# NEXUS AI Studio — Zero-Cost Neural Video Execution Guide (₹0 Budget)

## 1. Strict Zero-Cost & Compliance Policy
- **Monetary budget:** ₹0 ($0). No paid APIs, no credit cards, no subscriptions, and no auto-converting trials.
- **Compliance & ToS rules:**
  - Never bypass quotas, CAPTCHAs, or authentication.
  - Never deploy persistent background tunnel servers (`ngrok`, `pinggy`, `cloudflared`) inside free notebook runtimes where prohibited by platform Terms of Service.
  - Public ZeroGPU Spaces enforce daily fair-use limits; NEXUS automatically transitions to `PAUSED_QUOTA_OR_UNAVAILABLE` whenever a limit or HTTP 429 occurs.

## 2. Repository Audit Summary (Reused vs. Rejected Patterns)
| Repository | License | Hardware Target | Security & Audit Outcome |
|---|---|---|---|
| `Square-Zero-Labs/Wan2GP-on-Colab` | Apache-2.0 | Colab Free T4 (15 GB) | Safe interactive pattern; explicitly warns 720p OOMs on T4 and recommends Wan 2.2 TI2V 5B at 480p. Reused 480p guard. |
| `indiser/comfyui-kaggle-setup` | None specified | Kaggle Free T4/P100 | Reused `/tmp` model symlink trick and `Wan22` 480p parameter schema; **rejected & removed** `pyngrok`/`pinggy` tunnel cells and `uncensored_workflow.json`. |
| `IgorCSIS/nifty-vid` | MIT | HF Public ZeroGPU Space | Clean 2-step `/gradio_api/upload` + `/gradio_api/call/generate_video` SSE integration targeting Apache-2.0 Wan 2.2 Preview. |
| `mrnhilk/free-ai-video-gen` | None specified | Colab Free T4 | Reused clean `diffusers` `enable_model_cpu_offload()` + VAE slicing/tiling recipe for `CogVideoX-2b` / `Wan2.2-TI2V-5B`. |
| `Wan-Video/Wan2.2` | Apache-2.0 | Official Upstream | Apache-2.0 weights and TI2V-5B 480p model architecture suitable for commercial storytelling. |

## 3. Verified Live ₹0 Benchmark Clip
- **Reference Image (`FLUX.1-schnell`, `black-forest-labs/FLUX.1-schnell` ZeroGPU):** Generated 480×832 vertical image in **3.75s** -> `storage/neural_benchmarks/baby_monkey_lion_cub_ref.png`
- **Image-to-Video (`Wan 2.2`, `cbensimon/wan2-2-fp8da-aoti-preview2` ZeroGPU):** Generated 480×832, 16 fps, 81 frames (**5.06s**) H.264 MP4 in **36.20s** -> `storage/neural_benchmarks/baby_monkey_lion_cub_raw.mp4`
- **Final NEXUS Composition (Piper Public-Domain English TTS + Forest Underscore + SFX + Burned ASS Captions):** `storage/neural_benchmarks/baby_monkey_lion_cub_composed.mp4` (720×1280 H.264/AAC, 9.60s)

## 4. Free Account Setup (Optional Upgrades Inside ₹0 Tier)
1. **Kaggle Free GPU (30 hrs/week):**
   - Sign in at `https://www.kaggle.com/settings` -> **API** -> **Create New Token** -> save `kaggle.json` to `C:\Users\<USER>\.kaggle\kaggle.json`.
   - Install official CLI if desired: `.\.venv\Scripts\pip install kaggle`.
   - Push any exported NEXUS package: `kaggle kernels push -p storage\free_workflow\runs\<RUN_ID>\package` and retrieve via `kaggle kernels output <username>/<slug> -p ./outputs`.
   - Or run directly in browser: upload `nexus_kaggle_t4_480p_story.ipynb` + `prompts.json`, set Accelerator = GPU T4/P100, Internet = On.
2. **Google Colab Free Tier:**
   - Open `https://colab.research.google.com/` -> upload `nexus_colab_t4_480p_story.ipynb` -> `Runtime -> Change runtime type -> T4 GPU` -> **Run all**.
3. **Hugging Face Free Account:**
   - Create a read token at `https://huggingface.co/settings/tokens` and set `HF_TOKEN=...` in `.env` (or `huggingface-cli login`) to associate ZeroGPU fair-use quota with your personal free HF account.
