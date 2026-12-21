#!/usr/bin/env python3
"""Mix the full-length layers and export stems: mix_full.py [lead.wav choir.wav music.wav].

All layers follow source/original.wav's timeline. Writes to renders/:
  going-for-gold-full-gospel        lead + choir + backing
  going-for-gold-full-instrumental  backing only
  going-for-gold-full-lead-vocal, going-for-gold-full-choir   vocal layers alone, same timing
"""
import subprocess
import sys

import numpy as np

import mix_tv_cut as m

SR = m.SR
CHORUS = ((24.5, 42.5), (119.6, 142.0))      # s: "Go for it" sections
SOLO = (75.0, 97.6)                          # s: no singing
LEAD_IN_CHORUS_DB, CHOIR_DB, VOICE_DB = -3.0, 0.0, 0.5


def window(t, spans, fade=0.15):
    """1 inside the spans, 0 outside, with short linear fades."""
    return np.max([np.clip((t - a) / fade + 1, 0, 1) * np.clip((b - t) / fade + 1, 0, 1) for a, b in spans], axis=0)


def matched(path, stem, spans):
    """Load a render, remove any constant delay, and match its level to the source stem."""
    ref, x = m.load(m.SRC / stem), m.load(path)
    off = m.lag_to(x, ref)
    x = np.roll(x, -off, axis=0)
    t = np.arange(min(len(x), len(ref))) / SR
    on = window(t, spans) > 0.5
    gain = ref[:len(t)][on].std() / x[:len(t)][on].std()
    print(f"{stem}: offset {off / 48:.0f} ms, gain {20 * np.log10(gain):+.1f} dB")
    return x[:len(t)] * gain


def export(x, name, scale):
    """Write WAV and MP3 with one shared scale so the stems add back up to the mix."""
    out = m.OUT / f"going-for-gold-full-{name}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", str(out)], input=(x * scale).astype(np.float32).tobytes(), check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-b:a", "320k", str(out.with_suffix(".mp3"))], check=True)


def main():
    """Balance, gate, mix and export."""
    names = ("full-gospel-n075_1.wav", "full-choir-n075_1.wav", "full-music-n075_1.wav")
    lead_p, choir_p, music_p = sys.argv[1:4] if len(sys.argv) > 3 else [m.SRC / n for n in names]
    verses = ((0.3, 24.0), (43.0, 74.5), (98.0, 119.0))
    lead = matched(lead_p, "full-vocals.wav", verses)
    choir = matched(choir_p, "full-chorus.wav", CHORUS)
    music = matched(music_p, "full-music.wav", ((1.0, 140.0),))
    n = min(map(len, (lead, choir, music)))
    t = np.arange(n) / SR
    chorus, solo = window(t, CHORUS), window(t, (SOLO,))
    level = 10**(VOICE_DB / 20)
    lead = m.echo(lead[:n] * ((1 - solo) * (1 - chorus * (1 - 10**(LEAD_IN_CHORUS_DB / 20))) * level)[:, None])
    choir = m.echo(choir[:n] * (chorus * level * 10**(CHOIR_DB / 20))[:, None])
    music = music[:n]
    mix = lead + choir + music
    scale = 10**(-1.5 / 20) / np.abs(mix).max()
    for x, name in ((mix, "gospel"), (music, "instrumental"), (lead, "lead-vocal"), (choir, "choir")):
        export(x, name, scale)
    print(f"{n / SR:.1f} s; mix rms {20 * np.log10((mix * scale).std()):.1f} dB")


if __name__ == "__main__":
    main()
