#!/usr/bin/env python3
"""Mix the full-length layers and export stems: mix_full.py [lead.wav choir.wav music.wav].

All layers follow source/original.wav's timeline. Writes to renders/:
  going-for-gold-full-gospel-bright lead + choir + backing, tone-matched to the original and mastered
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
SPARKLE_DB = 3.5                             # extra lift above ~3 kHz over the original's tone
LOUDNESS = -10.8                             # LUFS target for the finished mix (original is -9.8)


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


def curve(x, on):
    """Average spectrum in dB on a log grid, using only the samples where on is True."""
    y = x.mean(1)[on[:len(x)]]
    win = 8192
    mag = (np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(y, win)[::win // 2]
                              * np.hanning(win), axis=1))**2).mean(0)
    freq = np.fft.rfftfreq(win, 1 / SR)
    grid = np.geomspace(100, 10500, 24)
    return grid, np.array([10 * np.log10(mag[(freq > g / 1.2) & (freq < g * 1.2)].mean() + 1e-12) for g in grid])


def tone_match(x, stem, spans, low_share, high_share, limit=9.0):
    """Move a layer's tone towards the original's: low_share below 1 kHz, high_share above 2 kHz."""
    ref = m.load(m.SRC / stem)
    n = min(len(x), len(ref))
    on = window(np.arange(n) / SR, spans) > 0.5
    grid, want = curve(ref[:n], on)
    have = curve(x[:n], on)[1]
    mid = (grid > 400) & (grid < 1000)
    diff = (want - want[mid].mean()) - (have - have[mid].mean())
    diff = np.convolve(np.pad(diff, 1, "edge"), [0.25, 0.5, 0.25], "valid")
    share = np.interp(np.log(grid), np.log([1000, 2000]), [low_share, high_share])
    sparkle = SPARKLE_DB / (1 + (3000 / grid)**3)
    eq = np.clip(diff * share, -limit, limit) + sparkle
    print(f"{stem} eq dB:", " ".join(f"{int(g)}:{e:+.1f}" for g, e in list(zip(grid, eq))[::3]))
    freq = np.fft.rfftfreq(len(x), 1 / SR)
    gain = 10**(np.interp(np.maximum(freq, 1), grid, eq) / 20)
    return np.fft.irfft(np.fft.rfft(x, axis=0) * gain[:, None], len(x), axis=0)


def de_ess(x, limit_db=7.0):
    """Hold back sudden bursts between 5 and 11 kHz so the added treble does not hiss on S sounds."""
    freq = np.fft.rfftfreq(len(x), 1 / SR)
    high = np.fft.irfft(np.fft.rfft(x, axis=0) * ((freq > 5000) & (freq < 11000))[:, None], len(x), axis=0)
    n = int(0.008 * SR)
    power = np.convolve((high**2).mean(1), np.ones(n) / n, "same")
    level = np.sqrt(power)
    typical = np.sqrt((level[level > level.max() * 0.02]**2).mean())
    cut = np.minimum(1, typical * 10**(limit_db / 20) / np.maximum(level, 1e-9))
    return x - high * (1 - cut)[:, None]


def master(mix, name):
    """Raise the finished mix to LOUDNESS with a true limiter and export it."""
    raw = m.OUT / f"{name}.tmp.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_f32le", str(raw)], input=mix.astype(np.float32).tobytes(), check=True)
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    now = float([ln for ln in log.splitlines() if ln.strip().startswith("I:")][-1].split()[1])
    out = m.OUT / f"{name}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af",
                    f"volume={LOUDNESS - now}dB,alimiter=limit=0.87:attack=4:release=80:level=false",
                    "-ar", str(SR), "-c:a", "pcm_s24le", str(out)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-b:a", "320k", str(out.with_suffix(".mp3"))], check=True)
    raw.unlink()
    print(f"{name}: {now:.1f} -> {LOUDNESS} LUFS")


def export(x, name, scale):
    """Write WAV and MP3 with one shared scale so the stems add up to the unmastered mix."""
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
    lead = de_ess(tone_match(lead, "full-vocals.wav", verses, 0.45, 1.0, 12.0))
    choir = de_ess(tone_match(choir, "full-chorus.wav", CHORUS, 0.6, 1.0))
    music = tone_match(music, "full-music.wav", ((1.0, 140.0),), 0.8, 1.0)
    n = min(map(len, (lead, choir, music)))
    t = np.arange(n) / SR
    chorus, solo = window(t, CHORUS), window(t, (SOLO,))
    level = 10**(VOICE_DB / 20)
    lead = m.echo(lead[:n] * ((1 - solo) * (1 - chorus * (1 - 10**(LEAD_IN_CHORUS_DB / 20))) * level)[:, None])
    choir = m.echo(choir[:n] * (chorus * level * 10**(CHOIR_DB / 20))[:, None])
    music = music[:n]
    mix = lead + choir + music
    scale = 10**(-1.5 / 20) / np.abs(mix).max()
    master(mix, "going-for-gold-full-gospel-bright")
    for x, name in ((music, "instrumental"), (lead, "lead-vocal"), (choir, "choir")):
        export(x, name, scale)
    print(f"{n / SR:.1f} s; mix rms {20 * np.log10((mix * scale).std()):.1f} dB")


if __name__ == "__main__":
    main()
