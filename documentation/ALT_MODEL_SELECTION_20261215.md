# Alternative Video Model Selection — 2026-12-15

## Context
Wan2.2-TI2V-5B (all variants incl. official-configuration baseline v6 and full-body proof) was
**founder-rejected on visual quality**. Do not continue optimizing it. Exactly one new-model
5-second proof may be generated, and only if a free-T4-viable path is credibly justified.
Founder visual inspection is the only acceptance authority.

## Candidates verified 2026-12-15 (HuggingFace API + license texts + diffusers wheel probes)

| Model | Checkpoint / repo | License | Size / hardware fit on Kaggle T4 (16GB VRAM, ~33.7GB RAM) | Verdict |
|---|---|---|---|---|
| **Kandinsky 6.0 Lite (3B)** | `kandinskylab/Kandinsky-6.0-Lite-5s-Diffusers`, pipeline `Kandinsky6TI2VAPipeline` (present in Kaggle preinstalled diffusers 0.42.0 **and** 0.43.0 wheels) | **MIT** (commercial OK) | Transformer bf16 file 7.48GB; VAE 0.99GB; Qwen2.5-VL text encoder ~16.6GB bf16 (sequential offload streams it); complete official Diffusers repo; official example itself uses CPU offload. Selective download (no audio VAE/vocoder) ≈ 25.6GB. Total resident RAM at load ≈ 25.6GB < 33.7GB. | **SELECTED** |
| HunyuanVideo 1.5 (8.3B) | `tencent/HunyuanVideo-1.5`; Diffusers mirror `hunyuanvideo-community/HunyuanVideo-1.5-Diffusers-480p_i2v` | Tencent Hunyuan Community License: royalty-free commercial use **outside EU/UK/South Korea** (India OK), <100M MAU needs no extra licence; outputs may not be used to improve other AI models; public posts must disclose AI-generated content | Mirror is **all-FP32**: transformer 33.3GB file → 16.6GB fp16 > T4 VRAM alone; total download 54.2GB; fp32 shard load RAM spike on 33.7GB RAM; official examples assume ≥24GB-class GPU (`pipe.to("cuda")`, VAE tiling). Viable only via quantization/GGUF+ComfyUI path = new framework risk. | REJECTED for T4 proof (revisit only with bigger/paid GPU) |
| LTX-2.5 (22B) | `Lightricks/LTX-2.5`, gated (auto) | LTX-2.x Community License | 22B bf16 ≈ 44GB + Gemma-12B encoder; even int8 ≈ 22GB > 16GB VRAM. Single-file ComfyUI format. | REJECTED — hardware-infeasible |
| LTX-2 (19B class) | `LTX2Pipeline` exists in diffusers 0.42/0.43 | as above | Same class of problem as LTX-2.5. | REJECTED |
| LongCat-Video (13.6B) | `meituan-longcat/LongCat-Video`, MIT (per prior research) | MIT | 13.6B transformer ≈ 27GB bf16 > VRAM; no verified low-VRAM official Diffusers path. | REJECTED — deprioritized (prior finding stands) |
| Wan2.2-TI2V-5B | — | Apache-2.0 | Fits T4, but **founder-rejected on quality** in official configuration. | EXCLUDED by founder decision |

## Selected proof configuration (single clip, no batch)
- Model: `kandinskylab/Kandinsky-6.0-Lite-5s-Diffusers` (**non-distilled**)
- Pipeline: `Kandinsky6TI2VAPipeline` from preinstalled diffusers 0.42.0 (no pip upgrade)
- Official example settings: 121 frames @ 24fps (5.04s), 50 steps, guidance 5.0, `sample_audio=False`, `expand_prompts=False`, height 864 × width 480 (portrait swap of official 480×864 example to match the portrait full-body input `sceneB_adi_walk_start.png` without cropping head/feet)
- Prompt/shot/seed/input: identical to the rejected Wan full-body proof (sceneB walk keyframe, same walk-stop-turn-wave prompt, seed 8402) — only the model/pipeline changes
- **Two documented T4-forced deviations** (both with measured precedent in prior kernel logs):
  1. `torch_dtype=float16` instead of official bf16 — bf16 SDPA on T4/sm75 falls back to the math backend and materializes seq² attention → CUDA OOM (proven in Wan baseline v2 log); fp16 uses mem-efficient SDPA on sm75.
  2. `enable_sequential_cpu_offload()` instead of the example's `enable_model_cpu_offload()` — model-offload co-residency of the ~16.6GB Qwen2.5-VL text encoder with the transformer OOMs on 16GB (same measured failure mode as Wan v3); sequential offload is the documented low-VRAM API and already proved end-to-end on this exact Kaggle image (Wan v6/full-body, peak 11.93GB).
