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
