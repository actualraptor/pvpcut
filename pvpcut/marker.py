"""Clip naming for the app's 'Name my clips' step: what the page shows for a clip, and saving what the
player picked. Names are saved in clip_names.json (see naming.save_name); the clip files are never changed."""
from __future__ import annotations
import re, subprocess
from pathlib import Path

from .naming import TYPES, EFFECT_TAGS, MARK_KINDS, build_name, parse_against, save_name, scan_folder
from .media import probe, forget_found

PLAYABLE = {".mp4", ".webm", ".mkv", ".mov"}      # what the app window / browser can play


def clip_info(c) -> dict:
    notes = {m["t"]: m["note"] for m in c.marks if m["kind"] == "kill"}
    marks = sorted([{"t": k, "kind": "kill", "note": notes.get(k, "")} for k in c.kills] +
                   [m for m in c.marks if m["kind"] != "kill"], key=lambda m: m["t"])
    return {"file": c.path.name, "typed": c.typed, "type": c.type, "kills": c.kills, "marks": marks, "rating": c.rating,
            "tags": sorted(t for t in c.tags if t in EFFECT_TAGS), "order": c.order,
            "note": " ".join(c.notes) if c.typed else "",      # words of a camera-style file name aren't notes
            "against": c.matchup.replace(" vs ", "v") if c.matchup else (c.versus[3:] if c.versus else ""),
            "playable": c.path.suffix.lower() in PLAYABLE}


def _breaks(clip: Path) -> list[tuple[float, float]]:
    """Stretches that aren't the fight: loading screens, the world map, ghost/graveyard, alt-tab to the desktop.
    They show up as 2+ hard picture changes within 1.5 s (a single change is usually just the camera swinging);
    a break lasts until the next change within 5 s, if any."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(clip), "-an", "-vf",
                        "scale=320:-2,select='gt(scene,0.2)',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True)
    cuts = sorted(float(m) for m in re.findall(r"pts_time:([\d.]+)", r.stderr))
    out, i = [], 0
    while i < len(cuts):
        j = i
        while j + 1 < len(cuts) and cuts[j + 1] - cuts[j] <= 1.5:
            j += 1
        if j > i:
            end = cuts[j + 1] if j + 1 < len(cuts) and cuts[j + 1] - cuts[j] <= 5.0 else cuts[j]
            out.append((cuts[i], end))
            j += 1 if end != cuts[j] else 0
        i = j + 1
    return out


def suggest(folder: Path, file: str) -> list[dict]:
    """Suggested 'fight starts' / 'fight over' markers for a player to check: the fight is taken to start
    FIGHT_LEAD (by rating) before the first kill or death, but never before a hard picture change, and to be over
    shortly after the last one, before any loading screen or map that follows."""
    from . import style as S
    clip = folder / Path(file).name
    c = next(c for c in scan_folder(folder) if c.path == clip)
    dur = probe(clip)["duration"]
    events = sorted(set(c.kills) | {m["t"] for m in c.marks if m["kind"] in ("death", "hit", "moment")})
    if not events:
        return []
    breaks = _breaks(clip)
    first, last = events[0], events[-1]
    start = max(0.0, first - S.FIGHT_LEAD.get(c.rating, 8.0))
    start = max([start] + [b + 0.3 for a, b in breaks if a < first - 2.0 and b + 0.3 < first - 1.0])
    after = [a for a, b in breaks if last < a <= last + 6.0]
    end = min(dur, (after[0] - 0.2) if after else last + 1.5)
    note = "suggested, check it"
    return [{"t": round(start, 2), "kind": "start", "note": note}, {"t": round(end, 2), "kind": "end", "note": note}]


def save(folder: Path, d: dict) -> dict:
    """Build and save a name from what the page sent. Returns the clip as pvpcut now reads it."""
    clip = folder / Path(d["file"]).name
    if not clip.is_file():
        raise ValueError(f"{d['file']} is not in the clips folder any more")
    if d.get("type") not in TYPES:
        raise ValueError("pick what the clip is first")
    versus, matchup = parse_against(d.get("against", ""))
    # saving is the player's check, so a suggestion they kept is no longer "to check"
    marks = [{"t": round(float(m["t"]), 2), "kind": m["kind"], "note": re.sub(r"^suggested, check it$", "", str(m.get("note", "")))}
             for m in d.get("marks", []) if m.get("kind") in MARK_KINDS]
    if "marks" not in d:                                 # older callers send only kill times
        marks = [{"t": round(float(k), 2), "kind": "kill", "note": ""} for k in d.get("kills", [])]
    kills = sorted({m["t"] for m in marks if m["kind"] == "kill"})
    try:
        dur = probe(clip)["duration"]
    except Exception:
        dur = None
    last = max((m["t"] for m in marks), default=None)
    if dur and last is not None and last > dur + 0.05:
        raise ValueError(f"a marker at {last:g} s is after the clip ends ({dur:.1f} s). Remove it or fix the time")
    stem = build_name(d["type"], kills, int(d.get("rating", 3)), [e for e in d.get("tags", []) if e in EFFECT_TAGS],
                      versus, matchup, d.get("order"), d.get("note", ""))
    save_name(clip, stem, marks)
    forget_found(folder.parent, clip.name)
    c = next(c for c in scan_folder(folder) if c.path == clip)
    return {**clip_info(c), "name": stem}
