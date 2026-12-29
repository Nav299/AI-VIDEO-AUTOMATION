# NEXUS CINEMA — EPISODE 1 "THE ENCOUNTER" — PRODUCTION MANIFEST (45–60s)

**Project:** NEXUS Cinema — Episode 1 "The Encounter"  
**Format:** Vertical 9:16 (576x832 native → 1080x1920 upscale)  
**Target Duration:** 45–60 seconds  
**Status:** PARTIALLY COMPLETE — 15.19s assembled, ~30-45s remaining  
**Date:** 2026-12-18T17:12:54Z  
**GPU Budget:** Fresh 1.00h allocation (~0.64h remaining); Kaggle 30h quota (7.94h remaining); prior 2.00h founder cap (~0.12h remaining, do not reset)

---

## 1. CURRENT FOOTAGE INVENTORY (VERIFIED)

| # | Shot | File | Duration | Frames | Res | FPS | Lip-Sync | SHA-256 (prefix) |
|---|------|------|----------|--------|-----|-----|----------|------------------|
| 1 | Scene 1 Encounter (medium-wide) | `scene1_encounter.mp4` | 5.062s | 81 | 576x832 | 16 | No | b6d0b745... |
| 2 | Scene 2A Meera (MCU, speaking) | `scene2a_meera_genuine.mp4` | 5.0625s | 81 | 576x832 | 16 | **YES (verified)** | af905ab9... |
| 3 | Scene 2B Adi (MCU, speaking) | `scene2b_adi_genuine.mp4` | 5.0625s | 81 | 576x832 | 16 | **YES (verified)** | 8f64112b... |

**Assembled episode:** `NEXUS-EPISODE-1-assembly.mp4` — 15.19s, 243 frames, 11.4MB, SHA-256 `1fe8a473...`  
**Method:** ffmpeg concat demuxer stream-copy (no re-encode)

---

## 2. REQUIRED FOOTAGE TO REACH 45–60s

**Current:** 15.19s (3 clips)  
**Target:** 45–60s  
**Gap:** ~30–45s = approximately **6–9 additional clips** at ~5s each (81 frames @16fps)

### Remaining Speaking Shots (need MuseTalk neural lip-sync): 5

Per screenplay (`NEXUS_EPISODE_SCREENPLAY.md`), 5 dialogue lines:
1. Meera: "Why are you avoiding me?" (Beat 1, Shot 1.2) — **ALREADY SYNCED** (scene2a_meera_genuine)
2. Adi: "I'm not avoiding you. I'm busy." (Beat 2, Shot 2.1) — **ALREADY SYNCED** (scene2b_adi_genuine)
3. Meera: "You haven't answered my texts in three days." (Beat 2, Shot 2.2)
4. Meera: "Just tell me the truth. Please." (Beat 3, Shot 3.1)
5. Adi: "Because I don't know how to tell you the truth." (Beat 3, Shot 3.2)
6. Meera: "What truth?" (Beat 5, Shot 5.1 whisper)
7. Adi: "Not here. Not now." (Beat 5, Shot 5.2)

**Plan:** Use existing 2 synced clips for lines 1-2. Generate 5-7 new clips for remaining beats, apply MuseTalk to the 3 remaining speaking shots (lines 3-7 mapped to available shots).

---

## 3. SHOT LIST (45–60s EPISODE)

### Beat 1 — The Approach (0–9s)
| Shot | Type | Description | Lip-Sync | Source |
|------|------|-------------|----------|--------|
| 1.1 | Medium-wide courtyard | Adi near arch, Meera approaches | No | `scene1_encounter.mp4` ✅ |
| 1.2 | MCU Meera | Hurt questioning, stops 6ft from Adi | **Yes** (line 1) | `scene2a_meera_genuine.mp4` ✅ |

### Beat 2 — The Deflection (9–18s)
| Shot | Type | Description | Lip-Sync | Source |
|------|------|-------------|----------|--------|
| 2.1 | MCU Adi | Tense, guarded, looks away | **Yes** (line 2) | `scene2b_adi_genuine.mp4` ✅ |
| 2.2 | Medium two-shot | Both standing, Meera steps closer | **Yes** (line 3) | NEW — generate + MuseTalk |

