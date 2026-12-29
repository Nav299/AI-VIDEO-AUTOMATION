# Kandinsky 6.0 Lite-Distill Proof — Report 2026-12-15

## Deliverable (founder visual approval required)
- **MP4:** `storage/upgrade_evidence/charlib_v2/proof_kandinsky/nexus_outputs/kandinsky_lite_walk_proof.mp4`
  - sha256 `dc2b58cfe68a3246a18c8ef047f18d2a0140d0e720ea8d440a7c2220128a454f` (verified vs manifest)
  - h264, 480×864, 24fps, 121 frames, 5.04s, 1,387,684 bytes
- Contact sheet: `storage/upgrade_evidence/charlib_v2/proof_kandinsky/kandinsky_contact_sheet.jpg` (input + f0/f30/f60/f90/f120)
- Manifest: `.../proof_kandinsky/nexus_outputs/kandinsky_manifest.json`; forensics: `.../proof_kandinsky/kandinsky_forensics.json`
- Selection rationale: `documentation/ALT_MODEL_SELECTION_20261215.md`

## What was generated
Exactly one 5-second proof. Input/prompt/seed identical to the founder-rejected Wan full-body proof
(sceneB Adi walk keyframe fitted 480×864; same walk-stop-turn-wave prompt; seed 8402) — only the
model changed, so the founder can A/B directly against `fullbody_official_walk.mp4`.
Model: `kandinskylab/Kandinsky-6.0-Lite-distill-5s-Diffusers` (MIT), `Kandinsky6TI2VAPipeline`,
diffusers 0.42.0 (Kaggle preinstalled), 10 steps, guidance 1.0, PiFlow scheduler (official distilled config).

## Path taken (4 kernel versions, all private, same account)
1. **v1 — disk-full:** `/kaggle/working` totals only 21.0GB < 25.6GB selective download. Died ~95s into download. ~2min GPU.
2. **v2 — decode OOM:** downloaded to `/tmp` overlay (2.7TB free; download+load 222s). Non-distilled checkpoint: **all 50 steps completed (175s/step)**, then VAE decode CUDA OOM (conv3d 3.36GiB alloc failed) — output lost after ~2.5h. Measured lesson: non-distilled ≈ 29h per 60s pilot → production-infeasible on free T4.
3. **v3 — missing PyAV:** distilled checkpoint + `vae.enable_tiling()` → generation+decode **succeeded** (pipe wall 1121s, peak VRAM 4.32GB), then `encode_video` failed (`No module named 'av'`). Frame PNGs preserved (`kandinsky_v3_raw/`). ~0.5h.
4. **v4 — success:** identical config/seed + PyAV dependency fix → COMPLETE; pipe wall 1046s, peak VRAM 4.32GB. Frame PNGs byte-size identical to v3 (deterministic reproduction). ~0.5h.

Total GPU spent today ≈ 3.5h. Exact remaining weekly quota is only visible in the Kaggle web UI (no CLI endpoint).

## Documented deviations from official examples (all forced, all with measured failure precedent)
1. fp16 instead of bf16 — bf16 SDPA on T4/sm75 → math backend seq² OOM (Wan v2 log).
2. `enable_sequential_cpu_offload()` instead of `enable_model_cpu_offload()` — 16.6GB Qwen2.5-VL text encoder co-residency OOM (Wan v3/v2 logs). Peak VRAM in v4: 4.32GB.
3. `pipe.vae.enable_tiling()` — decode-only; without it v2 OOM'd at decode after all steps. Denoising untouched.
4. Distilled checkpoint instead of full — production-economics decision (see v2 lesson), disclosed to founder for judgement.
5. Audio components excluded (`sample_audio=False`) — pipeline declares them optional.

## Quantitative forensics (NOT quality proof — founder eyes only)
| Signal | Result | Reading |
|---|---|---|
| Motion (frame-diff MAE) | mean 9.26, median 9.61, min 1.09 | Real motion throughout; no frozen stretch detected |
| Haar face present | 108/121 frames (0.89) | Weak detector; a face-like structure persists in most frames (small face, full-body shot) |
| Saturation / value | f0 135.5/131.4 → f80 130.9/141.5 → f120 91.1/171.5 | **Late brightening + desaturation** in final third — drift or lighting change; needs founder eyes |
| FFT checker cross-energy | f0 0.0884 (input 0.088) → f40 0.1331 → f100 0.1652 | Rises late; official Wan baseline stayed flat (0.088→0.086). Yellow flag, not conclusive |
| Sharpness (Laplacian var) | f0 927 → f40 221 → f100 94 | Softens late; could be motion/distance or degradation |
| f0 vs fitted keyframe MAE | 10.08 | Less first-frame faithful than Wan baseline (4.09) |

## Honest limitations
- **This agent cannot visually inspect the video** (no image/video input support). All quality claims above are proxies; the founder's viewing is the sole acceptance test.
- The proof uses the **distilled** Lite checkpoint (3B distilled), not the full Lite and not Pro (29B, infeasible here). Vendor quality claims were demonstrated largely on Pro.
- Production economics at measured speed: distilled ≈17.5min per 5s clip → ≈3.5h per 60s pilot (12 clips) on free T4 — feasible but quota-heavy (12h/week ⇒ ≲3 pilots/week theoretical, before failures/retakes).

## Status: STOPPED for founder approval. No further generation, no pilot production.
Next step is the founder's visual verdict on `kandinsky_lite_walk_proof.mp4` vs the Wan full-body proof and the reference benchmarks.
