# Workflow Audit — Human Rejection vs Proven Animal Pipeline

**Date:** 2026-12-20
**Purpose:** Reuse the best proven animal generation configuration; do not assume the failed human Wan2.2 A14B setup transfers to animals.

## 1. Rejected Human Pipeline (do not reuse)

- Wan2.2-I2V-A14B GGUF Q4_K_M, Lightning 4-step, CFG 1.0, 576x832, 81f @16 fps, single-shot kernels, human MuseTalk v1.5 lip-sync.
- Observed outcome: severe visual blurring, inconsistent faces, unnatural animation. Founder rejected.
- Human-specific MuseTalk is not appropriate for animal faces without compatibility validation.

## 2. Proven Animal Pipeline (WildHeart Tales) — reuse

Source: `nexus-wildheart-wan22-v3`, `nexus-wildheart-ep01-v3`, `identity_consistent_v1`, `character_packs/wildheart_stories/*`.

### 2.1 Keyframe stills
- Model: `SG161222/RealVisXL_V4.0` (SDXL-based, ungated, CreativeML Open RAIL++-M).
- 480x832 (9:16 vertical), 20 steps, CPU generator with locked per-shot seeds.
- Output: `ref_scene_XX.png` per shot; used as the I2V start frame.
- Prompts include species/fur/clothing/camera/lighting; WildHeart negatives included `cartoon, anthropomorphic human clothing, blurry, oversaturated, text` (to be inverted for NEXUS).

### 2.2 Video I2V
- Model: `Wan-AI/Wan2.2-TI2V-5B-Diffusers`.
- Load: 8-bit bitblas/int8 GPU-resident (`BitsAndBytesConfig load_in_8bit`), fallback fp16 + `enable_model_cpu_offload`.
- 480x832, 81 frames, 16 fps, 12 steps, CFG 5.0, flow_shift 5.0, UniPC multistep, VAE tiling/slicing.
- Prompt: cached UMT5 embeddings per scene; negative: `blurry, deformed hands, extra limbs, distorted face, flicker, watermark, text`.
- Motion prompt pattern: "Natural continuous motion: <action>, expressive facial reaction (<emotion>), front/side, stable clothing and proportions, <light>".
- Measured: **~588 s (9.8 min) per 5.06 s clip**, peak VRAM **10.52 GB** (manifest `wildheart_wan22_manifest.json`).

### 2.3 Identity / consistency
- `identity_consistent_v1`: IP-Adapter (`h94/IP-Adapter`, `ip-adapter-plus_sdxl_vit-h`, Apache-2.0) conditioned on character anchors/ turnarounds (`anchor_kabir.png`, multi-angle views).
- `character_packs/wildheart_stories/tiki|leo`: appearance/costume invariants, voice id, recommended commercial conditioning, 4 views + turnaround sheet, pack sha256.
- Blocked: `IP-Adapter-FaceID` (InsightFace dependency, noncommercial/blocked in their conditioning note).

### 2.4 Audio / editing
- Separate audio (narration/dialogue/SFX/music), not baked into I2V; FFmpeg concat/mix/grade; MuseTalk only where human-face compatibility was validated (not for animals in this pivot).

## 3. Adaptations for NEXUS "The Little Hero"

1. **Prompts:** add anthropomorphic animal + human clothing + bipedal locomotion + fur detail; keep species realism.
   - Positive additions: `anthropomorphic young monkey, realistic brown fur, detailed fur strands, human-like body proportions, upright two-leg walk, faded blue shirt, brown trousers, expressive animal face, cinematic`.
   - Negative additions: `cartoon, humanoid human face, animal-human hybrid, distorted anatomy, extra limbs, furless, malformed paws, clothing drift, blurry, flicker, text, watermark`.
2. **Keyframes:** 480x832, 20 steps, RealVisXL; generate 4-view anchors + turnaround per character; use IP-Adapter-plus-SDXL for identity.
3. **I2V:** unchanged 5B/8-bit/480x832/81f/12/CFG5/flow_shift5; per-shot motion prompts with clear actions (carry basket, walk upright, fall, bend, collect, collapse, envelope).
4. **No MuseTalk by default.** Validate a short animal face test separately; if lip-sync is required, use a compatible animal-aware pipeline or accept I2V expressive animation + post-dubbed dialogue.
5. **Continuity:** lock seeds per character/scene, reuse the same anchors, and keep a scene manifest (seed, start image, prompt, negative, output).

## 4. Validation Plan (before full production)

- **Test A (keyframes):** 4 characters × 4 views + turnaround; inspect anatomy, fur, clothing, proportions.
- **Test B (I2V stability):** 2 short clips (Chintu walking with basket; Raja knocking basket) at 480x832/81f; check fur stability, no limb duplication, no face drift, basket interaction.
- **Test C (audio-visual):** dialogue timing vs clip; no MuseTalk unless animal compatibility is proven.
- **Pass criteria:** no frozen frames, consistent identity across shots, natural upright gait, readable fur, intact clothing, believable object physics, 45–60 s assembled.

## 5. Conclusion

Reuse the WildHeart 5B + RealVisXL + IP-Adapter + character-pack stack. Replace the human A14B/MuseTalk path with anthropomorphic prompts, anchor-based identity, and separate audio. Validate with Tests A–C before spending episode-level GPU budget.