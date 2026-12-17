"""Clip filename grammar: plain words separated by spaces (or underscores), in any order.

    kill best 14s slowmo vs rogue.mp4
    02 group finale best 8s 10.5s 13s 1v3.mp4
    intro.mp4

Words the editor knows:
    what it is   intro, travel, funny, kill, duel, multi, group, finale, outro
    how good     filler, good, best            (nothing = normal)
    kill times   14s, 14.5s, 1m05s             (seconds from the start of the clip)
    extras       slowmo, freeze, bw, flash, mute, keep
    who/odds     vs rogue, 1v3
    order        a number at the start: 01, 02 ...
Anything else is a note and is ignored.

Older names (kill_r4_@14.2_vs-rogue) still work.
See NAMING.md for the user guide.
"""
from __future__ import annotations
import json, os, re
from dataclasses import dataclass, field
from pathlib import Path

# Moments a player can mark while watching a clip (the app's buttons): only kills go in the file name.
MARK_KINDS = {"start": "The fight starts (first hit)", "kill": "Someone I kill dies", "death": "I die (a fail, or the end of a fight)",
              "hit": "A big hit or crit", "moment": "Anything else worth keeping in the cut",
              "end": "The fight is over (the cut ends here)"}

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".webm", ".flv"}
MUSIC_EXTS = {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".wma"}

# type -> (energy weight for the rising run, plain description)
TYPES = {
    "intro":  (0, "Opening shot with no fighting (riding, flying in). Plays under the title."),
    "travel": (1, "A calm shot between fights: riding, scenery, waiting."),
    "funny":  (2, "A joke or a fail."),
    "kill":   (3, "One kill."),
    "duel":   (3, "A 1v1 duel."),
    "multi":  (4, "Two or more kills close together."),
    "group":  (5, "A group fight or battleground."),
    "finale": (6, "Your biggest fight. Goes last."),
    "outro":  (9, "Closing shot. Plays under the credits."),
}
TYPE_ALIASES = {"broll": "travel", "chill": "travel", "fight": "group", "bg": "group", "end": "outro",
                "opening": "intro", "fail": "funny", "joke": "funny", "double": "multi", "1v1": "duel"}

RATINGS = {"filler": 1, "meh": 1, "normal": 3, "ok": 3, "good": 4, "great": 4, "best": 5, "epic": 5}
RATING_WORD = {1: "filler", 2: "filler", 3: "", 4: "good", 5: "best"}

EFFECT_TAGS = {
    "slowmo": "Slow motion through each kill.",
    "freeze": "Freeze the picture on the last kill for a moment.",
    "bw":     "Black and white.",
    "flash":  "White flash on every kill (good and best kills already flash).",
    "mute":   "Turn off the game sound for this clip.",
    "keep":   "Never cut this clip out or shorten it.",
    "shake":  "Camera shake on the kill (good and best kills shake anyway).",
}
EFFECT_ALIASES = {"slow": "slowmo", "slowmotion": "slowmo", "blackwhite": "bw", "grey": "bw", "gray": "bw",
                  "nosnd": "mute", "nosound": "mute", "silent": "mute"}

CLASSES = {
    "warrior": "Warrior", "rogue": "Rogue", "mage": "Mage", "priest": "Priest", "warlock": "Warlock",
    "lock": "Warlock", "hunter": "Hunter", "druid": "Druid", "shaman": "Shaman", "paladin": "Paladin",
    "pally": "Paladin", "dk": "Death Knight", "deathknight": "Death Knight", "monk": "Monk",
    "dh": "Demon Hunter", "demonhunter": "Demon Hunter", "evoker": "Evoker",
    "horde": "Horde", "alliance": "Alliance", "everyone": "Everyone",
}
TWO_WORD = {("death", "knight"): "Death Knight", ("demon", "hunter"): "Demon Hunter"}


