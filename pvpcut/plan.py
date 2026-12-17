"""Turn a project folder of named clips + music into an edit plan (an edit decision list).

Rules come from the style bible:
- Order: intro -> rising run (calmer/lower-rated first, bigger fights and better kills later) -> finale -> outro.
- Each kill clip opens 1.5-3.5 s before its first kill, chosen so the first kill lands on a beat.
- Each clip ends 0.8-2.5 s after its last kill, on a beat ("let the kill land").
- Cuts get a white flash. Big kills (rating >= 4 or 'flash') get a kill flash; 'slowmo'/'freeze' as tagged.
- If clips run longer than the music, the lowest-rated clips are dropped first (never intro/finale/outro/'keep').
"""
from __future__ import annotations
import json, random, re, zlib
from dataclasses import dataclass, field, asdict
from pathlib import Path

from . import style as S
from .naming import Clip, scan_folder, MUSIC_EXTS
from .media import probe, detect_kills, have, read_found
from .beats import track, nearest


@dataclass
class Segment:
    file: str
    type: str
    rating: int
    tags: list
    src_in: float
    src_out: float
    pieces: list                 # [[a, b, speed], ...] in source seconds
    freeze_at: float | None      # source time of freeze frame, inserted after the piece ending there
    kills_src: list
    start: float = 0.0           # timeline start
    duration: float = 0.0
    kills: list = field(default_factory=list)       # timeline times
    flash_kills: list = field(default_factory=list)
    caption: str | None = None
    mute: bool = False
    has_audio: bool = True
    bw: bool = False
    notes: str = ""
    marks: list = field(default_factory=list)       # marked moments on the timeline: deaths, big hits, notes
    members: list = field(default_factory=list)     # type 'tiles' only: the clips of the tile build-up
    shake: list = field(default_factory=list)       # timeline times of camera shakes
    finish: str = ""                                # type 'tiles' only: how the grid ends (S.TILE_FINISHES)


def _out_time(pieces, freeze_at, src_t):
    """Segment-relative output time at which source time src_t appears."""
    t = 0.0
    for a, b, sp in pieces:
        if src_t <= b:
            return t + max(0.0, src_t - a) / sp
        t += (b - a) / sp
        if freeze_at is not None and abs(b - freeze_at) < 1e-6:
            t += S.FREEZE_SECONDS
    return t


def _pieces(src_in, src_out, kills, tags):
    if "slowmo" not in tags or not kills:
        return [[src_in, src_out, 1.0]]
    pieces, cur = [], src_in
    for k in kills:
        a, b = max(cur, k - S.SLOWMO_PRE), min(src_out, k + S.SLOWMO_POST)
        if b - a < 0.3:
            continue
        if a > cur + 0.05:
            pieces.append([cur, a, 1.0])
        pieces.append([a, b, S.SLOWMO_SPEED])
        cur = b
    if src_out > cur + 0.05:
        pieces.append([cur, src_out, 1.0])
    return pieces or [[src_in, src_out, 1.0]]


def _with_freeze(pieces, freeze_at):
    """Split pieces so one ends exactly at freeze_at."""
    if freeze_at is None:
        return pieces
    out = []
    for a, b, sp in pieces:
        if a < freeze_at < b - 0.05:
            out += [[a, freeze_at, sp], [freeze_at, b, sp]]
        else:
            out.append([a, b, sp])
    return out


def _seg_len(pieces, freeze_at):
    return sum((b - a) / sp for a, b, sp in pieces) + (S.FREEZE_SECONDS if freeze_at is not None else 0)


def load_clips(project: Path, detect: bool, log=print) -> list[Clip]:
    clips = scan_folder(project / "clips")
    found = read_found(project)
    for c in clips:
        info = probe(c.path)
        c.duration, c.has_audio = info["duration"], info["has_audio"]
        bad = [k for k in c.kills if k > c.duration]
        if bad:
            c.warnings.append(f"kill time(s) {bad} are after the clip ends ({c.duration:.1f}s), so they are ignored")
            c.kills = [k for k in c.kills if k <= c.duration]
        c.marks = [m for m in c.marks if m["t"] <= c.duration]
        if not c.events and c.type in ("kill", "multi", "group", "duel", "finale"):
            if c.path.name in found:
                c.kills, c.kills_source = found[c.path.name], "found"
                c.warnings.append("kills were found by reading the screen but nobody checked them yet "
                                  "(check them in 'Name your clips')")
            elif detect and have("tesseract"):
                log(f"  reading HK text in {c.path.name} ...")
                c.kills = detect_kills(c.path, info["width"], info["height"])
                c.kills_source = "ocr"
                if not c.kills:
                    c.warnings.append("no kills found on screen; add times like 14s to the name")
            else:
                c.kills_source = "none"
                c.warnings.append("no kill times in the name, so no kill effects and no beat-matching "
                                  "(mark them with 'Name my clips', or install Tesseract with 'Check / install requirements' "
                                  "so pvpcut can find them itself)")
    return clips


