# Going for Gold theme: sung cover

Started 2026-12-21. Brief: an accurate cover with sung lyrics, a prominent 1980s slap bass (the owner's
reference: Level 42), built in separate layers, with a 12 s instrumental reprise at the end.
Third-party music and lyrics: keep renders private; lyric files are git-ignored.

Sources
- `original.wav`: full version, 2:24, https://www.youtube.com/watch?v=8-7rWePM6lM (mono, to ~11 kHz)
- `original2.wav`: TV opening, 39 s, https://www.youtube.com/watch?v=n0pvFulUd98 (brighter, to ~16 kHz;
  announcer from 31.5 s, cut off). Owner prefers its sound. About 2.5-3% slower, same key.
- Lyrics: https://www.ukgameshows.com/ukgs/Going_for_Gold; two bridge lines corrected from a
  transcription of the recording.
- `join_sources.py` -> `tv-full.wav` (58.9 s, ~142 bpm): TV version to 31.15 s, then the full version's
  last chorus and ending, slowed (0.971) and tone-matched.

Layers from `tv-full.wav` by demucs: `tv-bass.wav`, `tv-band.wav` (drums + other), `tv-vocals.wav`. The
bass stem has little above 400 Hz: the slap's snap is lost, so the model must recreate it.
Owner on the first full-length take: the slap bass "seems to be gone".

Reprise: the bed under the announcer (TV 34.2-38.9 s) is the "Go for it" chorus backing, which is
34.2 s onward in `tv-full.wav`. Plan: after the ending, repeat 8 bars of band + bass (no voice) from
there with a 12 s fade-out.

## TV cut, 2026-12-21

- Owner on the full-length takes: 0.36 "terrible", 0.75 "great". Everything now uses 0.75 where possible.
- `original3.wav`: first 90 s of a 1995 episode (https://www.youtube.com/watch?v=8yAocvWtkEc). Same recording
  as the TV opening, starting ~13.6 s in. It shows the true ending: verse, a short instrumental chorus under
  the announcer, then a jump (about 37.7 s, 8 bars) to the last phrase and final hits. This replaces the
  planned 12 s reprise.
- `add_slap.py` -> `tv-bass-slap.wav`: synthesised slap on 249 tracked notes. The render used a version whose
  snap was 14 ms early; `mix_tv_cut.py` corrects that (`SNAP_LATE`). The script is now fixed, so set
  `SNAP_LATE = 0` if the bass is re-rendered.
- Singer: owner hears the original as a deep, husky gospel baritone (not as deep as Barry White) and found the
  first voice wrong. `deepen_voice.py` -> `tv-vocals-deep.wav` lowers the resonances, not the notes.
- `mix_tv_cut.py` -> `renders/going-for-gold-tv-cut-<name>.*` (45.4 s): `husky` (deep source, 0.75),
  `husky-freer` (deep source, 0.50), `husky-natural` (untouched source, 0.50), `tenor` (0.50).
  All share `layer-band-n075` and `layer-bass-n075` (bass +4 dB). `check_words.py`: 100% of words in the
  first three mixed. Owner's verdict: pending.

## Slap bass rejected, 2026-12-21

Owner on the TV cuts: the slap bass was "absurdly exaggerated and out of tune". Cause: synthesised slaps on
estimated pitches with stretched overtones, mixed 4 dB up; the rendered bass scored only 0.62 against the
original line. Check that score before mixing. The slap script, bass renders and all `tv-cut` mixes were
deleted, and a gentler bass render was cancelled when the owner asked to revert.
Current version: `renders/going-for-gold-n075.mp3` (full length, one-pass 0.75 cover, no added bass).
Kept for possible reuse: the band layer, the singer layers and `mix_tv_cut.py`.

Gospel singer without slap bass: `renders/going-for-gold-tv-cut-gospel.*` (deep source, 0.75) and
`-gospel-lighter.*` (untouched source, 0.50). The bass in both is the original recording's own separated
bass (`tv-bass.wav`), not a render. Owner's verdict: pending.

## Full-length gospel version with stems, 2026-12-21

Owner liked `tv-cut-gospel` ("much better" singer) and asked for the full length, plus a choir layer and a
pure instrumental. Rendered at 0.75 from `original.wav`'s layers: lead (`deepen_voice.py` source, husky
gospel prompt), "Go for it" choruses (gospel choir prompt), and the whole backing in one take, bass
included. The renders are in `source/full-*-n075_1.wav`; `mix_full.py` balances them and writes
`renders/going-for-gold-full-{gospel,instrumental,lead-vocal,choir}.*`, which add up to the mix.

Checks: lead 100% of 228 words, mix 97% (only extra "oh"s heard); no words heard in the instrumental; no
timing drift; bass (isolated by demucs) on the right note 81% of steady frames, 2% a semitone out, weakest
at 60-80 s (65%). Older renders deleted at the owner's request. Owner's verdict: pending.

Brightness pass: owner liked the structure and choir but found the mix less bright than the original.
Measured cause: the darkened lead (2-3 dB down at 2-8 kHz, 14 dB down at 8-11 kHz, +4 dB at 150-400 Hz)
and a mix 6 LU quieter than the original (-15.7 against -9.8 LUFS). `mix_full.py` now tone-matches each layer
to its source stem, adds `SPARKLE_DB`, de-esses and masters: `renders/going-for-gold-full-gospel-bright.*`.
The stems are re-exported with the same tone but without mastering. The earlier `-full-gospel.*` is kept
for comparison. Owner's verdict: pending.
