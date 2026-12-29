# Neural Video Generation — Root-Cause Diagnosis & Official Baseline Proof (2026-12-15)

## Founder-reported failure (all 7 benchmark videos rejected)
Severe grid-like corruption, distorted/morphing faces, characters disappearing,
gray/yellow textures, broken anatomy, ghosting. Automated metrics (face-detect,
motion, identity-drift proxies) failed to detect these. Production/batch rendering
stopped; this document covers the single authorised proof render only.

## Localisation: corruption develops during denoising, frame 0 is clean
Forensics on raw Kaggle clips vs input keyframes (`forensics/forensics2_report.json`):
- Frame 0 ≈ keyframe in every failed clip (MAE 2.5–7.6/255, colour intact) → VAE
  encode/decode of the conditioning frame and MP4 encoding are **not** the origin.
- Failed action clips then diverge monotonically: D-TI2V saturation 144→241 (yellow
  blowout), D-VACE value 127→203 (washout), C value 130→95; FFT axis/checkerboard
  energy grows ~1.7× by frame 40 (cross-energy 0.087→0.145…0.161 vs ~0.085 keyframe).
  Latents leave the model's manifold over time — the generation path feeding the
  denoiser was wrong, so later frames morph/disappear even though frame 0 anchors well.

## Code diff: failed kernels vs official Wan2.2 TI2V-5B diffusers path
Official sources checked: HF model README + `model_index.json` + scheduler/VAE configs,
diffusers 0.42 `pipeline_wan_i2v.py` source (wheel probe), diffusers 0.43 wheel probe.

| Setting | Failed kernels | Official | Verdict |
|---|---|---|---|
| Pipeline class | WanImageToVideoPipeline | WanImageToVideoPipeline for I2V (checkpoint default WanPipeline is T2V; 0.42/0.43 WanPipeline has no image arg) | Correct choice, exonerated |
| Scheduler | UniPC `from_config(flow_shift=5.0)` | Repo-default UniPCMultistepScheduler, flow_shift=5.0, order 2 | Equivalent, exonerated |
| VAE load | fp32, separate (same as official snippet) | fp32 separate | Exonerated; frame0 clean |
| **VAE tiling** | **`vae.enable_tiling()` ON** | Not enabled in official examples | **Prime suspect** — tiled 3D-VAE decode seams/checker growth (FFT signature matches) |
| **Offload** | **Group offload (block_level, non_blocking)** on transformer+VAE | `enable_model_cpu_offload`/`enable_sequential_cpu_offload` | **Prime suspect** — block-streaming interference/ghosting class of faults |
| Transformer dtype | fp16 | bf16 | Baseline also used fp16 with clean trajectories → **fp16 exonerated as primary cause** (bf16 infeasible on T4: see env faults) |
| Prompts | Pre-encoded fp32 embeds, text_encoder=None | String prompts, pipeline encodes | Removed in baseline; individual contribution unisolated |
| Steps | 25 | 50 | Removed in baseline; under-denoising minor contributor at most |
| Encoder | imageio libx264 | `export_to_video` | Frame0 clean in failed clips → encoder exonerated |

## Environment faults found (each reproduced in kernel logs)
1. **Missing `ftfy`** on Kaggle: diffusers Wan `prompt_clean` raises `NameError`
   (baseline v1; also VACE v3). This is why failed kernels pre-encoded prompts.
   Fix: pip install ftfy + patch module global (dependency fix, generation-neutral).
2. **bf16 SDPA OOM on T4/sm75** (baseline v2): no flash/mem-efficient bf16 kernel on
   Turing → math backend materialises seq² attention (~8190 tokens) → 6GB alloc fail.
   Official bf16 path is therefore infeasible on free T4; fp16 (mem-efficient SDPA) is forced.
3. **`enable_model_cpu_offload` co-residency OOM** (v3): UMT5 (~11GB) remains resident
   while transformer blocks stream in → 14.4GB allocated, 108MiB alloc fails.
   `enable_sequential_cpu_offload` fixes residency (peak 11.93GB measured).
4. Callback contract (v4) and np/PIL output (v5): v5 completed identical generation
   (1335.6s) and crashed only saving PNGs; v6 = same config + `output_type='pil'`.

## Official baseline proof (single clip, kernel `nexus-official-baseline-v2` v6, COMPLETE)
Path: `storage/upgrade_evidence/charlib_v2/baseline_raw2/nexus_outputs/baseline_official_A.mp4`
sha256 `a5b99b9ce866f6e0a3e05876eef4b9c02ad78674e5d8334485754990203f337d`, 480×832, 81f @16fps, 5.06s.
Config: WanImageToVideoPipeline (diffusers 0.42.0, torch 2.11+cu130), AutoencoderKLWan fp32 separate load,
transformer fp16 (sole deviation, T4-forced, see fault 2), repo-default UniPC (flow_shift 5.0, order 2),
no tiling, sequential CPU offload, string prompts (pipeline-encoded), official negative prompt,
50 steps, guidance 5.0, seed 8401, export_to_video. Gen 1384.5s (27.7s/step), peak VRAM 11.93GB.
Input: same `sceneA_meera_cu_start.png` keyframe as founder-rejected sample A (direct A/B).

Trajectory comparison (baseline vs failed):
- FFT checker cross-energy: **flat** 0.0882→0.0869→0.0856 (f0/f40/f80; keyframe 0.0845) vs failed
  action clips growing to 0.145–0.161. No grid growth signature.
