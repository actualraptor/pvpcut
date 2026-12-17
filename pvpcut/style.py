"""House style constants from the Oldschool PvP Movie Style Bible (classic look, no announcers).
Change values here, not inline in the renderer."""
import os

# Frame
# 4:3 like the period; 720p chosen 23 Nov 2026 (Raptor) as a middle ground: oldschool feel, readable footage.
# Text sizes in render.py are designed at 480p and scaled by HEIGHT/480.
WIDTH, HEIGHT, FPS = 960, 720, 30

# Grade + glow (glow MUST be blended in RGB/gbrp, never YUV -> purple tint)
GRADE = "eq=gamma=1.25:contrast=1.12:saturation=1.3:brightness=0.01"
GLOW_SIGMA, GLOW_OPACITY = 15, 0.35            # sigma 10 at 480p, scaled to 720p
GRAIN = 6                                     # temporal noise strength
OLD_CODEC_Q = 7                               # MPEG-4 part 2 pass, fakes the Xvid look

# Cut flash: white 85% -> 45% -> 15% over 0.27 s
CUT_FLASH = ((0.00, 0.07, 0.85), (0.07, 0.17, 0.45), (0.17, 0.27, 0.15))
# Dip to black (the other classic Vegas transition): used where the movie changes section
# (intro -> fights -> tile build-up -> multi-kills -> finale); cuts inside a section keep the white flash
DIP_BLACK = ((-0.20, -0.10, 0.45), (-0.10, 0.00, 0.85), (0.00, 0.12, 0.85), (0.12, 0.22, 0.45), (0.22, 0.30, 0.15))
# Moving transitions (the 2006 Sony Vegas set: push, iris, zoom), mixed in between the white flashes: every
# TRANS_EVERY-th cut inside a section. The incoming clip gets TRANS_SECONDS of extra footage before its planned start,
# so the blend never eats the fight. Names are ffmpeg xfade transitions, used in this order.
TRANS_EVERY = 2
TRANS_SECONDS = 0.5
TRANSITIONS = ("slideleft", "circleopen", "slideright", "zoomin")
# Tile slam: the last moment of the tile build-up, the 4 tiles crash into the middle; the next clip bursts in
# with a white flash and a camera shake
SLAM_SECONDS = 0.35
# How the tile grid ends; each movie picks one (seeded by its name, so a re-render keeps it):
#  slam    - tiles crash into the middle
#  scatter - tiles blow apart off the edges of the screen
#  zoom    - the camera punches into the last (best) tile until it fills the screen
TILE_FINISHES = ("slam", "scatter", "zoom")
# Kill flash (good/best kills, 'flash', 'slowmo', freeze frames, tile build-up): the bible says the same
# white flash as a cut (decided 23 Nov 2026: the live bible wins over the old softer warm flash)
KILL_FLASH = CUT_FLASH

# Big moments
# Camera shake (Raptor 23 Nov 2026, reversing the earlier 'no shake'): good/best kills, 'shake' tag, tile finish
SHAKE_PX, SHAKE_SECONDS = 7, 0.45             # px at 480p (scaled), fades out over this long
SLOWMO_SPEED = 0.45                           # 40-50% per the bible
SLOWMO_PRE, SLOWMO_POST = 0.7, 1.0            # seconds of source around the kill that are slowed
FREEZE_SECONDS = 0.8

# Editing
PREROLL_MIN, PREROLL_MAX = 1.5, 3.5           # seconds before the first hit of the fight ('fight starts' marker)
# No 'fight starts' marker: how much of the fight to show before the first kill, by rating (filler..best).
# The bible opens 1-3 s before the first HIT, not the killing blow; a kill alone isn't a fight.
FIGHT_LEAD = {1: 6.0, 2: 6.0, 3: 14.0, 4: 20.0, 5: 25.0}   # raised after the first real movie: fights lacked build-up
POSTROLL_MIN, POSTROLL_MAX = 0.8, 2.5         # seconds after the last kill ("let the kill land")
NO_KILL_MAX = {"intro": 14.0, "travel": 6.0, "funny": 10.0, "outro": 10.0}
DEFAULT_MAX_CLIP = 20.0
# Tile build-up (bible: Big moments): once per movie, a 2x2 grid that stays on screen. Each fight plays in its
# tile up to just before its kill and freezes there; when the grid is full, every kill fires at once on a downbeat.
TILE_MAX, TILE_MIN_RATING = 4, 4              # up to 4 single-kill clips; at least one must be good/best
TILE_LEAD = 6.0                               # seconds each fight plays in its tile before it freezes
TILE_CUT_BEFORE = 1.0                         # freeze this long before the marked kill (marks often land a bit late)
TILE_FREEZE = 0.6                             # beat between one tile freezing and the next starting
TILE_GRID_HOLD = 0.8                          # the full frozen grid holds before every kill fires
TILE_EXEC_PRE, TILE_EXEC_POST = 1.2, 2.8      # all tiles play from this long before to after their kills
MOVIE_MAX = 360.0                            # bible: 3-6 minutes; lowest-rated clips are dropped to fit
MIN_CLIP = 2.0
GAME_AUDIO_DB = -18                           # game sound under the song
CREDITS_SECONDS = 9.0
TITLE_SECONDS = 11.0

# Fonts (Windows paths first, then Linux)
def _font(*cands):
    for c in cands:
        if os.path.exists(c):
            return c
    return cands[-1]

SERIF = _font("C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/timesbd.ttf",
              "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf")
SANS = _font("C:/Windows/Fonts/verdanab.ttf", "C:/Windows/Fonts/arialbd.ttf",
             "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

GOLD, GREY, RED, BLUE = "0xFFD200", "0xCCCCCC", "0xC41F1F", "0x5AB0FF"
