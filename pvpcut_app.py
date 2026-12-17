"""Entry point for pvpcut.exe (see build_exe.py). The exe has no console window, so:
- ffmpeg and the other helper programs must not pop up console windows of their own, and
- a crash is shown in a message box instead of vanishing silently."""
import subprocess, sys, traceback

if getattr(sys, "frozen", False) and sys.platform == "win32":
    _popen_init = subprocess.Popen.__init__

    def _no_console(self, *a, **kw):
        kw.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
        _popen_init(self, *a, **kw)
    subprocess.Popen.__init__ = _no_console

from pvpcut.cli import main


def _box(text):
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text[-3000:], "pvpcut", 0x10)
    else:
        print(text)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0):
            _box(e.code if isinstance(e.code, str) else "pvpcut stopped.")
        raise
    except Exception:
        _box("Something went wrong and pvpcut has to close. A screenshot of this helps when asking for help:\n\n"
             + traceback.format_exc())
        sys.exit(1)
