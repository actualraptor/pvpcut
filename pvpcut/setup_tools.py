"""Find, check and install what pvpcut needs.

Needed:   Python 3.10+, numpy (pip), ffmpeg + ffprobe
Optional: Tesseract OCR (finds kills on screen when a clip has no kill times)

On Windows, missing tools are installed with winget (built into Windows 10/11).
Tools installed during this run are found right away, without reopening the window.
"""
from __future__ import annotations
import glob, importlib, os, platform, shutil, subprocess, sys
from pathlib import Path

WIN = platform.system() == "Windows"
MAC = platform.system() == "Darwin"


def _extra_dirs():
    """Places tools land after install that may not be on PATH yet."""
    dirs = []
    here = Path(__file__).resolve().parent.parent
    dirs += [here / "tools", here / "tools" / "bin", here / "tools" / "tesseract"]
    if WIN:
        la = os.environ.get("LOCALAPPDATA", "")
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        dirs += [Path(la) / "Microsoft" / "WinGet" / "Links"]
        dirs += [Path(p).parent for p in glob.glob(os.path.join(la, "Microsoft", "WinGet", "Packages",
                                                                 "Gyan.FFmpeg*", "**", "bin", "ffmpeg.exe"),
                                                    recursive=True)]
        dirs += [Path(pf) / "Tesseract-OCR", Path(la) / "Programs" / "Tesseract-OCR"]
        dirs += [Path(p) for p in glob.glob(r"C:\ffmpeg*\bin")]
    elif MAC:
        dirs += [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
    return [d for d in dirs if d.exists()]


def refresh_path():
    """Add known install folders to PATH for this process."""
    cur = os.environ.get("PATH", "").split(os.pathsep)
    add = [str(d) for d in _extra_dirs() if str(d) not in cur]
    if add:
        os.environ["PATH"] = os.pathsep.join(add + cur)
    data = Path(__file__).resolve().parent.parent / "tools" / "tesseract" / "tessdata"   # the app's own Tesseract
    if data.is_dir():
        os.environ.setdefault("TESSDATA_PREFIX", str(data))


def status() -> dict:
    refresh_path()
    st = {"python": sys.version_info >= (3, 10)}
    try:
        importlib.import_module("numpy")
        st["numpy"] = True
    except ImportError:
        st["numpy"] = False
    st["ffmpeg"] = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    st["tesseract"] = bool(shutil.which("tesseract"))
    st["winget"] = bool(WIN and shutil.which("winget"))
    return st


def _run(cmd):
    print("   > " + " ".join(cmd))
    return subprocess.run(cmd).returncode == 0


def install_numpy():
    ok = _run([sys.executable, "-m", "pip", "install", "--upgrade", "numpy"])
    _run([sys.executable, "-m", "pip", "install", "pywebview"])     # optional: the app's own window
    return ok


def _winget(pkg):
    return _run(["winget", "install", "--id", pkg, "-e", "--silent",
                 "--accept-source-agreements", "--accept-package-agreements"])


def install_ffmpeg():
    if WIN and shutil.which("winget"):
        return _winget("Gyan.FFmpeg")
    if MAC and shutil.which("brew"):
        return _run(["brew", "install", "ffmpeg"])
    print("   Install ffmpeg with your package manager, e.g.  sudo apt install ffmpeg")
    return False


def install_tesseract():
    if WIN and shutil.which("winget"):
        return _winget("UB-Mannheim.TesseractOCR")
    if MAC and shutil.which("brew"):
        return _run(["brew", "install", "tesseract"])
    print("   Install tesseract with your package manager, e.g.  sudo apt install tesseract-ocr")
    return False


def _ask(q, default_yes=True, assume_yes=False):
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        return default_yes
    a = input(f"{q} [{'Y/n' if default_yes else 'y/N'}] ").strip().lower()
    return (a in ("y", "yes", "j", "ja")) or (a == "" and default_yes)


def doctor(install=True, want_ocr=None, assume_yes=False, quiet=False) -> bool:
    """Check everything; offer to install what's missing. Returns True when the required parts work."""
    st = status()
    say = (lambda *a: None) if quiet else print

    def line(ok, name, extra=""):
        say(f"  [{'OK' if ok else '--'}] {name}{extra}")

    say("Checking what pvpcut needs ...")
    line(st["python"], f"Python {platform.python_version()}", "" if st["python"] else "  (need 3.10 or newer)")
    line(st["numpy"], "numpy")
    line(st["ffmpeg"], "ffmpeg")
    line(st["tesseract"], "Tesseract OCR (optional: finds kills on screen)")

    if not st["python"]:
        print("\nPlease install Python 3.10 or newer from https://www.python.org/downloads/ and run this again.")
        return False
    if install:
        if not st["numpy"] and _ask("\nInstall numpy now?", True, assume_yes):
            install_numpy()
        if not st["ffmpeg"] and _ask("\nInstall ffmpeg now? (about 100 MB)", True, assume_yes):
            install_ffmpeg()
        if not st["tesseract"]:
            want = want_ocr if want_ocr is not None else (
                not quiet and _ask("\nAlso install Tesseract OCR, so pvpcut can find kills by itself? (optional)",
                                   False, False))
            if want:
                install_tesseract()
        st2 = status()
        if st2 != st:
            say("\nAfter installing:")
            line(st2["numpy"], "numpy")
            line(st2["ffmpeg"], "ffmpeg")
            line(st2["tesseract"], "Tesseract OCR (optional)")
        st = st2
    ok = st["python"] and st["numpy"] and st["ffmpeg"]
    if not ok:
        print("\nSomething is still missing. If you just installed it, close this window and open it again."
              "\nStill stuck? See README.md, section 'Start'.")
    else:
        say("\nAll set." + ("" if st["tesseract"] else " (pvpcut can't find kills on screen by itself until Tesseract is installed; marking them works fine.)"))
    return ok


def ensure(quiet=True) -> None:
    """Called before every command: silently fix PATH; if required tools are missing, run the doctor."""
    st = status()
    if st["numpy"] and st["ffmpeg"]:
        return
    print("pvpcut is missing something it needs. Let's fix that first.\n")
    if not doctor(install=True, want_ocr=False):
        sys.exit(1)
