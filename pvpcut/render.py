"""Render an edit plan into the finished movie, classic 2006 look."""
from __future__ import annotations
import json, os, subprocess
from pathlib import Path

from . import style as S


def _ff(args, log):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *[str(a) for a in args]], capture_output=True, text=True)
    if r.returncode:
        log(r.stderr[-2000:])
        raise RuntimeError("ffmpeg failed (see above)")


def _font(p):          # escape for filter graphs (Windows drive colon)
    return p.replace("\\", "/").replace(":", "\\:")


def _txt(s):           # on-screen text: no quotes, colons, percent or backslashes
    return (s or "").replace("\\", "").replace("'", "").replace(":", " -").replace("%", "")


def _look():
    return (f"fps={S.FPS},crop='min(iw,ih*4/3)':ih,scale={S.WIDTH}:{S.HEIGHT}:flags=bilinear,setsar=1,"
            f"{S.GRADE},format=gbrp,split[la][lb];[lb]gblur=sigma={S.GLOW_SIGMA}[lg];"
            f"[la][lg]blend=all_mode=screen:all_opacity={S.GLOW_OPACITY},format=yuv420p")


def render_segment(seg: dict, idx: int, work: Path, log) -> Path:
    dst = work / f"seg_{idx:03d}.mkv"
    src_in, src_out = seg["src_in"], seg["src_out"]
    pcs, freeze = seg["pieces"], seg["freeze_at"]
    # Seek once, then work in clip-relative time (piece times are shifted by src_in)
    f = [f"[0:v]{_look()}{',hue=s=0' if seg['bw'] else ''}[base]"]
    gain = "0" if (seg["mute"] or not seg["has_audio"]) else f"{S.GAME_AUDIO_DB}dB"
    a_src = "[0:a]" if seg["has_audio"] else "[1:a]"
    f.append(f"{a_src}aformat=sample_rates=44100:channel_layouts=stereo,volume={gain}[abase]")
    n = len(pcs) + (1 if freeze is not None else 0)
    f.append(f"[base]split={n}" + "".join(f"[v{i}]" for i in range(n)))
    f.append(f"[abase]asplit={n}" + "".join(f"[a{i}]" for i in range(n)))
    parts, j = [], 0
    for a, b, sp in pcs:
        a0, b0 = a - src_in, b - src_in
        f.append(f"[v{j}]trim=start={a0:.3f}:end={b0:.3f},setpts=(PTS-STARTPTS)/{sp}[pv{j}]")
        at = "" if sp == 1 else ("atempo=0.5,atempo=" + f"{sp/0.5:.3f}" if sp < 0.5 else f"atempo={sp}")
        f.append(f"[a{j}]atrim=start={a0:.3f}:end={b0:.3f},asetpts=PTS-STARTPTS{',' + at if at else ''}[pa{j}]")
        parts.append(f"[pv{j}][pa{j}]")
        j += 1
        if freeze is not None and abs(b - freeze) < 1e-6:
            fz = freeze - src_in
            f.append(f"[v{j}]trim=start={max(0, fz - 1 / S.FPS):.3f}:end={fz:.3f},setpts=PTS-STARTPTS,"
                     f"tpad=stop_mode=clone:stop_duration={S.FREEZE_SECONDS},trim=duration={S.FREEZE_SECONDS}[pv{j}]")
            f.append(f"[a{j}]atrim=0:0.01,volume=0,apad=whole_dur={S.FREEZE_SECONDS}[pa{j}]")
            parts.append(f"[pv{j}][pa{j}]")
            j += 1
    f.append("".join(parts) + f"concat=n={len(parts)}:v=1:a=1[vo][ao]")
    script = work / f"seg_{idx:03d}.txt"
    script.write_text(";\n".join(f), encoding="utf-8")
    _ff(["-ss", f"{src_in:.3f}", "-t", f"{src_out - src_in + 0.1:.3f}", "-i", seg["file"],
         "-f", "lavfi", "-t", f"{src_out - src_in + 0.1:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
         "-filter_complex_script", script, "-map", "[vo]", "-map", "[ao]",
         "-t", f"{seg['duration']:.3f}", "-r", S.FPS,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
         "-c:a", "pcm_s16le", dst], log)
    return dst


