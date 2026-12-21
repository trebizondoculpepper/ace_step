#!/usr/bin/env python3
"""Restore the 1984 VHS audio: remove TV whistle, rumble, hiss and the spoken tagline.

  .venv/bin/python work/projects/frys-turkish-delight/restore.py

Reads source/original.wav; writes source/restored.wav (48 kHz, dual mono, voice-free).
Nothing is synthesised: treble the tape never captured stays missing.
"""
import subprocess
from pathlib import Path

import numpy as np

SR, N, HOP = 48000, 4096, 1024
SRC = Path(__file__).resolve().parent / "source"
NOISE_SPAN = (0.2, 0.9)      # s: lead-in before the music, noise only
VOICE_SPAN = (49.7, 54.9)    # s: spoken tagline; demucs output is used only here
FLOOR_DB = -20.0             # most the denoiser may cut a bin (avoids watery artefacts)
WHISTLE_HZ = 15625.0         # PAL line frequency


def load(path):
    """Decode to mono float at SR."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-af",
                          "pan=mono|c0=0.5*c0+0.5*c1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def save(path, x):
    """Write mono samples as 24-bit dual-mono WAV."""
    st = np.repeat(x[:, None], 2, axis=1).astype(np.float32).tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2",
                    "-i", "-", "-c:a", "pcm_s24le", str(path)], input=st, check=True)


def stft(x):
    """Hann STFT with edge padding."""
    x = np.pad(x, (N, N + HOP))
    return np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, N)[::HOP] * np.hanning(N), axis=1)


def istft(spec, length):
    """Overlap-add inverse of stft()."""
    win = np.hanning(N)
    out, norm = np.zeros(len(spec) * HOP + N), np.zeros(len(spec) * HOP + N)
    for i, f in enumerate(np.fft.irfft(spec, N, axis=1)):
        out[i * HOP:i * HOP + N] += f * win
        norm[i * HOP:i * HOP + N] += win**2
    return (out / np.maximum(norm, 1e-6))[N:N + length]


def whistle_report(x):
    """Print how far the TV whistle wanders (an indicator of tape speed error, if it was taped)."""
    t = np.arange(len(x)) / SR
    base = x * np.exp(-2j * np.pi * WHISTLE_HZ * t)
    k = np.hanning(4801)
    base = np.convolve(base, k / k.sum(), "same")[::480]
    dev = np.diff(np.unwrap(np.angle(base))) * 100 / (2 * np.pi)
    cents = 1200 * np.log2(1 + dev[20:-20] / WHISTLE_HZ)
    print(f"whistle: mean {cents.mean():+.2f} cents, wander sd {cents.std():.2f}, "
          f"range {np.percentile(cents, 1):+.2f}..{np.percentile(cents, 99):+.2f} cents")


def denoise(x):
    """Decision-directed Wiener filter using the lead-in as noise profile, plus band limits."""
    spec, freq = stft(x), np.fft.rfftfreq(N, 1 / SR)
    a, b = (int((s * SR + N) / HOP) for s in NOISE_SPAN)
    noise = (np.abs(spec[a + 2:b - 4])**2).mean(0)
    noise = np.convolve(np.pad(noise, 2, "edge"), np.ones(5) / 5, "valid") * 1.5
    floor, prev = 10**(FLOOR_DB / 20), np.zeros(len(freq))
    gains = np.empty(spec.shape)
    for i, frame in enumerate(spec):
        post = np.abs(frame)**2 / noise
        prio = 0.96 * prev + 0.04 * np.maximum(post - 1, 0)
        prio = np.maximum(prio, 0.3 * np.maximum(post - 4, 0))   # let real attacks through
        g = prio / (1 + prio)
        prev = g**2 * post
        gains[i] = np.maximum(g, floor)
    band = np.clip((freq - 45) / 30, 0, 1) * np.clip((11500 - freq) / 1500, 0, 1)  # drops a 12.4 kHz tone too
    return istft(spec * gains * band, len(x))


def remove_voice(x):
    """Replace only the spoken passage with demucs' voice-free stem, crossfaded over 0.2 s."""
    tmp = SRC / "denoised.wav"
    save(tmp, x)
    subprocess.run(["demucs", "--two-stems", "vocals", "-o", str(SRC / "stems"), str(tmp)],
                   check=True, capture_output=True)
    clean = load(SRC / "stems/htdemucs/denoised/no_vocals.wav")[:len(x)]
    t = np.arange(len(x)) / SR
    w = np.clip((t - VOICE_SPAN[0]) / 0.2, 0, 1) * np.clip((VOICE_SPAN[1] - t) / 0.2, 0, 1)
    return x * (1 - w) + np.pad(clean, (0, len(x) - len(clean))) * w


def brighten(x):
    """Gentle treble lift (+5 dB above ~3 kHz) to offset tape dullness."""
    freq = np.fft.rfftfreq(len(x), 1 / SR)
    lift = 5 / (1 + (3000 / np.maximum(freq, 1))**2)
    return np.fft.irfft(np.fft.rfft(x) * 10**(lift / 20), len(x))


def main():
    """Run the restoration chain."""
    x = load(SRC / "original.wav")
    whistle_report(x)
    y = brighten(remove_voice(denoise(x)))
    t, end = np.arange(len(y)) / SR, len(y) / SR
    y *= np.clip((t - 0.6) / 0.3, 0, 1) * np.clip((end - t) / 0.5, 0, 1)
    save(SRC / "restored.wav", y * 10**(-3 / 20) / np.abs(y).max())


if __name__ == "__main__":
    main()