def order_clips(clips: list[Clip]) -> list[Clip]:
    from .naming import TYPES
    def bucket(c):
        if c.type == "intro": return 0
        if c.type == "outro": return 3
        if c.is_finale: return 2
        return 1
    return sorted(clips, key=lambda c: (bucket(c), c.order if c.order is not None else 999,
                                        TYPES[c.type][0], c.rating, len(c.kills), c.path.name))


def concat_music(project: Path, out: Path) -> tuple[Path | None, list[str]]:
    songs = sorted(p for p in (project / "music").iterdir() if p.suffix.lower() in MUSIC_EXTS) \
        if (project / "music").exists() else []
    if not songs:
        return None, []
    dst = out / "music_joined.wav"
    import subprocess
    args = ["ffmpeg", "-v", "error", "-y"]
    for s in songs:
        args += ["-i", str(s)]
    fc = "".join(f"[{i}:a]aformat=sample_rates=44100:channel_layouts=stereo[a{i}];" for i in range(len(songs)))
    fc += "".join(f"[a{i}]" for i in range(len(songs))) + f"concat=n={len(songs)}:v=0:a=1[m]"
    subprocess.run(args + ["-filter_complex", fc, "-map", "[m]", str(dst)], check=True)
    return dst, [song_title(s.stem) for s in songs]


_JUNK = re.compile(r"\s*[\(\[][^\)\]]*\b(official|video|audio|lyrics?|hd|hq|4k|remaster(ed)?|visuali[sz]er)\b"
                   r"[^\)\]]*[\)\]]", re.I)


def song_title(stem: str) -> str:
    """'01 Dark_Tranquillity-Lethe (Official Video)' -> 'Dark Tranquillity - Lethe' for the credits."""
    n = re.sub(r"^\d{1,2}[ _.\-]+", "", stem).replace("_", " ")
    n = _JUNK.sub("", n).strip()
    n = re.sub(r"\s+-\s+[^-]*\bRecords?$", "", n, flags=re.I)          # "... - Century Media Records"
    if " - " not in n and n.count("-") == 1:
        n = " - ".join(x.strip() for x in n.split("-"))
    return re.sub(r"\s+", " ", n).strip() or stem


def load_movie(project: Path) -> dict:
    f = project / "movie.json"
    if not f.exists():
        return {}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except ValueError as e:
        raise SystemExit(f"movie.json has a typing mistake near line {getattr(e, 'lineno', '?')}.\n"
                         f"Use the menu option 'Movie title and credits' to fill it in again, "
                         f"or fix it in Notepad: {f}")


