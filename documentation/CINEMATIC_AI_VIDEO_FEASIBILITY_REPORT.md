# Cinematic Generative AI Video — Feasibility & Architecture Report

## 1. Strategic Direction
NEXUS AI Studio targets high-quality cinematic generative AI short films (photorealistic humans, photorealistic animals, clothed anthropomorphic animals, and cinematic 3D cartoons) rather than procedural 2D or low-poly geometric 3D animation. Existing 2D layered animation remains strictly labeled as a local fallback.

## 2. Recommended Open-Weight Generative AI Stack
1. **Reference Image (Text-to-Image):** `FLUX.1-schnell` (`black-forest-labs/flux`) — **Apache 2.0** (unrestricted commercial), 12–24 GB VRAM.
2. **Video Generation (I2V / T2V / Extension):** `Wan 2.1 / Wan 2.2` (`Wan-Video/Wan2.2`) — **Apache 2.0** code & weights (unrestricted commercial), 8–12 GB VRAM (`TI2V-5B`) or 16–24 GB FP8 (`14B MoE`).
3. **Character & Clothing Identity Conditioning:** `Wan2.1-VACE` / `Phantom` / standard CLIP `IP-Adapter` (**Apache 2.0**). Avoid `PuLID` / `IP-Adapter-FaceID` (InsightFace non-commercial restrictions) and `FLUX.1-Kontext [dev]` (non-commercial weights) for commercial pipelines.
4. **Alternative Models Evaluated:**
   - `LTX-Video / LTX-2`: Apache 2.0 code, LTX Community License (free commercial <\$10M ARR), 12–16 GB quantized VRAM.
   - `FramePack` (`lllyasviel/FramePack`): Apache 2.0 wrapper running on 6+ GB VRAM, but inherits underlying HunyuanVideo Community License restrictions.
   - `HunyuanVideo` (Tencent Community License) & `CogVideoX-5B` (custom community license): avoided for primary commercial automation.
   - `Kling API` (~\$0.11–\$0.21+/s) & `Google Veo` (Gemini/Vertex billing): high quality managed options requiring paid billing.

## 3. Free GPU Feasibility & Blockers
- **Local Workstation:** Ryzen 5 5500U, 2 GB integrated Radeon UMA, `CUDA=False`, ~21 GB free disk — cannot run modern neural video diffusion.
- **Google Colab Free (T4 15 GB) / Kaggle (30 hrs/wk):** Interactive/batch prototyping only; automated studio servers & unattended keep-alives violate ToS.
- **Hugging Face ZeroGPU / Inference API:** ZeroGPU (~5 GPU-min/day) is limited to public Space demos; legacy free serverless video Inference API is phased out.
- **Result:** Live neural benchmark generation is **BLOCKED** pending authorization for either a remote ComfyUI GPU or low-cost serverless provider (`Modal $30/mo free starter credit`, `RunPod RTX 4090 ~$0.34/hr`, or `fal.ai ~$0.003/image + per-second Wan`).
