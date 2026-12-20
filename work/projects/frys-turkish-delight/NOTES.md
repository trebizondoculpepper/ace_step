# Fry's Turkish Delight (1984 cinema ad): cover

Started 2026-12-20. Brief: an accurate, high-quality rendition of the music, with no voice.

Source: https://www.youtube.com/watch?v=qAY_o36paQ0 ("Fry's Turkish Delight", longer cinema
version, 59 s). Third-party music: keep renders private.

## Preparation

- `source/original.wav`: untouched download. `source/trimmed.wav`: 48 kHz stereo copy.
- Spoken tagline at about 50-54.5 s, removed with demucs (`htdemucs`, two stems).
- `source/instrumental.wav`: the voice-free stem, used as the cover source.
- The source has almost no low end before about 50 s. ACE-Step's analysis called it cinematic
  orchestral (flute, oboe, strings, horns); instruments have not been confirmed by ear.

## Renders

Turbo model, cover task, strength 1.0, thinking off, seed 1984, batch 1. Payloads in `logs/`.
Labels: `orch-s100-n025`, `orch-s100-n036`, `orch-s100-n050` (melody retention 0.25/0.36/0.50).

Melody similarity to `instrumental.wav` (1.0 = identical, 0.701 = unrelated passage):

| take | score | note |
|---|---|---|
| n025 | 0.877 | final chord ends early |
| n036 | 0.903 | |
| n050 | 0.929 | selected; full ending kept |

Selected: `renders/frys-cover-selected.wav` and `.mp3` (n050, lowered 3 dB, no other processing).
A transcription check found no speech. Low-frequency level (80-200 Hz) relative to the whole mix
matches the source, so the cover is still light on bass until the final chord.
Owner's listening verdict: pending.
