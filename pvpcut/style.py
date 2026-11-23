"""House style constants from the Oldschool PvP Movie Style Bible (classic look, no announcers).
Change values here, not inline in the renderer."""
import os

# Frame
WIDTH, HEIGHT, FPS = 640, 480, 30           # 4:3, WarcraftMovies upload size, Fraps-era frame rate

# Grade + glow (glow MUST be blended in RGB/gbrp, never YUV -> purple tint)
GRADE = "eq=gamma=1.25:contrast=1.12:saturation=1.3:brightness=0.01"
GLOW_SIGMA, GLOW_OPACITY = 10, 0.35
GRAIN = 6                                     # temporal noise strength
OLD_CODEC_Q = 7                               # MPEG-4 part 2 pass, fakes the Xvid look

# Cut flash: white 85% -> 45% -> 15% over 0.27 s
CUT_FLASH = ((0.00, 0.07, 0.85), (0.07, 0.17, 0.45), (0.17, 0.27, 0.15))
# Kill flash (used on rating >= 4 kills or 'flash' tag): softer, warm-white
KILL_FLASH = ((0.00, 0.05, 0.60), (0.05, 0.12, 0.25))

# Big moments
SLOWMO_SPEED = 0.45                           # 40-50% per the bible
SLOWMO_PRE, SLOWMO_POST = 0.7, 1.0            # seconds of source around the kill that are slowed
FREEZE_SECONDS = 0.8

# Editing
PREROLL_MIN, PREROLL_MAX = 1.5, 3.5           # seconds before the first kill
POSTROLL_MIN, POSTROLL_MAX = 0.8, 2.5         # seconds after the last kill ("let the kill land")
NO_KILL_MAX = {"intro": 14.0, "travel": 6.0, "funny": 10.0, "outro": 10.0}
DEFAULT_MAX_CLIP = 20.0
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
              "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf")
SANS = _font("C:/Windows/Fonts/verdanab.ttf", "C:/Windows/Fonts/arialbd.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

GOLD, GREY, RED, BLUE = "0xFFD200", "0xCCCCCC", "0xC41F1F", "0x5AB0FF"
