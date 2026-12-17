"""ffprobe helpers and optional OCR kill detection (needs tesseract on PATH)."""
from __future__ import annotations
import json, re, shutil, subprocess, tempfile, glob, os
import concurrent.futures as cf
from pathlib import Path


def run(cmd, **kw):
    # utf-8 + replace: on Windows a byte the console code page can't decode leaves stdout as None
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def probe(path: Path) -> dict:
    r = run(["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,width,height", "-of", "json", path])
    if r.returncode:
        raise RuntimeError(f"ffprobe failed on {path}: {r.stderr.strip()}")
    j = json.loads(r.stdout)
    v = next((s for s in j["streams"] if s.get("codec_type") == "video"), None)
    if not v:
        raise RuntimeError(f"no video stream in {path}")
    return {"duration": float(j["format"]["duration"]), "width": v["width"], "height": v["height"],
            "has_audio": any(s.get("codec_type") == "audio" for s in j["streams"])}


def have(tool: str) -> bool:
    return shutil.which(tool) is not None


FOUND_FILE = "found_kills.json"   # kills found by reading the screen, waiting for the player to check them


def read_found(project: Path) -> dict:
    f = project / FOUND_FILE
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _write_found(project: Path, found: dict) -> None:
    (project / FOUND_FILE).write_text(json.dumps(found, indent=1), encoding="utf-8")


def find_kills(project: Path, file: str) -> list[float]:
    """Read one clip's screen for kills and keep them in found_kills.json until the player checks the clip."""
    clip = project / "clips" / Path(file).name
    info = probe(clip)
    kills = detect_kills(clip, info["width"], info["height"])
    _write_found(project, {**read_found(project), clip.name: kills})
    return kills


def forget_found(project: Path, file: str) -> None:
    found = read_found(project)
    if found.pop(Path(file).name, None) is not None:
        _write_found(project, found)


def detect_kills(path: Path, width: int, height: int, full_frame: bool = True) -> list[float]:
    """Find honor kills by reading 'HK: <rank> (N Honor)' lines with tesseract, 4 frames per second.
    Returns kill times (first frame each HK line appears). Kills that land while an earlier HK line
    is still on screen can merge, so treat the result as a draft."""
    if not have("tesseract"):
        return []
    with tempfile.TemporaryDirectory() as tmp:
        if full_frame:
            cw, ch, cx, cy = int(width * .75), int(height * .75), int(width * .125), int(height * .09)
            scale = f"scale={cw}:{ch}"
        else:
            cw, ch, cx, cy = int(width * .55), int(height * .2), int(width * .225), int(height * .38)
            scale = f"scale={cw*2}:{ch*2}"
        r = run(["ffmpeg", "-v", "error", "-i", path, "-vf",
                 f"fps=4,crop={cw}:{ch}:{cx}:{cy},{scale},format=gray", os.path.join(tmp, "%05d.png")])
        if r.returncode:
            return []
        psm = "11" if full_frame else "6"

        def ocr(f):
            t = run(["tesseract", f, "-", "--psm", psm]).stdout
            return (int(Path(f).stem) - 1) / 4, " ".join(t.split())

        hits = []
        with cf.ThreadPoolExecutor(max(2, (os.cpu_count() or 4))) as ex:
            for ts, txt in ex.map(ocr, sorted(glob.glob(os.path.join(tmp, "*.png")))):
                if re.search(r"HK[:;.]|Honor\)|onor\)|\(\d+ ?Hon", txt):
                    hits.append(ts)
    kills, prev = [], -99.0
    for ts in hits:
        if ts - prev > 1.6:
            kills.append(max(0.0, ts - 0.2))
        prev = ts
    return kills
