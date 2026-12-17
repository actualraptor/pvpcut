"""pvpcut - oldschool WoW PvP movie editor.

Run with no arguments for the menu:      python -m pvpcut
Or use commands directly:
    python -m pvpcut setup  [--yes] [--ocr]     check and install what pvpcut needs
    python -m pvpcut init   <project>           make a project folder (clips, music, movie.json)
    python -m pvpcut add    <project> <files>   copy clips and songs into the project (never moves them)
    python -m pvpcut mark   <project>           name your clips in the browser: watch, press K at each kill
    python -m pvpcut label  <project> [--all]   name your clips by answering questions here
    python -m pvpcut details <project>          movie title and credits, asked as questions
    python -m pvpcut check  <project>           show how every clip name was understood
    python -m pvpcut plan   <project> [--detect]
    python -m pvpcut render <project> [--detect] [--preview START SECONDS] [--from-plan]
    python -m pvpcut names                      naming cheat sheet
Dropping files or a folder onto pvpcut.bat adds them to a project (see add_files).
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, sys
from pathlib import Path

from . import setup_tools
from .naming import TYPES, EFFECT_TAGS, VIDEO_EXTS, MUSIC_EXTS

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


def init_project(p: Path) -> None:
    for sub in ("clips", "music", "out"):
        (p / sub).mkdir(parents=True, exist_ok=True)
    mj = p / "movie.json"
    if not mj.exists():
        mj.write_text(json.dumps(EXAMPLE_MOVIE, indent=2), encoding="utf-8")
    guide = Path(__file__).resolve().parent.parent / "NAMING.md"
    if guide.exists():
        shutil.copy(guide, p / "NAMING.md")
    _remember(p)


def read_movie(p: Path) -> dict:
    """movie.json, or the example when it's missing or broken."""
    try:
        return json.loads((p / "movie.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(EXAMPLE_MOVIE)


def movie_fields(cfg: dict) -> dict:
    """movie.json -> the plain fields players fill in (blank when it's still the untouched example)."""
    if all(cfg.get(k) == EXAMPLE_MOVIE[k] for k in ("name", "subtitle", "tagline", "thanks")):
        cfg = {**cfg, "name": "", "subtitle": "", "tagline": "", "thanks": ""}
    m = re.match(r"(?:Level (.+?)\s+-\s+)?Part (.+)", cfg.get("tagline", ""))
    return {"name": cfg.get("name", ""), "spec": re.sub(r"\s*PvP$", "", cfg.get("subtitle", "")),
            "levels": (m.group(1) or "") if m else "", "part": m.group(2) if m else "I",
            "faction": "alliance" if "ALLIANCE" in cfg.get("faction_cry", "").upper() else "horde",
            "thanks": cfg.get("thanks", ""), "segment": bool(cfg.get("segment")), "tiles": cfg.get("tiles", True) is not False}


def apply_movie_fields(cfg: dict, f: dict) -> dict:
    lv, part, spec = f.get("levels", "").strip(), f.get("part", "").strip(), f.get("spec", "").strip()
    return {**cfg, "name": f.get("name", "").strip(), "subtitle": f"{spec} PvP" if spec else "",
            "tagline": f"Level {lv}  -  Part {part}" if lv else (f"Part {part}" if part else ""),
            "faction_cry": "FOR THE ALLIANCE!" if f.get("faction") == "alliance" else "FOR THE HORDE!",
            "thanks": f.get("thanks", "").strip(), "segment": bool(f.get("segment")),
            "tiles": bool(f.get("tiles", cfg.get("tiles", True)))}


def write_movie(p: Path, cfg: dict) -> None:
    p.mkdir(parents=True, exist_ok=True)
    (p / "movie.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def cmd_init(a):
    p = Path(a.project)
    init_project(p)
    print(f"Project ready: {p.resolve()}\n"
          f"  Next: add your clips and song ('Add clips and songs', or drag them onto pvpcut.bat),\n"
          f"  then 'Name my clips', then 'Make the movie'.")


def _ask(q, cur=""):
    a = input(f"{q}" + (f" [Enter = {cur}]" if cur else "") + ": ").strip()
    return a or cur


def cmd_details(a):
    """Movie title and credits as plain questions, so nobody has to edit JSON by hand."""
    p = Path(a.project)
    cfg = read_movie(p)
    f = movie_fields(cfg)
    print("\nMovie title and credits. Press Enter to keep what's in [brackets].\n")
    f["name"] = _ask("Your character name (big gold title)", f["name"])
    while not f["name"]:
        f["name"] = input("  The title card needs a name. Your character name: ").strip()
    f["spec"] = _ask("Spec and class, e.g. Elemental Shaman", f["spec"])
    f["levels"] = _ask("Level range, e.g. 40-50", f["levels"])
    f["part"] = _ask("Part number, e.g. I or 2", f["part"])
    fa = _ask("Horde or Alliance? (h/a)", f["faction"][0]).lower()
    f["faction"] = "alliance" if fa.startswith("a") else "horde"
    f["thanks"] = _ask("A thank-you line for the credits", f["thanks"])
    seg = _ask("Is this one part of a longer video, ending with TO BE CONTINUED...? (y/n)",
               "y" if f["segment"] else "n").lower()
    f["segment"] = seg.startswith(("y", "j"))
    cfg = apply_movie_fields(cfg, f)
    write_movie(p, cfg)
    print(f"\nSaved. Title card: {cfg['name'].upper()} / ~ {cfg['subtitle']} ~ / {cfg['tagline']}")


def add_files(project: Path, files) -> tuple[int, int]:
    """Copy videos into clips/ and songs into music/. Never moves or overwrites anything."""
    n_clips = n_songs = 0
    todo = []
    for f in map(Path, files):
        todo += sorted(f.iterdir()) if f.is_dir() else [f]
    for f in todo:
        ext = f.suffix.lower()
        sub = "clips" if ext in VIDEO_EXTS else "music" if ext in MUSIC_EXTS else None
        if not sub or not f.is_file():
            if f.is_file():
                print(f"  skipped {f.name} (not a video or song pvpcut knows)")
            continue
        dst = project / sub / f.name
        if dst.exists():
            print(f"  already there: {f.name}")
            continue
        twin = same_file_in(project / sub, f)
        if twin:
            print(f"  already there as {twin.name}: {f.name}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        print(f"  copying {f.name} -> {sub}")
        shutil.copy2(f, dst)
        n_clips += sub == "clips"
        n_songs += sub == "music"
    return n_clips, n_songs


_FP_CACHE: dict = {}


def fingerprint(f: Path):
    """Size + hash of the first and last MB: tells copies of the same video apart from different ones
    without reading whole multi-GB files. Cached by size and modification time."""
    st = f.stat()
    key = (str(f), st.st_size, st.st_mtime_ns)
    if key not in _FP_CACHE:
        h = hashlib.sha1()
        with f.open("rb") as fh:
            h.update(fh.read(1 << 20))
            if st.st_size > 2 << 20:
                fh.seek(-(1 << 20), 2)
                h.update(fh.read())
        _FP_CACHE[key] = (st.st_size, h.hexdigest())
    return _FP_CACHE[key]


def same_file_in(folder: Path, f: Path, exts=None) -> Path | None:
    """A file in folder with the same content as f (under any name), or None."""
    if not folder.is_dir():
        return None
    size, fp = f.stat().st_size, None
    for g in folder.iterdir():
        if g.is_file() and g != f and g.stat().st_size == size and (exts is None or g.suffix.lower() in exts):
            fp = fp or fingerprint(f)
            if fingerprint(g) == fp:
                return g
    return None


def _base_name(stem: str) -> str:
    """'hajj-720p', 'hajj (2)', 'hajj - Copy' -> 'hajj': names that only differ by a copy/size marker."""
    s = re.sub(r"\(\d+\)|\b(copy|kopia|\d{3,4}p|final|trimmed)\b", " ", stem.lower())
    return re.sub(r"[^a-z0-9]+", "", s)


def similar_names(folder: Path, exts) -> dict:
    """{file name: earlier file with nearly the same name}, e.g. 'hajj-720p.mp4' -> 'hajj.mp4'."""
    seen, out = {}, {}
    for g in sorted((g for g in folder.iterdir() if g.is_file() and g.suffix.lower() in exts),
                    key=lambda g: (len(g.stem), g.name)) if folder.is_dir() else []:   # plain name counts as the original
        b = _base_name(g.stem)
        if b and b in seen:
            out[g.name] = seen[b]
        else:
            seen.setdefault(b, g.name)
    return out


def duplicates(folder: Path, exts) -> dict:
    """{file name: name of the earlier file it's a copy of}, for files in folder."""
    seen, dup = {}, {}
    files = sorted((g for g in folder.iterdir() if g.is_file() and g.suffix.lower() in exts),
                   key=lambda g: (len(g.stem), g.name)) if folder.is_dir() else []    # shortest name is the original
    by_size: dict = {}
    for g in files:
        by_size.setdefault(g.stat().st_size, []).append(g)
    for group in by_size.values():
        if len(group) < 2:
            continue
        for g in group:
            fp = fingerprint(g)
            if fp in seen:
                dup[g.name] = seen[fp]
            else:
                seen[fp] = g.name
    return dup


def remove_from_movie(project: Path, sub: str, name: str) -> str:
    """Move the movie's copy of a clip/song into removed/ (not deleted, so it can be undone)."""
    src = project / sub / Path(name).name
    if sub not in ("clips", "music") or not src.is_file():
        raise ValueError(f"{name} isn't in this movie any more")
    dst_dir = project / "removed" / sub
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst, n = dst_dir / src.name, 2
    while dst.exists():
        dst, n = dst_dir / f"{src.stem} ({n}){src.suffix}", n + 1
    os.replace(src, dst)
    return dst.name


def restore_to_movie(project: Path, sub: str, removed_name: str, name: str) -> None:
    src = project / "removed" / sub / Path(removed_name).name
    dst = project / sub / Path(name).name
    if not src.is_file():
        raise ValueError(f"{removed_name} isn't in the removed folder any more")
    if dst.exists():
        raise ValueError(f"there's already a {dst.name} in this movie")
    os.replace(src, dst)


def cmd_add(a):
    p = Path(a.project)
    nc, ns = add_files(p, a.files)
    _remember(p)
    print(f"\nAdded {nc} clip(s) and {ns} song(s). Your original files were copied, not moved.")


def _open_folder(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    from .wizard import _open
    _open(path)


def cmd_add_menu(p: Path):
    _open_folder(p / "clips")
    _open_folder(p / "music")
    print(f"\n  Two folders opened:\n    clips: {p / 'clips'}\n    music: {p / 'music'}\n"
          "  Copy your clips into 'clips' and your song(s) into 'music'.\n"
          "  Songs play in name order, so you can start their names with 01, 02 ...\n"
          "  Tip: next time you can just drag clips and songs onto pvpcut.bat.")
    input("\n  Press Enter when you're done copying. ")
    from .naming import scan_folder
    nc = len(scan_folder(p / "clips"))
    ns = len([s for s in (p / "music").iterdir() if s.suffix.lower() in MUSIC_EXTS])
    print(f"  Found {nc} clip(s) and {ns} song(s)." + ("" if ns else "  (No song yet: the movie needs one.)"))


def cmd_mark(a):
    from . import app
    p = Path(a.project)
    _remember(p)
    app.run(p)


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
    songs = [P.song_title(s.stem) for s in sorted((p / 'music').glob('*')) if s.suffix.lower() in MUSIC_EXTS] \
        if (p / 'music').exists() else []
    print(f"\nMusic (as the credits will show it): {', '.join(songs) if songs else 'NONE - add a song first'}")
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
    print("\nOr let pvpcut name them for you:  menu option 'Name my clips'")


# ---------- menu ----------
PROJECTS = Path.home() / "Videos" / "pvpcut"
COMMANDS = {"menu", "setup", "init", "add", "mark", "label", "details", "check", "plan", "render", "names", "-h", "--help"}


def _project_from(answer: str) -> Path:
    """A bare name ('Lethe 2') goes in Videos/pvpcut; a dragged-in or typed path is used as it is."""
    a = answer.strip().strip('"')
    return Path(a) if ("/" in a or "\\" in a or ":" in a) else PROJECTS / a


def _yes(q):
    return input(q).strip().lower() in ("", "y", "yes", "j", "ja")


class _A:  # tiny args object for menu calls
    def __init__(self, **kw):
        self.__dict__.update(dict(detect=False, preview=None, from_plan=False, all=False), **kw)


def _new_project():
    a = input(f"Name for the new movie, e.g. Lethe 2 (it goes in {PROJECTS}),\n"
              "or drag a folder here: ").strip()
    if not a:
        return None
    p = _project_from(a)
    cmd_init(_A(project=str(p)))
    print("\nNow a few questions for the title card and credits (you can change them later).")
    cmd_details(_A(project=str(p)))
    if _yes("\nAdd your clips and songs now? [Y/n] "):
        cmd_add_menu(p)
    return p


def _pick_other():
    a = input("Drag the project folder here, or type its name: ").strip()
    if not a:
        return None
    p = _project_from(a)
    if not (p / "clips").exists():
        print(f"  {p} isn't a pvpcut project (no clips folder). Use 'Start a new movie project'.")
        return None
    _remember(p)
    return p


def _name_clips(p: Path):
    print("\n  How do you want to name your clips?")
    print("  1. In your web browser: watch each clip and press K at every kill (easiest)")
    print("  2. Here in this window, by answering questions")
    if input("  Choose [Enter = 1]: ").strip() == "2":
        cmd_label(_A(project=str(p)))
    else:
        cmd_mark(_A(project=str(p)))


def menu(project: Path | None = None):
    print("\n  ==========  pvpcut - oldschool WoW PvP movie editor  ==========")
    setup_tools.ensure()
    have_ocr = setup_tools.status()["tesseract"]
    while True:
        p = project or _last()
        print(f"\n  Project: {p.name}   ({p})" if p else "\n  No project yet: start with 1.")
        print("\n  1. Start a new movie project")
        print("  2. Add clips and songs")
        print("  3. Name my clips")
        print("  4. Movie title and credits")
        print("  5. Check my clips")
        print("  6. Make the movie")
        print("  7. Quick preview (20 seconds)")
        print("  8. Open a different project")
        print("  9. Check / install requirements")
        print("  N. Naming cheat sheet (if you name clips by hand)")
        print("  0. Quit")
        c = input("\n  Choose: ").strip().lower()
        try:
            if c == "1":
                project = _new_project() or project
            elif c == "8":
                project = _pick_other() or project
            elif c == "9":
                setup_tools.doctor(install=True)
            elif c == "n":
                cmd_names()
            elif c in ("0", "q", "quit", "exit"):
                return
            elif c in ("2", "3", "4", "5", "6", "7"):
                if not p:
                    print("  Start a new movie project first (1), or open one (8).")
                    continue
                if c == "2":
                    cmd_add_menu(p)
                elif c == "3":
                    _name_clips(p)
                elif c == "4":
                    cmd_details(_A(project=str(p)))
                elif c == "5":
                    cmd_check(_A(project=str(p)))
                elif c == "6":
                    dst = cmd_render(_A(project=str(p), detect=have_ocr))
                    if _yes("Open the movie now? [Y/n] "):
                        from .wizard import _open
                        _open(dst)
                else:
                    s = input("Start at which second of the movie? [Enter = 0]: ").strip() or "0"
                    dst = cmd_render(_A(project=str(p), detect=have_ocr, preview=(s, "20")))
                    from .wizard import _open
                    _open(dst)
            else:
                print("  Please type one of the numbers.")
        except SystemExit as e:
            if e.code not in (None, 0):
                print(f"\n  {e.code}" if isinstance(e.code, str) else "")
        except KeyboardInterrupt:
            print("\n  (stopped)")
        except Exception as e:
            print(f"\n  Something went wrong: {e}")


def _open_app(project=None, files=None):
    if not getattr(sys, "frozen", False):    # pvpcut.bat: fix missing numpy/ffmpeg here, in the console
        setup_tools.ensure()
    from . import app
    app.run(project, files)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        return _open_app()
    if argv[0] == "menu":                    # the old console menu, for people who like it
        return menu()
    if argv[0] not in COMMANDS and Path(argv[0]).exists():     # files dragged onto pvpcut.exe / .bat
        ps = [Path(x) for x in argv]
        if len(ps) == 1 and (ps[0] / "clips").is_dir():         # a movie folder: just open it
            _remember(ps[0])
            return _open_app(ps[0])
        return _open_app(files=argv)
    ap = argparse.ArgumentParser(prog="pvpcut", description="Oldschool WoW PvP movie editor")
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("setup", help="check and install what pvpcut needs")
    s.add_argument("--yes", action="store_true", help="install without asking")
    s.add_argument("--ocr", action="store_true", help="also install Tesseract OCR")
    s.set_defaults(fn=cmd_setup)
    for name, fn in (("init", cmd_init), ("add", cmd_add), ("mark", cmd_mark), ("label", cmd_label),
                     ("details", cmd_details), ("check", cmd_check), ("plan", cmd_plan), ("render", cmd_render)):
        s = sp.add_parser(name)
        s.add_argument("project")
        if name == "add":
            s.add_argument("files", nargs="+")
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
