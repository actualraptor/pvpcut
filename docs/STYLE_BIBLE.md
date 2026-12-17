# Oldschool PvP Movie Style Bible: WoW Forever

Copy of the live doc for offline use and for Claude Code. Live version: https://claude.ai/artifact/9idPbgtshM5RWmWZHABrjt (23 Nov 2026). If they differ, the live doc wins.

## Mission

Every WoW Forever PvP movie we make should look and feel like it was pulled off WarcraftMovies in 2006: the footage, the song and period editing, with no modern overlays and no announcers. The goal is a recognisable house style, so anyone who sees five seconds of a clip knows it belongs to this series.

The timing is right: Blizzard launched WoW Forever on 5 November 2026 with *Warpath*, an animated Horde-versus-Alliance music video set to metal that the German press said brings back the feel of the old PvP videos.

Three rules hold the style together:

- **The footage is the star.** Effects punch up kills; they never cover the fight.
- **The music is the clock.** Cuts, flashes and slow-motion land on the beat or on a kill, never at random.
- **Period tools only.** If a 2006 editor couldn't do it in Sony Vegas or Windows Movie Maker, we don't do it.

## What the classic era got right

The best 2004-2008 movies won on one thing first: a player with a clear identity doing something the viewer had not seen. Editing made that identity louder. WarcraftMovies.com was the main home for these videos before YouTube and Twitch.

| Creator | Class | What made the movies stick |
| --- | --- | --- |
| Vurtne | Mage | Series benchmark; part 3, *Elemental PvP*, is called his peak. Low-grade gear, bait plays, comedy moments. |
| Pat and Mai | Warrior | The template for warrior movies: huge crits in world PvP and battlegrounds. |
| Laintime | Warrior | No healer, no addons; constant movement and kiting. |
| Grim | Rogue | Cinematic editing plus humour; *Total Annihilation* (2006). |
| Otherguy | Mage | Showed keybinds, camera work and side-stepping. |
| Buddhist | Warrior | *Ming Must Die*: a story and a running joke around the fights. |
| Swifty | Warrior | Burst combos, duels and macro tricks; carried the format to YouTube. |
| Drakedog | Warlock | Destruction warlock with Seduce and Soul Fire combos; Engineering gadgets for crowd control; pure entertainment. |
| GeForce | To fill in | Added as inspiration. |

Patterns worth copying: a name and a numbered series; gear and odds as a story (say it on screen); music welded to big hits (distortion, grayscale shots, projectile slowdowns timed to crits); the 4:3, crushed-compression look of the time. The trap: endless nameless kills with nothing new. Every movie needs a hook.

## Visual language

| Layer | Setting | Why |
| --- | --- | --- |
| Aspect | Centre crop to 4:3 | Period monitors were 4:3; also trims side bars and chat |
| Resolution | 960x720 (720p), 30 fps | Still 4:3; one step up from the 640x480 WarcraftMovies size so fights are readable (decided 23 Nov 2026) |
| Grade | Gamma 1.25, contrast 1.12, saturation 1.3 | Lifts dark footage; colours pop like CRT captures |
| Glow | Blur sigma 10, screen blend 35%, in RGB | The Sony Vegas glow everyone used |
| Texture | Light temporal grain (6) plus an MPEG-4 pass at q7 | Fakes the Xvid rip look |
| Fraps counter | Yellow digits 29-31, top-left | Instant 2006 signal |
| Cut flashes | White 85% -> 45% -> 15% over 0.27 s | The classic Vegas transition |
| Moving transitions | Push left/right, iris open, zoom in, 0.5 s, every second cut inside a section; the next clip starts 0.5 s earlier so no fight is cut short | The Vegas transition pack every 2006 movie leaned on |
| Dip to black | Between sections (intro, fights, tile build-up, multi-kills, finale) | Marks a new chapter of the movie |

## Editing and music

A movie runs 3-6 minutes on one or two songs, and the song decides every cut.

1. **Cold open (0:00-0:25).** A slow cinematic shot under the title card. No kills.
2. **First fight on the first beat drop.**
3. **Rising run.** Fights get bigger and kills come faster. Solo kills first, multi-kills later.
4. **Finale.** The biggest group fight, cut to the song's biggest moment.
5. **Credits (last 8-10 s).** Songs, thanks, faction cry.

