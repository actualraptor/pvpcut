"""Clip filename grammar.

A clip name is a list of tokens separated by underscores, in any order:

    [NN]_<type>_[rN]_[tags...]_[@kill ...]_[free words].mp4

    01_intro.mp4
    kill_r4_slowmo_@14.2.mp4
    group_r5_finale_1v3_@8.1_@10.6_@13.0.mp4
    duel_r4_vs-rogue_freeze_@22.mp4

See NAMING.md for the full guide.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".webm", ".flv"}

# type -> (energy weight used for the rising run, description)
TYPES = {
    "intro":  (0, "Cinematic opener, plays under the title card. No kills expected."),
    "broll":  (1, "Atmosphere: riding, flying, standing in a zone. Used as breathers."),
    "funny":  (2, "A joke or fail. Placed early or between fights."),
    "kill":   (3, "A single kill."),
    "duel":   (3, "A 1v1 duel."),
    "multi":  (4, "Two or more kills close together."),
    "group":  (5, "Group or battleground fight."),
    "finale": (6, "The biggest fight. Always placed last before the outro."),
    "outro":  (9, "Closing shot, plays under the credits."),
}
EFFECT_TAGS = {
    "slowmo": "Slow-motion (45%) through each kill.",
    "freeze": "Freeze frame on the last kill of the clip.",
    "bw":     "Whole clip in grayscale.",
    "flash":  "Extra white flash on every kill (kills already flash by default if rating >= 4).",
    "nosnd":  "Mute the game sound of this clip.",
    "keep":   "Never drop or shorten this clip to fit the song.",
    "finale": "Treat this clip as the finale even if its type is something else.",
}
CLASSES = ["warrior", "rogue", "mage", "priest", "warlock", "hunter", "druid", "shaman", "paladin",
           "deathknight", "dk", "monk", "dh", "demonhunter", "evoker"]


@dataclass
class Clip:
    path: Path
    type: str = "kill"
    order: int | None = None
    rating: int = 3
    tags: set = field(default_factory=set)
    kills: list = field(default_factory=list)       # seconds into the clip
    matchup: str | None = None                       # e.g. "1 vs 3"
    versus: str | None = None                        # e.g. "vs Rogue"
    notes: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    duration: float = 0.0
    has_audio: bool = True
    kills_source: str = "filename"

    @property
    def is_finale(self):
        return self.type == "finale" or "finale" in self.tags

    @property
    def caption(self):
        parts = [p for p in (self.matchup, self.versus) if p]
        return "  ".join(parts) if parts else None


_num = re.compile(r"^\d{1,3}$")
_rating = re.compile(r"^r([1-5])$")
_kill = re.compile(r"^@(?:(\d+)m)?(\d+(?:\.\d+)?)s?$")       # @14.2  @1m02.5
_kill_colon = re.compile(r"^@(\d+)[.:-](\d{2}(?:\.\d+)?)$")   # @1-02.5 (colon not allowed on Windows)
_matchup = re.compile(r"^(\d)v(\d)$")


def parse(path: Path) -> Clip:
    stem = path.stem
    tokens = [t for t in re.split(r"[_\s]+", stem) if t]
    c = Clip(path=path)
    found_type = False
    for raw in tokens:
        t = raw.lower()
        if _num.match(t) and c.order is None:
            c.order = int(t)
        elif t in TYPES and not found_type:
            c.type, found_type = t, True
        elif t in TYPES and t == "finale":
            c.tags.add("finale")
        elif m := _rating.match(t):
            c.rating = int(m.group(1))
        elif t in EFFECT_TAGS:
            c.tags.add(t)
        elif m := _kill.match(t):
            c.kills.append(int(m.group(1) or 0) * 60 + float(m.group(2)))
        elif (m := _kill_colon.match(t)) and len(m.group(2)) >= 2:
            c.kills.append(int(m.group(1)) * 60 + float(m.group(2)))
        elif m := _matchup.match(t):
            c.matchup = f"{m.group(1)} vs {m.group(2)}"
        elif t.startswith("vs-") and len(t) > 3:
            c.versus = "vs " + t[3:].replace("-", " ").title()
        elif t.startswith("@"):
            c.warnings.append(f"could not read kill time '{raw}' (use @14.2 or @1m02.5)")
        else:
            c.notes.append(raw)
    if not found_type:
        c.warnings.append("no clip type in name; treated as 'kill' (add intro/kill/multi/group/duel/funny/broll/finale/outro)")
    c.kills.sort()
    return c


def scan_folder(folder: Path) -> list[Clip]:
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in VIDEO_EXTS)
    return [parse(p) for p in files]
