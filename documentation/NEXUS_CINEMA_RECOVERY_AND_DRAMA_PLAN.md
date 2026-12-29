# NEXUS Cinema — Recovery Audit & 15s Emotional College Drama Plan (2026-12-17)

## 1. Recovery Summary (No Data Discarded, No Duplicate GPU Jobs)

### Git & Working Tree State
- Branch: `master` at commit `c161879`.
- Preserved uncommitted changes from prior sessions (Benchmark v2 dashboard + ASTRA review wall + `adi`/`meera` Kokoro blends + `UPGRADE_PROGRESS.md`):
  - Modified: `backend/main.py`, `backend/multi_channel_router.py`, `documentation/UPGRADE_PROGRESS.md`, `engines/human_voice_engine.py`, `frontend/src/app/page.tsx`.
  - Untracked: `backend/benchmark_samples_router.py`, `frontend/src/components/BenchmarkSamplesV2.tsx`, `storage/db/`, and 10 investigation/report docs in `documentation/`.
- Legacy Kilo worktree `.kilo/worktrees/sweltering-bug` left intact.

### Kaggle Kernels & Live Quota Verification
Verified via `.venv\Scripts\kaggle.exe quota` and `kernels status`:
- **Live Quota:** `18.91h used / 11.09h remaining` of `30.00h` GPU (`refreshAt: 2026-12-19T00:00:00+00:00`). TPU `0.00h / 20.00h`.
- **Recent NEXUS Cinema Kernels (all `KernelWorkerStatus.COMPLETE`, none running/queued):**
  - `naveen321nrom/nexus-cinema-charrefs-v1` (2026-12-16 07:17 UTC) — 12 RealVisXL character refs (`charrefs_v1/`).
  - `naveen321nrom/nexus-cinema-seqstarts-v1` (2026-12-16 07:30 UTC) — 3 walking start PNGs (`seqstarts_v1/`).
  - `naveen321nrom/nexus-cinema-seq15-v1` (2026-12-16 08:36 UTC) — 3 walking clips (`seq15_v1/`, 4550.4s / 1.26h).
- **Zero corrupted/partial files:** All 3 MP4s in `seq15_v1` pass SHA-256 verification against `seq15_manifest.json`, with 81 decoded PNGs per shot (243 frames total) and `seq15_forensics.json` complete.

### Visual Inspection Findings (Direct Image Inspection)
- `charrefs_v1` (`charrefs_combined_sheet.jpg`): Male (seed 8402: cream shirt, dark trousers, sneakers) and Female (seed 8403: rust-orange kurta, cream dupatta, dark leggings, sandals) are well-rendered; minor trouser color variation in male side view (beige vs black) noted.
- `seqstarts_v1` & `seq15_v1`:
  1. **Task mismatch:** `seq15_v1` rendered 3 walking demonstrations, NOT the connected 15s emotional college drama (Encounter / Conversation / Cliffhanger).
  2. **Shot 3 outfit swap & wrong pose:** In `shot3_both_walk.png`, SDXL swapped outfits (male wears rust-orange kurta/shirt, female wears cream kurta with dark vest) and posed them arm-in-arm facing camera.
  3. **Feet cutoff & late-frame grid/haze:** By frame 81 in `shot1`, `shot2`, and `shot3`, feet exit the frame (`foot_y` up to `1.153`) and a pronounced diagonal/crosshatch canvas texture + desaturation/haze appears across all 3 shots.

