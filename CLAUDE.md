# CLAUDE.md: pvpcut

pvpcut edits WoW PvP clips into oldschool (2006 WarcraftMovies-era) PvP movies for the WoW Forever community. Every visual and editing decision must follow the **style bible**: `docs/STYLE_BIBLE.md` (live doc: https://claude.ai/artifact/9idPbgtshM5RWmWZHABrjt). Read it before changing anything the viewer will see or hear.

## The house style in ten rules

1. **Classic look only.** 4:3, 640x480, 30 fps, gamma 1.25 / contrast 1.12 / saturation 1.3, Vegas glow (blur sigma 10, screen 35%), light grain, an MPEG-4 q7 pass, a yellow Fraps counter flickering 29-31.
2. **Period tools only.** If a 2006 editor couldn't do it in Sony Vegas or Windows Movie Maker, don't add it. **No announcer voices, no kill titles, no kill counters, no added hit sounds, no screen shake.** (These were tried and retired on 23 Nov 2026.)
3. **The footage is the star.** Nothing covers the fight. The only text during fights is the Fraps counter and short captions ("1 vs 3", "vs Rogue").
4. **The music is the clock.** Cuts and first kills land on beats; the song is the soundtrack, game sound sits at about -18 dB under it.
5. **Movie shape:** intro under the title card, a rising run (calm and smaller fights first, bigger and better later), finale, outro under the credits, about 3-6 minutes.
6. **Cuts:** white flash 85% -> 45% -> 15% over 0.27 s. Open 1.5-3.5 s before the first kill, leave 0.8-2.5 s after the last.
7. **Big moments:** white flash on great kills, slow-motion at 40-50% for 1-2 s through a killing blow, freeze frame 0.5-1 s, grayscale shots, a small punch zoom (5%, no shake) at most once or twice a minute.
8. **Titles:** player name in a heavy gold serif (#FFD200), "~ Spec PvP ~" under it, "Level range - Part N" in grey sans. Credits: "Thanks for watching!", songs, thanks, then FOR THE HORDE! (red) or FOR THE ALLIANCE! (blue). Segments end "TO BE CONTINUED...".
9. **Re-cuts of a finished edit keep its timing**; slow-motion/reordering only in fresh edits.
10. All style numbers live in `pvpcut/style.py`. Change them there, never inline.

## Codebase

- `pvpcut/naming.py`: the filename grammar: plain words with spaces (`kill best 14s slowmo vs rogue.mp4`). Old `kill_r4_@14.2_vs-rogue` names must keep parsing. `build_name()` must round-trip through `parse()` (tested). Any new word goes in `TYPES`/`EFFECT_TAGS`/aliases **and** in `NAMING.md`, the `names` command and the wizard menus.
- `pvpcut/wizard.py`: the "Name my clips" helper. Questions in plain language, numbered choices, Enter keeps the current value, never loses a file (rename only, collision-safe).
- `pvpcut/setup_tools.py`: checks Python/numpy/ffmpeg/Tesseract, installs with pip/winget, and adds known install folders to PATH so new installs work without reopening. Every command calls `ensure()` first.
- `pvpcut/media.py`: ffprobe + optional Tesseract OCR of "HK: Rank (N Honor)" lines.
- `pvpcut/beats.py`: numpy-only beat tracking (no librosa, so it installs anywhere).
- `pvpcut/plan.py`: builds `out/plan.json`, the edit decision list. Plans are pure data; keep planning and rendering separate so plans can be hand-edited and re-rendered with `--from-plan`.
- `pvpcut/render.py`: per-clip pass (look, slow-mo pieces, freeze, game audio) -> concat -> final pass (flashes, titles, captions, Fraps, credits, music).
- `pvpcut/cli.py`: menu (no arguments) plus `setup`, `init`, `label`, `check`, `plan`, `render`, `names`. Import numpy-dependent modules lazily so `setup` works before numpy is installed.
- `pvpcut.bat`: Windows launcher; finds or installs Python, then opens the menu. Keep CRLF line endings.
- `tests/`: pytest; run `python -m pytest -q`.

## ffmpeg gotchas we already hit

- Blend the glow in RGB (`format=gbrp`), never YUV: YUV blending turns the picture purple.
- Any time-based expression with `exp()` must clamp its argument (`exp(-max(0,t-k)*n)`), or it overflows far from the event.
- Expressions such as `fontsize` are evaluated on every frame even when `enable` is off; clamp them (`clip(x,0,1)`).
- On-screen text: strip `:` `'` `%` and backslashes (`_txt()` in render.py). Windows font paths need the drive colon escaped (`_font()`).
- Use `-filter_complex_script` files, not giant command lines (Windows has a ~32k character limit).
- `atempo` only goes down to 0.5 per instance; chain two for 0.45.
- Check single frames before "fixing" something seen on a contact sheet: tiles can make borders look like they bleed.

## Users and platform

- Users are WoW players on **Windows**, not developers. Error messages must say what to do in plain words. Paths and clip names contain spaces. Prefer menu options and questions over flags.
- Dependencies: Python 3.10+, ffmpeg on PATH, numpy; Tesseract optional. Don't add heavy dependencies (no torch, no librosa) without asking.
- Never overwrite files in `clips/` or `music/`; everything generated goes in `out/`.

## Ideas queue (ask the user before starting big ones)

- Drag-and-drop GUI (e.g. a small local web page or Tkinter) that shows `plan.json` as a timeline and lets the user nudge trims.
- Beat-snapped slow-motion: stretch the slow part so the snap-back lands on the next downbeat.
- Grayscale "flashback" intro option, and a letterboxed widescreen variant for "cinematic" clips.
- Per-song cue points in `music/<song>.cues.json` (drop, chorus) so the finale starts on the drop.
- Speed: render clips in parallel; cache per-clip renders by a hash of the segment entry.
