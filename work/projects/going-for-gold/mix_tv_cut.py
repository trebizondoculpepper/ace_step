#!/usr/bin/env python3
"""Mix the rendered layers into the TV cut with the broadcast ending.

  .venv/bin/python work/projects/going-for-gold/mix_tv_cut.py <name> <band.wav> <bass.wav> <voice.wav>

The 1995 broadcast plays the verse, one phrase of instrumental chorus, then jumps to the last phrase
and final hits. All layers share tv-full.wav's timeline, so the same jump is cut into each. The voice
is removed after the sung "gold". Levels start from the original's layer balance.
Writes renders/going-for-gold-tv-cut-<name>.wav/.mp3.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 48000
HERE = Path(__file__).resolve().parent
SRC, OUT = HERE / "source", HERE / "renders"
JUMP_FROM, JUMP_LEN = 37.70, 13.45      # s: approximate; refined to the beat by refine()
VOICE_OUT = (32.6, 33.8)                # s: fade after the sung "gold"
SNAP_LATE = 0.014                       # s: measured against the drums (0 for re-timed slap sources)
TRIM_DB = {"band": 0.0, "bass": 4.0, "voice": 0.5}   # relative to the original's balance


def load(path):
    """Decode to stereo float at SR, shape (n, 2)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(float)


def flux(x):
    """Onset strength every 2 ms."""
    m = np.log1p(50 * np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x.mean(1), 1024)[::96]
                                         * np.hanning(1024), axis=1)))
    f = np.maximum(np.diff(m, axis=0), 0).sum(1)
    return f - np.convolve(f, np.ones(151) / 151, "same")


def refine(band):
    """Find the jump length that lines the drum hits up exactly."""
    f = flux(band)
    a, b = int(34.4 * 500), int(39.5 * 500)
    lags = range(int((JUMP_LEN - 0.25) * 500), int((JUMP_LEN + 0.25) * 500))
    score = [np.corrcoef(f[a:b], f[a + k:b + k])[0, 1] for k in lags]
    best = int(np.argmax(score))
    print(f"jump {lags[best] / 500:.3f} s, drum match {score[best]:.2f}")
    return lags[best] / 500


def lag_to(part, ref):
    """Constant offset (samples) of a render against its source layer."""
    n = min(len(part), len(ref), 50 * SR)
    a, b = flux(part[:n]), flux(ref[:n])
    m = min(len(a), len(b))
    lags = range(-60, 61)
    score = [np.dot(a[60 + k:m - 60 + k], b[60:m - 60]) for k in lags]
    return lags[int(np.argmax(score))] * 96


def late_snap(x, seconds):
    """Delay only the bass's snap (above ~600 Hz): the slap was laid slightly ahead of the beat."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    high = np.fft.irfft(np.fft.rfft(x, axis=0) * (1 / (1 + (600 / np.maximum(f, 1))**6))[:, None], len(x), axis=0)
    return x - high + np.roll(high, int(seconds * SR), axis=0)


def jump(x, length):
    """Cut the jump with a 12 ms equal-power crossfade."""
    a, b, n = int(JUMP_FROM * SR), int((JUMP_FROM + length) * SR), int(0.012 * SR)
    w = np.sin(np.linspace(0, np.pi / 2, n))[:, None]
    return np.concatenate([x[:a - n], x[a - n:a] * w[::-1] + x[b - n:b] * w, x[b:]])


def echo(x):
    """Light 1980s plate-style room on the voice."""
    rng = np.random.default_rng(1987)
    t = np.arange(int(1.4 * SR)) / SR
    size = len(x) + len(t)
    f = np.fft.rfftfreq(size, 1 / SR)
    tone = np.clip(f / 300, 0, 1) / (1 + (f / 6500)**2)
    wet = np.zeros_like(x)
    for c in range(2):
        ir = rng.normal(0, 1, len(t)) * np.exp(-5 * t / 1.4) * (t > 0.022)
        wet[:, c] = np.fft.irfft(np.fft.rfft(x.mean(1), size) * np.fft.rfft(ir, size) * tone, size)[:len(x)]
    return x + wet * x.std() / wet.std() * 10**(-15 / 20)


def main():
    """Align, balance, cut and export."""
    name, *paths = sys.argv[1:]
    stems = {"band": "tv-band.wav", "bass": "tv-bass.wav", "voice": "tv-vocals.wav"}
    parts = {}
    for (part, stem), path in zip(stems.items(), paths):
        ref, x = load(SRC / stem), load(path)
        off = 0 if part == "bass" else lag_to(x, ref)
        x = np.roll(x, -off, axis=0)
        span = slice(13 * SR, 31 * SR)
        gain = ref[span].std() / x[span].std() * 10**(TRIM_DB[part] / 20)
        print(f"{part}: offset {off / 48:.0f} ms, gain {20 * np.log10(gain):+.1f} dB")
        parts[part] = late_snap(x, SNAP_LATE) * gain if part == "bass" else x * gain
    size = min(len(v) for v in parts.values())
    t = np.arange(size) / SR
    sung = np.clip((VOICE_OUT[1] - t) / (VOICE_OUT[1] - VOICE_OUT[0]), 0, 1) * np.clip((t - 11.6) / 0.2, 0, 1)
    voice = echo(parts["voice"][:size] * sung[:, None])
    length = refine(load(SRC / "tv-band.wav"))
    mix = jump(parts["band"][:size] + parts["bass"][:size] + voice, length)
    last = np.flatnonzero(np.abs(mix).max(1) > 0.004 * np.abs(mix).max())[-1]
    mix = mix[:min(len(mix), last + SR // 4)]
    mix[-SR // 4:] *= np.linspace(1, 0, SR // 4)[:, None]
    mix = np.tanh(mix / np.abs(mix).max() * 1.5)           # gentle bus limiting
    mix *= 10**(-1.5 / 20) / np.abs(mix).max()
    out = OUT / f"going-for-gold-tv-cut-{name}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", str(out)], input=mix.astype(np.float32).tobytes(), check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-b:a", "320k", str(out.with_suffix(".mp3"))], check=True)
    print(f"{out.name}: {len(mix) / SR:.1f} s")


if __name__ == "__main__":
    main()
