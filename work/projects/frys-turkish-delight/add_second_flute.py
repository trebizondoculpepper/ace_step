#!/usr/bin/env python3
"""Add a low second flute that shadows the lead very slightly out of time.

  .venv/bin/python work/projects/frys-turkish-delight/add_second_flute.py

Uses the line from add_undertone.py. Each note gets its own small random delay, and the part has
its own vibrato, breath noise and room sound, so it reads as a second player and not an echo.
Writes renders/frys-cover-two-flutes-{tight,loose}.wav/.mp3.
"""
import subprocess

import numpy as np

import add_undertone as u
import restore as r

LEVEL_DB = -9.0                               # second flute relative to the lead note
TIMING = {"tight": (0.028, 0.010), "loose": (0.050, 0.016)}   # s: mean lateness, note-to-note sd
HARMONICS = (1.0, 0.30, 0.10, 0.04)
VIBRATO_HZ, VIBRATO_CENTS = 4.7, 11.0


def late_line(line, env, mean, sd, rng):
    """Delay each note by its own amount; return per-hop pitch, level and the delays used."""
    note = np.round(line)
    onsets = np.flatnonzero(np.r_[True, np.abs(np.diff(note)) > 0] | np.r_[False, np.diff((env > 1e-4).astype(int)) > 0])
    keep = [onsets[0]]
    for o in onsets[1:]:
        if o - keep[-1] >= 10:                # ignore glides shorter than 0.1 s
            keep.append(o)
    late = np.clip(rng.normal(mean, sd, len(keep)), 0.008, mean + 2 * sd)
    n = np.arange(len(line))
    src = n - np.interp(n, keep, late) * r.SR / u.HOP
    return np.interp(src, n, u.smooth(line, 7)), np.interp(src, n, env), late


def flute(line, env, length, rng):
    """Synthesise a soft low flute from per-hop pitch and level."""
    n, hops = np.arange(length) / u.HOP, np.arange(len(line))
    t = np.arange(length) / r.SR
    lev = np.interp(n, hops, env)
    drift = u.smooth(rng.normal(0, 1, len(line)), 81)
    drift *= 4 / drift.std()                  # +/- a few cents of slow intonation drift
    rate = VIBRATO_HZ + 0.35 * np.sin(2 * np.pi * 0.23 * t + 1)
    vib = np.sin(2 * np.pi * np.cumsum(rate) / r.SR)
    cents = VIBRATO_CENTS * vib + np.interp(n, hops, drift)
    hz = 440 * 2**((np.interp(n, hops, line) - 69 + cents / 100) / 12)
    phase = 2 * np.pi * np.cumsum(hz) / r.SR
    tone = sum(a * np.sin((k + 1) * phase) for k, a in enumerate(HARMONICS))
    f = np.fft.rfftfreq(length, 1 / r.SR)
    shape = np.exp(-(np.log2(np.maximum(f, 1) / 900) / 1.1)**2)
    breath = np.fft.irfft(np.fft.rfft(rng.normal(0, 1, length)) * shape, length)
    return lev * (tone * (1 + 0.10 * vib) + 0.035 * breath / breath.std())


def room(x, rng, wet_db=-11.0, seconds=1.3):
    """Add a short diffuse reverb so the part sits with the recording."""
    t = np.arange(int(seconds * r.SR)) / r.SR
    ir = rng.normal(0, 1, len(t)) * np.exp(-5.5 * t / seconds) * np.clip(t / 0.015, 0, 1)
    size = len(x) + len(ir)
    f = np.fft.rfftfreq(size, 1 / r.SR)
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size) / (1 + (f / 2500)**2), size)[:len(x)]
    return x + wet * 10**(wet_db / 20) * x.std() / wet.std()


def main():
    """Mix and export both timings."""
    x = r.load(u.RENDERS / "xl-clean-s100-n075_1.wav")
    line, env = u.low_line(x)
    for name, (mean, sd) in TIMING.items():
        rng = np.random.default_rng(1984)
        pitch, level, late = late_line(line, env, mean, sd, rng)
        part = room(flute(pitch, level, len(x), rng), rng)
        print(f"{name}: {len(late)} notes, late by {late.min() * 1e3:.0f}-{late.max() * 1e3:.0f} ms, "
              f"mean {late.mean() * 1e3:.0f} ms")
        mix = x + part * 10**(LEVEL_DB / 20)
        out = u.RENDERS / f"frys-cover-two-flutes-{name}.wav"
        r.save(out, mix * 10**(-3 / 20) / np.abs(mix).max())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-b:a", "320k",
                        str(out.with_suffix(".mp3"))], check=True)


if __name__ == "__main__":
    main()
