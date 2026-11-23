# How to name your clips

The editor reads everything it needs from the **file name**. Name a clip well and it gets put in the right place, trimmed around the kill, cut on the beat and given the right effect. You don't need any other settings.

```
[order]_<type>_[rating]_[effects]_[matchup]_[@kill times]_[your own words].mp4
```

Parts go between underscores `_`, in any order. Only the **type** is needed; everything else is optional.

## 1. Type (required): what is this clip?

| Type | Use it for | Where it goes in the movie |
| --- | --- | --- |
| `intro` | Cinematic opener: mount ride, flying in, standing in a zone. No fighting. | First, under the title card |
| `broll` | Breathers: travel, scenery, dancing on a mailbox | Early, between fights |
| `funny` | A joke, a fail, a troll moment | Early |
| `kill` | One kill | Middle |
| `duel` | A 1v1 duel | Middle |
| `multi` | Two or more kills close together | Later |
| `group` | Group fight, battleground, world PvP brawl | Late |
| `finale` | Your biggest fight of the movie | Last fight, before the outro |
| `outro` | Closing shot | Under the credits |

Without your own numbers, the editor builds the classic rising run: intro, then calm clips and smaller kills, then bigger fights and better-rated clips, then the finale and outro.

## 2. Kill times: `@` + seconds (strongly recommended)

Write when each **killing blow** happens, counted from the start of *that clip* (check your video player's timer).

- `@14.2` = 14.2 seconds in
- `@1m02.5` = 1 minute 2.5 seconds in
- Several kills: `@8.1_@10.6_@13`

Kill times let the editor:
- start the clip 1.5 to 3.5 s before the first kill, chosen so **the kill lands on a beat of the song**
- end it 1 to 2.5 s after the last kill, also on a beat
- put flashes, slow-motion and freeze frames in exactly the right spot

No kill times? Run with `--detect` and the editor tries to read the "HK: Rank (N Honor)" text (needs Tesseract). Writing them yourself is more reliable.

## 3. Rating: `r1` to `r5` (default `r3`)

How good the clip is. `r1` = filler, `r5` = best in the movie.
- Higher ratings are placed later in the run.
- `r4` and `r5` kills get a white flash on the killing blow.
- If the clips are longer than the song, the **lowest-rated clips are dropped first**.

## 4. Effects (optional)

| Tag | Effect |
| --- | --- |
| `slowmo` | Slow-motion (45%) through each kill, then snaps back |
| `freeze` | Freeze frame on the last kill of the clip |
| `bw` | Whole clip in black and white |
| `flash` | White flash on every kill, whatever the rating |
| `nosnd` | Mute the game sound of this clip |
| `keep` | Never drop or trim this clip |
| `finale` | Make this the finale, whatever its type |

Use `slowmo` and `freeze` on your best moments only; once or twice a movie each is the classic amount.

## 5. Captions (optional)

Shown for a few seconds at the start of the clip, in classic style:
- `1v3` shows "1 vs 3"
- `vs-rogue` shows "vs Rogue" (`vs-death-knight` shows "vs Death Knight")

## 6. Order (optional): a number

`01`, `02`, `03`... forces the order inside each part of the movie (intro, run, finale, outro). Mix freely: numbered clips go first in their part, in number order.

## Your own words

Anything the editor doesn't recognise is ignored, so you can keep notes in the name: `kill_r4_@12_tarren-mill-ganker.mp4`.

## Examples

```
01_intro.mp4
broll_r2_riding-to-tm.mp4
kill_r3_@6.6.mp4
duel_r4_vs-mage_@22.4.mp4
kill_r5_slowmo_@6.75_huge-pyro.mp4
multi_r4_flash_1v2_@4.4_@5.9.mp4
group_r5_finale_1v4_bw_@0.5_@3.5_@9.5_@13.5.mp4
outro.mp4
```

## Music

Put songs in `music/`, named `01 Artist - Song.mp3`, `02 Artist - Song.mp3`. They play in that order, and the names (without the number) appear in the credits. Metal and hard rock suit the style.

## Recording tips

- Record at 1280x720 or higher. The editor crops to 4:3, so keep the action in the **middle**; the outer edges are cut.
- Turn off announcer addons and big on-screen kill text before recording.
- Keep the "HK:" honour-kill message visible; `--detect` uses it.
- Save clips with a few seconds of lead-in before the fight and a few after.

## Check your names

```
python -m pvpcut check MyMovie
```

This prints how every clip was understood and warns about anything it couldn't read.
