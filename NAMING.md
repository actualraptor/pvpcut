# Naming your clips

**Easiest way:** open pvpcut and go to **3. Name your clips**. It plays each clip: press **S** where the fight starts and **E** where it's over, **K** when someone you kill dies, **D** when you die (a fail), **H** for a big hit and **M** for any other moment worth keeping, and add a note to any of them if you like. Then click what the clip is and how good it is. Your clip files keep their names; pvpcut remembers its names in `clip_names.json`. You don't need to read the rest of this page.

The words below are what pvpcut understands, if you'd rather type names into the file names yourself.

If you'd rather type names yourself, use plain words with spaces:

```
kill best 14s slowmo vs rogue.mp4
```

That says: *a kill, one of my best, the killing blow is 14 seconds in, slow it down, it's against a rogue.*

## The words

**1. What is it?** Start with one of these. This is the only word you must have.

| Word | Use it for |
| --- | --- |
| `intro` | Opening shot with no fighting (riding, flying in) |
| `travel` | A calm shot between fights |
| `funny` | A joke or a fail |
| `kill` | One kill |
| `duel` | A 1v1 duel |
| `multi` | Two or more kills close together |
| `group` | A group fight or battleground |
| `finale` | Your biggest fight (goes last) |
| `outro` | Closing shot (plays under the credits) |

**2. When are the kills?** Seconds from the start of the clip, with an `s`: `14s`, `22.5s`, `1m05s`. Several kills: `8s 10.5s 13s`.

This matters most. It lets pvpcut start the clip just before the kill and **land the kill on the beat of the song**.

**3. How good is it?** `filler`, `good` or `best`. Leave it out for normal. Better clips play later and get a white flash on the kill. If the song is too short, filler goes first.

**4. Extras** (optional, use on your best moments only)

| Word | What it does |
| --- | --- |
| `slowmo` | Slow motion through the kill |
| `freeze` | Freezes the picture on the last kill for a moment |
| `bw` | Black and white |
| `flash` | White flash on every kill |
| `mute` | No game sound for this clip |
| `keep` | Never cut out or shortened |
| `shake` | Camera shake on the kill (good and best kills shake anyway).|

**5. Who is it against?** (optional) `vs rogue`, `vs death knight`, or odds like `1v3`. Shown on screen for a few seconds, oldschool style.

**6. Order** (optional): put a number first, `01`, `02`, to choose the order yourself. Without numbers, pvpcut builds up from calm clips and small fights to the big ones.

Any other words are just notes for you and are ignored: `kill good 12s tarren mill ganker.mp4`.

## Examples

```
01 intro.mp4
travel riding to tarren mill.mp4
kill 6.5s.mp4
duel good 22s vs mage.mp4
kill best 6.75s slowmo huge pyro.mp4
multi good 4.4s 5.9s 1v2.mp4
group finale best 8s 10.5s 13s bw 1v4.mp4
outro.mp4
```

## Songs

Put songs in the `music` folder as `01 Artist - Song.mp3`, `02 Artist - Song.mp3`. They play in that order, and the names show in the credits.

## Recording tips

- Keep the fight in the middle of the screen; the edges get cut for the oldschool 4:3 picture.
- Record a few seconds before and after each fight.
- Turn off announcer addons and big on-screen kill text.

The **Make the movie** step warns about anything in a name that pvpcut didn't understand.
