#!/usr/bin/env python3
"""Join the brighter TV opening to the full version's last chorus and ending.

  .venv/bin/python work/projects/going-for-gold/join_sources.py

source/original2.wav (TV opening, talked over from 31.5 s, cut off) is used up to the sung "gold";
source/original.wav supplies the rest, slowed without changing pitch, tone- and level-matched.
Writes source/tv-full.wav.
"""
import subprocess
from pathlib import Path

import numpy as np

SR = 48000
SRC = Path(__file__).resolve().parent / "source"
TV_REF, FULL_REF = (27.5, 31.0), (110.0, 119.0)   # s: the same sung line in each version
TV_JOIN = 31.15                                   # s: just before the announcer
SLOWER = 0.971                                    # tempo match, measured from the drum hits


def load(path, af="anull"):
    """Decode to mono float at SR through an optional ffmpeg filter."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-af",
                          f"{af},pan=mono|c0=0.5*c0+0.5*c1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def shape(x, a, z, hop):
    """Log-spectrum frames between a and z seconds, flattened and normalised."""
    win = 8192
    idx = (np.arange(a, z, hop) * SR).astype(int)
    mag = np.log(np.abs(np.fft.rfft(x[idx[:, None] + np.arange(win)] * np.hanning(win), axis=1))[:, 20:400] + 0.05)
    mag -= mag.mean(1, keepdims=True)
    return mag / np.linalg.norm(mag, axis=1, keepdims=True)


def curve(x):
    """Smoothed long-term spectrum in dB on a log-frequency grid."""
    win = 8192
    mag = (np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, win)[::win] * np.hanning(win), axis=1))**2).mean(0)
    freq = np.fft.rfftfreq(win, 1 / SR)
    grid = np.geomspace(50, 10000, 28)
    return grid, 10 * np.log10([mag[(freq > g / 1.25) & (freq < g * 1.25)].mean() for g in grid])


def main():
    """Align, match and join."""
    tv = load(SRC / "original2.wav")
    full = load(SRC / "original.wav", f"atempo={SLOWER}")
    q = shape(tv, *TV_REF, 0.02)
    lo, hi = (s / SLOWER for s in FULL_REF)
    f = shape(full, lo, hi + 4, 0.02)
    scores = [(q * f[k:k + len(q)]).sum() / len(q) for k in range(int((hi - lo) / 0.02))]
    k = int(np.argmax(scores))
    shift = lo + k * 0.02 - TV_REF[0]
    print(f"match {scores[k]:.2f} (median {np.median(scores):.2f}); full = tv + {shift:.2f} s")
    a = int((TV_JOIN + shift) * SR)
    n = int(TV_JOIN * SR)
    tail = full[a - SR:]
    span = slice(int(14 * SR), int(31 * SR))
    ref = slice(int((14 + shift) * SR), int((31 + shift) * SR))
    grid, want = curve(tv[span])
    have = curve(full[ref])[1]
    eq = np.clip(want - have, -12, 12)
    print("tone match dB:", dict(zip(grid.round().astype(int)[::4].tolist(), eq.round(1)[::4].tolist())))
    freq = np.fft.rfftfreq(len(tail), 1 / SR)
    tail = np.fft.irfft(np.fft.rfft(tail) * 10**(np.interp(freq, grid, eq) / 20), len(tail))
    fade = int(0.04 * SR)
    w = np.sin(np.linspace(0, np.pi / 2, fade))
    seam = tv[n - fade:n] * w[::-1] + tail[SR - fade:SR] * w
    out = np.r_[tv[:n - fade], seam, tail[SR:]]
    end = np.flatnonzero(np.abs(out) > 0.002)[-1]
    out = out[:min(len(out), end + SR // 2)]
    out *= 0.85 / np.abs(out).max()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "pan=stereo|c0=c0|c1=c0", "-c:a", "pcm_s24le", str(SRC / "tv-full.wav")],
                   input=out.astype(np.float32).tobytes(), check=True)
    lev = [round(20 * np.log10(out[int(s * SR):int((s + 1) * SR)].std()), 1) for s in range(26, 37)]
    print(f"{len(out) / SR:.1f} s; level per second 26-36 s: {lev}")


if __name__ == "__main__":
    main()
