"""pvpcut's app: one window (pywebview / Edge WebView2) showing app.html, served by Python's built-in web
server on 127.0.0.1. Without pywebview the same page opens in the web browser.

Five steps: project -> clips and songs -> name the clips -> title and credits -> make the movie.
Clip files are copied in, never moved or changed; names go to clip_names.json; output goes to out/."""
from __future__ import annotations
import json, os, re, subprocess, sys, threading, time, traceback, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote, urlparse, parse_qs

from . import setup_tools
from .cli import (PROJECTS, _last, _remember, init_project, read_movie, movie_fields, apply_movie_fields,
                  write_movie, add_files, duplicates, similar_names, same_file_in, remove_from_movie,
                  restore_to_movie)
from .marker import clip_info, save as save_clip, suggest
from .media import find_kills, read_found, have
from .naming import TYPES, EFFECT_TAGS, VIDEO_EXTS, MUSIC_EXTS, scan_folder

PAGE = Path(__file__).with_name("app.html")
RATINGS = [(1, "filler"), (3, "normal"), (4, "good"), (5, "best")]
MIME = {".mp4": "video/mp4", ".webm": "video/webm", ".mkv": "video/webm", ".mov": "video/mp4",
        ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav", ".ogg": "audio/ogg"}
WINDOW = None                                   # the pywebview window, when there is one


class State:
    def __init__(self, project: Path | None):
        self.project = project
        self.job = {"running": False}
        self.lock = threading.Lock()


def _projects(cur: Path | None) -> list[dict]:
    found = {p for p in PROJECTS.glob("*") if (p / "clips").is_dir()} if PROJECTS.exists() else set()
    if cur and (cur / "clips").is_dir():
        found.add(cur)
    return [{"name": p.name, "path": str(p)} for p in sorted(found, key=lambda p: -p.stat().st_mtime)]


def _songs(p: Path) -> list[dict]:
    from .plan import song_title           # plan needs numpy; only loaded once it's there
    d = p / "music"
    dup = duplicates(d, MUSIC_EXTS)
    return [{"file": s.name, "title": song_title(s.stem), "copyOf": dup.get(s.name)}
            for s in sorted(d.iterdir()) if s.suffix.lower() in MUSIC_EXTS] if d.exists() else []


def _movie_file(p: Path, preview=False) -> Path | None:
    out = p / "out"
    if not out.exists():
        return None
    mp4s = sorted(out.glob("*_preview.mp4" if preview else "*_OLDSCHOOL.mp4"), key=lambda f: f.stat().st_mtime)
    return mp4s[-1] if mp4s else None


def project_info(p: Path) -> dict:
    clips = scan_folder(p / "clips") if (p / "clips").exists() else []
    info = []
    dup, alike = duplicates(p / "clips", VIDEO_EXTS), similar_names(p / "clips", VIDEO_EXTS)
    found = read_found(p)
    for c in clips:
        d = clip_info(c)
        d["found"] = found.get(c.path.name)          # kills read off the screen, not checked yet (None: not looked)
        d["warnings"] = [w for w in c.warnings if "doesn't know what this clip is" not in w]
        d["copyOf"], d["alike"] = dup.get(c.path.name), alike.get(c.path.name)
        info.append(d)
    movie = _movie_file(p)
    return {"name": p.name, "path": str(p), "clips": info, "songs": _songs(p),
            "movie": movie_fields(read_movie(p)),
            "result": movie.name if movie else None,
            "preview": (_movie_file(p, True) or Path()).name or None}


def _run_job(st: State, preview: float | None):
    from . import plan as P
    from .render import render
    job = st.job
    log = job["log"]

    def say(*a):
        line = " ".join(str(x) for x in a)
        log.append(line)
        m = re.search(r"clip (\d+)/(\d+)", line)
        if m:
            job["progress"] = int(m.group(1)) / (int(m.group(2)) + 2)
            job["phase"] = f"Working on clip {m.group(1)} of {m.group(2)}"
        elif "final pass" in line:
            job["progress"], job["phase"] = 0.9, "Adding titles, flashes, credits and music"
        elif "finding the beat" in line:
            job["phase"] = "Finding the beat of your song"

    try:
        job["phase"] = "Planning the cuts"
        pl = P.build(st.project, detect=setup_tools.status()["tesseract"], log=say)
        if not pl["music"]:
            raise SystemExit("There's no song yet. Add one in step 2: the song decides every cut.")
        say(P.describe(pl))
        dst = render(pl, st.project, preview=(preview, 20) if preview is not None else None, log=say)
        job.update(result=dst.name, progress=1.0, phase="Done")
    except SystemExit as e:
        job["error"] = str(e.code) if isinstance(e.code, str) else "Stopped."
    except Exception as e:
        log.append(traceback.format_exc())
        job["error"] = (f"Something went wrong while making the movie: {e}. "
                        "The details are below; a screenshot of them helps when asking for help.")
    finally:
        job["running"] = False


def _run_install(st: State):
    job = st.job
    try:
        job["phase"] = "Installing what pvpcut needs (this can take a few minutes)"
        setup_tools.doctor(install=True, want_ocr=job.get("ocr", False), assume_yes=True, quiet=True)
        job["progress"], job["phase"] = 1.0, "Done"
    except Exception as e:
        job["error"] = f"Install failed: {e}"
    finally:
        job["running"] = False


def _start(st: State, target, **extra) -> bool:
    with st.lock:
        if st.job.get("running"):
            return False
        st.job = {"running": True, "progress": 0.0, "phase": "Starting", "log": [], "error": None,
                  "result": None, "started": time.time(), **extra}
    threading.Thread(target=target, args=(st,) + tuple(extra.get("args", ())), daemon=True).start()
    return True


def _open(path: Path, select=False):
    if sys.platform == "win32":
        if select:
            subprocess.Popen(["explorer", "/select,", str(path)])
        else:
            os.startfile(str(path))                                   # noqa
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def make_handler(st: State):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj).encode("utf-8"))

        def _err(self, text, code=400):
            self._json({"error": text}, code)

        # ---------- GET ----------
        def do_GET(self):
            u = urlparse(self.path)
            path = unquote(u.path)
            if path == "/":
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if path == "/api/state":
                s = setup_tools.status()
                return self._json({
                    "project": project_info(st.project) if st.project and s["numpy"] else
                               ({"name": st.project.name, "path": str(st.project)} if st.project else None),
                    "projects": _projects(st.project), "projectsHome": str(PROJECTS),
                    "needs": {"numpy": s["numpy"], "ffmpeg": s["ffmpeg"], "tesseract": s["tesseract"]},
                    "nativeWindow": WINDOW is not None,
                    "types": [{"id": k, "desc": v[1]} for k, v in TYPES.items()],
                    "ratings": [{"id": r, "label": w} for r, w in RATINGS],
                    "effects": [{"id": k, "desc": v} for k, v in EFFECT_TAGS.items()],
                })
            if path == "/api/job":
                j = dict(st.job)
                j["log"] = j.get("log", [])[-60:]
                return self._json(j)
            for prefix, sub, exts in (("/video/", "clips", VIDEO_EXTS), ("/song/", "music", MUSIC_EXTS),
                                      ("/out/", "out", {".mp4"})):
                if path.startswith(prefix) and st.project:
                    return self._file(st.project / sub / Path(path[len(prefix):]).name, exts)
            self._send(404, b"not found", "text/plain")

        def _file(self, f: Path, exts):
            if not f.is_file() or f.suffix.lower() not in exts:
                return self._send(404, b"not found", "text/plain")
            size = f.stat().st_size
            start, end = 0, size - 1
            rng = self.headers.get("Range", "")
            if rng.startswith("bytes="):            # browsers need ranges to seek in a video
                a, _, b = rng[6:].split(",")[0].partition("-")
                start = int(a) if a else max(0, size - int(b))
                end = min(int(b), size - 1) if (a and b) else end
            length = max(0, end - start + 1)
            self.send_response(206 if rng else 200)
            self.send_header("Content-Type", MIME.get(f.suffix.lower(), "application/octet-stream"))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(length))
            if rng:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            try:
                with f.open("rb") as fh:
                    fh.seek(start)
                    while length > 0:
                        chunk = fh.read(min(1 << 20, length))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        length -= len(chunk)
            except (ConnectionError, OSError):      # the player stops reading when you seek; that's fine
                pass

        # ---------- POST ----------
        def _body(self):
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")

        def do_POST(self):
            u = urlparse(self.path)
            path = unquote(u.path)
            try:
                if path.startswith("/api/upload/"):
                    return self._upload(Path(path[len("/api/upload/"):]).name)
                d = self._body()
                if path == "/api/project/new":
                    name = re.sub(r"\s+", " ", re.sub(r'[<>:"/\\|?*]+', " ", d.get("name", ""))).strip(" .")
                    if not name:
                        return self._err("Give the movie a name first.")
                    p = PROJECTS / name
                    if (p / "clips").exists():
                        return self._err(f"There's already a movie called '{name}'. Open it from the list, "
                                         "or pick another name.")
                    init_project(p)
                    st.project = p
                    return self._json({"ok": True})
                if path == "/api/project/open":
                    p = Path(d.get("path", "").strip().strip('"'))
                    if not (p / "clips").is_dir():
                        return self._err("That folder isn't a pvpcut movie (it has no 'clips' folder).")
                    st.project = p
                    _remember(p)
                    return self._json({"ok": True})
                if path == "/api/pick-folder":
                    if WINDOW is None:
                        return self._err("no-dialog")
                    import webview
                    r = WINDOW.create_file_dialog(webview.FOLDER_DIALOG, directory=str(PROJECTS))
                    return self._json({"path": r[0] if r else None})
                if not st.project and path not in ("/api/install",):
                    return self._err("Pick or start a movie first.")
                if path == "/api/suggest":                  # suggested start/end, not saved: the player checks them
                    return self._json({"marks": suggest(st.project / "clips", d["file"])})
                if path == "/api/findkills":                # one clip at a time, so the page can show progress
                    setup_tools.refresh_path()
                    if not have("tesseract"):
                        return self._err("no-ocr")
                    return self._json({"kills": find_kills(st.project, d["file"])})
                if path == "/api/option":                   # one movie.json switch, e.g. the tile build-up
                    cfg = read_movie(st.project)
                    cfg.update({k: bool(v) for k, v in d.items() if k in ("tiles",)})
                    write_movie(st.project, cfg)
                    return self._json({"ok": True})
                if path == "/api/save":
                    return self._json(save_clip(st.project / "clips", d))
                if path == "/api/remove":                   # moved to removed/, never deleted
                    if st.job.get("running") and st.job.get("kind") != "install":
                        return self._err("Wait until the movie is finished before removing files.")
                    return self._json({"removedAs": remove_from_movie(st.project, d["kind"], d["file"])})
                if path == "/api/restore":
                    restore_to_movie(st.project, d["kind"], d["removedAs"], d["file"])
                    return self._json({"ok": True})
                if path == "/api/movie":
                    f = d.get("fields", {})
                    if not f.get("name", "").strip():
                        return self._err("The title card needs your character name.")
                    write_movie(st.project, apply_movie_fields(read_movie(st.project), f))
                    return self._json({"ok": True})
                if path == "/api/make":
                    pv = d.get("preview")
                    ok = _start(st, _run_job, kind="preview" if pv is not None else "movie",
                                args=(None if pv is None else float(pv),))
                    return self._json({"ok": True}) if ok else self._err("Already working on something; wait for it to finish.")
                if path == "/api/install":
                    ok = _start(st, _run_install, kind="install", ocr=bool(d.get("ocr")))
                    return self._json({"ok": ok})
                if path == "/api/open":
                    what = d.get("what")
                    target = {"clips": st.project / "clips", "music": st.project / "music",
                              "project": st.project, "out": st.project / "out"}.get(what)
                    if what == "movie":
                        m = _movie_file(st.project, bool(d.get("preview")))
                        if not m:
                            return self._err("No movie yet.")
                        _open(m, select=bool(d.get("select")))
                    elif target:
                        target.mkdir(parents=True, exist_ok=True)
                        _open(target)
                    return self._json({"ok": True})
                self._send(404, b"not found", "text/plain")
            except (ValueError, KeyError, TypeError) as e:
                self._err(str(e))

        def _upload(self, name: str):
            """Copy one dropped file into the movie: videos to clips/, songs to music/. Never overwrites."""
            if not st.project:
                return self._err("Pick or start a movie first.")
            ext = Path(name).suffix.lower()
            sub = "clips" if ext in VIDEO_EXTS else "music" if ext in MUSIC_EXTS else None
            length = int(self.headers.get("Content-Length") or 0)
            if not sub:
                self.rfile.read(length)
                return self._err(f"{name} isn't a video or song pvpcut knows ({', '.join(sorted(VIDEO_EXTS | MUSIC_EXTS))}).", 415)
            dst = st.project / sub / name
            if dst.exists():
                self.rfile.read(length)
                return self._json({"ok": True, "skipped": True, "kind": sub})
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + ".part")
            try:
                with tmp.open("wb") as fh:
                    left = length
                    while left > 0:
                        chunk = self.rfile.read(min(1 << 20, left))
                        if not chunk:
                            raise ConnectionError("upload stopped")
                        fh.write(chunk)
                        left -= len(chunk)
                twin = same_file_in(dst.parent, tmp)
                if twin:                            # same video under another name: keep just one
                    tmp.unlink()
                    return self._json({"ok": True, "skipped": True, "kind": sub, "sameAs": twin.name})
                os.replace(tmp, dst)
            except Exception:
                tmp.unlink(missing_ok=True)
                raise
            return self._json({"ok": True, "kind": sub})
    return H


def run(project: Path | None = None, files=None) -> None:
    global WINDOW
    setup_tools.refresh_path()
    project = project or _last()
    if files:                                   # files dragged onto pvpcut.exe / pvpcut.bat
        if not project:
            project = PROJECTS / "My movie"
            init_project(project)
        add_files(project, files)
    st = State(project)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(st))
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        import webview
    except ImportError:
        webview = None
    if webview:
        try:
            WINDOW = webview.create_window("pvpcut - oldschool WoW PvP movies", url, width=1280, height=880,
                                           min_size=(900, 640), background_color="#14110d")
            webview.start()
            return
        except Exception as e:                  # e.g. WebView2 missing: the browser still works
            WINDOW = None
            print(f"(Couldn't open pvpcut's window: {e}. Using your web browser instead.)")
    print(f"pvpcut is open in your web browser: {url}\nKeep this window open while you work; close it when you're done.")
    webbrowser.open(url)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
