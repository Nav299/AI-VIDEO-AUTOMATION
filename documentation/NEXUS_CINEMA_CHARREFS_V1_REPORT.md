# NEXUS Cinema — Character References v1 (founder approval gate)

Kernel `naveen321nrom/nexus-cinema-charrefs-v1` COMPLETE. Package: `storage/kaggle_packages/nexus-cinema-charrefs-v1/`.
Outputs: `storage/upgrade_evidence/nexus_cinema/charrefs_v1/nexus_outputs/` (12 PNGs + `charrefs_manifest.json`);
verification `charrefs_v1/charrefs_verify.json`; sheets `charrefs_male_sheet.jpg`, `charrefs_female_sheet.jpg`, `charrefs_combined_sheet.jpg`.

## Method (exactly as instructed)
- Fresh txt2img per view (RealVisXL SDXL fp16, approved STEP1 config: 832×1216, 30 steps, CFG 7.0, cpu_offload). No img2img anywhere; full-body/side/walking views are direct txt2img, not derived from close-ups.
- Male: identical description block ("23-year-old Indian male actor … cream shirt, dark trousers and sneakers" — same block as approved STEP1 image) + constant seed **8402** in all 6 views.
- Female: identical description block ("24-year-old Indian female actress … rust-orange kurta top, cream dupatta, dark leggings and sandals") + constant seed **8403** in all 6 views.
- Views per character: closeup, medium, fullbody_front, side, walking, emotion.

## Programmatic verification (all 12 pass)
SHA-256 matches manifest for every file; finite pixels; MediaPipe pose detected in all 12;
Haar face present in all 12 (multi-counts 2–5 on some frames are Haar false positives on background/texture — founder visual check decides).
Generation 32–39s/image, peak VRAM 5.48GB.

## Framing note (honest limitation)
Despite "clear headroom/footroom" prompt wording, generated full-body views still fill the frame:
male walking feet y≈0.90/0.94, head y≈0.16; female walking feet y≈0.92/0.96. This is better than the
STEP1 baseline start (feet y≈0.94) but does not fully meet the ≤0.85 feet target in
`NEXUS_CINEMA_QUALITY_INVESTIGATION_20261216.md`. For sequence shots the mitigation will be:
locked-off camera prompts ("full body remains fully in frame, walks within the frame") and, if the
founder prefers, a dedicated small-subject start-image generation before video. Flagged here rather than silently accepted.

## Next step (blocked on founder)
Founder reviews both contact sheets. Only after explicit approval of male + female references:
generate the single 15s three-shot sequence (3×5s, approved Lightning baseline, decoded PNGs before MP4).
No video has been generated under this objective yet.
