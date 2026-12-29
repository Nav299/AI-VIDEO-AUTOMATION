# ASTRA v1 Quality Investigation (2026-12-14)

Founder rejected ASTRA Ep1 visual quality vs 5 reference AI short films. This document
records evidence-based root causes from the actual generation artifacts. **No reference
video was visually inspected by the session model** (it cannot view images/video); reference
entries below are programmatic profiles only. Full JSON:
`storage/upgrade_evidence/astra_quality_v2/investigation_report.json`.

## Reference videos (candidate files located in Downloads)

`video.mp4` in Downloads is byte-identical to our ASTRA master (sha256 prefix
`86117e442ef5`), i.e. the founder's copy of our output. The other five files downloaded
2026-12-14 20:49-20:57 IST are presumed to be the references (founder confirmation pending):

| File | Founder mapping | Duration | Size | Motion (1fps mean diff) | Est. cuts | Notes (programmatic only) |
|------|-----------------|----------|------|--------------------------|-----------|---------------------------|
| 4.mp4 | Forest adventure - natural full-body movement, faces, environmental interaction, camera angles. **Primary benchmark: overall cinematic quality + movement** | 114.5s | 480x864@30 | 30.3 | ~72 | long-form film |
| WhatsApp Video .... 8.52.42 PM.mp4 | Photorealistic human face, skin texture, eyes, hair, subtle expressions. **Primary benchmark: facial realism** | 10.0s | 480x864@24 | 27.4 | ~7 | short excerpt |
| 2.mp4 | School romance, emotional storytelling, realistic students, cinematic continuity. **Primary benchmark: emotional storytelling** | 10.0s | 480x864@24 | 60.8 | ~9 | very high motion |
| 3.mp4 | Horror investigation, anatomy, suspense, atmospheric lighting | 10.0s | 480x864@24 | 25.8 | ~6 | dark: mean RGB ~(33,39,35) low-key lighting |
| 5.mp4 | Animal characters, consistent identity, fur, clothing, physical interaction | 85.3s | 480x864@30 | 30.7 | ~49 | long-form film |

Cut estimates from 1fps frame-diff threshold are inflated by fast motion; treat as
relative profile, not exact shot counts. Six evenly-spaced frames per reference were
saved to `storage/upgrade_evidence/astra_quality_v2/reference_frames/` for founder-side
before/after dashboard use.

## ASTRA v1 measurements (existing artifacts)

### Faces frequently undetectable
MediaPipe FaceMesh (refine_landmarks) on the 10 RealVisXL keyframes found a face in
only 4/10 scenes (4: 103x117px, 6: 145x161px, 8: 179x190px, 10: 129x119px at 480x832).
Scenes 2 (walk), 3 (run), 5 (Kaelith entrance), 7 (power), 9 (action) have **no
detectable face** - at 480x832 a full-body face is ~30-60px and often turned/profile.
Scene 5's face was also undetectable in sampled base-clip frames, yet MuseTalk
reported SYNCED for it: sync on an unstable/turning head is a probable mouth-artifact source.

### Identity drift (crude geometric proxy)
Similarity-aligned FaceMesh landmark descriptors (normalized by inter-eye distance):
only one frontal comparable pair per character exists among keyframes (Aarav s4-s8 RMS 0.177,
Kaelith s6-s10 RMS 0.137) because most frames have no detectable frontal face. The metric is
too sparse to be conclusive alone; combined with the settings audit it confirms the structural
problem below.

### Settings audit (from manifests / shot plan)
- Keyframes: independent txt2img per scene, seeds 5001-5010, 480x832. **No shared character
  reference, no IP-Adapter, no img2img chain, no seed lock.** Every scene invents the character anew.
- i2v: Wan2.2-TI2V-5B, 81 frames @16fps, **12 UniPC steps**, first-frame only. No end-frame,
  no pose/depth control - action endpoints, foot contact and limb anatomy are uncontrolled.
- Keyframe sharpness (Laplacian variance) varies 129 (scene 4, the key acting shot - softest)
  to 1088 (scene 5): per-scene generation lottery, no acceptance gate.
- Lighting: keyframe mean luma 81-125 with unrelated setups per prompt; no continuity anchors.
- Editing: uniform 5.0s segments, hard cuts, no prev-end-frame continuity, no J/L bridges.

### Lipsync distortion (measured)
Base-vs-synced landmark identity shift: scene 4 = 0.062, scene 6 = 0.023 (descriptor RMS).
Mouth landmark jitter (35%->65% frames) similar base vs synced on scene 4 (0.010 vs 0.010):
MuseTalk did not add measurable jitter where the face is stable/frontal, but scene 5 sync was
applied where FaceMesh finds no face at sampled timestamps - unmeasurable and suspect.

## Ranked root causes
1. **No identity conditioning (primary).** Independent per-scene txt2img keyframes; nothing
   persistent to condition on. Fix: character reference library + img2img/IP-Adapter conditioning
   for every keyframe, fixed identity tokens, founder-approved anchors.
2. **Faces unresolved in wide/action shots at 480x832.** Fix: shot-scale-aware generation -
   close-ups/reaction shots at higher keyframe resolution (832x1216+), wide shots designed so
   faces are not asked to carry expression; more i2v steps.
3. **12-step first-frame-only i2v.** Fix: 25-30 steps, better scheduler; start+end frame pairs
   for action endpoints; benchmark Wan2.1-FLF2V-14B and LTX against tuned TI2V-5B.
4. **Uniform-duration disconnected editing.** Fix: story-first shot design (2-6s), action-matched
   cuts, end-frame continuity, J/L sound bridges, ambience/footsteps, single consistent grade.
5. **Lipsync gating absent.** Fix: sync only where a stable frontal face track exists
   (>=~150px, >=90% frames); otherwise OTS/reaction + off-screen voice.

## Remediation workflow (benchmark phase, no full episode yet)
1. Character library: 2 original leads for a realistic human-drama benchmark series
   (superhero action deferred per mission). Anchor portraits (832x1216, 30 steps) ->
   all views (front/3-4/profile/full-body/walk/sit/expressions) via img2img chain from
   anchor + IP-Adapter image conditioning. Programmatic drift gate vs anchor + founder pick.
2. Scene keyframe pairs: start frame (reference-conditioned) + end frame (img2img from start,
   denoise ~0.45) per shot, with exact positions/poses/camera/lighting specified per shot.
3. Model benchmark on free Kaggle T4: tuned Wan2.2-TI2V-5B vs Wan2.1-FLF2V-14B-720P
   (Apache-2.0) vs LTX-Video (license to verify). HunyuanVideo only if needed (license conditions).
4. Samples A-E per mission section 10, same 2 identities throughout. Then STOP for founder review.
