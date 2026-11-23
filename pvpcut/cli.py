"""pvpcut - oldschool WoW PvP movie editor.

Run with no arguments for the menu:      python -m pvpcut
Or use commands directly:
    python -m pvpcut setup  [--yes] [--ocr]     check and install what pvpcut needs
    python -m pvpcut init   <project>           make a project folder (clips, music, movie.json)
    python -m pvpcut label  <project> [--all]   name your clips by answering questions
    python -m pvpcut check  <project>           show how every clip name was understood
    python -m pvpcut plan   <project> [--detect]
    python -m pvpcut render <project> [--detect] [--preview START SECONDS] [--from-plan]
    python -m pvpcut names                      naming cheat sheet
"""
from __future__ import annotations
import argparse, json, os, shutil, sys
from pathlib import Path

from . import setup_tools
from .naming import TYPES, EFFECT_TAGS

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
LAST = Path.home() / ".pvpcut_last_project"


def _remember(p: Path):
    try:
        LAST.write_text(str(p.resolve()), encoding="utf-8")
    except OSError:
        pass


def _last():
    try:
        p = Path(LAST.read_text(encoding="utf-8").strip())
        return p if p.exists() else None
    except OSError:
        return None


def cmd_setup(a):
    ok = setup_tools.doctor(install=True, want_ocr=(True if a.ocr else None), assume_yes=a.yes)
    sys.exit(0 if ok else 1)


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
    _remember(p)
    print(f"Project ready: {p.resolve()}\n"
          f"  1. Copy your clips into   {p / 'clips'}\n"
          f"  2. Copy your song(s) into {p / 'music'}   (name them like '01 Artist - Song.mp3')\n"
          f"  3. Open movie.json and type your character name, spec and so on\n"
          f"  4. Name the clips (menu option 'Name my clips'), then make the movie")


def cmd_label(a):
    setup_tools.ensure()
    from . import wizard
    p = Path(a.project)
    _remember(p)
    wizard.run(p, all_clips=a.all)


def cmd_check(a):
    setup_tools.ensure()
    from . import plan as P
    p = Path(a.project)
    _remember(p)
    if not (p / "clips").exists():
        sys.exit(f"No clips folder in {p}. Make a project first (init).")
    clips = P.load_clips(p, detect=False, log=lambda *x: None)
    if not clips:
        sys.exit(f"No videos in {p / 'clips'} yet.")
    print(f"{'#':>2}  {'clip':46} {'what':7} {'how good':8} {'kills at':16} {'extras':14} caption")
    rw = {1: "filler", 2: "filler", 3: "normal", 4: "good", 5: "best"}
    for i, c in enumerate(P.order_clips(clips), 1):
        k = " ".join(f"{x:g}s" for x in c.kills) or "-"
        print(f"{i:>2}  {c.path.name[:46]:46} {c.type:7} {rw[c.rating]:8} {k[:16]:16} "
              f"{' '.join(sorted(c.tags))[:14]:14} {c.caption or ''}")
        for w in c.warnings:
            print(f"      ! {w}")
    songs = [s.name for s in sorted((p / 'music').glob('*'))] if (p / 'music').exists() else []
    print(f"\nMusic: {', '.join(songs) if songs else 'NONE - put a song in the music folder'}")
    print("The list above is the order the movie will use.")


def cmd_plan(a):
    setup_tools.ensure()
    from . import plan as P
    p = Path(a.project)
    _remember(p)
    plan = P.build(p, detect=a.detect)
    print(P.describe(plan))
    print(f"\nSaved {p / 'out' / 'plan.json'}")
    return plan


def cmd_render(a):
    setup_tools.ensure()
    from . import plan as P
    from .render import render
    p = Path(a.project)
    pj = p / "out" / "plan.json"
    if a.from_plan:
        if not pj.exists():
            sys.exit("No out/plan.json yet. Run 'plan' first.")
        plan = json.loads(pj.read_text(encoding="utf-8"))
        print(P.describe(plan))
    else:
        plan = cmd_plan(a)
    prev = (float(a.preview[0]), float(a.preview[1])) if a.preview else None
    dst = render(plan, p, preview=prev)
    print(f"\nDone: {dst}")
    return dst