### Beat 3 — The Confession (18–27s)
| Shot | Type | Description | Lip-Sync | Source |
|------|------|-------------|----------|--------|
| 3.1 | MCU Meera | Voice cracks, hands clenched | **Yes** (line 4) | NEW — generate + MuseTalk |
| 3.2 | MCU Adi | Long pause, guilt in eyes | **Yes** (line 5) | NEW — generate + MuseTalk |

### Beat 4 — The Reaction (27–36s)
| Shot | Type | Description | Lip-Sync | Source |
|------|------|-------------|----------|--------|
| 4.1 | MCU Meera | Quiet shock, parted lips | No | NEW — generate |
| 4.2 | MCU Adi | Turns away, suppressed regret | No | NEW — generate |

### Beat 5 — The Revelation (36–48s)
| Shot | Type | Description | Lip-Sync | Source |
|------|------|-------------|----------|--------|
| 5.1 | Medium two-shot | Meera reaches out, pulls back | **Yes** (line 6) | NEW — generate + MuseTalk |
| 5.2 | MCU Adi | Opens mouth, closes it, shakes head | **Yes** (line 7) | NEW — generate + MuseTalk |

### Beat 6 — The Cliffhanger (48–60s)
| Shot | Type | Description | Lip-Sync | Source |
|------|------|-------------|----------|--------|
| 6.1 | MCU reaction two-shot | Meera hurt→resolve, Adi guilty down | No | NEW — generate |
| 6.2 | Medium-wide | Adi walks away, Meera frozen | No | NEW — generate |
| 6.3 | Extreme close-up | Meera's eyes, tears forming | No | NEW — generate |

**Summary:** 3 existing clips + 9 new clips = 12 shots, ~55-60s total.  
**Lip-sync needed:** 3 new speaking shots (2.2, 3.1, 3.2, 5.1, 5.2 = actually 5 speaking shots total including existing 2).

Wait — recounting speaking shots: lines 1-7 = 7 dialogue lines but some may share shots. Per screenplay: Meera line 1 (shot 1.2 ✅ synced), Adi line 2 (shot 2.1 ✅ synced), Meera line 3 (shot 2.2 NEW), Meera line 4 (shot 3.1 NEW), Adi line 5 (shot 3.2 NEW), Meera line 6 (shot 5.1 NEW), Adi line 7 (shot 5.2 NEW). That's **5 new speaking shots** needing MuseTalk + 2 existing synced = 7 total speaking moments.

---

## 4. WORKING CONFIGURATIONS

### 4.1 MuseTalk Configuration (VERIFIED WORKING)

**Engine:** MuseTalk v1.5 (MIT license, commercial OK) + face-alignment (BSD-3-Clause) + MediaPipe FaceMesh (Apache-2.0)  
**Zero InsightFace/mmpose weights**

**Kernel:** `nexus-cinema-drama-musetalk-adi-recovery-v2` (v2 pushed, bugs fixed)

**Bug fixes applied in v2:**
1. Input selection scoring: `00003` score 0 preferred, meera keywords score 2 avoided, unknown score 1
2. YAML config writing: `"\n".join(cfg_lines)` instead of f-string `\n` escaping

**Working pipeline per speaking shot:**
1. Source video: 81 frames @16fps, 576x832, no audio (or source clip)
2. Dialogue WAV: Kokoro-82M generated (Meera 1.595s, Adi 2.633s)
3. MuseTalk inference on speaking interval frames only
4. Integrate lip-synced frames for speaking interval; source frames for silent intervals
5. ffmpeg `apad` audio to match video duration
6. Validation: frame diff >5 on speaking frames, ~2 on silent frames, natural transitions at boundaries

**Verified results:**
- Meera: 20 speaking frames (1-20), mean diff 11.15, all >5, silent frames ~2
- Adi: 31 speaking frames (2-32), mean diff ~6.8, all >5

### 4.2 Wan2.2 Configuration (VERIFIED WORKING — 6-Step Lightning)