def render(plan: dict, project: Path, preview: tuple | None = None, log=print) -> Path:
    out = project / "out"
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    cfg = plan["movie"]
    segs = plan["segments"]

    # 1) each clip: look, slow-mo, freeze, game audio level
    files = []
    for i, s in enumerate(segs):
        log(f"  clip {i + 1}/{len(segs)}: {Path(s['file']).name}")
        files.append(render_segment(s, i, work, log))

    # 2) join
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in files), encoding="utf-8")
    joined = work / "joined.mkv"
    _ff(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], log)

    # 3) final pass: flashes, titles, captions, Fraps counter, credits, music
    D = plan["duration"]
    C = plan["credits_start"]
    has_outro = bool(segs) and segs[-1]["type"] == "outro"
    tail = max(0.0, D - (segs[-1]["start"] + segs[-1]["duration"])) if segs else S.CREDITS_SECONDS
    SERIF, SANS = _font(S.SERIF), _font(S.SANS)

    def btw(a, b): return f"between(t,{a:.3f},{b:.3f})"

    def fade_txt(s, size, y, t0, t1, font=SERIF, color="white"):
        a = f"if(lt(t,{t0}+0.6),(t-{t0})/0.6,if(gt(t,{t1}-0.6),({t1}-t)/0.6,1))"
        return (f"drawtext=fontfile='{font}':text='{_txt(s)}':fontsize={size}:fontcolor={color}:x=(w-tw)/2:y={y}:"
                f"borderw=2:bordercolor=black:shadowx=3:shadowy=3:shadowcolor=black@0.7:alpha='{a}':"
                f"enable='{btw(t0, t1)}'")

    d = []
    if C < D:
        d.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=black@{0.72 if has_outro or cfg.get('segment') else 1}:t=fill:"
                 f"enable='gte(t,{C:.3f})'")
    for c in plan["cuts"]:
        for a0, a1, al in S.CUT_FLASH:
            d.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@{al}:t=fill:enable='{btw(c + a0, c + a1)}'")
    for s in segs:
        for k in s["flash_kills"]:
            for a0, a1, al in S.KILL_FLASH:
                d.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=0xFFF6E0@{al}:t=fill:enable='{btw(k + a0, k + a1)}'")
        if s["caption"]:
            d.append(fade_txt(s["caption"], 24, 400, s["start"] + 0.3, s["start"] + 3.0, font=SANS, color=S.GOLD))
    # title card over the first clip
    name = cfg.get("name", "PvP")
    ns = min(72, int(590 / (0.79 * max(1, len(name)))))
    t0 = 1.0
    t1 = min(t0 + S.TITLE_SECONDS, (segs[0]["duration"] if segs else 12) - 0.3) if segs and segs[0]["type"] == "intro" \
        else t0 + 6
    d.append(fade_txt(name.upper(), ns, 150 + (72 - ns) // 2, t0, t1, color=S.GOLD))
    if cfg.get("subtitle"):
        d.append(fade_txt(f"~ {cfg['subtitle']} ~", 28, 240, t0 + 1.2, t1))
    if cfg.get("tagline"):
        d.append(fade_txt(cfg["tagline"], 22, 285, t0 + 2.4, t1, font=SANS, color=S.GREY))
    # Fraps counter
    d.append(f"drawtext=fontfile='{SANS}':text='%{{eif\\:29+mod(floor(t*1.3)\\,3)\\:d}}':fontcolor=yellow:"
             f"fontsize=26:x=8:y=6:borderw=1:bordercolor=black@0.6:enable='lt(t,{C:.3f})'")
    # credits / to be continued
    c0, c1 = C + 0.4, D - 0.1
    cry = cfg.get("faction_cry", "FOR THE HORDE!")
    cry_col = S.RED if "HORDE" in cry.upper() else S.BLUE
    if cfg.get("segment"):
        d += [fade_txt("TO BE CONTINUED...", 40, 200, c0, c1, color=S.GOLD),
              fade_txt(cry, 30, 300, c0 + 0.5, c1, color=cry_col)]
    else:
        d.append(fade_txt("Thanks for watching!", 40, 110, c0, c1, color=S.GOLD))
        y = 185
        if plan["songs"]:
            d.append(fade_txt("Music", 20, y, c0 + 0.6, c1, font=SANS, color="0xAAAAAA")); y += 28
            for s_ in plan["songs"][:4]:
                d.append(fade_txt(s_, 22, y, c0 + 0.6, c1)); y += 28
        y += 12
        for line in ([cfg["thanks"]] if cfg.get("thanks") else []) + cfg.get("credits_extra", []):
            d.append(fade_txt(line, 18, y, c0 + 1.2, c1, font=SANS, color="0xAAAAAA")); y += 28
        d.append(fade_txt(cry, 30, 400, c0 + 2.0, c1, color=cry_col))

    f = [f"[0:v]tpad=stop_mode=add:stop_duration={tail + 0.1:.3f}:color=black," + ",".join(d) +
         f",noise=alls={S.GRAIN}:allf=t,trim=duration={D:.3f}[vout]",
         f"[0:a]apad=whole_dur={D:.3f}[game]"]
    inputs = ["-i", joined]
    if plan["music"]:
        inputs += ["-i", plan["music"]]
        f.append(f"[1:a]atrim=duration={D:.3f},afade=t=out:st={max(0, D - 3):.3f}:d=3,"
                 f"lowpass=f=15000,acompressor=threshold=-14dB:ratio=3[mus]")
        f.append("[mus][game]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[aout]")
    else:
        f.append("[game]volume=18dB,alimiter=limit=0.95[aout]")
    script = work / "final.txt"
    script.write_text(";\n".join(f), encoding="utf-8")
    tim = ["-ss", str(preview[0]), "-t", str(preview[1])] if preview else ["-t", f"{D:.3f}"]
    stage = work / "final_mpeg4.avi"
    log("  final pass ...")
    _ff([*inputs, "-filter_complex_script", script, "-map", "[vout]", "-map", "[aout]", *tim,
         "-c:v", "mpeg4", "-q:v", S.OLD_CODEC_Q, "-c:a", "pcm_s16le", stage], log)
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name).strip("_") or "movie"
    dst = out / (f"{safe}_preview.mp4" if preview else f"{safe}_OLDSCHOOL.mp4")
    _ff(["-i", stage, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", dst], log)
    return dst
