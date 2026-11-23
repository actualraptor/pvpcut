"""Interactive helper: asks a few questions per clip and renames it to a clean pvpcut name."""
from __future__ import annotations
import os, platform, re, subprocess, sys
from pathlib import Path

from .naming import (TYPES, EFFECT_TAGS, CLASSES, TWO_WORD, scan_folder, build_name, parse_time_input,
                     parse, VIDEO_EXTS)

TYPE_MENU = ["intro", "travel", "funny", "kill", "duel", "multi", "group", "finale", "outro"]
RATE_MENU = [(1, "filler"), (3, "normal"), (4, "good"), (5, "best")]
FX_MENU = list(EFFECT_TAGS)
NO_KILL_TYPES = {"intro", "travel", "outro"}


def _open(path: Path):
    try:
        if platform.system() == "Windows":
            os.startfile(str(path))                                   # noqa
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception as e:
        print(f"   (couldn't open the video: {e})")


def _choose(prompt, options, default=None):
    while True:
        a = input(prompt).strip().lower()
        if a == "" and default is not None:
            return default
        if a.isdigit() and 1 <= int(a) <= len(options):
            return options[int(a) - 1]
        for o in options:
            if a == str(o).lower():
                return o
        print("   Please type one of the numbers.")


def _duration(path):
    try:
        from .media import probe
        return probe(path)["duration"]
    except Exception:
        return None


def label_clip(path: Path) -> Path | None:
    old = parse(path)
    dur = _duration(path)
    print("\n" + "-" * 60)
    print(f"Clip: {path.name}" + (f"   ({dur:.1f} seconds)" if dur else ""))
    a = input("Press Enter to name it, 'w' to watch it first, 's' to skip: ").strip().lower()
    if a == "s":
        return None
    if a == "w":
        _open(path)
        input("   Watching... press Enter when you're ready to name it. ")

    print("\n1) What is in this clip?")
    for i, t in enumerate(TYPE_MENU, 1):
        print(f"   {i}. {t:7} {TYPES[t][1]}")
    typ = _choose("   Number: ", TYPE_MENU, default=old.type if old.typed else None)

    kills = []
    if typ not in NO_KILL_TYPES:
        print("\n2) When does each kill happen? Seconds from the start of the clip.")
        print("   Examples:  14     or   14 22.5 1:05     (Enter = I don't know)")
        if old.kills:
            print(f"   Now: {' '.join(f'{k:g}' for k in old.kills)}   (Enter keeps these)")
        while True:
            txt = input("   Kill times: ")
            if not txt.strip():
                kills = list(old.kills)
                break
            try:
                kills = parse_time_input(txt)
                if dur and any(k > dur for k in kills):
                    print(f"   One of those is after the clip ends ({dur:.1f}s). Try again.")
                    continue
                break
            except ValueError as e:
                print(f"   Couldn't read '{e}'. Use seconds like 14 or 14.5, or minutes like 1:05.")

    print("\n3) How good is it?")
    for i, (_, w) in enumerate(RATE_MENU, 1):
        print(f"   {i}. {w}")
    cur = next((i for i, (r, _) in enumerate(RATE_MENU) if r == old.rating), 1)
    rating = _choose(f"   Number (Enter = {RATE_MENU[cur][1]}): ", RATE_MENU, default=RATE_MENU[cur])[0]

    print("\n4) Any extras? Type the numbers, e.g.  1 3   (Enter = none)")
    for i, fx in enumerate(FX_MENU, 1):
        print(f"   {i}. {fx:7} {EFFECT_TAGS[fx]}")
    fx = []
    while True:
        txt = input("   Extras: ").strip()
        if not txt:
            fx = sorted(old.tags & set(FX_MENU))
            break
        try:
            fx = [FX_MENU[int(x) - 1] for x in re.split(r"[\s,]+", txt) if x]
            break
        except (ValueError, IndexError):
            print("   Please type numbers from the list, separated by spaces.")

    print("\n5) Who is it against, or what are the odds? e.g.  rogue   or   1v3   (Enter = skip)")
    txt = input("   Against: ").strip().lower()
    versus = matchup = None
    if txt:
        m = re.match(r"^(\d)\s*(?:v|vs)\s*(\d)$", txt)
        if m:
            matchup = f"{m.group(1)} vs {m.group(2)}"
        else:
            w = txt.replace("vs", "").split()
            versus = TWO_WORD.get(tuple(w[:2])) or CLASSES.get("".join(w)) or txt.title()
    else:
        versus = old.versus[3:] if old.versus else None
        matchup = old.matchup

    note = input("\n6) A short note for yourself? (Enter = none): ").strip()
    if not note and old.notes:
        note = "-".join(old.notes)

    new_stem = build_name(typ, kills, rating, fx, versus, matchup, old.order, note)
    new = path.with_name(new_stem + path.suffix)
    n = 2
    while new.exists() and new.resolve() != path.resolve():
        new = path.with_name(f"{new_stem} ({n}){path.suffix}")
        n += 1
    if new != path:
        path.rename(new)
    print(f"\n   Named:  {new.name}")
    return new


def run(project: Path, all_clips=False):
    folder = project / "clips"
    if not folder.exists():
        print(f"No clips folder in {project}. Make a project first.")
        return
    clips = scan_folder(folder)
    todo = [c.path for c in clips if all_clips or not c.typed]
    if not clips:
        print(f"No videos in {folder}. Copy your clips there first ({', '.join(sorted(VIDEO_EXTS))}).")
        return
    if not todo:
        a = input("All clips already have names pvpcut understands. Go through them anyway? [y/N] ").strip().lower()
        if a not in ("y", "yes", "j", "ja"):
            return
        todo = [c.path for c in clips]
    print(f"{len(todo)} clip(s) to name. You can stop any time with Ctrl+C; finished ones stay named.")
    try:
        for p in todo:
            label_clip(p)
    except KeyboardInterrupt:
        print("\nStopped. Clips named so far keep their new names.")
