# NEXUS Cinema — Wan2.2 A14B GGUF + Lightning Preflight (STEP 2–4) — 2026-12-15

Status: **preparation only. No Wan GPU job launched.** STEP 5 (single video proof) remains blocked
until the founder approves the STEP 1 starting image
(`storage/upgrade_evidence/nexus_cinema/start_v1/nexus_outputs/nexus_cinema_actor_start_v1.png`).

## STEP 4 — measured environment (verified today, CLI/runtime/docs)
- **Kaggle GPU quota (`kaggle quota`, authoritative): used 15.70h, remaining 14.30h of 30.00h, refreshes 2026-12-19T00:00:00Z.** (Earlier notes assuming 12h/week were wrong; the local ledger is superseded by this CLI reading.)
- **Accelerator:** Kaggle's GPU option is now **GPU T4 x2 by default** (`machine_shape=NvidiaTeslaT4` in kernel-metadata / `--accelerator` on push; P100 retired 2026-09-15). Two separate 16GB T4s — **VRAM is not pooled for compute**; both GPUs count against the same quota.
- **Host RAM:** T4x2 spec 29GB (measured 32.1GB total / ~30.3GB available in prior single-T4 sessions — re-verify in the STEP 5 kernel preflight print).
- **Storage:** `/kaggle/working` = 20GB nominal (measured 21.0GB total — v1 Kandinsky disk-full); scratch `/tmp` overlay measured 2.7TB free. **All STEP 5 model downloads go under `/tmp`** (ComfyUI clone + models), outputs copied to `/kaggle/working/nexus_outputs` only at the end (MP4 + frames are small).
- **Per-GPU memory:** 15.64GB usable per T4 (measured). Encoder/VAE residency must be planned per-GPU (see allocation below).

## STEP 2 — Wan2.2 I2V A14B preparation (exact artifacts, sizes verified via HF API)
| Artifact | Source | Size | License |
|---|---|---|---|
| Base model | `Wan-AI/Wan2.2-I2V-A14B` | — (GGUF path used, not safetensors) | Apache-2.0 |
| High-noise expert GGUF Q4_K_M | `QuantStack/Wan2.2-I2V-A14B-GGUF` → `HighNoise/Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf` | 9,651,728,896 B | Apache-2.0 |
| Low-noise expert GGUF Q4_K_M | same repo → `LowNoise/Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf` | 9,651,728,896 B | Apache-2.0 |
| VAE | `wan_2.1_vae.safetensors` (Comfy-Org repackaged per official workflow; QuantStack repo also carries `Wan2.1_VAE.safetensors` 253,815,318 B) | ~254MB | Apache-2.0 |
| Text encoder | `umt5_xxl_fp16.safetensors` (Comfy-Org/Wan_2.2_ComfyUI_Repackaged, `text_encoders/`) | verify exact bytes at download (~11GB fp16 class) | Apache-2.0 (T5) |
| Lightning LoRA high | `lightx2v/Wan2.2-Lightning` → `Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1/high_noise_model.safetensors` | 1,226,977,424 B | Apache-2.0 |
| Lightning LoRA low | same folder → `low_noise_model.safetensors` | 1,226,977,424 B | Apache-2.0 |

