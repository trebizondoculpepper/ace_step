#!/usr/bin/env python3
"""Add one soft undertone beneath the strongest note, instead of a bass chord.

  .venv/bin/python work/projects/frys-turkish-delight/add_undertone.py

Tracks the lead note in the clean XL cover and synthesises a single near-sine tone one or two
octaves below it, following its pitch and loudness. No model pass, so it cannot be roughened.
Silent when no note clearly leads, and from the final chord on (that has its own low notes).
Writes renders/frys-cover-undertone-{soft,full}.wav/.mp3.
"""
import subprocess

import numpy as np

import restore as r

HOP, WIN = 480, 8192
LEVELS = {"soft": -14.0, "full": -8.0}   # undertone level relative to the lead note
END_CHORD = 49.0
MAX_GAP = 70                             # hops (0.7 s): shorter breaks stay inside a phrase
CENTRE = 185.0                           # Hz: each phrase is dropped by octaves to sit near this
RENDERS = r.SRC.parent / "renders"
NAMES = "C C# D D# E F F# G G# A A# B".split()


def smooth(v, n):
    """Moving Hann average."""
    k = np.hanning(n + 2)[1:-1]
    return np.convolve(np.pad(v, n, "edge"), k / k.sum(), "same")[n:-n]


def track(x):
    """Viterbi-track the lead: return (midi pitch, amplitude, prominence dB) per hop."""
    pad = np.pad(x, WIN // 2)
    frames = np.lib.stride_tricks.sliding_window_view(pad, WIN)[::HOP]
    mag = np.abs(np.fft.rfft(frames * np.hanning(WIN), 4 * WIN, axis=1)) * 4 / WIN
    grid = np.arange(61, 87, 0.2)
    bins = 440 * 2**((grid - 69) / 12) * 4 * WIN / r.SR
    level = mag[:, np.round(bins).astype(int)]
    score = 20 * np.log10(level + 0.4 * mag[:, np.round(2 * bins).astype(int)] + 1e-6)
    jump = np.minimum(np.abs(grid[:, None] - grid[None]) * 1.5, 14)
    cost, back = score[0], []
    for row in score[1:]:
        total = cost[:, None] - jump
        back.append(total.argmax(0))
        cost = total.max(0) + row
    path = [int(cost.argmax())]
    for b in reversed(back):
        path.append(int(b[path[-1]]))
    path = np.array(path[::-1])
    amp = level[np.arange(len(path)), path]
    drone = np.where(np.abs(grid[None] - grid[path][:, None]) > 0.8, level, 0).max(1)
    return grid[path], amp, 20 * np.log10(amp / (drone + 1e-6))


def close_gaps(on, hops):
    """Fill short False runs so one musical phrase stays one span."""
    on, idx = on.copy(), np.flatnonzero(on)
    for a, b in zip(idx, idx[1:]):
        if b - a <= hops:
            on[a:b] = True
    return on


def drop_short(on, hops):
    """Remove True runs shorter than hops."""
    on = on.copy()
    edges = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a < hops:
            on[a:b] = False
    return on


def hold_pitch(midi, clear):
    """Keep the last clear pitch through unclear hops, after a median filter removes blips."""
    out = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(midi, 6, "edge"), 13), axis=1)
    for i in range(1, len(out)):
        if not clear[i]:
            out[i] = out[i - 1]
    return out


def low_line(x):
    """Return (pitch in MIDI, amplitude) per hop for the line beneath the lead."""
    midi, amp, prom = track(x)
    t = np.arange(len(midi)) * HOP / r.SR
    live = (t < END_CHORD - 0.6) & (t > 2.5)
    clear = drop_short((smooth(prom, 15) > 3) & live, 12)
    midi = hold_pitch(midi, clear)
    lead = close_gaps(clear, MAX_GAP)
    edges = np.flatnonzero(np.diff(np.r_[0, lead.astype(int), 0]))
    drop, gate = np.zeros(len(midi)), np.zeros(len(midi))
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a < 30:
            continue
        mid = 440 * 2**((np.median(midi[a:b]) - 69) / 12)
        octs = max(1, round(np.log2(mid / CENTRE)))
        drop[a:b], gate[a:b] = 12 * octs, 1
        notes = [NAMES[int(round(m)) % 12] + str(int(round(m)) // 12 - 1) for m in midi[a:b]]
        seq = [n for i, n in enumerate(notes) if i == 0 or n != notes[i - 1]]
        print(f"{t[a]:5.1f}-{t[b - 1]:5.1f}s  -{octs} oct  {' '.join(seq)}")
    last = 12.0
    for i in range(len(drop)):           # hold the octave through gaps so fades do not jump
        last = drop[i] = drop[i] if gate[i] else last
    return midi - drop, smooth(amp * gate * clear, 41)


def undertone(x):
    """Return the synthesised undertone at the lead note's own level."""
    line, env = low_line(x)
    hz = 440 * 2**((smooth(line, 9) - 69) / 12)
    n = np.arange(len(x)) / HOP
    phase = 2 * np.pi * np.cumsum(np.interp(n, np.arange(len(hz)), hz)) / r.SR
    return np.interp(n, np.arange(len(env)), env) * (np.sin(phase) + 0.12 * np.sin(2 * phase))


def main():
    """Mix and export both levels."""
    x = r.load(RENDERS / "xl-clean-s100-n075_1.wav")
    tone = undertone(x)
    for name, db in LEVELS.items():
        mix = x + tone * 10**(db / 20)
        out = RENDERS / f"frys-cover-undertone-{name}.wav"
        r.save(out, mix * 10**(-3 / 20) / np.abs(mix).max())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-b:a", "320k",
                        str(out.with_suffix(".mp3"))], check=True)


if __name__ == "__main__":
    main()
