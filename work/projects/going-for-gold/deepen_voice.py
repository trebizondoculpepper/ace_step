#!/usr/bin/env python3
"""Darken a sung layer without changing its notes: deepen_voice.py [in.wav out.wav] (in source/).

Default: tv-vocals.wav -> tv-vocals-deep.wav.

Shifts the vocal resonances (formants) down, as a larger chest and throat would, and warms the low
mids. Pitch, timing and words stay as sung.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

SR, N, HOP = 48000, 2048, 512
FORMANT = 0.87                 # resonances move to 87% of their original frequency
SRC = Path(__file__).resolve().parent / "source"


def main():
    """Warp each frame's spectral envelope and resynthesise."""
    src, dst = sys.argv[1:3] if len(sys.argv) > 2 else ("tv-vocals.wav", "tv-vocals-deep.wav")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(SRC / src), "-af",
                          "pan=mono|c0=0.5*c0+0.5*c1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(float)
    pad = np.pad(x, (N, 2 * N))
    win = np.hanning(N)
    spec = np.fft.rfft(np.lib.stride_tricks.sliding_window_view(pad, N)[::HOP] * win, axis=1)
    logmag = np.log(np.abs(spec) + 1e-5)
    ceps = np.fft.irfft(logmag, axis=1)
    lifter = np.zeros(N)
    lifter[:70] = lifter[-69:] = 1                       # keep the smooth envelope only
    env = np.fft.rfft(ceps * lifter, axis=1).real
    bins = np.arange(N // 2 + 1)
    freq = bins * SR / N
    warped = np.stack([np.interp(bins / FORMANT, bins, e) for e in env])
    gain = np.clip(warped - env, -2.3, 2.3)
    warm = 3.0 * np.exp(-(np.log2(np.maximum(freq, 1) / 260) / 0.9)**2) - 2.5 / (1 + (5000 / np.maximum(freq, 1))**4)
    frames = np.fft.irfft(spec * np.exp(gain) * 10**(warm / 20), N, axis=1) * win
    out, norm = np.zeros(len(pad)), np.zeros(len(pad))
    for i, f in enumerate(frames):
        out[i * HOP:i * HOP + N] += f
        norm[i * HOP:i * HOP + N] += win**2
    y = (out / np.maximum(norm, 1e-3))[N:N + len(x)]
    y *= np.abs(x).max() / np.abs(y).max()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "pan=stereo|c0=c0|c1=c0", "-c:a", "pcm_s24le", str(SRC / dst)],
                   input=y.astype(np.float32).tobytes(), check=True)


if __name__ == "__main__":
    main()