@dataclass
class Clip:
    path: Path
    type: str = "kill"
    order: int | None = None
    rating: int = 3
    tags: set = field(default_factory=set)
    kills: list = field(default_factory=list)
    matchup: str | None = None
    versus: str | None = None
    notes: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    duration: float = 0.0
    has_audio: bool = True
    kills_source: str = "filename"
    typed: bool = True
    marks: list = field(default_factory=list)    # extra moments from clip_names.json (see save_name)

    @property
    def events(self) -> list:
        """Every marked moment the cut should keep in view: kills, my deaths, big hits, other moments."""
        return sorted(set(self.kills) | {m["t"] for m in self.marks if m["kind"] != "kill"})

    @property
    def is_finale(self):
        return self.type == "finale" or "finale" in self.tags

    @property
    def caption(self):
        parts = [p for p in (self.matchup, self.versus) if p]
        return "  ".join(parts) if parts else None


_num = re.compile(r"^\d{1,3}$")
_secs = re.compile(r"^(?:(\d+)m)?(\d+(?:[.,]\d+)?)s$")              # 14s 14.5s 1m05s
_at = re.compile(r"^@(?:(\d+)m)?(\d+(?:[.,]\d+)?)s?$")             # old: @14.2 @1m02.5
_rating_old = re.compile(r"^r([1-5])$")
_matchup = re.compile(r"^(\d)(?:v|vs)(\d)$")


def _f(x):
    return float(x.replace(",", "."))


def parse(path: Path) -> Clip:
    words = [w for w in re.split(r"[\s_]+", path.stem) if w]
    c = Clip(path=path, typed=False)
    i = 0
    while i < len(words):
        raw = words[i]
        t = raw.lower()
        nxt = words[i + 1].lower() if i + 1 < len(words) else None
        if _num.match(t) and c.order is None and i == 0:
            c.order = int(t)
        elif (tt := TYPE_ALIASES.get(t, t)) in TYPES and not c.typed:
            c.type, c.typed = tt, True
        elif tt == "finale":
            c.tags.add("finale")
        elif t in RATINGS:
            c.rating = RATINGS[t]
        elif m := _rating_old.match(t):
            c.rating = int(m.group(1))
        elif (e := EFFECT_ALIASES.get(t, t)) in EFFECT_TAGS:
            c.tags.add(e)
        elif m := _secs.match(t):
            c.kills.append(int(m.group(1) or 0) * 60 + _f(m.group(2)))
        elif m := _at.match(t):
            c.kills.append(int(m.group(1) or 0) * 60 + _f(m.group(2)))
        elif m := _matchup.match(t):
            c.matchup = f"{m.group(1)} vs {m.group(2)}"
        elif t in ("vs", "versus") and nxt:
            n2 = words[i + 2].lower() if i + 2 < len(words) else None
            if (nxt, n2) in TWO_WORD:
                c.versus = "vs " + TWO_WORD[(nxt, n2)]; i += 2
            else:
                c.versus = "vs " + CLASSES.get(nxt, words[i + 1].replace("-", " ").title()); i += 1
        elif t.startswith("vs-") and len(t) > 3:                      # old style vs-rogue
            k = t[3:].replace("-", "")
            c.versus = "vs " + CLASSES.get(k, t[3:].replace("-", " ").title())
        elif t.startswith("@") or re.match(r"^\d+[.,]?\d*s\w+$", t):
            c.warnings.append(f"could not read the kill time '{raw}' (write it like 14s, 14.5s or 1m05s)")
        else:
            c.notes.append(raw)
        i += 1
    if not c.typed:
        c.warnings.append("pvpcut doesn't know what this clip is yet, so it is treated as a 'kill'. "
                          "Use 'Name my clips' (or start the file name with intro, travel, funny, kill, duel, "
                          "multi, group, finale or outro)")
    c.kills.sort()
    return c


