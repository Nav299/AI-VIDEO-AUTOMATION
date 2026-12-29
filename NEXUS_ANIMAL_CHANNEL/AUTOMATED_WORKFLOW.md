# Automated Animal Production Workflow — THE LITTLE HERO

**Pipeline:** RealVisXL_V4.0 keyframes → Wan2.2-TI2V-5B I2V → FFmpeg edit/mix (local CPU, zero GPU for audio/editing). Kaggle GPU only for image + video generation.

## 1. Per-episode order (gated)

1. Authorize budget/quota; verify Kaggle GPU quota remaining.
2. Generate/verify 4 character packs (4 views + turnaround) via IP-Adapter-plus-SDXL anchors.
3. Generate 11 keyframes (one per shot), validate continuity (tear persistence, costume, gait).
4. Generate 11 I2V clips (Wan2.2-TI2V-5B, 480x832, 81f @16, 12 steps, CFG 5, flow_shift 5, UniPC, 8-bit).
5. Extract first/middle/last frames; programmatic QA (sharpness, luma, hash).
6. Audio build: dialogue/narration + original music + ambience + SFX (local CPU).
7. Edit/grade/assemble (FFmpeg) to 45–60 s; no burned subtitles.
8. Thumbnail from character refs.
9. QA report + GPU usage report + production manifest (hashes, seeds, prompts, time).

## 2. Kaggle job pattern (per shot)

- Notebook package with `kernel-metadata.json` (`language: python`, `code_file`, `enable_gpu: true`, `machine_shape: NvidiaTeslaT4`, `SAVE_AND_RUN_ALL`).
- `inputs/wh_i2v.json` per shot: scene_index, start_image (charref or keyframe), prompt, negative, seed, output path.
- Outputs: 81 PNGs + MP4 + mid/first/last frames + manifest JSON.
- Download via `api.kernels_output(slug, path)`; no `datasets download` inside Kaggle.

## 3. Dependency rule (current blocker)

- First I2V clip MUST use the approved permanent Chintu character reference as its start image/anchor, not a fresh text-to-image keyframe.
- The queued `nexus-little-hero-ep01-test-v1` clip currently generates its own keyframe from scratch — if it runs before charrefs complete, its output is NOT compliant and must not be used for founder review.

## 4. Concurrency / quota

- Kaggle max 2 concurrent GPU sessions.
- Weekly GPU quota: 21,600s; ~2,225s remaining (~37 min) → enough for ~1–3 clips only this week.
- Founder internal authorization: 3.00h (not binding vs Kaggle account cap).
- Do not launch duplicate jobs; do not exceed quota; stop and report if insufficient.

## 5. No-human rule

- No human MuseTalk lip-sync on animal faces without compatibility evidence.
- I2V expressive animation + post-dubbed dialogue/narration.

## 6. Deliverables per episode

- Character reference packs (permanent)
- THE_LITTLE_HERO_EP01_FINAL.mp4
- THE_LITTLE_HERO_EP01_THUMBNAIL.jpg (+ 1280x720 variant)
- Production manifest (shots, seeds, prompts, audio, GPU time, hashes)
- Quality report
- GPU usage report