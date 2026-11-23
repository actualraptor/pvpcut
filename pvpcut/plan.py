"""Turn a project folder of named clips + music into an edit plan (an edit decision list).

Rules come from the style bible:
- Order: intro -> rising run (calmer/lower-rated first, bigger fights and better kills later) -> finale -> outro.
- Each kill clip opens 1.5-3.5 s before its first kill, chosen so the first kill lands on a beat.
- Each clip ends 0.8-2.5 s after its last kill, on a beat ("let the kill land").
- Cuts get a white flash. Big kills (rating >= 4 or 'flash') get a kill flash; 'slowmo'/'freeze' as tagged.
- If clips run longer than the music, the lowest-rated clips are dropped first (never intro/finale/outro/'keep').
"""
from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path

from . import style as S
from .naming import Clip, scan_folder
from .media import probe, detect_kills, have
from .beats import track, nearest

MUSIC_EXTS = {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".wma"}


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
    for c in clips:
        info = probe(c.path)
        c.duration, c.has_audio = info["duration"], info["has_audio"]
        bad = [k for k in c.kills if k > c.duration]
        if bad:
            c.warnings.append(f"kill time(s) {bad} are after the clip ends ({c.duration:.1f}s), so they are ignored")
            c.kills = [k for k in c.kills if k <= c.duration]
        if not c.kills and c.type in ("kill", "multi", "group", "duel", "finale"):
            if detect and have("tesseract"):
                log(f"  reading HK text in {c.path.name} ...")
                c.kills = detect_kills(c.path, info["width"], info["height"])
                c.kills_source = "ocr"
                if not c.kills:
                    c.warnings.append("no kills found on screen; add times like 14s to the name")
            else:
                c.kills_source = "none"
                c.warnings.append("no kill times in the name, so no kill effects and no beat-matching "
                                  "(add times like 14s, or run with --detect)")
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
    names = []
    for s in songs:
        n = s.stem
        if len(n) > 3 and n[:2].isdigit() and n[2] in " _-.":
            n = n[3:].strip()
        names.append(n.replace("_", " "))
    return dst, names


def build(project: Path, detect=False, log=print) -> dict:
    cfg = json.loads((project / "movie.json").read_text(encoding="utf-8")) if (project / "movie.json").exists() else {}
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
    max_len = cfg.get("max_length") or (beats["duration"] - S.CREDITS_SECONDS if music else None)
    dropped = []

    while True:
        segs, t = [], 0.0
        for c in ordered:
            seg = _plan_clip(c, t, B)
            if seg is None:
                continue
            segs.append(seg)
            t = seg.start + seg.duration
        total = t
        if not max_len or total <= max_len + 0.5:
            break
        cands = [c for c in ordered if c.type not in ("intro", "outro") and not c.is_finale and "keep" not in c.tags]
        if not cands:
            break
        victim = min(cands, key=lambda c: (c.rating, len(c.kills), -c.duration))
        ordered.remove(victim)
        dropped.append(victim.path.name)

    credits_start = total
    plan = {
        "project": str(project), "movie": cfg, "songs": song_names, "music": str(music) if music else None,
        "bpm": beats["bpm"], "beats": B, "segments": [asdict(s) for s in segs],
        "cuts": [s.start for s in segs[1:]], "credits_start": round(credits_start, 3),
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


def _has_outro(segs):
    return bool(segs) and segs[-1].type == "outro"


def _plan_clip(c: Clip, t: float, B: list) -> Segment | None:
    kills = list(c.kills)
    if "keep" in c.tags:
        src_in, src_out = 0.0, c.duration
    elif kills:
        k0, kn = kills[0], kills[-1]
        # pre-roll: land the first kill on a beat
        lo = max(0.0, k0 - S.PREROLL_MAX)
        hi = max(0.0, k0 - S.PREROLL_MIN)
        src_in = max(0.0, k0 - 2.5)
        if B and hi > lo:
            best = None
            for cand in [lo + i * 0.05 for i in range(int((hi - lo) / 0.05) + 1)]:
                pcs = _pieces(cand, c.duration, kills, c.tags)
                tk = t + _out_time(pcs, None, k0)
                err = abs(nearest(B, tk) - tk)
                score = err + 0.02 * abs((k0 - cand) - 2.5)
                if best is None or score < best[0]:
                    best = (score, cand)
            src_in = best[1]
        elif hi <= lo:
            src_in = 0.0
        # post-roll: end on a beat after the last kill
        end_lo = min(c.duration, kn + S.POSTROLL_MIN)
        end_hi = min(c.duration, kn + S.POSTROLL_MAX)
        src_out = end_hi
        if B and end_hi > end_lo:
            freeze = kn if "freeze" in c.tags else None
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
        src_in = 0.0
        src_out = min(c.duration, cap)
        if B:
            te = nearest(B, t + src_out, lo=t + S.MIN_CLIP, hi=t + min(c.duration, cap))
            src_out = max(S.MIN_CLIP, min(c.duration, te - t))
    if src_out - src_in < S.MIN_CLIP / 2:
        return None
    freeze = kills[-1] if ("freeze" in c.tags and kills and src_in < kills[-1] < src_out) else None
    pcs = _with_freeze(_pieces(src_in, src_out, [k for k in kills if src_in <= k <= src_out], c.tags), freeze)
    dur = _seg_len(pcs, freeze)
    tl_kills = [round(t + _out_time(pcs, freeze, k), 3) for k in kills if src_in <= k <= src_out]
    flash = tl_kills if (c.rating >= 4 or "flash" in c.tags or "slowmo" in c.tags) else []
    return Segment(file=str(c.path), type=c.type, rating=c.rating, tags=sorted(c.tags),
                   src_in=round(src_in, 3), src_out=round(src_out, 3), pieces=[[round(a, 3), round(b, 3), sp] for a, b, sp in pcs],
                   freeze_at=freeze, kills_src=kills, start=round(t, 3), duration=round(dur, 3), kills=tl_kills,
                   flash_kills=flash, caption=c.caption, mute=("mute" in c.tags), has_audio=c.has_audio,
                   bw=("bw" in c.tags), notes=" ".join(c.notes))


def describe(plan: dict) -> str:
    lines = [f"Song(s): {', '.join(plan['songs']) or 'none'}   tempo {plan['bpm']} BPM",
             f"{'#':>2}  {'start':>6}  {'len':>5}  {'type':7} {'r':1}  {'source in-out':>15}  kills  effects   file"]
    for i, s in enumerate(plan["segments"], 1):
        fx = ",".join(x for x in s["tags"] if x in ("slowmo", "freeze", "bw", "flash", "mute")) or "-"
        lines.append(f"{i:>2}  {_ts(s['start']):>6}  {s['duration']:5.1f}  {s['type']:7} {s['rating']}  "
                     f"{s['src_in']:6.1f}-{s['src_out']:<6.1f}  {len(s['kills']):>5}  {fx:9} {Path(s['file']).name}")
    lines.append(f"Credits at {_ts(plan['credits_start'])}, movie length {_ts(plan['duration'])}")
    if plan["dropped"]:
        lines.append("Dropped to fit the song: " + ", ".join(plan["dropped"]))
    for f, ws in plan["warnings"].items():
        for w in ws:
            lines.append(f"! {f}: {w}")
    return "\n".join(lines)


def _ts(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"
