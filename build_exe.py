"""Build the app: dist/pvpcut/pvpcut(.exe) with Python, numpy, pywebview and ffmpeg inside, then pack it as
dist/pvpcut-windows.zip or dist/pvpcut-linux.tar.gz for players (unpack, run pvpcut, nothing to install).
On Linux, CI builds it (.github/workflows/linux.yml) with a static ffmpeg on PATH.

    py -3 -m pip install -r requirements.txt pyinstaller
    py -3 build_exe.py

ffmpeg/ffprobe are taken from PATH (e.g. winget install Gyan.FFmpeg). They are GPL builds: when you share
the zip, also point people to the ffmpeg source (https://ffmpeg.org) - see FFMPEG-LICENSE.txt in the zip.
"""
import os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"


def _dlls(d):
    """The DLLs tesseract.exe loads from its own folder (about a third of them); all of them without ldd."""
    ldd = shutil.which("ldd")                        # comes with Git for Windows
    out = subprocess.run([ldd, str(d / "tesseract.exe")], capture_output=True, text=True).stdout if ldd else ""
    need = {line.split()[0].lower() for line in out.splitlines() if line.strip()}
    every = list(d.glob("*.dll"))
    return [f for f in every if f.name.lower() in need] if need & {f.name.lower() for f in every} else every


def _tesseract(sep, win):
    """Tesseract for 'Find kills' (Windows only: the Linux build asks for  sudo apt install tesseract-ocr).
    Just the program, its DLLs and the English data, not the whole install."""
    t = shutil.which("tesseract")
    if not (win and t):
        print("Tesseract not bundled: 'Find kills' will ask players to install it.")
        return []
    d = Path(t).parent
    files = [d / "tesseract.exe", *_dlls(d)]
    data = [d / "tessdata" / f for f in ("eng.traineddata", "osd.traineddata") if (d / "tessdata" / f).exists()]
    return [a for f in files for a in ("--add-binary", f"{f}{sep}tools/tesseract")] + \
           [a for f in data for a in ("--add-data", f"{f}{sep}tools/tesseract/tessdata")]


def main():
    sys.path.insert(0, str(HERE))
    from pvpcut.setup_tools import refresh_path
    refresh_path()                                   # finds a winget ffmpeg/tesseract even if PATH isn't updated yet
    tools = [shutil.which(t) for t in ("ffmpeg", "ffprobe")]
    if not all(tools):
        sys.exit("ffmpeg/ffprobe not found. Install it first:  winget install Gyan.FFmpeg")
    sep = os.pathsep                                 # PyInstaller's src/dest separator: ; on Windows, : elsewhere
    win = sys.platform == "win32"
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
            "--name", "pvpcut", "--distpath", str(DIST), "--workpath", str(HERE / "build"),
            "--specpath", str(HERE / "build"), *(["--icon", str(HERE / "pvpcut" / "icon.ico")] if win else []),
            "--add-data", f"{HERE / 'pvpcut' / 'app.html'}{sep}pvpcut",
            "--add-data", f"{HERE / 'NAMING.md'}{sep}.",
            "--collect-all", "webview",
            *[a for t in tools for a in ("--add-binary", f"{t}{sep}tools")],   # setup_tools puts tools/ on PATH
            *_tesseract(sep, win),
            str(HERE / "pvpcut_app.py")]
    subprocess.run(args, check=True)
    app = DIST / "pvpcut"
    for doc in ("README.md", "NAMING.md"):
        shutil.copy(HERE / doc, app / doc)
    lic = next((l for l in (Path(tools[0]).parent.parent / n for n in ("LICENSE", "LICENSE.txt")) if l.exists()),
               Path("-"))
    (app / "FFMPEG-LICENSE.txt").write_text(
        (lic.read_text(encoding="utf-8", errors="ignore") if lic.exists() else "") +
        "\n\nffmpeg is included as a separate program. Source code: https://ffmpeg.org/download.html\n",
        encoding="utf-8")
    zipped = shutil.make_archive(str(DIST / ("pvpcut-windows" if win else "pvpcut-linux")),
                                 "zip" if win else "gztar", DIST, "pvpcut")   # tar keeps the exec bits
    print(f"\nBuilt {app / ('pvpcut.exe' if win else 'pvpcut')}\nShare this: {zipped}")


if __name__ == "__main__":
    main()
