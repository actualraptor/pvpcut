"""Beat tracking with numpy only (no librosa): spectral-flux onsets, autocorrelation tempo,
then a fixed-tempo grid whose phase best matches the onsets. Good enough for rock/metal."""
from __future__ import annotations
import subprocess
import numpy as np

SR = 22050
HOP = 512


def load_mono(path, sr=SR) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr),
                        "-f", "s16le", "-"], capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="ignore"))
    return np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def onset_envelope(y: np.ndarray) -> np.ndarray:
    n_fft = 2048
    if len(y) < n_fft:
        return np.zeros(1)
    frames = np.lib.stride_tricks.sliding_window_view(y, n_fft)[::HOP]
    spec = np.abs(np.fft.rfft(frames * np.hanning(n_fft), axis=1))
    spec = np.log1p(spec * 10)
    flux = np.maximum(0, np.diff(spec, axis=0)).sum(axis=1)
    flux = np.concatenate([[0], flux])
    flux -= np.convolve(flux, np.ones(16) / 16, mode="same")     # remove slow trend
    return np.maximum(flux, 0)


def track(path) -> dict:
    y = load_mono(path)
    env = onset_envelope(y)
    fps = SR / HOP
    # tempo: autocorrelation peak in 70..180 BPM, weighted toward 120
    ac = np.correlate(env, env, mode="full")[len(env) - 1:]
    lags = np.arange(len(ac))
    bpm = np.where(lags > 0, 60 * fps / np.maximum(lags, 1), 0)
    ok = (bpm >= 70) & (bpm <= 180)
    weight = np.exp(-0.5 * (np.log2(np.maximum(bpm, 1) / 120) / 0.9) ** 2)
    score = np.where(ok, ac * weight, 0)
    lag = int(np.argmax(score)) or int(fps / 2)
    period = lag / fps
    # phase: try every offset within one period, keep the one whose grid lands on most onset energy
    best, best_off = -1, 0
    for off in range(lag):
        idx = np.arange(off, len(env), lag)
        s = env[idx].sum()
        if s > best:
            best, best_off = s, off
    beats = np.arange(best_off, len(env), lag) / fps
    # strength of each beat (for picking 'hard' beats / downbeats)
    strength = np.array([env[min(len(env) - 1, int(b * fps))] for b in beats])
    downbeat_phase = int(np.argmax([strength[i::4].sum() for i in range(4)])) if len(beats) >= 8 else 0
    return {"bpm": round(60 / period, 1), "beats": beats.round(3).tolist(),
            "strength": (strength / (strength.max() or 1)).round(3).tolist(),
            "downbeats": beats[downbeat_phase::4].round(3).tolist(),
            "duration": len(y) / SR}


def nearest(beats, t, lo=None, hi=None):
    """Nearest beat to t, optionally limited to [lo, hi]. Returns t if none fit."""
    cand = [b for b in beats if (lo is None or b >= lo) and (hi is None or b <= hi)]
    return min(cand, key=lambda b: abs(b - t)) if cand else t