- Saturation 67.7→76.8, value 129.2→120.8 over 5s — gentle drift, no blowout/washout
  (failed D: sat +97, val +76).
- Flicker (mean abs frame diff) 9.92, max single-frame 21.3 — smooth motion, no pops.
- **Blinks present**: EAR min 0.135 vs median 0.321, two dip runs. Failed A (same keyframe,
  explicit blink prompt): EAR min 0.272, zero dips, mouth aperture std 0.039 vs baseline 0.086.
- Face-detect 41/41 sampled frames. Landmark-geometry drift first→last is higher (0.255 vs
  failed-A 0.029) — expected artifact of real expression/head movement; this proxy punishes
  acting and proves nothing about identity either way.

## Attribution honesty
The baseline changed tiling, offload mode, prompt path, steps, and saver together (minimal-official
mandate), so individual shares cannot be isolated without more renders (not authorised).
By mechanism + FFT signature, VAE tiling and group-offload are the prime suspects; fp16, scheduler,
pipeline class, VAE load, and encoder are exonerated by frame-0/trajectory evidence. The A-shot
(close-up) had stable global colour even when failed, so trajectory metrics alone cannot grade it —
**founder viewing is the acceptance test for this clip.**

## Remaining defects / untested
- D-class full-body action under official path **untested** (single-clip constraint); blowout
  signatures were worst there. Next proof after founder approval of this clip: one D pickup clip.
- Identity consistency across cuts, lip-sync, audio: untouched by this proof (silent generation test).
- 720×1280 official-path cost unmeasured (failed-path cost was 4077s/clip fp16 group-offload);
  sequential offload at 720p token count (~2.25× pixels) needs a memory check before any use.
- bf16 remains infeasible on free T4 (fault 2); production standard on this tier is fp16 + mem-efficient SDPA.

## Recommended production generation standard (only if founder approves this clip)
WanImageToVideoPipeline official path exactly as baseline v6 config above (fp16-T4, sequential offload,
no tiling, pipeline string prompts, repo UniPC, 50 steps, official negative, string prompts, fps16, seed 8401/8402
as recorded per-experiment), `export_to_video`, 50 steps @480×832. Estimated ~23min generation per 5s clip
on free T4 (≈1385s measured) — budget pilots accordingly. No further renders until founder verdict.

---

## Experiment 2 — Full-body action proof (2026-12-15, kernel `nexus-fullbody-proof-v2` v1 COMPLETE)
Single render, authorised as the next controlled step after baseline v6. **Only variable changed vs v6:**
shot type — input keyframe `sceneB_adi_walk_start.png` (charlib v2) + walk→slow→turn-to-camera→greeting-wave
prompt + seed 8402. Every generation setting identical to v6 (fp16 T4-forced, fp32 VAE, repo UniPC
flow_shift 5.0, no tiling, sequential offload, string prompts, official negative, 50 steps, guidance 5.0).

Output: `storage/upgrade_evidence/charlib_v2/proof_fullbody/fullbody_official_walk.mp4`
sha256 `0afd7c5a51406624760489a91e268d607612007d770f2f69bb92a1fc2ab3802f`, 480×832, 81f @16fps, gen 1390.9s, peak VRAM 11.93GB.
Frames f0/f20/f40/f60/f80 + fitted input + manifest in the same folder; contact sheet in `forensics/fullbody_review/`.

Quantitative (this session cannot view frames; founder visual review is the acceptance test):
- Frame0 vs keyframe MAE 6.98 (clean anchor, as v6).
- Colour: saturation 146.7→100.5 (desaturation drift −46 by f80), value 134.0→156.8 (+23).
  No blowout explosion (failed D-TI2V sat +97; failed D-VACE val +76) — residual drift is smaller but present.
- FFT checker cross-energy: 0.0886 (f0) → 0.1336 (f40) → 0.1116 (f80); keyframe 0.0881.
  Partial mid-clip growth that recedes (failed D-TI2V reached 0.1445@f40; baseline A flat 0.086).
  Walking-motion edges also raise this metric — grid recurrence cannot be confirmed/excluded numerically.
- Flicker (every-frame mean abs diff): mean 20.5, max 30.8 (large-area walking motion; baseline CU was 9.9).
- Face detect 0.63 of sampled frames (failed B-walk: 0.10) — consistent with walk-toward-camera + frontal turn.
  Motion peak @2.5s (turn beat, not a boundary artifact). One possible blink dip (EAR min 0.20).
  Sharpness mean 828.9 (ambiguous: detail vs noise — not a quality claim).

Honest reading: catastrophic failure signatures of the old path are absent; moderate temporal drift
remains on the action shot. Whether that residual is inherent TI2V-5B latency drift, prompt complexity
(4 beats in 5s), or the 720p-tuned flow_shift=5.0 at 480p cannot be separated without isolated tests.
Hand/finger anatomy during the wave, gait foot-contact, clothing/identity stability, and environment
consistency are **founder-visual-review items** — frames provided, no metric claim made.

Candidate next single-variable experiments (NOT run; awaiting founder verdict on both proofs):
(a) flow_shift 3.0 @480p (diffusers 480P guidance) vs repo-default 5.0; (b) 2-beat prompt (walk only)
to separate prompt complexity from config; (c) 720p sequential-offload memory/cost probe.
Status: STOPPED for founder visual review. No further rendering.
