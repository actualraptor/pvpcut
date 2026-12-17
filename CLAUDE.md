# CLAUDE.md: pvpcut

pvpcut edits WoW PvP clips into oldschool (2006 WarcraftMovies-era) PvP movies for the WoW Forever community. Every visual and editing decision must follow the **style bible**: `docs/STYLE_BIBLE.md` (live doc: https://claude.ai/artifact/9idPbgtshM5RWmWZHABrjt). Read it before changing anything the viewer will see or hear.

## The house style in ten rules

1. **Classic look only.** 4:3, 960x720 (720p since 23 Nov 2026; text is designed at 480p and scaled), 30 fps, gamma 1.25 / contrast 1.12 / saturation 1.3, Vegas glow (blur sigma 15 at 720p, screen 35%), light grain, an MPEG-4 q7 pass, a yellow Fraps counter flickering 29-31.
2. **Period tools only.** If a 2006 editor couldn't do it in Sony Vegas or Windows Movie Maker, don't add it. **No announcer voices, no kill titles, no kill counters, no added hit sounds.** (These were tried and retired on 23 Nov 2026. Camera shake came back the same evening at Raptor's request, for big kills only.)
3. **The footage is the star.** Nothing covers the fight. The only text during fights is the Fraps counter and short captions ("1 vs 3", "vs Rogue").
4. **The music is the clock.** Cuts and first kills land on beats; the song is the soundtrack, game sound sits at about -18 dB under it.
5. **Movie shape:** intro under the title card, a rising run (calm and smaller fights first, bigger and better later), finale, outro under the credits, about 3-6 minutes.
6. **Cuts:** white flash 85% -> 45% -> 15% over 0.27 s. Open 1.5-3.5 s before the first kill, leave 0.8-2.5 s after the last.
7. **Big moments:** white flash on great kills, slow-motion at 40-50% for 1-2 s through a killing blow, freeze frame 0.5-1 s, grayscale shots, a small punch zoom (5%) at most once or twice a minute, camera shake on good and best kills, the tile build-up once per movie.
8. **Titles:** player name in a heavy gold serif (#FFD200), "~ Spec PvP ~" under it, "Level range - Part N" in grey sans. Credits: "Thanks for watching!", songs, thanks, then FOR THE HORDE! (red) or FOR THE ALLIANCE! (blue). Segments end "TO BE CONTINUED...".
9. **Re-cuts of a finished edit keep its timing**; slow-motion/reordering only in fresh edits.
10. All style numbers live in `pvpcut/style.py`. Change them there, never inline.

## Codebase

- `pvpcut/naming.py`: the filename grammar: plain words with spaces (`kill best 14s slowmo vs rogue.mp4`). Old `kill_r4_@14.2_vs-rogue` names must keep parsing. `build_name()` must round-trip through `parse()` (tested). Any new word goes in `TYPES`/`EFFECT_TAGS`/aliases **and** in `NAMING.md`, the `names` command and the wizard menus.
- Markers: start (fight starts) / end (fight over) / kill / death (I die) / hit (big hit) / moment, each with an optional note (naming.MARK_KINDS). Kill times live in the name; the rest (and kill notes) are stored as `{"name": ..., "marks": [...]}` in clip_names.json and read into `Clip.marks`. `Clip.events` (all marked times) drives the trims, so fails and big hits stay in the cut; only kills get the beat landing, flashes, slow-motion and freeze. Notes never appear on screen (no kill titles).
- Pacing (plan.py): a clip opens 1.5-3.5 s before its 'start' marker, but never more than `FIGHT_LEAD[rating]` before the first kill (no marker: exactly that lead); it ends at its 'end' marker (never after: a loading screen may follow) or 0.8-2.5 s after the last moment. Unmarked fight/fail clips keep their last seconds. Movies cap at `MOVIE_MAX` (6 min), dropping lowest-rated first but always keeping one funny clip.
- Tile build-up (`_tile_members`/`_plan_tiles`, `render_tiles`): up to 4 of the best single-kill clips become one segment of type 'tiles' (bible: Big moments): a persistent 2x2 grid, each fight plays in its tile and freezes before the kill, then all kills fire together on a downbeat with flash + shake. Movie switch: movie.json `tiles` (app: Make the movie step). Per-movie variety is seeded from name + tagline (`plan.build` rng): the tile finish (`TILE_FINISHES`: slam / scatter / zoom) and the order of the moving transitions, so a re-render is identical and different movies differ. The finale's last kill always gets a freeze frame. Shake: segment `shake` times, drawn in the final pass (crop jitter) before the text. Suggested start/end markers: `marker.suggest` (FIGHT_LEAD before the first kill, moved past 'breaks' = clusters of hard scene changes such as loading screens, map, ghost, desktop). Cuts (`plan._cut_styles`): between sections (intro / run / tiles / multis / finale) dip to black; out of the tile build-up 'slam' (tiles crash to the middle, flash + shake); every `TRANS_EVERY`-th cut inside a section a moving xfade transition (`TRANSITIONS`), for which the incoming clip borrows `TRANS_SECONDS` of extra lead-in (start moves earlier, kills keep their timeline times) and render joins with xfade/acrossfade instead of concat-copy; the rest flash white. Kill flash = cut flash (bible).
- Names the helpers give are saved in `<project>/clip_names.json` (`naming.save_name`/`parse_clip`); a saved name wins over the file name. **The helpers never rename or change clip files.** Hand-typed file names still work.
- `pvpcut/wizard.py`: the same naming in the console window. Questions in plain language, numbered choices, Enter keeps the current value.
- `pvpcut/setup_tools.py`: checks Python/numpy/ffmpeg/Tesseract, installs with pip/winget, and adds known install folders to PATH so new installs work without reopening. Every command calls `ensure()` first.
- `pvpcut/media.py`: ffprobe + optional Tesseract OCR of "HK: Rank (N Honor)" lines. The app's "Find kills in all clips" keeps what it finds in the movie's `found_kills.json`; saving a clip in "Name your clips" counts as checking it and removes its entry. Unchecked found kills are used at render with a warning.
- `pvpcut/beats.py`: numpy-only beat tracking (no librosa, so it installs anywhere).
- `pvpcut/plan.py`: builds `out/plan.json`, the edit decision list. Plans are pure data; keep planning and rendering separate so plans can be hand-edited and re-rendered with `--from-plan`.
- `pvpcut/render.py`: per-clip pass (look, slow-mo pieces, freeze, game audio) -> concat -> final pass (flashes, titles, captions, Fraps, credits, music).
- `pvpcut/cli.py`: no arguments or dropped files/folder -> the app. `menu` is the old console menu (in workflow order, remembers the current project). Commands: `setup`, `init`, `add`, `mark`, `label`, `details`, `check`, `plan`, `render`, `names`. `details` asks the movie.json questions so players never edit JSON. Import numpy-dependent modules lazily so `setup` works before numpy is installed. Step names are quoted in README.md and NAMING.md: keep them in sync.
- `pvpcut.bat`: Windows launcher; finds or installs Python, then opens the menu. Keep CRLF line endings.
- `pvpcut/app.py` + `app.html`: **the app players use.** One pywebview window (Edge WebView2) showing app.html, served by stdlib `http.server` on 127.0.0.1 (random port); without pywebview it opens in the browser. Five steps: movie -> clips and songs (drag-drop uploads copy files in, never overwrite) -> name clips (K marks a kill) -> title and credits (live title-card preview) -> make the movie (background job with progress, result plays in the window). Clips/songs/output are served with HTTP Range so seeking works; only files directly in clips/, music/, out/ are served. `pvpcut/marker.py` holds the clip-naming save logic it uses. Remove in the app moves the movie's copy to `<movie>/removed/<clips|music>/` (Undo moves it back); nothing is ever deleted. Duplicates: same size + hash of first/last MB = exact copy (skipped on import, offered for removal); names that differ only by a copy/size marker (`-720p`, `(2)`, `copy`) are flagged as 'maybe another version'. The shortest name counts as the original.
- `pvpcut_app.py` + `build_exe.py`: pvpcut.exe. PyInstaller one-folder, windowed (no console) build with numpy, pywebview and ffmpeg/ffprobe (in `tools/`, which `setup_tools` puts on PATH). In the exe, child programs get CREATE_NO_WINDOW (no flashing consoles) and crashes show a message box, so app code must never call `input()`. Paths inside the package use `Path(__file__)`, which works frozen too.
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
