# NEXUS Cinema — Preserved Baseline (founder-approved 2026-12-16)

Founder verdict: Wan2.2 A14B Lightning walking proof is **significantly better than previous outputs**
and is preserved as the current baseline. Do not restart model research or replace this engine.

## Baseline artifacts (verified hashes 2026-12-16)
- Proof video: `storage/upgrade_evidence/nexus_cinema/wan22_proof/nexus_outputs/nexus_cinema_wan22_lightning_walk_00001_.mp4`
  sha256 `a626d3d0e9fa8ec4f1bcdae9b8149eaefd939afecfa1222c230b521fa9ca9e55` (576×832, 16fps, 81f, 5.06s)
- Decoded frames: `nexus_cinema_frame_00001_.png` … `_00081_.png` (same folder)
- Approved starting image: `storage/upgrade_evidence/nexus_cinema/start_v1/nexus_outputs/nexus_cinema_actor_start_v1.png`
  sha256 `a0fcaa64df269c4ca98a788c7d81d973b830f0c47e05cfb8267a3d2f1e9321d8` (RealVisXL SDXL txt2img, seed 8402)
- Executed workflow (API graph): `wan22_proof/nexus_outputs/wan22_lightning_workflow_api.json`
- Manifest: `wan22_proof/nexus_outputs/wan22_lightning_manifest.json`
- Kernel packages: `storage/kaggle_packages/nexus-cinema-wan22-proof-v4/` (video), `storage/kaggle_packages/nexus-cinema-start-v1/` (image)
- Reports: `documentation/ALT_MODEL_SELECTION_20261215.md`, `documentation/NEXUS_CINEMA_WAN22_A14B_PREFLIGHT.md`,
  `documentation/NEXUS_CINEMA_STEP5_PROOF_REPORT_20261216.md`

## Exact baseline configuration (do not drift)
- Engine: Wan2.2-I2V-A14B via ComfyUI **v0.49.0** (pinned, commit 81ede54) + ComfyUI-GGUF (city96) + ComfyUI-MultiGPU (installed, unused in graph)
- Experts: QuantStack GGUF **Q4_K_M** HighNoise + LowNoise (9,651,728,896 B each), plain `UnetLoaderGGUF` on GPU0 (DisTorch2 fallback untested)
- Lightning: lightx2v Seko-V1 rank64 LoRAs (high/low 1,226,977,424 B each), strength 1.0, **4 steps split 2+2, euler/simple, CFG 1.0, ModelSamplingSD3 shift 5.0, seed 42**
- Encoders: umt5_xxl_fp16 (`wan` type), wan_2.1_vae FP32 decode; no CLIP-vision; no BF16; no SageAttention
- Output: 576×832, 81 frames @16fps (5.06s), SaveImage decoded frames before SaveVideo MP4
- Measured cost: setup+downloads ~5min (fresh session), generation 922s (v3 run 1663s), GPU0 ~11.8GB @100%, GPU1 idle
- Quota at preservation: 13.15h remaining of 30h (refresh 2026-12-19)

## Known baseline defects (founder-visible, from forensics — see STEP5 report)
Feet drift out of bottom of frame by ~f52; progressive softening (lap-var 520→137); desaturation
(105→66); FFT cross-energy rise (0.122→0.165). Improvement plan (one variable at a time) is in
`documentation/NEXUS_CINEMA_QUALITY_INVESTIGATION_20261216.md`. The 4-step workflow remains the
fallback for all future shots unless a single-variable A/B proves a documented alternative better
within budget.