def build(project: Path, detect=False, log=print) -> dict:
    cfg = load_movie(project)
    out = project / "out"
    out.mkdir(exist_ok=True)
    clips = load_clips(project, detect, log)
    if not clips:
        raise SystemExit("No video clips found in clips/. See NAMING.md.")
    music, song_names = concat_music(project, out)
    beats = {"beats": [], "downbeats": [], "bpm": 0, "duration": 0}
    if music:
        log("  finding the beat ...")
        beats = track(music)
        log(f"  {beats['bpm']} BPM, {len(beats['beats'])} beats, song length {beats['duration']:.1f}s")
    B = beats["beats"]

    ordered = order_clips(clips)
    # Each movie gets its own editing choices (tile finish, transition order), the same every time it's rendered
    rng = random.Random(zlib.crc32(f"{cfg.get('name', '')}|{cfg.get('tagline', '')}".encode()))
    finish = rng.choice(S.TILE_FINISHES)
    for c in ordered:   # the movie's last fight ends on a freeze frame before the credits (bible: freeze frame)
        if c.is_finale and c.kills:
            c.tags.add("freeze")
    max_len = cfg.get("max_length") or (min(beats["duration"], S.MOVIE_MAX) - S.CREDITS_SECONDS if music else None)
    dropped = []

    while True:
        segs, t = [], 0.0
        tiles = _tile_members(ordered) if cfg.get("tiles", True) else []
        for c in ordered:
            if c in tiles[:-1]:
                continue                    # played inside the tile build-up, which sits where the last one was
            seg = _plan_tiles(tiles, t, B, beats.get("downbeats"), finish) if (tiles and c is tiles[-1]) \
                else _plan_clip(c, t, B)
            if seg is None:
                continue
            segs.append(seg)
            t = seg.start + seg.duration
        total = t
        if not max_len or total <= max_len + 0.5:
            break
        cands = [c for c in ordered if c.type not in ("intro", "outro") and not c.is_finale and "keep" not in c.tags]
        funny = [c for c in cands if c.type == "funny"]
        if len(funny) == 1:             # keep one fail or joke: the bible's classics mixed comedy into the run
            cands.remove(funny[0])
        if not cands:
            break
        victim = min(cands, key=lambda c: (c.rating, len(c.kills), -c.duration))
        ordered.remove(victim)
        dropped.append(victim.path.name)

    credits_start = total
    styles = _cut_styles(segs, rng.sample(S.TRANSITIONS, len(S.TRANSITIONS)))  # also gives their extra lead-in
    plan = {
        "project": str(project), "movie": cfg, "songs": song_names, "music": str(music) if music else None,
        "bpm": beats["bpm"], "beats": B, "segments": [asdict(s) for s in segs],
        "cuts": [s.start for s in segs[1:]], "credits_start": round(credits_start, 3),
        "cut_styles": styles,
        "duration": round(credits_start + (S.CREDITS_SECONDS if not _has_outro(segs) else 0), 3),
        "dropped": dropped,
        "warnings": {c.path.name: c.warnings for c in clips if c.warnings},
    }
    if _has_outro(segs):
        o = segs[-1]
        plan["credits_start"] = round(max(o.start, o.start + o.duration - S.CREDITS_SECONDS), 3)
        plan["duration"] = round(max(total, plan["credits_start"] + S.CREDITS_SECONDS), 3)
    (out / "plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    return plan


def _cut_styles(segs: list, order=S.TRANSITIONS) -> list[str]:
    """How each cut looks: 'slam' out of the tile build-up, 'dip' (to black) between sections, a moving
    transition (S.TRANSITIONS) every S.TRANS_EVERY-th cut inside a section, else the white 'flash'.
    A moving transition overlaps the clips, so the incoming clip starts S.TRANS_SECONDS earlier in its source;
    its kills stay where they were on the timeline (and on the beat)."""
    out, n_moving, since = [], 0, 0
    T = S.TRANS_SECONDS
    for a, b in zip(segs, segs[1:]):
        since += 1
        if a.type == "tiles":
            style = "slam"
        elif _section(a) != _section(b):
            style, since = "dip", 0
        elif since % S.TRANS_EVERY == 0 and b.type != "tiles" and b.pieces and b.pieces[0][2] == 1 \
                and b.src_in >= T and b.start >= a.start + T + 1.0:
            style = order[n_moving % len(order)]
            n_moving += 1
            b.src_in = round(b.src_in - T, 3)
            b.pieces[0][0] = b.src_in
            b.start = round(b.start - T, 3)
            b.duration = round(b.duration + T, 3)
        else:
            style = "flash"
        if style == "slam":
            b.shake = sorted(set(b.shake) | {b.start})
        out.append(style)
    return out


def _section(s) -> str:
    """The movie's sections; a cut between two of them dips to black instead of flashing white."""
    if s.type in ("multi", "group"):
        return "big"
    return s.type if s.type in ("intro", "tiles", "finale", "outro") else "run"


def _has_outro(segs):
    return bool(segs) and segs[-1].type == "outro"


def _tile_members(ordered: list[Clip]) -> list[Clip]:
    """The tile build-up: up to 4 of the best single-kill clips of the run (good/best first)."""
    ok = [c for c in ordered if c.type in ("kill", "duel") and len(c.kills) == 1 and c.rating >= 3
          and "keep" not in c.tags and c.kills[0] >= S.TILE_EXEC_PRE + S.TILE_CUT_BEFORE
          and c.kills[0] + 0.5 <= c.duration]
    best = sorted(ok, key=lambda c: (c.rating, ordered.index(c)))[-S.TILE_MAX:]
    if len(best) < 2 or max(c.rating for c in best) < S.TILE_MIN_RATING:
        return []
    return sorted(best, key=ordered.index)


def _tile_times(members):
    """Per member: play seconds in its tile and when it freezes; then when all kills fire, and the length."""
    parts, off, freezes = [], 0.0, []
    for m in members:
        play = max(0.5, m["kill"] - S.TILE_CUT_BEFORE - m["src_in"])
        parts.append(play)
        off += play
        freezes.append(off)
        off += S.TILE_FREEZE
    exec_at = off + S.TILE_GRID_HOLD + S.TILE_EXEC_PRE
    return parts, freezes, exec_at, exec_at + S.TILE_EXEC_POST


def _plan_tiles(clips: list[Clip], t: float, B: list, downbeats: list | None = None, finish="slam") -> Segment:
    members = [{"file": str(c.path), "kill": c.kills[0], "src_in": max(0.0, c.kills[0] - S.TILE_LEAD),
                "duration": c.duration, "has_audio": c.has_audio, "mute": "mute" in c.tags, "bw": "bw" in c.tags}
               for c in clips]
    grid = downbeats or B           # all the kills land together, on a downbeat when the song has them
    if grid:    # slide the first clip's start (up to 1.5 s) so the shared kill lands on it
        base, best = members[0]["src_in"], None
        lo = max(0.0, base - 1.5)
        hi = min(members[0]["kill"] - S.TILE_CUT_BEFORE - 0.5, base + 1.5)
        for i in range(int(max(0.0, hi - lo) / 0.05) + 1):
            members[0]["src_in"] = lo + i * 0.05
            tk = t + _tile_times(members)[2]
            err = abs(nearest(grid, tk) - tk)
            if best is None or err < best[0]:
                best = (err, members[0]["src_in"])
        members[0]["src_in"] = round(best[1], 3)
    parts, freezes, exec_at, dur = _tile_times(members)
    for m, p in zip(members, parts):
        m["play"] = round(p, 3)
    hit = round(t + exec_at, 3)
    return Segment(file="", type="tiles", rating=max(c.rating for c in clips), tags=[], src_in=0.0, src_out=0.0,
                   pieces=[], freeze_at=None, kills_src=[], start=round(t, 3), duration=round(dur, 3),
                   kills=[hit], flash_kills=[round(t + f, 3) for f in freezes] + [hit], caption=None,
                   has_audio=True, shake=[hit], finish=finish,
                   notes="tile build-up: " + ", ".join(c.path.name for c in clips), members=members)


def _plan_clip(c: Clip, t: float, B: list) -> Segment | None:
    kills = list(c.kills)
    events = c.events                   # kills plus my deaths, big hits and other marked moments
    if "keep" in c.tags:
        src_in, src_out = 0.0, c.duration
    elif events:
        starts = [m["t"] for m in c.marks if m["kind"] == "start"]
        e0, kn = events[0], events[-1]
        k0 = kills[0] if kills else e0  # the moment that lands on a beat: first kill, else first marked moment
        # pre-roll: open 1.5-3.5 s before the fight starts. Without a 'fight starts' marker, show FIGHT_LEAD
        # seconds of fight before the first kill (a kill alone isn't a fight), landing k0 on a beat.
        if starts:      # but never more than FIGHT_LEAD before the first kill: long lulls lose the viewer
            s0 = max(min(starts), kills[0] - S.FIGHT_LEAD.get(c.rating, 8.0)) if kills else min(starts)
            lo, hi = max(0.0, s0 - S.PREROLL_MAX), max(0.0, s0 - S.PREROLL_MIN)
        else:
            lead = S.FIGHT_LEAD.get(c.rating, 8.0) if kills else 0.0
            lo = max(0.0, e0 - lead - S.PREROLL_MAX)
            hi = max(0.0, e0 - max(lead, S.PREROLL_MIN))
        mid = (lo + hi) / 2
        src_in = mid
        if B and hi > lo:
            best = None
            for cand in [lo + i * 0.05 for i in range(int((hi - lo) / 0.05) + 1)]:
                pcs = _pieces(cand, c.duration, kills, c.tags)
                tk = t + _out_time(pcs, None, k0)
                err = abs(nearest(B, tk) - tk)
                score = err + 0.02 * abs(cand - mid)
                if best is None or score < best[0]:
                    best = (score, cand)
            src_in = best[1]
        elif hi <= lo:
            src_in = 0.0
        # post-roll: end on a beat after the last marked moment
        ends = [m["t"] for m in c.marks if m["kind"] == "end"]
        if ends:        # 'fight is over' marker: end right there (but never before a kill has landed)
            last = max(max(ends), (kills[-1] + S.POSTROLL_MIN) if kills else 0.0)
            end_hi = min(c.duration, last)          # never past it: what follows may be a loading screen
            before = [e for e in events if e < end_hi and e not in ends]    # the death or kill it ends on stays in
            end_lo = min(end_hi, max(src_in + S.MIN_CLIP, end_hi - S.POSTROLL_MIN, max(before, default=0) + 0.2))
        else:
            end_lo = min(c.duration, kn + S.POSTROLL_MIN)
            end_hi = min(c.duration, kn + S.POSTROLL_MAX)
        src_out = end_hi
        if B and end_hi > end_lo:
            freeze = kills[-1] if ("freeze" in c.tags and kills) else None
            best = None
            for cand in [end_lo + i * 0.05 for i in range(int((end_hi - end_lo) / 0.05) + 1)]:
                pcs = _with_freeze(_pieces(src_in, cand, kills, c.tags), freeze)
                te = t + _seg_len(pcs, freeze)
                err = abs(nearest(B, te) - te)
                if best is None or err < best[0] - 1e-9:
                    best = (err, cand)
            src_out = best[1]
        # clip too long between kills? keep it; long fights are the point
    else:
        cap = S.NO_KILL_MAX.get(c.type, S.DEFAULT_MAX_CLIP)
        length = min(c.duration, cap)
        if B:
            te = nearest(B, t + length, lo=t + S.MIN_CLIP, hi=t + length)
            length = max(S.MIN_CLIP, min(c.duration, te - t))
        if c.type in ("intro", "travel", "outro"):
            src_in, src_out = 0.0, length
        else:   # a fight or fail with nothing marked: players stop recording after it ends, so keep the END
            src_in, src_out = max(0.0, c.duration - length), c.duration
    if src_out - src_in < S.MIN_CLIP / 2:
        return None
    freeze = kills[-1] if ("freeze" in c.tags and kills and src_in < kills[-1] < src_out) else None
    pcs = _with_freeze(_pieces(src_in, src_out, [k for k in kills if src_in <= k <= src_out], c.tags), freeze)
    dur = _seg_len(pcs, freeze)
    tl_kills = [round(t + _out_time(pcs, freeze, k), 3) for k in kills if src_in <= k <= src_out]
    flash = tl_kills if (c.rating >= 4 or {"flash", "slowmo"} & c.tags) else ([round(t + _out_time(pcs, freeze, freeze), 3)] if freeze is not None else [])
    return Segment(file=str(c.path), type=c.type, rating=c.rating, tags=sorted(c.tags),
                   src_in=round(src_in, 3), src_out=round(src_out, 3), pieces=[[round(a, 3), round(b, 3), sp] for a, b, sp in pcs],
                   freeze_at=freeze, kills_src=kills, start=round(t, 3), duration=round(dur, 3), kills=tl_kills,
                   flash_kills=flash, shake=tl_kills if (c.rating >= 4 or "shake" in c.tags) else [], caption=c.caption, mute=("mute" in c.tags), has_audio=c.has_audio,
                   bw=("bw" in c.tags), notes=" ".join(c.notes),
                   marks=[{**m, "t": round(t + _out_time(pcs, freeze, m["t"]), 3)} for m in c.marks
                          if src_in <= m["t"] <= src_out])


def describe(plan: dict) -> str:
    lines = [f"Song(s): {', '.join(plan['songs']) or 'none'}   tempo {plan['bpm']} BPM",
             f"{'#':>2}  {'start':>6}  {'len':>5}  {'type':7} {'r':1}  {'source in-out':>15}  kills  effects   file"]
    for i, s in enumerate(plan["segments"], 1):
        fx = ",".join(x for x in s["tags"] if x in ("slowmo", "freeze", "bw", "flash", "mute", "shake")) or "-"
        lines.append(f"{i:>2}  {_ts(s['start']):>6}  {s['duration']:5.1f}  {s['type']:7} {s['rating']}  "
                     f"{s['src_in']:6.1f}-{s['src_out']:<6.1f}  {len(s['kills']):>5}  {fx:9} "
                     + (s.get("notes", "") if s["type"] == "tiles" else Path(s["file"]).name))
    lines.append(f"Credits at {_ts(plan['credits_start'])}, movie length {_ts(plan['duration'])}")
    if plan["dropped"]:
        lines.append("Dropped to fit the song: " + ", ".join(plan["dropped"]))
    for f, ws in plan["warnings"].items():
        for w in ws:
            lines.append(f"! {f}: {w}")
    return "\n".join(lines)


def _ts(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"
