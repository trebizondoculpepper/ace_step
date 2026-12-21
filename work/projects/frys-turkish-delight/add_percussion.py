#!/usr/bin/env python3
"""Rebuild the bell rattle (39 s) and reversed cymbal (47 s) that the model blurred into hiss.

  .venv/bin/python work/projects/frys-turkish-delight/add_percussion.py

The rattle's strikes and both loudness curves are measured from the restored original; the sounds
are synthesised (struck-metal modes), so they regain treble the tape lost. The cover's own hiss at
those points is ducked first, keeping its pitched notes. Writes renders/frys-cover-percussion.*
(no second flute), renders/frys-cover-full.* (with it) and logs/percussion-only.wav.
"""
import subprocess

import numpy as np

import add_second_flute as flute
import add_undertone as u
import restore as r

SR = r.SR
RATTLE, CYMBAL = (39.2, 40.95), (45.9, 49.10)   # s
BAND = (2500, 4500)                            # Hz: where levels are matched to the original
BELLS = 26
PERC_DB = -10.0                                # trim below the original's measured level (owner's taste)


def band(x, lo, hi):
    """Zero-phase brick-wall band-pass."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) * ((f >= lo) & (f < hi)), len(x))


def envelope(x, ms):
    """Smoothed amplitude envelope at audio rate."""
    k = np.hanning(int(ms * SR / 1000) | 1)
    size = len(x) + len(k)
    y = np.fft.irfft(np.fft.rfft(x**2, size) * np.fft.rfft(k / k.sum(), size), size)
    return np.sqrt(np.maximum(y[len(k) // 2:len(k) // 2 + len(x)], 0))


def strikes(src):
    """Find individual rattle strikes in the original: list of (time s, strength)."""
    b = band(src, 3500, 8500)
    fine, slow = envelope(b, 5), envelope(b, 90)
    a, z = (int(s * SR) for s in RATTLE)
    out = []
    for i in range(a, z, 48):
        w = fine[i - 480:i + 480]
        if fine[i:i + 48].max() >= w.max() and fine[i] > 1.12 * slow[i]:
            out.append((i / SR, fine[i]))
    return out


def rattle(src, rng):
    """Synthesise a bell rattle: many small bells, struck where the original was struck."""
    out = np.zeros(len(src))
    n = np.arange(int(0.35 * SR)) / SR
    ratios = np.array([1.0, 1.51, 1.98, 2.44, 3.07, 3.89])
    bells = []
    for f0 in rng.uniform(2300, 4300, BELLS):
        tone = np.zeros(len(n))
        for k, q in enumerate(ratios * rng.normal(1, 0.02, len(ratios))):
            if f0 * q < 17000:
                tone += (rng.uniform(0.5, 1) * 0.80**k * np.exp(-n / (0.060 / (1 + 0.45 * k)))
                         * np.sin(2 * np.pi * f0 * q * n + rng.uniform(0, 6.28)))
        click = rng.normal(0, 1, len(n)) * np.exp(-n / 0.0035)          # pellet hitting the shell
        bells.append((tone / np.abs(tone).max() + 0.55 * click) * np.clip(n / 0.0004, 0, 1))
    found = strikes(src)
    print(f"rattle: {len(found)} strikes measured over {found[0][0]:.2f}-{found[-1][0]:.2f} s")
    for time, strength in found:
        for _ in range(rng.integers(3, 6)):                            # several bells per shake
            i = int((time + abs(rng.normal(0, 0.007))) * SR)
            out[i:i + len(n)] += strength * rng.uniform(0.3, 1) * bells[rng.integers(BELLS)]
    return out


def cymbal(length, rng):
    """Synthesise a crash cymbal and return it reversed, ending dead at CYMBAL[1]."""
    dur = CYMBAL[1] - CYMBAL[0] + 0.3
    n = np.arange(int(dur * SR)) / SR
    crash = np.zeros(len(n))
    for f in 330 * (16000 / 330)**rng.uniform(0, 1, 420)**0.8:         # dense inharmonic plate modes
        decay = 1.5 * (1000 / max(f, 1000))**0.55 * rng.uniform(0.7, 1.3)
        beat = 1 + 0.35 * np.sin(2 * np.pi * rng.uniform(0.7, 6) * n + rng.uniform(0, 6.28))
        crash += rng.rayleigh(1) * np.exp(-n / decay) * beat * np.sin(2 * np.pi * f * n + rng.uniform(0, 6.28))
    noise = np.fft.rfft(rng.normal(0, 1, len(n)))
    freq = np.fft.rfftfreq(len(n), 1 / SR)
    hiss = np.fft.irfft(noise * np.clip(freq / 5000, 0, 1) * np.exp(-(freq / 13000)**4), len(n))
    crash = crash / crash.std() + 0.55 * hiss / hiss.std() * np.exp(-n / 0.55)
    crash = band(crash, 700, 17000)
    rev = crash[::-1] * np.clip(np.arange(len(n)) / (0.5 * SR), 0, 1)
    rev[-240:] *= np.linspace(1, 0, 240)                                # 5 ms choke
    out, end = np.zeros(length), int(CYMBAL[1] * SR)
    out[end - len(rev):end] = rev
    return out


def follow(part, src, span, ms, gain, fade):
    """Give part the original's loudness curve within span, measured in BAND."""
    want, have = envelope(band(src, *BAND), ms), envelope(band(part, *BAND), ms)
    t = np.arange(len(src)) / SR
    bg = np.percentile(want[int((span[0] - 0.8) * SR):int((span[0] - 0.1) * SR)], 50)
    want = np.sqrt(np.maximum(want**2 - bg**2, 0))
    g = np.minimum(want / (have + 0.05 * have.max()), 4 * want.max() / have.max())
    g *= np.clip((t - span[0]) / 0.1, 0, 1) * np.clip((span[1] - t) / fade + 1, 0, 1)
    return part * g * gain


