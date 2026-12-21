#!/usr/bin/env python3
"""Add a quiet bass layer to the restored source, built from its own notes.

  .venv/bin/python work/projects/frys-turkish-delight/add_bass.py

Reads source/restored.wav; writes source/restored-bass.wav. The layer is the music pitched down
one octave (cello range) and two octaves (double-bass range). The two-octave part fades out
before the final chord, which already has its own low notes. This is an arrangement choice:
the recording has almost nothing below ~290 Hz before 49 s.
"""
import subprocess

import numpy as np

import restore as r

CELLO_DB, BASS_DB = -9.0, -11.0      # layer RMS relative to the music's RMS
END_CHORD = 49.0                     # s: final low chord starts just after this


def pitched_down(semitones):
    """Return restored.wav pitch-shifted down with its timing unchanged."""
    out = r.SRC / f"down{semitones}.wav"
    if has_rubberband():
        af = f"rubberband=pitch={2 ** (-semitones / 12)}"
    else:
        ratio = 2 ** (-semitones / 12)
        af = f"asetrate={int(r.SR * ratio)},aresample={r.SR}" + ",atempo=2" * (semitones // 12)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(r.SRC / "restored.wav"), "-af", af,
                    "-c:a", "pcm_f32le", str(out)], check=True)
    return r.load(out)


def has_rubberband():
    """Return True if this ffmpeg build includes the rubberband filter."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    return " rubberband " in p.stdout


def align(y, x):
    """Match length of x and remove any constant delay, using loudness envelopes."""
    y = np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]
    hop = 480
    env = [np.sqrt((v[:len(v) // hop * hop].reshape(-1, hop)**2).mean(1)) for v in (x, y)]
    a, b = (e - e.mean() for e in env)
    lags = range(-15, 16)
    best = max(lags, key=lambda k: float((a[20:-20] * np.roll(b, k)[20:-20]).sum()))
    print(f"alignment {best * 10} ms")
    return np.roll(y, best * hop)


def lowpass(x, hz):
    """Smooth zero-phase low-pass (24 dB/octave)."""
    f = np.fft.rfftfreq(len(x), 1 / r.SR)
    return np.fft.irfft(np.fft.rfft(x) / (1 + (f / hz)**4), len(x))


def main():
    """Build the layer, mix it and save."""
    x = r.load(r.SRC / "restored.wav")
    t = np.arange(len(x)) / r.SR
    music = t < END_CHORD
    rms = np.sqrt((x[music]**2).mean())
    mix = x.copy()
    for semis, hz, db in ((12, 260, CELLO_DB), (24, 130, BASS_DB)):
        layer = lowpass(align(pitched_down(semis), x), hz)
        layer *= rms * 10**(db / 20) / np.sqrt((layer[music]**2).mean())
        layer *= np.clip((END_CHORD - t) / 1.5, 0 if semis == 24 else 0.35, 1)
        mix += layer
    r.save(r.SRC / "restored-bass.wav", mix * 10**(-3 / 20) / np.abs(mix).max())


if __name__ == "__main__":
    main()