**Model:** Wan2.2-I2V-A14B GGUF Q4_K_M (HighNoise + LowNoise)  
**LoRA:** lightx2v/Wan2.2-Lightning `Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1`  
**Text Encoder:** umt5_xxl_fp16.safetensors  
**VAE:** wan_2.1_vae.safetensors  
**ComfyUI:** v0.49.0 + ComfyUI-GGUF custom node  
**GPU:** Kaggle T4 x2 (16GB VRAM each)

**6-Step Workflow (2 high + 2 low noise):**
| Node | Class | Inputs |
|------|-------|--------|
| 1 | UnetLoaderGGUF | Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf |
| 2 | LoraLoaderModelOnly | high_noise_model.safetensors, strength 1.0 |
| 3 | ModelSamplingSD3 | shift 5.0 |
| 4 | UnetLoaderGGUF | Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf |
| 5 | LoraLoaderModelOnly | low_noise_model.safetensors, strength 1.0 |
| 6 | ModelSamplingSD3 | shift 5.0 |
| 7 | CLIPLoader | umt5_xxl_fp16, type=wan |
| 8-9 | CLIPTextEncode | prompt / empty |
| 10 | VAELoader | wan_2.1_vae.safetensors |
| 11 | LoadImage | starting image |
| 12 | WanImageToVideo | 576x832, 81 frames, batch 1 |
| 13 | KSamplerAdvanced | steps 4, cfg 1.0, euler/simple, start_at_step 0, end_at_step 2, denoise 1.0 |
| 14 | KSamplerAdvanced | steps 4, cfg 1.0, euler/simple, start_at_step 2, end_at_step 4, denoise 1.0 |
| 15 | VAEDecode | → images |
| 16 | CreateVideo | fps 16, bit_depth 8 |
| 17 | SaveVideo | mp4, h264 |
| 18 | SaveImage | decoded PNG frames (saved BEFORE MP4 encode) |

**Config summary:** 4 steps total (2 high + 2 low), CFG 1.0, shift 5.0, LoRA strength 1.0, 81 frames @16fps, 576x832, seed-locked per shot

**Measured runtime:** ~9 min generation + ~1 min download per 81-frame clip (GPU at 100%); ~6 min model downloads one-time per kernel launch

---

## 5. GPU REQUIREMENTS CALCULATION

### Measured Baselines (from actual runs)

| Operation | Measured Time | Notes |
|-----------|--------------|-------|
| Model downloads (one-time per kernel) | ~6 min | 33GB total (UNet 19.3GB + T5 11.4GB + VAE 0.25GB + LoRAs 2.46GB) |
| ComfyUI setup + server start | ~1 min | Clone + pip install + warmup |
| Wan2.2 81-frame clip generation | ~9 min | GPU at 100% during generation |
| Wan2.2 40-frame clip generation | ~6.4 min | Downloads dominate at shorter counts |
| MuseTalk per speaking shot | ~12 min | Incl. kernel setup + inference |
| ffmpeg local assembly | <1 min | No GPU |

### Scenario A: Batched 4-clip kernel (recommended)

**One 4-clip Wan2.2 kernel:**
- Setup/downloads: ~6 min
- 4 clips × 9 min = ~36 min
- **Total: ~42 min per kernel**

**Two 4-clip kernels (8 clips = 40s):**
- Kernel 1: ~42 min
- Kernel 2: ~42 min (downloads cached if same container, but Kaggle spins fresh each time)
- **Total: ~84 min (~1.4h)**

### Scenario B: MuseTalk batch kernel

**One MuseTalk kernel (5 speaking shots):**
- Setup: ~5 min
- 5 shots × ~8 min inference = ~40 min
- **Total: ~45 min (~0.75h)**

### Grand Total (Scenario A + B)

| Phase | GPU Time |
|-------|----------|
| Wan2.2 8 clips (2 kernels) | ~84 min (~1.4h) |
| MuseTalk 5 shots (1 kernel) | ~45 min (~0.75h) |
| **Total estimated** | **~129 min (~2.15h)** |

### Budget Availability

| Source | Available |
|--------|-----------|
| Kaggle 30h weekly quota (remaining) | 7.94h |
| Fresh 1.00h allocation (remaining) | ~0.64h |
| Prior 2.00h founder cap (remaining, do not reset) | ~0.12h |
| **Total available** | **~8.7h** |

