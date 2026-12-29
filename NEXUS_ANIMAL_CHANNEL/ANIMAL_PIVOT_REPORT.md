# NEXUS Cinema — Anthropomorphic Animal Pivot: Preparation Report

**Date:** 2026-12-20
**Status:** PREPARED — no GPU jobs launched; awaiting production budget authorization
**Channel:** NEXUS Cinema (general-audience cinematic) — distinct from WildHeart Tales (children's animal stories)

## 1. Pivot Acknowledged

- The realistic human Episode 1 is rejected (visual blurring, inconsistent faces, unnatural animation).
- **All realistic human video generation is stopped.** No new human clips, no human lip-sync, no human Wan2.2 A14B runs.
- All existing human episodes, source code, assets, evidence, datasets, kernels and YouTube connections are **preserved unchanged**. Nothing was deleted or overwritten.

## 2. New Direction (as specified)

Anthropomorphic animals that behave like humans: upright walking/running, consistent human clothing, baskets/bags/objects, work/travel/sit/eat/interact, full emotional range, genre-spanning stories. Realistic animal faces and detailed fur with believable human-like body proportions; no distorted hybrids.

**First series: THE LITTLE HERO (40–50 connected episodes).**
- Chintu — young monkey, realistic brown fur, faded blue shirt, brown trousers.
- Amma — mother monkey, green sari, gentle expression.
- Raja — wealthy monkey, expensive clothing.
- Sheru — loyal anthropomorphic dog.

**Episode 1 — "A Son's Promise"** (45–60 s, village, 7 scenes, strong cliffhanger): Chintu helps Amma → walks to market with fruit basket → Raja mocks torn clothes and knocks over the basket → Chintu collects fallen fruit → returns home to find Amma collapsed → emotional conversation → Chintu finds a mysterious envelope outside. Cliffhanger ending.

## 3. Audit of Proven Animal Workflow (WildHeart Tales)

The proven animal pipeline is `nexus-wildheart-wan22-v3` (and the WildHeart Ep01 v3 keyframe pass):

| Stage | Proven configuration | Notes |
|---|---|---|
| Keyframe image | `SG161222/RealVisXL_V4.0` (SDXL-based, ungated), 480x832, 20 steps, CPU seed | Realistic fur/people-scale renders; used for every `ref_scene_XX.png` |
| Identity | IP-Adapter (`h94/IP-Adapter`, `ip-adapter-plus_sdxl_vit-h`, Apache-2.0) + locked character anchors/turnaround | `identity_consistent_v1` and `character_packs` prove this pattern |
| Video | `Wan-AI/Wan2.2-TI2V-5B-Diffusers`, 8-bit int8 GPU-resident (fp16 offload fallback), 480x832, 81 frames @16 fps, 12 steps, CFG 5.0, flow_shift 5.0, UniPC | Measured **~588 s (9.8 min) per clip**, peak VRAM **10.52 GB** |
| Motion prompt | Per-scene "natural continuous motion: ... expressive facial reaction (...), front/side, stable clothing and proportions" | Keeps anatomy/clothing stable |
| Negative | `blurry, deformed hands, extra limbs, distorted face, flicker, watermark, text` (WildHeart) | Must be extended for anthropomorphic clothing/anatomy |

**Why this beats the rejected human pipeline:** the 5B TI2V I2V with explicit SDXL keyframes + IP-Adapter identity anchors + short 12-step motion is tuned for stable, fur-textured character motion. The human A14B 4-clip run produced blurring/face drift; it is not reused.

**What must change for NEXUS (anthropomorphic, not naturalistic wildlife):**
- Add anthropomorphic costume/anatomy to keyframes and motion prompts (upright biped, human clothing, expressive face).
- Negative: add `cartoon, humanoid human face, animal-human hybrid, distorted anatomy, extra limbs, furless, torn clothing consistency drift` (keep WildHeart's clutter negatives).
- **Do not apply human MuseTalk** to animal faces. Validate compatibility first; otherwise use expressive I2V animation + separately synthesized dialogue/narration/SFX.
- Reuse the 5B/RealVisXL/IP-Adapter stack, character-pack format, and per-shot JSON (`wh_i2v.json`) pattern.

## 4. Local Preparation Completed (no GPU)

- Proven workflow audit (this package).
- Character designs + pack manifests for Chintu, Amma, Raja, Sheru (views/turnaround/IP-Adapter plan; image generation pending budget).
- Episode 1 screenplay with 7 scenes, 9–11 shots, timecodes, prompts, dialogue, audio, editing, thumbnail plan.
- 40–50 episode series plan and template.
- Measured GPU requirements from the proven 5B run (588 s/clip, 10.52 GB) and per-episode/series estimates.
- Gated builder script (`build_animal_ep01.py`) that refuses to run without an explicit authorization flag.

## 5. Quality Gates (Episode 1)

- 45–60 s, no frozen-frame padding, no repeated footage.
- ≥2 speaking characters (Chintu, Amma, Raja planned).
- Clear visuals throughout motion; consistent animal anatomy; natural upright walking; stable fur; consistent clothing; believable object interaction (basket).
- Original music, ambience, SFX, natural dialogue/narration.
- Attractive sharp thumbnail; **no burned dialogue subtitles** (clean master + optional soft `.srt`; title-only thumbnail art).
- Professional editing, cinematic grade, 1080x1920.

## 6. Budget Gate — NO GPU LAUNCHED

- ₹0 expenditure. No paid services, no publishing, no commits, no duplicate jobs.
- **No Kaggle/GPU job has been started for the animal pivot.** Reference images, turnaround sheets, keyframes and clips will only be generated after the founder authorizes the new production budget and quota.
- Measured cost basis: ~9.8 min GPU per 5 s clip (588 s), 10.52 GB peak; 9–11 clips per episode ≈ 1.5–1.8 h GPU/episode before keyframes/anchors. 40–50 episodes therefore require a formal budget/quota plan before execution.

## 7. Next Step (requires authorization)

1. Founder authorizes animal production budget/quota.
2. Generate 4 character packs (4 views + turnaround) with RealVisXL + IP-Adapter; validate anatomy/fur/clothing.
3. Generate Episode 1 keyframes (9–11) and I2V clips with the proven 5B workflow; no MuseTalk unless a compatibility test passes.
4. Audio (dialogue/narration/SFX/original music), edit, grade, clean master + optional soft subs, thumbnail.
5. Deliver 45–60 s Episode 1 and report actual GPU consumption against the authorized budget.