def cmd_names(a=None):
    print("Name your clips with plain words, separated by spaces. Example:  kill best 14s slowmo vs rogue.mp4\n")
    print("What it is (pick one):")
    for k, (_, d) in TYPES.items():
        print(f"  {k:8} {d}")
    print("\nHow good (optional):  filler   good   best        (nothing = normal)")
    print("Kill times:           14s   22.5s   1m05s         (seconds from the start of the clip)")
    print("Extras (optional):")
    for k, d in EFFECT_TAGS.items():
        print(f"  {k:8} {d}")
    print("Opponent (optional):  vs rogue    vs death knight    1v3")
    print("Order (optional):     a number first: 01, 02 ...")
    print("\nOr let pvpcut ask you and rename the clips:  menu option 'Name my clips'")


# ---------- menu ----------
def _pick_project(new=False):
    last = _last()
    if last and not new:
        a = input(f"Project folder [Enter = {last}]: ").strip().strip('"')
        return Path(a) if a else last
    a = input("Project folder (drag it here, or type a new folder path): ").strip().strip('"')
    return Path(a) if a else None


class _A:  # tiny args object for menu calls
    def __init__(self, **kw):
        self.__dict__.update(dict(detect=False, preview=None, from_plan=False, all=False), **kw)


def menu():
    print("\n  ==========  pvpcut - oldschool WoW PvP movie editor  ==========")
    setup_tools.ensure()
    have_ocr = setup_tools.status()["tesseract"]
    while True:
        print("\n  1. Start a new movie project")
        print("  2. Name my clips (I'll ask you a few questions per clip)")
        print("  3. Check my clips")
        print("  4. Make the movie")
        print("  5. Quick preview (20 seconds)")
        print("  6. Naming cheat sheet")
        print("  7. Check / install requirements")
        print("  0. Quit")
        c = input("\n  Choose: ").strip()
        try:
            if c == "1":
                p = _pick_project(new=True)
                if p: cmd_init(_A(project=str(p)))
            elif c == "2":
                p = _pick_project()
                if p: cmd_label(_A(project=str(p)))
            elif c == "3":
                p = _pick_project()
                if p: cmd_check(_A(project=str(p)))
            elif c == "4":
                p = _pick_project()
                if p:
                    dst = cmd_render(_A(project=str(p), detect=have_ocr))
                    if input("Open the movie now? [Y/n] ").strip().lower() in ("", "y", "yes", "j", "ja"):
                        from .wizard import _open
                        _open(dst)
            elif c == "5":
                p = _pick_project()
                if p:
                    s = input("Start at which second? [Enter = 0]: ").strip() or "0"
                    dst = cmd_render(_A(project=str(p), detect=have_ocr, preview=(s, "20")))
                    from .wizard import _open
                    _open(dst)
            elif c == "6":
                cmd_names()
            elif c == "7":
                setup_tools.doctor(install=True)
            elif c in ("0", "q", "quit", "exit"):
                return
        except SystemExit as e:
            if e.code not in (None, 0):
                print(f"\n  {e.code}" if isinstance(e.code, str) else "")
        except KeyboardInterrupt:
            print("\n  (stopped)")
        except Exception as e:
            print(f"\n  Something went wrong: {e}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        return menu()
    ap = argparse.ArgumentParser(prog="pvpcut", description="Oldschool WoW PvP movie editor")
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("setup", help="check and install what pvpcut needs")
    s.add_argument("--yes", action="store_true", help="install without asking")
    s.add_argument("--ocr", action="store_true", help="also install Tesseract OCR")
    s.set_defaults(fn=cmd_setup)
    for name, fn in (("init", cmd_init), ("label", cmd_label), ("check", cmd_check),
                     ("plan", cmd_plan), ("render", cmd_render)):
        s = sp.add_parser(name)
        s.add_argument("project")
        if name == "label":
            s.add_argument("--all", action="store_true", help="go through every clip, not only unnamed ones")
        if name in ("plan", "render"):
            s.add_argument("--detect", action="store_true", help="find kills on screen when a clip name has no times")
        if name == "render":
            s.add_argument("--preview", nargs=2, metavar=("START", "SECONDS"))
            s.add_argument("--from-plan", action="store_true", help="render out/plan.json as it is (after hand edits)")
        s.set_defaults(fn=fn)
    s = sp.add_parser("names"); s.set_defaults(fn=cmd_names)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
