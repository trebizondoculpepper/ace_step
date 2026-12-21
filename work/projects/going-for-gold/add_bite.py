#!/usr/bin/env python3
"""Give the separated bass line a little pluck without inventing notes: -> source/tv-bass-bite.wav.

Mild saturation creates overtones of the bass's own signal, so they are always in tune. They are
emphasised at the start of each note and kept well below the bass itself.
"""
import subprocess
from pathlib import Path

import numpy as np

SR = 48000
SRC = Path(__file__).resolve().parent / "source"
BITE_DB = -19.0                      # overtone layer relative to the bass


def smooth(v, ms):
    """Moving average over ms milliseconds."""
    n = int(ms * SR / 1000) | 1
    c = np.cumsum(np.pad(v, (n // 2 + 1, n // 2), "edge"))
    return (c[n:] - c[:-n]) / n


def main():
    """Create and mix the overtone layer."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(SRC / "tv-bass.wav"), "-af",
                          "pan=mono|c0=0.5*c0+0.5*c1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(float)
    level = np.sqrt(smooth(x**2, 60)) + 1e-3
    driven = np.tanh(2.2 * x / (level * 1.6)) * level
    freq = np.fft.rfftfreq(len(x), 1 / SR)
    shape = 1 / (1 + (500 / np.maximum(freq, 1))**6) / (1 + (freq / 3500)**4)
    bite = np.fft.irfft(np.fft.rfft(driven) * shape, len(x))
    fast, slow = np.sqrt(smooth(x**2, 8)), np.sqrt(smooth(x**2, 120)) + 1e-3
    bite *= 0.4 + np.clip(fast / slow - 0.8, 0, 1.2)
    mix = x + bite * x.std() / bite.std() * 10**(BITE_DB / 20)
    mix *= 0.7 / np.abs(mix).max()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "pan=stereo|c0=c0|c1=c0", "-c:a", "pcm_s24le", str(SRC / "tv-bass-bite.wav")],
                   input=mix.astype(np.float32).tobytes(), check=True)


if __name__ == "__main__":
    main()
