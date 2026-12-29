# Audio Score & Environmental Sounds Plan — THE LITTLE HERO, Ep.1

**Format:** original music + ambience + SFX, post-dubbed, mixed in FFmpeg (local CPU, zero GPU). Target master ~57.0 s.

## 1. Original music cue (~57 s)

| Segment | Time | Mood | Tempo / instrumentation |
|---|---|---|---|
| Opening | 0:00–0:07 | warm, gentle | 90 BPM, soft strings + piano, morning light |
| Market walk | 0:07–0:17 | hopeful, walking rhythm | ~100 BPM, light percussion, strings |
| Raja mockery | 0:17–0:27 | tension, small indignity | tempo tightens, minor-shift strings |
| Collecting fruit | 0:27–0:31 | determined | steady pulse, solitary strings |
| Amma collapsed | 0:31–0:38 | grief, soft | 70 BPM, low drone, piano |
| Conversation / promise | 0:38–0:48 | tender, resolve | warm strings, rising slightly |
| Envelope cliffhanger | 0:48–0:57 | suspense, mystery | cool, low drone, suspense sting at end |

Music ducked −12 to −18 dB under all dialogue.

## 2. Ambience (bed, continuous under music)

- Village morning (birds, distant market): S1–S2 (0:00–0:17)
- Market crowd (distant chatter, carts): S3–S4 (0:17–0:31)
- Interior room (quiet, soft): S5–S6 (0:31–0:48)
- Dusk exterior (crickets, distant wind): S7 (0:48–0:57)

## 3. SFX (spot effects)

- Basket cloth rustle, pot carry (S1)
- Fruit impact / rolling on road (S3–S4)
- Footsteps, upright gait (S2)
- Door creak (S5)
- Envelope paper, soft sting (S7)

## 4. Source assets (placeholders, preserved from prior human work — zero cost)

- `storage/upgrade_evidence/nexus_cinema/drama_15s_v1/audio/courtyard_ambience_15s.wav`
- `storage/upgrade_evidence/nexus_cinema/drama_15s_v1/audio/drama_score_15s.wav`
- `storage/upgrade_evidence/nexus_cinema/drama_15s_v1/audio/cliffhanger_sting.wav`

These are short 15s/1s placeholders; they will be looped/extended or replaced with original animal-appropriate audio before final mix.

## 5. Mix & deliverable

- Dialogue-forward; music −12 to −18 dB under speech; no clipping.
- Final mux: `THE_LITTLE_HERO_EP01_FINAL.mp4`, AAC, 48 kHz, `-t 57`, `apad` if needed.
- Optional soft `.srt` (no burned subtitles).

## 6. Gate

Audio mix locked and decoded-clean before video assembly. No burned subtitles.