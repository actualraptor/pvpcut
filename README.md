# pvpcut: oldschool WoW PvP movie editor

Drop your clips and a song in a folder, name the clips (pvpcut can do it for you by asking a few questions), and pvpcut cuts them into a 2006-style WarcraftMovies PvP movie:

- 4:3, 640x480, 30 fps, with Vegas-style glow, grain and a yellow Fraps counter
- clips ordered into a rising run (intro, small fights, big fights, finale, outro)
- every cut and first kill lined up with the beat of the song
- a built-in helper that names your clips for you, and a setup check that installs what's missing
- white flashes on cuts, flashes, slow-motion and freeze frames on your best kills
- a gold serif title card, classic captions ("1 vs 3", "vs Rogue") and credits

The rules come from the **Oldschool PvP Movie Style Bible** (`docs/STYLE_BIBLE.md`, live version: https://claude.ai/artifact/9idPbgtshM5RWmWZHABrjt).

## Start (Windows)

1. Unzip the `pvpcut` folder anywhere.
2. Double-click **`pvpcut.bat`**.

That's it. The first time, pvpcut checks what it needs and offers to install anything missing, using winget (built into Windows 10 and 11):

| Needed | Installed with |
| --- | --- |
| Python 3.10+ | `winget install Python.Python.3.12` (the launcher does this) |
| numpy | `pip install numpy` |
| ffmpeg | `winget install Gyan.FFmpeg` |
| Tesseract OCR (optional, finds kills on screen) | `winget install UB-Mannheim.TesseractOCR` |

You can run the check again from the menu (**7. Check / install requirements**) or with `python -m pvpcut setup`. If a tool was just installed and still isn't found, close the window and open pvpcut again.

## Make a movie

From the menu:

1. **Start a new movie project**: makes a folder with `clips`, `music` and `movie.json`.
2. Copy your clips into `clips` and your song into `music`. Open `movie.json` and type your character name and so on.
3. **Name my clips**: answer a few questions per clip (what it is, when the kills happen, how good it is) and pvpcut renames it. Or name them yourself; see NAMING.md. Example: `kill best 14s slowmo vs rogue.mp4`.
4. **Check my clips**: shows the order and anything pvpcut didn't understand.
5. **Make the movie**: the finished video lands in `out`.

The same steps as commands (for scripts and Claude Code):

```
python -m pvpcut setup  [--yes] [--ocr]
python -m pvpcut init   "C:\Videos\Lethe 2"
python -m pvpcut label  "C:\Videos\Lethe 2"
python -m pvpcut check  "C:\Videos\Lethe 2"
python -m pvpcut plan   "C:\Videos\Lethe 2"
python -m pvpcut render "C:\Videos\Lethe 2" [--detect] [--preview 60 20] [--from-plan]
```

- `--detect` reads "HK:" kill messages on screen for clips with no kill times in their name (needs Tesseract).
- `--preview 60 20` renders 20 seconds from 1:00 to check something quickly.
- `--from-plan` renders `out/plan.json` exactly as it is, after you hand-edit it.

## movie.json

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
| Probe and find kills | `pvpcut/media.py` | ffprobe; optional Tesseract OCR of "HK:" lines |
| Find the beat | `pvpcut/beats.py` | numpy-only onset detection, tempo and beat grid |
| Plan the edit | `pvpcut/plan.py` | Order, beat-aligned trims, slow-motion pieces, freeze frames, flashes; writes `out/plan.json` |
| Render | `pvpcut/render.py` | Each clip gets the look and effects, clips are joined, then titles, flashes, credits and the music mix are added in one final pass |
| Style values | `pvpcut/style.py` | Every number from the bible lives here |


## Working on it with Claude Code

Open this folder in Claude Code. `CLAUDE.md` tells Claude the house style and the rules of the codebase, so you can ask for things like "add a grayscale flash-back intro option" or "make a GUI where I drag clips in", and it will keep to the bible.
