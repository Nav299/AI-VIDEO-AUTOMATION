# Measured GPU Requirements — THE LITTLE HERO (NEXUS Animal Channel)

**Measured from the proven WildHeart animal pipeline**, not from the rejected human A14B/MuseTalk run.
**Status:** planning figures; no GPU jobs launched. Budget/quota authorization still required.

## 1. Proven Baseline (per 5.06 s clip)

| Item | Value |
|---|---|
| Video model | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` |
| Precision/load | 8-bit bitblas/int8 GPU-resident; fp16 + model CPU offload fallback |
| Resolution | 480x832 (9:16) |
| Frames | 81 @ 16 fps (5.0625 s) |
| Steps | 12 |
| CFG | 5.0 |
| Flow shift | 5.0 |
| Scheduler | UniPC multistep |
| VAE | tiling/slicing enabled |
| Clip time (measured) | **~588 s (9.8 min) per clip** |
| Peak VRAM (measured) | **10.52 GB** |
| Keyframe model | `SG161222/RealVisXL_V4.0`, 480x832, 20 steps, CPU generator seeds (image-only; no video GPU) |
| Identity | IP-Adapter `h94/IP-Adapter` + `ip-adapter-plus_sdxl_vit-h` (Apache-2.0); FaceID blocked |

## 2. Episode 1 Cost Model (11 clips)

- 11 × 588 s ≈ **6,468 s ≈ 1.80 h** GPU for I2V clips (video only).
- Keyframes/anchors: image-gen on CPU/other hardware per WildHeart workflow; if GPU image generation is required, estimate separately (SDXL 20-step images are far cheaper than 5B video, but do not assume zero without measurement).
- Audio/editing: local CPU/ffmpeg (no GPU expected).
- Validation set: 2 test clips (walking with basket; Raja knocks basket) ≈ 1,176 s ≈ 0.33 h, included if not part of the 11.
- Realistic first episode budget: **≈1.8–2.2 h GPU** (video + validation), before batch retries; plan headroom for 10–20% retries.

## 3. Per-Episode / Series Estimates (video only, 11 clips/episode)

- 11 clips × 0.98 min ≈ **10.8 min/episode** video; with validation/retries ≈ **12–13 min/episode**.
- 40–50 episodes ≈ **8–11 h** video-only; with validation, retries, keyframes and image generation, plan a formal budget per block (e.g., 8-episode block ≈ 1.7–2.2 h video + image work) rather than committing the full series at once.
- The proven 5B run is the cost basis; any model change (e.g., larger model or MuseTalk) requires re-measurement.

## 4. Infrastructure Constraints

- Kaggle GPU sessions max 2 concurrent; sessions limited (quota/duration); datasets cannot be downloaded inside Kaggle — mount `/kaggle/input/` datasets instead.
- No local CUDA in this environment (`torch.cuda.is_available() == False`), so all heavy runs are Kaggle jobs.
- Push notebooks via the Python API (`api.kernels_push(dir)`) with `kernel-metadata.json` using `language`/`code_file`; CLI push has JSON-parse failures.
- `datasets download` fails inside Kaggle; pre-create mount dirs (`START_IMG_DIR.mkdir(parents=True, exist_ok=True)`) and use `/kaggle/input/`.
- Per-shot pattern: `inputs/wh_i2v.json` with scene id, start image, prompt, negative, seed, output path; produce 81 PNGs + MP4; package outputs back.

## 5. Budget Gate

- No GPU job has been launched for the animal pivot. ₹0 spent.
- First actionable step requires explicit authorization of production budget/quota. Then: character packs → validation clips → Ep1 clips → audio/edit → QA/hashes → report actual GPU use vs authorized amount.
- Do not launch duplicate jobs or exceed the authorized allocation; stop and report if quota is insufficient.