def duck_hiss(x):
    """Reduce the cover's blurred percussion above 1.6 kHz but keep its steady pitched partials."""
    spec = r.stft(x)
    mag, freq = np.abs(spec), np.fft.rfftfreq(r.N, 1 / SR)
    when = (np.arange(len(spec)) * r.HOP - r.N / 2) / SR
    gains = np.ones(mag.shape)
    for a, z in (RATTLE, (CYMBAL[0], CYMBAL[1])):
        rows = np.flatnonzero((when > a - 0.1) & (when < z + 0.1))
        for i in rows:
            line = np.median(mag[max(i - 6, 0):i + 7], axis=0)
            around = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(line, 20, "edge"), 41), axis=1)
            tonal = np.convolve((line > 2.8 * around).astype(float), np.ones(5), "same") > 0
            edge = np.clip(min(when[i] - a + 0.1, z + 0.1 - when[i]) / 0.12, 0, 1)
            cut = np.where(tonal, 0.0, 24.0) * np.clip((freq - 1600) / 500, 0, 1) * edge
            gains[i] = 10**(-cut / 20)
    return r.istft(spec * gains, len(x))


def soften(x):
    """Roll the top off gently: real small bells and cymbals sit well below a flat spectrum."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / (1 + (f / 7500)**2)**1.1, len(x))


def export(x, name):
    """Write a -3 dBFS WAV and MP3 to renders/."""
    out = u.RENDERS / f"{name}.wav"
    r.save(out, x * 10**(-3 / 20) / np.abs(x).max())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-b:a", "320k",
                    str(out.with_suffix(".mp3"))], check=True)


def main():
    """Synthesise, match, mix and export."""
    rng = np.random.default_rng(1984)
    src, cover = r.load(r.SRC / "restored.wav"), r.load(u.RENDERS / "xl-clean-s100-n075_1.wav")
    size = min(len(src), len(cover))
    src, cover = src[:size], cover[:size]
    music = slice(36 * SR, 49 * SR)
    gain = band(cover, 300, 1000)[music].std() / band(src, 300, 1000)[music].std()
    perc = follow(rattle(src, rng), src, RATTLE, 60, gain, 0.25) + follow(cymbal(size, rng), src, CYMBAL, 250, gain, 0.005)
    perc = flute.room(perc, rng, wet_db=-15.0, seconds=0.9)
    perc = soften(perc) * np.clip((CYMBAL[1] + 0.03 - np.arange(size) / SR) / 0.03, 0, 1)
    perc *= 10**(PERC_DB / 20)
    base = duck_hiss(cover) + perc
    export(base, "frys-cover-percussion")
    line, env = u.low_line(cover)
    mean, sd = flute.TIMING["tight"]
    frng = np.random.default_rng(1984)
    pitch, level, _ = flute.late_line(line, env, mean, sd, frng)
    second = flute.room(flute.flute(pitch, level, size, frng), frng)
    export(base + second * 10**(flute.LEVEL_DB / 20), "frys-cover-full")
    r.save(r.SRC.parent / "logs/percussion-only.wav", perc * 0.5 / np.abs(perc).max())


if __name__ == "__main__":
    main()