## 2. GPU Budget Blocker (Must Be Acknowledged Honestly)
- At baseline preservation (`NEXUS_CINEMA_BASELINE.md`), Kaggle quota was **`16.85h used` (`13.15h remaining`)**.
- Current live Kaggle quota is **`18.91h used` (`11.09h remaining`)** — a consumption of **`2.06h` GPU** since baseline preservation (`charrefs_v1` + `seqstarts_v1` + `seq15_v1` wall times = ~1.44h + session/queue overhead = 2.06h total).
- Under the strict **maximum 2.00-hour GPU budget for the emotional drama experiment (including consumption from the interrupted session)**, that 2.00h allocation has **already been reached/exceeded (`2.06h`)**.
- Generating the 3 new drama starting images (`~0.06h`), 3 Wan2.2 A14B clips (`~1.26h`), and MuseTalk v1.5 lip-sync (`~0.12h`) requires **`~1.44h` additional GPU** (from the `11.09h` remaining weekly quota).
- **Action taken:** Zero new Kaggle GPU jobs launched. All zero-GPU local prep completed below and gated on explicit founder authorization.

## 3. Completed Zero-GPU Prep for the 15s Emotional College Drama

1. **Storyboard & Prompt Spec (`storage/upgrade_evidence/nexus_cinema/drama_15s_v1/drama_storyboard.json`):**
   - **Scene 1 — The Encounter (0.00–5.06s, 81f @16fps):** Medium-wide courtyard shot; male (`Adi`, cream shirt + dark trousers) turns slightly as he notices female (`Meera`, rust-orange kurta + cream dupatta) approaching along the courtyard path.
   - **Scene 2 — The Conversation (5.06–10.12s, 81f @16fps):** Medium 3/4 two-shot facing each other (both faces clear for MuseTalk ROI lip-sync, spatially separated prompts + anti-swap negative terms to prevent outfit swap). Female: *"Why are you avoiding me?"* Male: *"Because I don't know how to tell you the truth."*
   - **Scene 3 — The Cliffhanger (10.12–15.19s, 81f @16fps):** Medium close-up reaction two-shot; female reacts with shock/uncertainty, male looks away with guilt; suspenseful cut to black.
2. **Local Dialogue & Audio Beds Synthesized (`storage/upgrade_evidence/nexus_cinema/drama_15s_v1/audio/`):**
   - Female (`meera`, `vulnerable_tense`, Kokoro-82M Apache-2.0): `scene2_female_line.wav` — **1.595s**, `-17.03 dBFS`, `clear_human_grade`.
   - Male (`adi`, `reflective_regret`, Kokoro-82M Apache-2.0): `scene2_male_line.wav` — **2.633s**, `-18.27 dBFS`, `clear_human_grade`.
   - Multi-turn spread: **1.24 dB** (consistent); combined speech **4.228s** fits cleanly inside Scene 2 (`5.0625s`) with natural `0.35s` reaction gap.
   - Courtyard ambience (`15.2s`), melancholic emotional music (`15.2s`), and cliffhanger tension sting (`1.2s`) synthesized and verified.
3. **Staged Starting-Image Kernel Package (UNPUSHED):**
   - `storage/kaggle_packages/nexus-cinema-drama-starts-v1/` (`nexus-cinema-drama-starts-v1.ipynb` + `kernel-metadata.json`), using STEP 1 approved `RealVisXL_V5.0` fp16 (`832×1216`, 30 steps, CFG 7.0).

## 4. Next Execution Step (Gated on Founder)
1. **Founder Budget Decision:** Authorize spending `~0.06h` (~4 min) out of `11.09h` remaining Kaggle quota to push `nexus-cinema-drama-starts-v1` (and subsequently `~1.38h` for 3 Wan2.2 A14B clips + MuseTalk v1.5 lip-sync), acknowledging the prior `2.06h` interrupted-session consumption.
2. **After starting images render:** Inspect and deliver the 3 starting images + contact sheet for founder approval **before** any video generation.
3. **After image approval:** Run the 3-shot Wan2.2 A14B Lightning render (preserving decoded PNGs before MP4), run MuseTalk v1.5 on Scene 2 speaker ROIs (or label honestly if any ROI fails), and assemble one edited, playable `1080×1920` 15s master with subtitles, ambience, ducked score, and cliffhanger cut.