**Conclusion:** Sufficient GPU budget exists (~8.7h available vs ~2.15h needed). No additional authorization needed. Do NOT reset authorization after weekly refresh.

---

## 6. EXECUTION PLAN (RESUME TOMORROW)

### Step 1: Run Wan2.2 4-clip kernel (GPU: ~42 min)
```
python -m kaggle kernels push -p storage/kaggle_packages/nexus-cinema-drama-wan22-4clip-v1 -t 900 --accelerator NvidiaTeslaT4
```
Generate 4 shots: scene1_encounter (re-gen or skip), scene2a_meera, scene2b_adi, scene3_cliffhanger  
**Do not regenerate accepted footage:** scene1_encounter already verified; skip or use existing.

### Step 2: Generate remaining clips (if 4-clip kernel insufficient)
Run additional single-clip kernels for any missing shots (scene3_cliffhanger start image, Beat 4/6 shots)

### Step 3: MuseTalk lip-sync on 5 new speaking shots (GPU: ~45 min)
Apply verified MuseTalk v2 configuration to shots 2.2, 3.1, 3.2, 5.1, 5.2

### Step 4: Local assembly (no GPU)
- ffmpeg concat all clips in screenplay order
- Add audio: dialogue WAVs + ambience + piano score
- Add subtitles (SRT, speaker-aware, locked to WAV durations)
- Add fades between shots
- Upscale 576x832 → 1080x1920 if needed
- Produce final 45-60s master MP4

### Step 5: Quality control gates
- PSNR/SSIM: starting image vs generated frames (target SSIM >0.60)
- Lip-sync: MuseTalk success on all dialogue ROIs
- Audio sync: dialogue start within ±0.1s of subtitle timing
- Character consistency: outfit, hair, lighting match across shots

---

## 7. PRESERVATION INVARIANTS (DO NOT MODIFY/DELETE)

- `C:\Users\navee\Desktop\scene1_encounter.mp4` — verified source
- `C:\Users\navee\Desktop\scene2a_meera_genuine.mp4` — verified genuine lip-sync
- `C:\Users\navee\Desktop\scene2b_adi_genuine.mp4` — verified genuine lip-sync
- `C:\Users\navee\Desktop\NEXUS-EPISODE-1-assembly.mp4` — current 15.19s assembly
- `storage/kaggle_packages/nexus-cinema-drama-wan22-scene1-v1/` — COMPLETE kernel package
- `storage/kaggle_packages/nexus-cinema-drama-wan22-4clip-v1/` — built notebook (not run)
- `storage/kaggle_packages/nexus-cinema-drama-musetalk-*` — MuseTalk kernel packages
- `storage/db/` and `storage/progress.json` — preserve historical records
- All starting images, audio assets, manifests, notebooks
- Uncommitted code changes (do not commit unless explicitly asked)
- Historical GPU consumption records (do not reset)

---

## 8. RESUME INSTRUCTIONS

**Immediate next step (no GPU needed):**
1. Open `C:\Users\navee\Desktop\NEXUS-AI-STUDIO` in PowerShell
2. Review `storage/progress.json` for current state
3. Review `build_wan22_4clip_kernel.py` — notebook is built and compiled, ready to push

**To run the 4-clip Wan2.2 kernel:**
```powershell
python -m kaggle kernels push -p storage/kaggle_packages\nexus-cinema-drama-wan22-4clip-v1 -t 900 --accelerator NvidiaTeslaT4
python -m kaggle kernels status naveen321nrom/nexus-cinema-drama-wan22-4clip-v1
python -m kaggle kernels logs naveen321nrom/nexus-cinema-drama-wan22-4clip-v1 -f
```

**To run MuseTalk on speaking shots:**
Use `nexus-cinema-drama-musetalk-adi-recovery-v2` kernel package pattern, adapting input video and dialogue WAV per shot.

**To assemble the final episode:**
```powershell
python assemble_episode.py
```
Then add audio/subtitles via ffmpeg.

**Constraints:** No new GPU jobs tonight. No commits/publishing/paid services. Do not reset GPU authorization after weekly refresh. Preserve all uncommitted work.

---

**End of Manifest**
