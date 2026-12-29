# NEXUS Cinema STEP 5 — Wan2.2 A14B Lightning Proof Report — 2026-12-16

## Deliverable (founder visual judgement required; agent cannot inspect video)
- **MP4:** `storage/upgrade_evidence/nexus_cinema/wan22_proof/nexus_outputs/nexus_cinema_wan22_lightning_walk_00001_.mp4`
  - sha256 `a626d3d0e9fa8ec4f1bcdae9b8149eaefd939afecfa1222c230b521fa9ca9e55` (verified vs manifest)
  - h264, 576×832, 16fps, 81 frames, 5.06s, 3,224,504 bytes
- **81 decoded PNG frames** (saved by SaveImage node before MP4 encode, per instruction): `nexus_outputs/nexus_cinema_frame_00001_.png` … `_00081_.png`
- Contact sheet: `storage/upgrade_evidence/nexus_cinema/wan22_proof/wan22_contact_sheet.jpg` (approved start image + frames 1/21/41/61/81)
- Forensics: `wan22_forensics.json`; workflow (actual executed API graph): `wan22_lightning_workflow_api.json`; manifest: `wan22_lightning_manifest.json`; server log tail + nvidia-smi snapshot alongside.

## Configuration actually executed (verified node-for-node vs official workflow)
ComfyUI **v0.49.0** (pinned) + ComfyUI-GGUF + ComfyUI-MultiGPU (installed, unused in graph) on Kaggle **dual T4** (`machine_shape=NvidiaTeslaT4`, both GPUs detected, compute on GPU0).
Graph = lightx2v `Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1-NativeComfy.json` with ONLY these substitutions:
- `UNETLoader` → `UnetLoaderGGUF` with QuantStack Q4_K_M experts (HighNoise + LowNoise, 9.65GB each)
- Image size 1280×720 (workflow default) → **576×832** portrait matched to the approved starting image aspect
- `return_with_leftover_noise="disable"` added (required input in ComfyUI v0.49; schema completion, no sampling effect)
Unchanged from official: **4 steps split 2 high + 2 low, euler/simple, CFG 1.0, ModelSamplingSD3 shift 5.0, LoRA strength 1.0 (high/low Seko-V1), seed 42, 81 frames @16fps, empty negative prompt.** No BF16, no SageAttention. VAE = wan_2.1_vae (FP32 decode in ComfyUI). Text encoder = umt5_xxl_fp16 (type wan). No CLIP-vision (not in official workflow).
Starting image delivered losslessly via `kernel_sources` attachment of the STEP 1 kernel output (Kaggle dataset-create CLI is broken in this environment; base64 embedding exceeds the ~1MB notebook limit — both verified). Runtime SHA-256 assert passed (`a0fcaa64…`).

## Resource consumption (measured)
- Setup (clone ComfyUI + packs, pip, 35GB downloads): ~317s. Generation (prompt submission→complete): **921.9s** (v3 identical-config run: 1663s; variance across sessions). GPU0: 100% util during sampling, ~11.7–12.1GB used; GPU1 idle 107MiB (plain GGUF loaders; DisTorch2 not engaged — preflight fallback path).
- Quota (authoritative `kaggle quota` after all attempts): used 16.85h / **remaining 13.15h** of 30h, refresh 2026-12-19 00:00 UTC. STEP 5 total spend incl. 3 failed-iteration kernels (v1/v2 schema rejects ~6min each, v3 completed generation lost to a post-processing bug): ~1.15h.

## Iteration history (for the independent reviewer)
- v1: setup perfect, prompt 400 — missing `return_with_leftover_noise`.
- v2: validator — value must be enum `disable/enable`, not boolean.
- v3: **generation completed (1663s)**, then my extraction code KeyError (`videos` vs v0.49's `images` history key); outputs stranded in ephemeral `/tmp`. Workflow JSON salvaged.
- v4: identical generation config/seed; frames copied first, tolerant video resolution. COMPLETE in 1238s total.

## Quantitative forensics (proxies only — NOT quality proof)
| Signal | Result | Reading |
|---|---|---|
| Motion (frame-diff MAE) | mean 4.85, median 4.32, min 2.94, max 27.52 | Continuous motion; one spike (possible abrupt change) needs founder eyes |
| Pose (MediaPipe, every 4th frame) | detected 21/21; Haar face 21/21 | Figure + face persist all sampled frames |
| Feet landmarks | Lfoot y 0.91 (f0) → 1.31 (f80), visibility 0.97 → 0.06 | **Feet drift down and exit the bottom of frame by ~f52**; nose y roughly stable (0.16→0.19), wrist x-spread widens (0.65/0.36 → 0.76/0.30). Consistent with subject enlarging/moving toward camera out of frame bottom — framing defect candidate |
| Colour | sat 105.0 → 68.1 (f40) → 65.8; val 160.6 → 133.1 | Noticeable desaturation/darkening after f0 |
| FFT checker cross / sharpness | cross 0.122 → 0.165; lap-var 520 → 137 | Softening + high-frequency pattern growth over time (same yellow-flag family as prior rejected clips, milder than Wan bench corruption) |

## Remaining defects / limits (stated plainly)
1. **Founder must judge realism** — natural walk/foot contact, anatomy/hands, face identity consistency, clothing motion, environmental stability cannot be assessed by this agent (no video input). Metrics above already flag likely issues (feet exiting frame, late softening/desaturation).
2. **4-step Lightning acceleration may itself compromise realism.** Per instruction, that limitation (if the founder sees it) attaches to the accelerated checkpoint/config — it does **not** by itself declare the full Wan2.2 A14B model unsuitable. A non-Lightning high-step A14B comparison was not run (would be a separate, expensive decision).
3. Portrait 576×832 chosen for T4 time/VRAM + aspect match; workflow default is 1280×720 landscape.
4. DisTorch2/dual-GPU compute was **not** exercised (single-GPU GGUF path sufficed at 11.8GB); MultiGPU pack is archived upstream (Sep 2026) — recorded risk stands.
5. GGUF Q4_K_M quantization + LoRA-on-GGUF (upstream: experimental) are part of the executed stack; any realism deficit could come from base model, Lightning distillation, quantization, or LoRA interaction — this single proof does not isolate which.

**Status: STOPPED. One proof delivered. No batch, no episode production, no publishing, no further GPU jobs without founder/Antigravity direction.**
