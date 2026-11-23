# pvpcut: oldschool WoW PvP movie editor

Drop your clips and a song in a folder, name the clips the way NAMING.md says, and pvpcut cuts them into a 2006-style WarcraftMovies PvP movie:

- 4:3, 640x480, 30 fps, with Vegas-style glow, grain and a yellow Fraps counter
- clips ordered into a rising run (intro, small fights, big fights, finale, outro)
- every cut and first kill lined up with the beat of the song
- white flashes on cuts, flashes, slow-motion and freeze frames on your best kills
- a gold serif title card, classic captions ("1 vs 3", "vs Rogue") and credits

The rules come from the **Oldschool PvP Movie Style Bible** (`docs/STYLE_BIBLE.md`, live version: https://claude.ai/artifact/9idPbgtshM5RWmWZHABrjt).

## Install (Windows)

1. **Python 3.10 or newer**: https://www.python.org/downloads/ (tick "Add python.exe to PATH" during setup).
2. **ffmpeg**: open PowerShell and run `winget install Gyan.FFmpeg`, then open a new window.
3. **numpy**: `pip install -r requirements.txt`
4. Optional, for automatic kill finding: **Tesseract OCR** with `winget install UB-Mannheim.TesseractOCR`.

Check it works: `python -m pvpcut names` prints the naming cheat sheet.

## Make a movie

```
python -m pvpcut init  C:\Videos\Lethe2      (creates clips\, music\, out\, movie.json, NAMING.md)
  ...copy clips into clips\ and name them, put songs in music\, edit movie.json...
python -m pvpcut check  C:\Videos\Lethe2     (shows how every name was read and the clip order)
python -m pvpcut plan   C:\Videos\Lethe2     (shows the edit: what plays when, trims, effects)
python -m pvpcut render C:\Videos\Lethe2     (makes out\<Name>_OLDSCHOOL.mp4)
```

Or double-click `pvpcut.bat` and drag the project folder onto the window when asked.

Useful options:

- `--detect` reads "HK:" kill messages with OCR for clips that have no `@` kill times in their name.
- `--preview 60 20` renders only 20 seconds starting at 1:00, to check something quickly.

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
| Read names | `pvpcut/naming.py` | Filename tokens become type, rating, effects, kill times, captions |
| Probe and find kills | `pvpcut/media.py` | ffprobe; optional Tesseract OCR of "HK:" lines |
| Find the beat | `pvpcut/beats.py` | numpy-only onset detection, tempo and beat grid |
| Plan the edit | `pvpcut/plan.py` | Order, beat-aligned trims, slow-motion pieces, freeze frames, flashes; writes `out/plan.json` |
| Render | `pvpcut/render.py` | Each clip gets the look and effects, clips are joined, then titles, flashes, credits and the music mix are added in one final pass |
| Style values | `pvpcut/style.py` | Every number from the bible lives here |

You can hand-edit `out/plan.json` (move a trim, add a kill, change a caption) and render exactly that with `python -m pvpcut render C:\Videos\Lethe2 --from-plan`.

## Working on it with Claude Code

Open this folder in Claude Code. `CLAUDE.md` tells Claude the house style and the rules of the codebase, so you can ask for things like "add a grayscale flash-back intro option" or "make a GUI where I drag clips in", and it will keep to the bible.
