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


def _look(n=""):       # n keeps the inner labels unique when one graph has several inputs
    return (f"fps={S.FPS},crop='min(iw,ih*4/3)':ih,scale={S.WIDTH}:{S.HEIGHT}:flags=bilinear,setsar=1,"
            f"{S.GRADE},format=gbrp,split[la{n}][lb{n}];[lb{n}]gblur=sigma={S.GLOW_SIGMA}[lg{n}];"
            f"[la{n}][lg{n}]blend=all_mode=screen:all_opacity={S.GLOW_OPACITY},format=yuv420p")


def _silence(d, label):
    return f"aevalsrc=0|0:s=44100:d={d:.3f},aformat=sample_rates=44100:channel_layouts=stereo[{label}]"


def render_tiles(seg: dict, idx: int, work: Path, log) -> Path:
    """Tile build-up: a 2x2 grid that stays on screen. Each fight plays in its own tile up to just before its
    kill and freezes there (the frozen tiles stay while the next one plays); then, after a short hold of the full
    frozen grid, every tile plays its kill at the same moment."""
    dst = work / f"seg_{idx:03d}.mkv"
    ms = seg["members"]
    n = len(ms)
    W, H = S.WIDTH // 2, S.HEIGHT // 2
    pos = [(0, 0), (W, 0), (0, H), (W, H)]
    if n == 2:
        pos = [(0, H // 2), (W, H // 2)]
    elif n == 3:
        pos = [(0, 0), (W, 0), (W // 2, H)]
    fz, hold, pre, post = S.TILE_FREEZE, S.TILE_GRID_HOLD, S.TILE_EXEC_PRE, S.TILE_EXEC_POST
    tile = f"scale={W - 6}:{H - 6},pad={W}:{H}:3:3:black,setsar=1"
    black = lambda d, lab: f"color=c=black:s={S.WIDTH}x{S.HEIGHT}:r={S.FPS}:d={d:.3f},format=yuv420p[{lab}]"
    f, args = [], []
    for i, m in enumerate(ms):
        k = m["kill"] - m["src_in"]
        args += ["-ss", f"{m['src_in']:.3f}", "-t", f"{k + post + 0.2:.3f}", "-i", m["file"]]
        p = m["play"]
        later = n - 1 - i                    # phases after this one show this tile frozen
        f.append(f"[{i}:v]{_look(i)}{',hue=s=0' if m['bw'] else ''},{tile},split={2 + (1 if later else 0)}"
                 f"[p{i}][x{i}]" + (f"[f{i}]" if later else ""))
        # its own phase: play, then hold the last frame until the next tile starts
        f.append(f"[p{i}]trim=end={p:.3f},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={fz}[P{i}]")
        if later:                            # the frozen frame, shown in every later phase
            f.append(f"[f{i}]trim=start={max(0, p - 1 / S.FPS):.3f}:end={p:.3f},setpts=PTS-STARTPTS,"
                     f"split={later}" + "".join(f"[s{i}_{j}]" for j in range(i + 1, n)))
        # the finish: frozen at its cut point through the hold, then plays through the kill
        end = min(k + post, m["duration"] - m["src_in"])
        f.append(f"[x{i}]trim=start={k - pre:.3f}:end={end:.3f},setpts=PTS-STARTPTS,"
                 f"tpad=start_mode=clone:start_duration={hold}:stop_mode=clone:stop_duration={pre + post}[X{i}]")
        if m["has_audio"] and not m["mute"]:
            f.append(f"[{i}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={S.GAME_AUDIO_DB}dB,"
                     f"asplit=2[pa{i}][xa{i}]")
            f.append(f"[pa{i}]atrim=end={p:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={p + fz:.3f}[Pa{i}]")
            f.append(f"[xa{i}]atrim=start={k - pre:.3f}:end={end:.3f},asetpts=PTS-STARTPTS,"
                     f"adelay={int(hold * 1000)}:all=1,apad=whole_dur={hold + pre + post:.3f}[Xa{i}]")
        else:
            f += [_silence(p + fz, f"Pa{i}"), _silence(hold + pre + post, f"Xa{i}")]
    parts = []
    for i in range(n):                       # phase i: frozen tiles 0..i-1, tile i playing, the rest empty
        d = ms[i]["play"] + fz
        f.append(black(d, f"g{i}_0"))
        layer = 0
        for j in range(i):
            f.append(f"[s{j}_{i}]tpad=stop_mode=clone:stop_duration={d:.3f}[t{j}_{i}]")
            f.append(f"[g{i}_{layer}][t{j}_{i}]overlay={pos[j][0]}:{pos[j][1]}[g{i}_{layer + 1}]")
            layer += 1
        f.append(f"[g{i}_{layer}][P{i}]overlay={pos[i][0]}:{pos[i][1]}:eof_action=repeat,"
                 f"trim=duration={d:.3f}[G{i}]")
        parts.append(f"[G{i}][Pa{i}]")
    d = hold + pre + post
    f.append(black(d, "e0"))
    # the finish, in the last SLAM_SECONDS (ease-in); the next clip then bursts in with a flash and a shake
    finish = seg.get("finish") or "slam"
    t0, sl = d - S.SLAM_SECONDS, S.SLAM_SECONDS
    ease = f"pow(clip((t-{t0:.3f})/{sl},0,1),2)"
    cx, cy = (S.WIDTH - W) // 2, (S.HEIGHT - H) // 2
    for i in range(n):
        x, y = pos[i]
        if finish == "slam":                 # crash into the middle
            tx, ty = cx, cy
        elif finish == "scatter":            # blow apart, off the edges
            tx, ty = x + (x - cx) * 3 + (1 if x >= cx else -1) * W, y + (y - cy) * 3 + (1 if y >= cy else -1) * H
        else:                                # zoom: the grid holds still while the camera punches in
            tx, ty = x, y
        f.append(f"[e{i}][X{i}]overlay=x='{x}+({tx - x})*{ease}':y='{y}+({ty - y})*{ease}':eof_action=repeat[e{i + 1}]")
    if finish == "zoom":                     # punch into the last (best) tile until it fills the screen
        lx, ly = pos[n - 1]
        z = f"(1+{ease.replace('(t-', '(it-')})"
        f.append(f"[e{n}]zoompan=z='{z}':x='{lx}*({z}-1)':y='{ly}*({z}-1)':d=1:s={S.WIDTH}x{S.HEIGHT}:fps={S.FPS},"
                 f"trim=duration={d:.3f}[E]")
    else:
        f.append(f"[e{n}]trim=duration={d:.3f}[E]")
    f.append("".join(f"[Xa{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,atrim=duration={d:.3f}[Ea]")
    parts.append("[E][Ea]")
    f.append("".join(parts) + f"concat=n={n + 1}:v=1:a=1[vo][ao]")
    script = work / f"seg_{idx:03d}.txt"
    script.write_text(";\n".join(f), encoding="utf-8")
    _ff([*args, "-filter_complex_script", script, "-map", "[vo]", "-map", "[ao]",
         "-t", f"{seg['duration']:.3f}", "-r", S.FPS,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
         "-c:a", "pcm_s16le", dst], log)
    return dst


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


def _join_with_transitions(files, segs, styles, dst, work, log):
    """Join the clip renders; a moving transition blends the last TRANS_SECONDS of one clip into the extra
    lead-in of the next (xfade + acrossfade), every other cut is a straight join. Offsets come from the plan,
    so the joined video lines up with the plan's timeline (flashes, kills, beats)."""
    T = S.TRANS_SECONDS
    f, args = [], []
    for p in files:
        args += ["-i", p]
    tb = f"fps={S.FPS},settb=AVTB"           # one timebase everywhere: xfade refuses to mix them
    f.append(f"[0:v]setpts=PTS-STARTPTS,{tb}[v0];[0:a]asetpts=PTS-STARTPTS[a0]")
    for i in range(1, len(files)):
        st = styles[i - 1]
        f.append(f"[{i}:v]setpts=PTS-STARTPTS,{tb}[w{i}];[{i}:a]asetpts=PTS-STARTPTS[b{i}]")
        if st in S.TRANSITIONS:
            off = segs[i]["start"]                       # the blend starts where the incoming clip starts
            f.append(f"[v{i - 1}][w{i}]xfade=transition={st}:duration={T}:offset={off:.3f},{tb}[v{i}]")
            f.append(f"[a{i - 1}][b{i}]acrossfade=d={T}[a{i}]")
        else:
            f.append(f"[v{i - 1}][a{i - 1}][w{i}][b{i}]concat=n=2:v=1:a=1[cv{i}][a{i}];[cv{i}]{tb}[v{i}]")
    n = len(files) - 1
    script = work / "join.txt"
    script.write_text(";\n".join(f), encoding="utf-8")
    _ff([*args, "-filter_complex_script", script, "-map", f"[v{n}]", "-map", f"[a{n}]", "-r", S.FPS,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", dst], log)


def render(plan: dict, project: Path, preview: tuple | None = None, log=print) -> Path:
    out = project / "out"
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    cfg = plan["movie"]
    segs = plan["segments"]

    # 1) each clip: look, slow-mo, freeze, game audio level
    files = []
    for i, s in enumerate(segs):
        log(f"  clip {i + 1}/{len(segs)}: " + ("tile build-up" if s["type"] == "tiles" else Path(s["file"]).name))
        files.append((render_tiles if s["type"] == "tiles" else render_segment)(s, i, work, log))

    # 2) join
    joined = work / "joined.mkv"
    styles = plan.get("cut_styles") or ["flash"] * len(plan["cuts"])     # older plans: all white flashes
    if any(st in S.TRANSITIONS for st in styles):
        log("  joining with transitions ...")
        _join_with_transitions(files, segs, styles, joined, work, log)
    else:
        lst = work / "list.txt"
        lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in files), encoding="utf-8")
        _ff(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], log)

    # 3) final pass: flashes, titles, captions, Fraps counter, credits, music
    D = plan["duration"]
    C = plan["credits_start"]
    has_outro = bool(segs) and segs[-1]["type"] == "outro"
    tail = max(0.0, D - (segs[-1]["start"] + segs[-1]["duration"])) if segs else S.CREDITS_SECONDS
    SERIF, SANS = _font(S.SERIF), _font(S.SANS)

    def btw(a, b): return f"between(t,{a:.3f},{b:.3f})"

    U = S.HEIGHT / 480                      # text sizes and places are designed at 480p, scaled to the output

    def u(v): return int(round(v * U))

    def fade_txt(s, size, y, t0, t1, font=SERIF, color="white"):
        a = f"if(lt(t,{t0}+0.6),(t-{t0})/0.6,if(gt(t,{t1}-0.6),({t1}-t)/0.6,1))"
        return (f"drawtext=fontfile='{font}':text='{_txt(s)}':fontsize={u(size)}:fontcolor={color}:x=(w-tw)/2:y={u(y)}:"
                f"borderw={u(2)}:bordercolor=black:shadowx={u(3)}:shadowy={u(3)}:shadowcolor=black@0.7:alpha='{a}':"
                f"enable='{btw(t0, t1)}'")

    d = []
    # camera shake on big kills (bible: big moments): a small jitter that dies away, text stays still
    shakes = [k for s in segs for k in s.get("shake", [])]
    if shakes:
        A, dur = u(S.SHAKE_PX), S.SHAKE_SECONDS
        env = "+".join(f"between(t,{k:.3f},{k + dur:.3f})*(1-(t-{k:.3f})/{dur})" for k in shakes)
        d.append(f"pad=iw+{2 * A}:ih+{2 * A}:{A}:{A}:black,"
                 f"crop={S.WIDTH}:{S.HEIGHT}:x='{A}+{A}*sin(t*97)*({env})':y='{A}+{A}*cos(t*83)*({env})'")
    if C < D:
        d.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=black@{0.72 if has_outro or cfg.get('segment') else 1}:t=fill:"
                 f"enable='gte(t,{C:.3f})'")
    styles = plan.get("cut_styles") or ["flash"] * len(plan["cuts"])     # older plans: all white flashes
    for c, style in zip(plan["cuts"], styles):
        if style in S.TRANSITIONS:
            continue                                  # the moving transition is the cut; no flash on top
        steps, col = (S.DIP_BLACK, "black") if style == "dip" else (S.CUT_FLASH, "white")
        for a0, a1, al in steps:
            d.append(f"drawbox=x=0:y=0:w=iw:h=ih:color={col}@{al}:t=fill:enable='{btw(c + a0, c + a1)}'")
    for s in segs:
        for k in s["flash_kills"]:
            for a0, a1, al in S.KILL_FLASH:
                d.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@{al}:t=fill:enable='{btw(k + a0, k + a1)}'")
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
             f"fontsize={u(26)}:x={u(8)}:y={u(6)}:borderw={u(1)}:bordercolor=black@0.6:enable='lt(t,{C:.3f})'")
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
