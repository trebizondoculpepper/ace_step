#!/usr/bin/env python3
"""Put the slap back on the separated bass line: add_slap.py -> source/tv-bass-slap.wav.

Finds each plucked note in source/tv-bass.wav, tracks its pitch, and layers a synthesised slapped
string (bright decaying harmonics plus a fret click) on top. Low notes get a thumb slap; notes that
jump up get a sharper finger pop. The original low end is kept.
"""
import subprocess
from pathlib import Path

import numpy as np

SR = 48000
SRC = Path(__file__).resolve().parent / "source"
SNAP_DB = -5.0                 # slap layer peak relative to the bass line's peak
MIN_GAP = 0.085                # s: faster repeats are treated as one note
DRY = 0.9


def load(path):
    """Decode to mono float."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-af", "pan=mono|c0=0.5*c0+0.5*c1",
                          "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def onsets(x):
    """Return [(sample, strength 0-1)] for plucked notes."""
    hop, win = 240, 2048
    mag = np.log1p(50 * np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, win)[::hop]
                                           * np.hanning(win), axis=1)))
    flux = np.maximum(np.diff(mag, axis=0), 0).sum(1)
    local = np.convolve(flux, np.ones(81) / 81, "same")
    gap, last, out = int(MIN_GAP * SR / hop), -10**6, []
    top = np.percentile(flux, 99)
    for i in range(4, len(flux) - 4):
        if flux[i] == flux[i-4:i+5].max() and flux[i] > 1.5 * local[i] and flux[i] > 0.12 * top and i - last >= gap:
            out.append((i * hop + win // 2, min(flux[i] / top, 1.0)))
            last = i
    return out


def pitch(x, at):
    """Fundamental (Hz) just after a pluck, searched over the bass range."""
    win = 6144
    seg = x[at + 480:at + 480 + win]
    if len(seg) < win:
        return None
    mag = np.log(np.abs(np.fft.rfft(seg * np.hanning(win), 8 * win)) + 1e-3)
    grid = 440 * 2**((np.arange(28, 56, 0.1) - 69) / 12)
    score = sum(w * mag[np.round(grid * k * 8 * win / SR).astype(int)]
                for k, w in ((1, 1.0), (2, 0.8), (3, 0.5), (4, 0.3)))
    return grid[int(np.argmax(score))]


def slapped(hz, pop, rng):
    """One bright slapped or popped string hit."""
    t = np.arange(int(0.28 * SR)) / SR
    out = np.zeros(len(t))
    place = 0.09 if pop else 0.14                       # where the string is struck
    for k in range(3, 60):
        f = hz * k * np.sqrt(1 + 0.00012 * k * k)       # stiff-string stretch
        if not 300 < f < 9500:
            continue
        amp = abs(np.sin(np.pi * k * place)) / k**(0.45 if pop else 0.65)
        out += amp * np.exp(-t * (9 + f / (190 if pop else 150))) * np.sin(2 * np.pi * f * t + rng.uniform(0, 0.6))
    click = rng.normal(0, 1, len(t)) * np.exp(-t / (0.0022 if pop else 0.0035))
    click = np.diff(click, prepend=0)
    out = out / np.abs(out).max() + (0.35 if pop else 0.25) * click / np.abs(click).max()
    return out * np.clip(t / 0.0005, 0, 1)


def main():
    """Build the slap layer and mix it onto the bass line."""
    rng = np.random.default_rng(1987)
    x = load(SRC / "tv-bass.wav")
    layer, prev, pops, hits = np.zeros(len(x) + SR), None, 0, onsets(x)
    for at, strength in hits:
        hz = pitch(x, at)
        level = np.sqrt((x[at:at + 4800]**2).mean())
        if hz is None or level < 0.01:
            continue
        pop = prev is not None and hz > prev * 1.35
        pops += pop
        prev = hz
        start = at + int(0.010 * SR)          # lands with the drums; 4 ms early measured 14 ms ahead
        note = slapped(hz, pop, rng) * (0.45 + 0.55 * strength)
        layer[start:start + len(note)] += note
    layer = layer[:len(x)]
    ref = np.percentile(np.abs(x), 99.8)
    mix = DRY * x + layer * ref * 10**(SNAP_DB / 20) / np.percentile(np.abs(layer), 99.8)
    mix *= 0.7 / np.abs(mix).max()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "pan=stereo|c0=c0|c1=c0", "-c:a", "pcm_s24le", str(SRC / "tv-bass-slap.wav")],
                   input=mix.astype(np.float32).tobytes(), check=True)
    print(f"{len(hits)} notes, {pops} pops, {len(hits) / (len(x) / SR):.1f} notes/s")


if __name__ == "__main__":
    main()
