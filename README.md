# pvpcut: oldschool WoW PvP movie editor

Drop your clips and a song in a folder, name the clips (pvpcut can do it for you by asking a few questions), and pvpcut cuts them into a 2006-style WarcraftMovies PvP movie:

- 4:3, 960x720 (720p), 30 fps, with Vegas-style glow, grain and a yellow Fraps counter
- clips ordered into a rising run (intro, small fights, big fights, finale, outro)
- every cut and first kill lined up with the beat of the song
- a built-in helper that names your clips for you, and a setup check that installs what's missing
- white flashes on cuts, flashes, slow-motion and freeze frames on your best kills
- a gold serif title card, classic captions ("1 vs 3", "vs Rogue") and credits

The rules come from the **Oldschool PvP Movie Style Bible** (`docs/STYLE_BIBLE.md`, live version: https://claude.ai/artifact/9idPbgtshM5RWmWZHABrjt).

## Start (Windows)

**Easiest: the app.** Unzip `pvpcut-windows.zip` anywhere and double-click **`pvpcut.exe`**. Python, numpy, ffmpeg and Tesseract (for finding kills) are inside, so there's nothing to install.

**From the source code:** double-click **`pvpcut.bat`**. The first time, it checks what pvpcut needs and offers to install anything missing, using winget (built into Windows 10 and 11):

| Needed | Installed with |
| --- | --- |
| Python 3.10+ | `winget install Python.Python.3.12` (the launcher does this) |
| numpy, pywebview | `pip install -r requirements.txt` |
| ffmpeg | `winget install Gyan.FFmpeg` |
| Tesseract OCR (optional, finds kills on screen) | `winget install UB-Mannheim.TesseractOCR` |

Without pywebview, the app opens in your web browser instead of its own window. Run the check again with `python -m pvpcut setup`.

## Start (Linux)

**Easiest: the app.** Download `pvpcut-linux.tar.gz` from the latest release, then:

```
tar xzf pvpcut-linux.tar.gz
./pvpcut/pvpcut
```

numpy and ffmpeg are inside. For **Find kills**, also run `sudo apt install tesseract-ocr`. It opens in your web browser (or its own window if your system has GTK or Qt WebKit for pywebview). Built on Ubuntu 22.04, so it runs on most distros from 2022 on.

**From the source code:** install Python 3.10+ and ffmpeg (`sudo apt install python3 python3-venv ffmpeg`, optionally `tesseract-ocr`), then run `./pvpcut.sh`. It makes a `.venv` with numpy the first time.

## Make a movie

The app walks you through five steps (the list on the left shows where you are):

1. **Your movie**: type a name to start a new movie, or pick one you made before. Movies are saved in `Videos\pvpcut`.
2. **Clips and songs**: drag your clips and song into the window (or onto `pvpcut.exe`). They are copied in; the originals stay where they are.
3. **Name your clips**: click **🔎 Find kills in all clips** and pvpcut reads the "HK:" lines on screen in every clip you haven't named yet. Clips with kills to check get a **?**: open each, fix a kill with ½ s or **Here**, remove wrong ones with ×, add missed ones with **K**, then click what the clip is and how good it is and save. Saving is what marks the kills as checked. Kills it found that nobody checked are still used when you make the movie, with a warning. Your clip files are never renamed; the names are saved in `clip_names.json`.
4. **Title and credits**: your name, spec, levels, part and faction, with a live preview of the title card.
5. **Make the movie**: a quick 20-second preview or the whole movie, with a progress bar. The finished video plays right there and lands in `out`.

The old console menu is still there for people who like it: `python -m pvpcut menu`. The same steps as commands (for scripts and Claude Code):

```
python -m pvpcut setup  [--yes] [--ocr]
python -m pvpcut init   "C:\Videos\Lethe 2"
python -m pvpcut add    "C:\Videos\Lethe 2" "D:\Recordings\fight 1.mp4" "D:\Music\song.mp3"
python -m pvpcut details "C:\Videos\Lethe 2"
python -m pvpcut label  "C:\Videos\Lethe 2"     (name clips by answering questions)
python -m pvpcut check  "C:\Videos\Lethe 2"
python -m pvpcut plan   "C:\Videos\Lethe 2"
python -m pvpcut render "C:\Videos\Lethe 2" [--detect] [--preview 60 20] [--from-plan]
```

- `--detect` reads "HK:" kill messages on screen for clips with no kill times (needs Tesseract). The app does this by itself when Tesseract is installed.
- `--preview 60 20` renders 20 seconds from 1:00 to check something quickly.
- `--from-plan` renders `out/plan.json` exactly as it is, after you hand-edit it.

## movie.json

The app's **Title and credits** step fills this in for you. By hand it looks like this:

```json
{
  "name": "Lethe",
  "subtitle": "Elemental Shaman PvP",
  "tagline": "Level 40-50  -  Part I",
  "faction_cry": "FOR THE HORDE!",
  "thanks": "Special thanks to my guild",
  "credits_extra": ["Recorded on WoW Forever"],
  "segment": false,
  "max_length": null
}
```

- `segment: true` ends with "TO BE CONTINUED..." instead of full credits, for one part of a bigger video.
- `max_length` caps the movie length in seconds. Otherwise the movie fits the song; when clips run longer, the lowest-rated ones are dropped (the plan lists them).

## How it works

| Step | File | What happens |
| --- | --- | --- |
| Read names | `pvpcut/naming.py` | Plain-word file names become type, rating, effects, kill times, captions |
| Name clips | `pvpcut/wizard.py` | Asks questions and renames clips |
| Setup | `pvpcut/setup_tools.py` | Finds tools, installs missing ones (pip, winget) |
| Probe and find kills | `pvpcut/media.py` | ffprobe; optional Tesseract OCR of "HK:" lines; found kills wait in `found_kills.json` until the player saves the clip |
| Find the beat | `pvpcut/beats.py` | numpy-only onset detection, tempo and beat grid |
| Plan the edit | `pvpcut/plan.py` | Order, beat-aligned trims, slow-motion pieces, freeze frames, flashes; writes `out/plan.json` |
| Render | `pvpcut/render.py` | Each clip gets the look and effects, clips are joined, then titles, flashes, credits and the music mix are added in one final pass |
| Style values | `pvpcut/style.py` | Every number from the bible lives here |


## Working on it with Claude Code

Open this folder in Claude Code. `CLAUDE.md` tells Claude the house style and the rules of the codebase, so you can ask for things like "add a grayscale flash-back intro option" or "make a GUI where I drag clips in", and it will keep to the bible.

## Building the app (pvpcut.exe)

```
py -3 -m pip install -r requirements.txt pyinstaller
py -3 build_exe.py
```

This makes `dist/pvpcut/pvpcut.exe` and `dist/pvpcut-windows.zip` (about 170 MB, mostly ffmpeg). ffmpeg is taken from your PATH (`winget install Gyan.FFmpeg`). It is GPL software: the zip includes its license and a link to its source code; keep those when you share it.

The Linux app (`pvpcut-linux.tar.gz`) is built by GitHub Actions (`.github/workflows/linux.yml`) and attached to each release automatically. Run it by hand from the Actions tab to build without a release.