- Audio components excluded from download (pipeline declares them optional, `sample_audio=False`); loading-only fallback to full hub load if the selective load fails.
- Output: one MP4 + frame PNGs + manifest in `/kaggle/working/nexus_outputs`. **STOP after delivery for founder visual approval. No batch, no pilot production.**

## Known risks (stated before spending GPU time)
- Kaggle remaining GPU quota (12h/week free tier) has **no CLI endpoint** — exact remainder only visible in the Kaggle web UI. Prior benchmark+baseline+full-body generation consumed ≳5.9h plus failed attempts. This proof is estimated at well under 1h generation; if quota is exhausted the kernel will fail fast in the queue.
- Kaggle working-disk capacity: **verified by v1 failure (2026-12-15) — `/kaggle/working` totals only 21.0GB**, so the 25.6GB selective download died with `No space left on device` during the text-encoder download (kernel `nexus-kandinsky-proof-v1` ERROR at ~95s, no generation attempted, negligible quota spent). v2 probes every writable filesystem and either downloads to the largest one with ≥28GB free, or falls back to a sequenced load (text encoder downloaded first, loaded into RAM, shards deleted, remainder downloaded, preloaded components passed to `from_pretrained` — loading orchestration only, generation math unchanged).
- v2 outcome (measured): `/tmp` overlay has 2.7TB free — download+load finished in 222s. All **50 denoising steps completed** (175s/step, peak VRAM 2.51GB under sequential offload), then **VAE decode OOM'd** (`conv3d` failed to allocate 3.36GiB; 11.91GB already allocated) and the output was lost. Two consequences: (1) decode needs the documented `pipe.vae.enable_tiling()` (decode-only API on `AutoencoderKLHunyuanVideo`); (2) at 175s/step the non-distilled checkpoint costs ~2.4h per 5s clip ≈ **29h per 60s pilot — production-infeasible on the free tier**. The production-viable checkpoint is therefore **Lite-distill** (official: 10 steps, guidance 1.0, PiFlow scheduler, ~29min/clip). v3 uses Lite-distill + VAE tiling; all other settings (input, prompt, seed, fp16, sequential offload, 480×864, 121 frames) unchanged from v2. If the founder rejects distilled quality, the non-distilled checkpoint remains available only with larger/paid GPU.
- v3 outcome (measured): generation+decode **succeeded** with tiling (10 steps, pipe wall 1121s, peak VRAM 4.32GB), then `encode_video` failed with `ImportError: No module named 'av'` (PyAV absent on the Kaggle image) before the MP4 was written. Frame PNGs (f0/f30/f60/f90/f120 + fitted input) were saved before the encode step and preserved locally in `storage/upgrade_evidence/charlib_v2/kandinsky_v3_raw/`. v4 is an identical-config re-run (same seed/settings) with only the PyAV dependency fix (`pip install av`, `export_to_video` fallback) to obtain the MP4 — not a new sample.
- Model quality vs the founder's Veo-comparable bar is **unknown** — that is precisely what this single proof tests. Lite (3B) vendor quality claims were largely demonstrated on Pro (29B); do not assume Lite matches them.
- License note for future monetisation: MIT (Kandinsky) imposes no output restrictions; input keyframes (RealVisXL/Juggernaut charlib) still need their own licence re-verification before any commercial release.
