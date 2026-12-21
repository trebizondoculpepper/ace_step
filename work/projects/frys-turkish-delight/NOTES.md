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

## XL turbo re-render, 2026-12-21

Downloaded `acestep-v15-xl-turbo` (4B DiT, 20 GB) and re-rendered with the identical request
(caption, strength 1.0, melody retention 0.50, seed 1984): `renders/xl-s100-n050_1.wav`,
114 s to render. Melody similarity 0.957 (turbo take 0.929). Low end (80-200 Hz) sits about
16.5 dB below the full mix, against about 28 dB for the turbo take, so it is noticeably fuller.
No speech detected. Exported as `renders/frys-cover-xl.wav` / `.mp3` (lowered 3 dB).
Owner's listening verdict: pending.

## Restoration and bass, 2026-12-21

Goal: recover a clean, accurate version with little reinvention, then degrade it to sound like VHS.
Owner preferred XL to turbo; the turbo renders (`orch-*`, `frys-cover-selected.*`) were deleted at
the owner's request.

- `restore.py`: `original.wav` -> `restored.wav` (copy: `renders/frys-original-cleaned.*`). Removes
  15.625 kHz PAL line whistle (the loudest fault), a 12.4 kHz tone, rumble and hiss; replaces only
  49.7-54.9 s with the demucs voice-free stem; treble lift up to 5 dB. The whistle showed no
  meaningful speed error (sd 0.74 cents). Owner: "sounds good".
- The source has almost nothing below ~290 Hz before 49 s, though the final chord's 185-260 Hz notes
  recorded well, so the high voicing looks intentional.
- `add_bass.py`: `restored.wav` -> `restored-bass.wav`; adds the music's own notes one and two octaves
  down (an arrangement choice, not a recovery).

XL turbo, strength 1.0, seed 1984; melody similarity against `restored.wav` (0.686 = unrelated):

| take | source | score |
|---|---|---|
| xl-clean-s100-n075 | restored | 0.964 |
| xl-clean-s100-n050 | restored | 0.948 |
| xl-bass-s100-n075 | restored-bass | 0.955 |
| xl-bass-s100-n050 | restored-bass | 0.940 |

Retention above ~0.65 all snaps to the last step, so 1.0 equals 0.75. In both bass takes the model
dropped most of the added bass during the high solo (25-38 s); n075 keeps more of it elsewhere.
Owner's verdict on the bass takes: "really nasty". Likely cause: the drone's adjacent notes (F, G, A)
turn to mud when dropped two octaves, and the model pass roughened them.

Second approach (owner's idea): `add_undertone.py` tracks the strongest single note in
`xl-clean-s100-n075_1.wav` and adds one near-sine tone one or two octaves below, mixed directly with
no model pass. Exports `renders/frys-cover-undertone-soft.*` (-14 dB below the lead) and `-full.*`
(-8 dB). Silent between phrases and from the final chord on. Owner: "sounds better".

Third step (owner's idea: make it two flute players): `add_second_flute.py` plays the same low line
as a synthesised low flute with its own vibrato, breath and room sound, each note late by its own
small amount. Exports `renders/frys-cover-two-flutes-tight.*` (mean 29 ms late) and `-loose.*`
(mean 51 ms), 9 dB below the lead. Melody similarity 0.960. Owner's verdict: pending.
Owner hears the instruments as a flute and a synth; the render prompt said cor anglais, flute, oboe.
Next: VHS effects.

## Percussion rebuilt, 2026-12-21

Owner heard a bell rattle at 39 s and a back-masked cymbal at 47 s in the original, but brushed
cymbals in the cover. Spectrograms agree: the original has dozens of fast separate strikes at
39.2-41 s, and a metallic swell from about 46 s that stops dead at 49.1 s; the model blurred both.
`add_percussion.py` ducks the cover's hiss there and adds a synthesised bell rattle (strike times
measured from the original) and a synthesised crash, reversed. Levels are matched at 2.5-4.5 kHz.

- `renders/frys-cover-full.*`: clean XL cover + second flute (tight) + percussion. Similarity 0.959.
- `renders/frys-cover-percussion.*`: the same without the second flute. Similarity 0.963.
- `renders/xl-clean-s100-n075_1.wav`: the clean cover all the scripts build from. Keep it.

Older renders were deleted at the owner's request. The undertone and two-flute mixes can be remade
in seconds with their scripts; the XL takes need re-rendering (requests are in `logs/`).
Owner: percussion "way too loud" at the matched level; now 10 dB lower (`PERC_DB`). Next: VHS effects.

## Second flute dropped, bass under the drone, 2026-12-21

Owner dropped the second flute and asked for the undertone idea on the synth drone.
`add_drone_bass.py` plays only the root of each chord (two octaves below the drone, plus a quieter
copy one octave below), as a soft detuned synth note, with no model pass. Correction to the earlier
note: the drone is not a held F-G-A cluster but a chord progression, read from the restored original:

Gm 1.1 | F 12.1 | Gm 17.7 | F 24.6 | Eb 26.9 | F 32.8 | D7 36.2 | Gm 37.8 | F 41.2 | Eb 41.9 |
F 44.3 | D7 45.0 | Gm 46.7 | final low chord from about 50 s (s = start time)

- `renders/frys-cover-bass-light.*` (bass 15 dB below the music) and `-deep.*` (9 dB below):
  clean cover + percussion + drone bass. Similarity 0.960 / 0.951. Owner's verdict: pending.
- The clean XL cover moved to `source/cover-master.wav`; every script builds from it. Keep it.
- `frys-cover-full.*` and `frys-cover-percussion.*` deleted at the owner's request.