- **No CLIP-vision dependency:** the official NativeComfy workflow contains no CLIPVisionLoader (image conditioning is via VAE/WanImageToVideo only). Encoder dependencies = umt5_xxl (type `wan`) + wan_2.1 VAE. ✔ verified against downloaded workflow JSON.
- **Framework:** ComfyUI (recent build with custom-ops support, per ComfyUI-GGUF README) cloned to `/tmp`, `pip install --upgrade gguf` (sole inference dependency of ComfyUI-GGUF), nodes: **ComfyUI-GGUF** (`Unet Loader (GGUF)`; LoRA via built-in `LoraLoaderModelOnly` — README: experimental but supported) + **ComfyUI-MultiGPU/DisTorch2** (`UnetLoaderGGUFDisTorch2MultiGPU`).
- ⚠️ **Compatibility risk recorded:** ComfyUI-MultiGPU's upstream repo was **archived 2026-09-30, unmaintained**. STEP 5 build must pin an exact ComfyUI commit contemporaneous with the node pack and smoke-test node import before generation. Fallback if DisTorch2 breaks: single-GPU GGUF load (one Q4_K_M expert ≈9.65GB quantized fits a 16GB T4 with CLIP/VAE offloaded to CPU or GPU1 via plain MultiGPU device selection).
- **DisTorch2 semantics (do not overclaim):** it *distributes weight residency* across devices (cuda:0/cuda:1/cpu) to free compute-GPU VRAM; workflow execution remains sequential on the compute GPU. Activations/latents still live on the compute GPU. Combined VRAM is **not** pooled compute memory.
- **T4 constraints honored:** FP16 compute via ComfyUI's PyTorch SDPA attention (default sdpa path); **no BF16** (sm75 SDPA math-backend OOM precedent), **no SageAttention** (requires sm80+/FA2-class support, absent on T4). VAE decode in FP32 (ComfyUI Wan VAE default), VAE tiling available if decode OOMs (measured need on Kandinsky v2).
- Total `/tmp` footprint: GGUF experts 19.3GB + LoRAs 2.45GB + umt5 ~11GB + VAE 0.25GB + ComfyUI/runtime ~2GB ≈ **35GB** — fits `/tmp` (2.7TB free) with huge margin; does **not** fit `/kaggle/working` (21GB) — hence `/tmp` placement is mandatory.

## STEP 3 — Lightning configuration (verified against the exact downloaded official workflow)
Workflow: `lightx2v/Wan2.2-Lightning/.../Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1-NativeComfy.json` (21,634 B, downloaded and parsed 2026-12-15). Node values confirm the instructed settings **exactly**:
- Note node: *"Set steps to 4, split step to 2. Shift to 5"*
- High-noise branch: `KSamplerAdvanced` steps=4, step range **0→2**, euler / simple, CFG=1, denoise=1 → `LoraLoaderModelOnly(high_noise_model.safetensors, strength 1.0)` → `ModelSamplingSD3(shift=5.0)`
- Low-noise branch: `KSamplerAdvanced` steps=4, step range **2→4**, euler / simple, CFG=1, denoise=1 → `LoraLoaderModelOnly(low_noise_model.safetensors, strength 1.0)` → `ModelSamplingSD3(shift=5.0)`
- `WanImageToVideo` (workflow default 1280×720, 81 frames), `CreateVideo` fps=16 (81f ≈ 5.06s), `SaveVideo` mp4/h264.
- Only substitutions for STEP 5: `UNETLoader` → GGUF loader (+DisTorch2) with the QuantStack Q4_K_M files; image size matched to the approved starting image's aspect (proposed 480×832 portrait @81f for T4 time/VRAM; final size decided at STEP 5 build, recorded in manifest). **Steps/sampler/scheduler/CFG/shift/LoRA strengths will not be altered.** If 4-step acceleration visibly compromises realism, that limitation gets recorded against the LoRA configuration — not extrapolated to the full 14B model.

## STEP 1 outcome feeding STEP 5 (for the record)
FLUX.1-schnell rejected at runtime (gated repo, no safe headless token path; fp16 resident ~33.9GB > RAM avail ~30GB — both printed in the STEP 1 kernel log). SDXL fallback used: `SG161222/RealVisXL_V5.0` (openrail++), fp16 variant, repo-default DDIM scheduler, `enable_model_cpu_offload`, 832×1216, 30 steps, CFG 7.0, seed 8402, peak VRAM 5.48GB, 39.4s. Pose verification (MediaPipe, local): full body nose y=0.16 → foot-index y=0.94, feet 11% above bottom edge, hands/legs/shoes landmarks present, Haar face at expected location. **Agent cannot visually inspect the PNG — founder approval is the gate.**

## STEP 5 readiness checklist (execute only after founder image approval)
1. Fresh kernel, `machine_shape=NvidiaTeslaT4` (dual T4); preflight prints: `nvidia-smi`, GPU count=2, RAM, `/tmp` free, torch/CUDA/ComfyUI versions, node-import smoke test.
2. Download artifacts above to `/tmp`; save decoded PNG frames before MP4 encode (ComfyUI `SaveImage`/frame export + video combine), one 5s proof, simple walk action.
3. Deliver: MP4, contact sheet, workflow JSON + generation config, measured time/VRAM per GPU, remaining defects. Single job, no duplicates, no batch.