Cutting rules: cut on the beat (hide off-beat starts under a white flash); open each clip 1-3 s before the first hit; leave 0.5-1 s after a kill; never cut mid-cast on a big hit; metal and hard rock fit best. If we re-cut a finished edit, keep its timing.

## Big moments

Classic movies sold a kill with editing, not overlays: no announcer voices, no kill titles, no counters. The game's own damage numbers and "HK:" line are the scoreboard.

| Tool | How to use it | When |
| --- | --- | --- |
| White flash | Same flash as a cut, on the killing blow | Best kills, on the beat |
| Slow-motion | 40-50% speed for 1-2 s through the killing blow, then snap back | Fresh edits only |
| Freeze frame | Hold the killing-blow frame 0.5-1 s | Last kill of a clip, on a hard beat; always on the finale's last kill, before the credits |
| Grayscale or distortion | Desaturate or warp a shot | Intros, a big crit, the finale |
| Punch zoom | Small 5% zoom on impact | Once or twice a minute |
| Camera shake | A short jolt that dies out in under half a second, on the killing blow | Good and best kills and the tile build-up finish only (added 23 Nov 2026) |
| Tile build-up | A 2x2 grid that stays on screen: 2-4 fights each play in their tile up to just before the kill and freeze there with a flash; when the grid is full, every tile plays its kill at the same moment on a downbeat, with a flash and a camera shake, then the grid finishes one of three ways - the tiles slam together, blow apart off the screen, or the camera punches into the best tile - and the next clip bursts in with a flash and a shake (Vegas track motion). Each movie picks its own finish and transition order, so no two look the same | Once per movie, building into the big fights |
| Beat sync | Land the big crit or killing blow on a drum hit | Every big moment |

**Sound:** the song carries the movie. Game sounds low (about -18 dB) or muted. No added hits, booms or voice lines.

## Titles and typography

One heavy serif carries the story, with a plain sans for small print. Nothing on screen during fights except the Fraps counter and short captions.

| Element | Font | Size at 480p | Colour | Motion |
| --- | --- | --- | --- | --- |
| Player name | Heavy serif (Georgia Bold / DejaVu Serif Bold) | up to 72, shrinks to fit | Gold #FFD200 | 0.6 s fade in and out |
| Subtitle | Serif 28 / Sans 22 | 22-28 | White / grey | Staggered fade in |
| Captions ("1 vs 3", "vs Rogue") | Sans | 24 | Gold | First 3 s of the clip |
| Fraps counter | Sans bold | 26 | Yellow | Flickers 29-31 |
| Credits | Serif and Sans | 18-40 | Gold, white, grey, red/blue | Fade in |

Title card: **NAME**, then *~ Spec PvP ~*, then *Level range - Part N*. Credits end with **FOR THE HORDE!** or **FOR THE ALLIANCE!**. Ask players to turn off announcer addons and on-screen kill text before recording.

## File naming for the editor

pvpcut's **Name my clips** helper names clips by asking questions. Typed by hand, a name is plain words with spaces: `kill best 14s slowmo vs rogue.mp4`.

- What it is (required): intro, travel, funny, kill, duel, multi, group, finale, outro
- Kill times: `14s`, `22.5s`, `1m05s`; these put the kill on the beat
- How good: filler, good, best (nothing = normal)
- Extras: slowmo, freeze, bw, flash, mute, keep
- Opponent: `vs rogue`, `1v3`; order: a number first
- Songs: `music/01 Artist - Song.mp3`

Full guide: `NAMING.md`.

## Per-video checklist

- [ ] Player name, class, spec, level range and faction confirmed
- [ ] Clips named (Name my clips helper, or NAMING.md); Check my clips shows no warnings
- [ ] Songs in music/, named for the credits
- [ ] Announcer addons off in the footage (or the player told for next time)
- [ ] Big moments picked: flashes on the beat, slow-motion or freeze frames only where the edit allows
- [ ] Rendered; frames checked on kills, between kills, title and credits
- [ ] Song stays clean and game sound sits under it
