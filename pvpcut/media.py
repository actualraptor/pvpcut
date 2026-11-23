"""ffprobe helpers and optional OCR kill detection (needs tesseract on PATH)."""
from __future__ import annotations
import json, re, shutil, subprocess, tempfile, glob, os
import concurrent.futures as cf
from pathlib import Path


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)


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
