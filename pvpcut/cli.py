"""pvpcut - oldschool WoW PvP movie editor.

    python -m pvpcut init   <project>          create a project folder with clips/, music/, movie.json
    python -m pvpcut check  <project>          show how every clip name was understood
    python -m pvpcut plan   <project> [--detect]
    python -m pvpcut render <project> [--detect] [--preview START SECONDS]
"""
from __future__ import annotations
import argparse, json, shutil, sys
from pathlib import Path

from .naming import scan_folder, TYPES, EFFECT_TAGS
from . import plan as P

EXAMPLE_MOVIE = {
    "name": "Lethe",
    "subtitle": "Elemental Shaman PvP",
    "tagline": "Level 40-50  -  Part I",
    "faction_cry": "FOR THE HORDE!",
    "thanks": "Special thanks to my guild",
    "credits_extra": [],
    "segment": False,
    "max_length": None,
}


def need_ffmpeg():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("ffmpeg/ffprobe not found on PATH. Install ffmpeg (see README.md) and try again.")


def cmd_init(a):
    p = Path(a.project)
    for sub in ("clips", "music", "out"):
        (p / sub).mkdir(parents=True, exist_ok=True)
    mj = p / "movie.json"
    if not mj.exists():
        mj.write_text(json.dumps(EXAMPLE_MOVIE, indent=2), encoding="utf-8")
    guide = Path(__file__).resolve().parent.parent / "NAMING.md"
    if guide.exists():
        shutil.copy(guide, p / "NAMING.md")
    print(f"Project ready at {p.resolve()}\n  1. Put clips in clips/ named like 'kill_r4_@14.2.mp4' (see NAMING.md)\n"
          f"  2. Put your song(s) in music/ as '01 Artist - Song.mp3'\n  3. Edit movie.json\n"
          f"  4. python -m pvpcut check \"{p}\"   then   python -m pvpcut render \"{p}\"")


def cmd_check(a):
    need_ffmpeg()
    p = Path(a.project)
    clips = P.load_clips(p, detect=False, log=lambda *x: None)
    print(f"{'file':44} {'type':7} {'#':>3} {'r':1} {'kills':18} {'tags':16} caption")
    for c in P.order_clips(clips):
        k = ",".join(f"{x:g}" for x in c.kills) or "-"
        print(f"{c.path.name[:44]:44} {c.type:7} {c.order if c.order is not None else '':>3} {c.rating} "
              f"{k[:18]:18} {','.join(sorted(c.tags))[:16]:16} {c.caption or ''}")
        for w in c.warnings:
            print(f"   ! {w}")
    songs = [s.name for s in sorted((p / 'music').glob('*'))] if (p / 'music').exists() else []
    print(f"\nMusic: {', '.join(songs) if songs else 'NONE - add a song to music/'}")
    print("Order above is the order the movie will use.")


def cmd_plan(a):
    need_ffmpeg()
    plan = P.build(Path(a.project), detect=a.detect)
    print(P.describe(plan))
    print(f"\nSaved {Path(a.project) / 'out' / 'plan.json'}")
    return plan


def cmd_render(a):
    from .render import render
    pj = Path(a.project) / "out" / "plan.json"
    if a.from_plan:
        if not pj.exists():
            sys.exit("No out/plan.json yet. Run 'plan' first.")
        plan = json.loads(pj.read_text(encoding="utf-8"))
        print(P.describe(plan))
    else:
        plan = cmd_plan(a)
    prev = (float(a.preview[0]), float(a.preview[1])) if a.preview else None
    dst = render(plan, Path(a.project), preview=prev)
    print(f"\nDone: {dst}")


def cmd_names(a):
    print("Clip types:")
    for k, (_, d) in TYPES.items():
        print(f"  {k:8} {d}")
    print("Effect tags:")
    for k, d in EFFECT_TAGS.items():
        print(f"  {k:8} {d}")
    print("Other tokens: 01 (order), r1-r5 (rating), @14.2 / @1m02.5 (kill time), 1v3 (matchup), vs-rogue (opponent)")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pvpcut", description="Oldschool WoW PvP movie editor")
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("init", cmd_init), ("check", cmd_check), ("plan", cmd_plan), ("render", cmd_render)):
        s = sp.add_parser(name)
        s.add_argument("project")
        if name in ("plan", "render"):
            s.add_argument("--detect", action="store_true", help="find kills with OCR when a clip name has no @times")
        if name == "render":
            s.add_argument("--preview", nargs=2, metavar=("START", "SECONDS"))
            s.add_argument("--from-plan", action="store_true", help="render out/plan.json as it is (after hand edits)")
        s.set_defaults(fn=fn)
    s = sp.add_parser("names"); s.set_defaults(fn=cmd_names)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