def _secs_word(s: float) -> str:
    s = round(s, 2)
    if s >= 60:
        m = int(s // 60)
        r = round(s - m * 60, 2)
        return f"{m}m{int(r):02d}s" if r == int(r) else f"{m}m{int(r):02d}{str(round(r % 1, 2))[1:]}s"
    return f"{s:g}s"


def build_name(type_: str, kills=(), rating: int = 3, effects=(), versus: str | None = None,
               matchup: str | None = None, order: int | None = None, note: str = "") -> str:
    """Make a clean, readable clip name (without extension) that parse() reads back the same way."""
    parts = []
    if order is not None:
        parts.append(f"{order:02d}")
    parts.append(type_)
    if RATING_WORD.get(rating):
        parts.append(RATING_WORD[rating])
    parts += [_secs_word(k) for k in sorted(kills)]
    parts += [e for e in effects if e in EFFECT_TAGS]
    if matchup:
        parts.append(matchup.replace(" ", "").replace("vs", "v"))
    if versus:
        parts += ["vs", re.sub(r"^vs ", "", versus.lower()).replace(" ", "-")]
    if note:
        parts.append(re.sub(r"[^\w\-]+", "-", note.strip()).strip("-"))
    return " ".join(p for p in parts if p)


def parse_time_input(text: str) -> list[float]:
    """Read kill times the way people type them: '14 22.5 1:05 1m05s 75s'."""
    out = []
    for w in re.split(r"[\s,;]+", text.strip()):
        if not w:
            continue
        w = w.lower().rstrip("s")
        if m := re.match(r"^(\d+)[:m](\d+(?:\.\d+)?)$", w):
            out.append(int(m.group(1)) * 60 + float(m.group(2)))
        elif re.match(r"^\d+(?:\.\d+)?$", w):
            out.append(float(w))
        else:
            raise ValueError(w)
    return sorted(out)


def parse_against(txt: str) -> tuple[str | None, str | None]:
    """What a player types for the opponent ('rogue', 'death knight', '1v3') -> (versus, matchup)."""
    txt = txt.strip().lower()
    if not txt:
        return None, None
    if m := re.match(r"^(\d)\s*(?:v|vs)\s*(\d)$", txt):
        return None, f"{m.group(1)} vs {m.group(2)}"
    w = txt.replace("vs", "").split()
    return TWO_WORD.get(tuple(w[:2])) or CLASSES.get("".join(w)) or txt.title(), None


# Names given by the helpers live in this list next to clips/, so the player's own files are never renamed.
NAMES_FILE = "clip_names.json"


def _names_path(clip: Path) -> Path:
    return clip.parent.parent / NAMES_FILE


def load_names(folder: Path) -> dict:
    f = folder.parent / NAMES_FILE
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except (OSError, ValueError):
        return {}


def save_name(clip: Path, name: str, marks: list | None = None) -> None:
    """Remember a pvpcut name for this clip (without touching the clip itself).
    marks: extra moments that don't fit in a name, [{"t": 12.3, "kind": "death"|"hit"|"moment"|"kill", "note": ""}].
    Kill times stay in the name; a 'kill' mark only carries its note."""
    names = load_names(clip.parent)
    marks = [{"t": round(float(m["t"]), 2), "kind": m["kind"], "note": str(m.get("note", "")).strip()}
             for m in (marks or []) if m.get("kind") in MARK_KINDS and (m["kind"] != "kill" or m.get("note"))]
    names[clip.name] = {"name": name, "marks": marks} if marks else name
    tmp = _names_path(clip).with_suffix(".tmp")
    tmp.write_text(json.dumps(names, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, _names_path(clip))


def parse_clip(path: Path, names: dict | None = None) -> Clip:
    """Like parse(), but a name saved by the helpers wins over the file name."""
    names = load_names(path.parent) if names is None else names
    if path.name not in names:
        return parse(path)
    entry = names[path.name]
    entry = entry if isinstance(entry, dict) else {"name": entry}
    c = parse(Path(entry.get("name", "") + path.suffix))
    c.path = path
    c.marks = sorted((m for m in entry.get("marks", []) if m.get("kind") in MARK_KINDS), key=lambda m: m["t"])
    return c


def scan_folder(folder: Path) -> list[Clip]:
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in VIDEO_EXTS)
    names = load_names(folder)
    return [parse_clip(p, names) for p in files]
