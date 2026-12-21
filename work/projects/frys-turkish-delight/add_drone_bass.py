#!/usr/bin/env python3
"""Deepen the synth drone with a soft bass on the root of each chord.

  .venv/bin/python work/projects/frys-turkish-delight/add_drone_bass.py

Finds the chord changes in the restored original, then plays only the root (never the full chord,
which turns to mud) two octaves below the drone, with a quieter copy one octave below. Slow fades
join the notes. Stops before the final chord, which has its own low notes.
Writes renders/frys-cover-bass-{light,deep}.wav/.mp3.
"""
import numpy as np

import add_percussion as perc
import restore as r

SR = r.SR
# Drone notes (MIDI) that must all be sounding for each chord, and the bass root for it.
CHORDS = {"Gm": (67, 70, 74), "F": (65, 69, 72), "Eb": (63, 67, 70), "D7": (66, 69, 72)}
ROOT_MIDI = {"Gm": 43, "F": 41, "Eb": 39, "D7": 38}                # G2, F2, Eb2, D2
START, STOP = 1.1, 49.0                                            # s: drone entry, final chord
LEVELS = {"light": -15.0, "deep": -9.0}                            # bass RMS relative to the music
HOP = SR // 10


def chords(x):
    """Return [(start s, end s, chord name)].

    A chord scores by its weakest note: melody notes can add pitches but cannot fake a full chord.
    """
    win = 24576
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, win // 2), win)[::HOP]
    mag = np.abs(np.fft.rfft(frames * np.hanning(win), axis=1)) * 4 / win
    freq = np.fft.rfftfreq(win, 1 / SR)

    def level(midi):
        near = np.abs(freq - 440 * 2**((midi - 69) / 12)) < 4
        return np.clip(20 * np.log10(mag[:, near].max(1) + 1e-6), -65, -30)

    names = list(CHORDS)
    fit = np.stack([np.min([level(m) for m in CHORDS[n]], axis=0) for n in names], 1)
    for mark in (63, 66):                 # E-flat4 and F#4 are never melody: they rule chords out
        heard = np.maximum(level(mark) + 50, 0)
        fit -= heard[:, None] * np.array([mark not in CHORDS[n] for n in names])
    a, z = int(START * 10), int(STOP * 10)
    cost, back = fit[a].copy(), []
    for row in fit[a + 1:z]:
        total = cost[:, None] - 40 * (1 - np.eye(len(names)))      # discourage quick changes
        back.append(total.argmax(0))
        cost = total.max(0) + row
    path = [int(cost.argmax())]
    for b in reversed(back):
        path.append(int(b[path[-1]]))
    path = path[::-1]
    cuts = [0] + [i for i in range(1, len(path)) if path[i] != path[i - 1]] + [len(path)]
    return [(START + i / 10, START + j / 10, names[path[i]]) for i, j in zip(cuts, cuts[1:])]


def voice(midi, t, rng):
    """One warm, slightly detuned synth note at a constant level."""
    out = np.zeros(len(t))
    for cents in (-3.0, 3.0):
        hz = 440 * 2**((midi - 69 + cents / 100) / 12)
        for k, amp in enumerate((1.0, 0.38, 0.14, 0.06)):
            out += amp * np.sin(2 * np.pi * hz * (k + 1) * t + rng.uniform(0, 6.28))
    return out / 2


def bass_part(progression, size, rng):
    """Play the chord roots with overlapping slow fades."""
    t = np.arange(size) / SR
    out = np.zeros(size)
    for a, z, name in progression:
        rise = 1.2 if a == START else 0.35
        fade = 0.30 if z >= STOP - 0.11 else 0.35
        env = np.clip((t - a + rise / 3) / rise, 0, 1) * np.clip((z + fade / 2 - t) / fade, 0, 1)
        env = np.sin(env * np.pi / 2)**2
        root = ROOT_MIDI[name]
        out += env * (voice(root, t, rng) + 0.55 * voice(root + 12, t, rng))
    return out * (1 + 0.10 * np.sin(2 * np.pi * 0.21 * t))          # slow movement, like the drone


def main():
    """Mix and export both levels."""
    x = perc.build()
    progression = chords(r.load(r.SRC / "restored.wav"))
    for a, z, name in progression:
        print(f"{a:5.1f}-{z:5.1f}s {name}")
    bass = bass_part(progression, len(x), np.random.default_rng(1984))
    span = slice(5 * SR, 48 * SR)
    bass *= x[span].std() / bass[span].std()
    for name, db in LEVELS.items():
        perc.export(x + bass * 10**(db / 20), f"frys-cover-bass-{name}")


if __name__ == "__main__":
    main()
