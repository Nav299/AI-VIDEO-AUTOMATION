# ASTRA v2 Benchmark — Founder Visual Review Package (2026-12-15)

**Gate: FOUNDER VISUAL APPROVAL REQUIRED.** Everything below is a generation-quality
candidate set. Programmatic metrics do NOT prove visual acceptance. No pilot
production, scheduler integration, or publishing is authorised until the founder
visually approves these samples. Expenditure: ₹0 (free Kaggle T4 only).

## Playable samples (dashboard + direct files)

Dashboard: `http://127.0.0.1:3000` → section **“ASTRA v2 Benchmark Samples A–E —
Founder Visual Review”** (renders under MultiChannel Master Hub).
API: `GET http://127.0.0.1:8000/api/benchmark/samples` ·
video: `/api/benchmark/samples/{id}/video` (HTTP range/streaming verified live).

| Sample | File (storage/upgrade_evidence/charlib_v2/samples_v2/) | Source clip (Kaggle) | Audio |
|---|---|---|---|
| A — Meera CU acting | `sample_A_face.mp4` (720×1280) | `clip_A_face.mp4` sha `cc1b059c…` | silent (test) |
| B — Adi walk | `sample_B_walk.mp4` (480×832) | `clip_B_walk.mp4` sha `1aa49a4b…` | silent (test) |
| C — Two-shot dialogue | `sample_C_interact.mp4` (480×832) | `clip_C_interact.mp4` sha `315e87b8…` | Kokoro Meera @0.15s + Adi @3.35s, loudnorm −16 LUFS (mean −16.6 dB, max −1.4 dB). No lip-sync by design (two-shot) |
| D (TI2V) — bend/reach pickup | `sample_D_reach_ti2v.mp4` (480×832) | `clip_D_reach.mp4` sha `7327c9e2…` | silent (test) |
| D (VACE) — pickup→sit | `sample_D_reach_vace.mp4` (480×832) | `clip_D_pickup_sit_vace13b.mp4` sha `dad5626e…` | silent (test) |
| E1 — Wide establishing | `sample_E1_wide.mp4` (480×832) | `clip_E1_wide.mp4` sha `4b4eb004…` | silent (test) |
| E4 — Meera reaction | `sample_E4_react.mp4` (480×832) | `clip_E4_react.mp4` sha `5b40035b…` | Kokoro Meera @1.2s, loudnorm (mean −19.4 dB, max −1.5 dB). No lip-sync |

Sample-level sha256 + probes: `samples_v2/samples_manifest_v2.json`.
Contact sheets: `bench_ti2v_review/` (A/B/D-TI2V), `bench_wave2_review/` (C/E1/E4/D-VACE);
VACE control strip: `bench_vace_raw/nexus_outputs/vace_control_strip.png`.

## Programmatic metrics (81 frames @16 fps each; FaceMesh, every-2nd-frame unless noted)

| Clip | Face detect | Sharpness | Motion (mean) | Drift 1st→last | Blink dips | Cost (gen) | VRAM |
|---|---|---|---|---|---|---|---|
| A_face @720p | 1.00 (81/81 dense) | 710 | 13.1 | **0.029** | none* | 4077s | 9.3 GB |
| B_walk | 0.10 (full-body, expected) | 153 | 14.2 | n/a | none | 1900s | 9.3 GB |
| D_reach TI2V | 0.52 | 612 | **30.3** | 0.138† | none | 1886s | 9.3 GB |
| C_interact | 0.29 | 282 | 10.5 (peak @1.0s) | 0.462‡ | none | 1935s | 9.3 GB |
| E1_wide | 0.22 (wide, expected) | 67 | 5.8 (subtle by prompt) | 0.071 | none | 1915s | 9.3 GB |
| E4_react | 1.00 | 336 | 9.6 | 0.063 | none* | 1893s | 9.3 GB |
| D VACE pose | 0.22 (full-body) | 561 | 18.6 | 0.162† | none | **4647s** | 4.2 GB |

\* A and E4 prompts explicitly requested slow blinks; EAR proxy shows **no blink in any clip**
(A: min 0.272 vs median 0.336 over all 81 frames). TI2V-5B at 25 steps does not produce a
measurable blink here — prompting does not fix it. A mouth aperture varies (mean 0.140, std 0.039);
E4 mouth is near-static (std 0.011) — E4 reads as eyes/brows reaction, dialogue lands as reaction-before-speech.
† Few detections + large pose change; drift proxy not comparable across actions.
‡ C drift compares largest detected face first-vs-last; in a turning two-shot the detector can
switch person, inflating the number. **Inconclusive — judge C visually.**

## VACE vs TI2V on sample D (head-to-head)

- **Task shape:** TI2V D only *reaches/grasps* (endpoint uncontrolled). VACE D was given an authored
  skeleton arc stand→bend→grasp→rise holding book→turn→seated reading (`reference_images` identity anchor).
  Founder check: hands/book contact at grasp (~1.5–2s), seated end pose vs control strip, and the first
  0.5s (motion peak measured at 0.12s — possible frame-0→generated boundary pop).
- **Speed anomaly:** VACE took 4647s vs TI2V 1886s at identical 480×832/25 steps despite 1.3B vs 5B
  parameters (VRAM 4.2 GB vs 9.3 GB). Cause not proven (control/mask/reference latent overhead suspected;
  both kernels ran concurrently). **Do not adopt VACE for production until this is retested.**
- **Excluded:** Wan2.1-FLF2V/I2V-14B and LTX-13B — all OOM-killed on free T4 (16 GB VRAM); no further attempts.

## Recommended workflow (pending founder verdict)

1. **Primary: Wan2.2-TI2V-5B tuned** (25 steps, guidance 5.0, UniPC flow_shift 5.0, pre-encoded prompts)
   at **480×832** for action/wide/two-shot (~32 min per 5s clip). Identity from charlib v2 keyframes
   (ASTRA v1 drift 0.137–0.177 → v2 CU drift 0.029–0.063).
2. **720×1280 close-ups only if founder prefers A over E4-style 480p reactions** — 2.1× GPU cost (68 min/clip).
3. **VACE-1.3B:** specialist for endpoint-critical actions only, and only if D-VACE visually beats D-TI2V
   *and* wall-time retest is sane. Not primary (1.3B quality ceiling + 4647s anomaly).
4. Frontal dialogue → MuseTalk pass at pilot stage; two-shot/OTS dialogue stays voice-over (as in C/E4 samples).
5. Pilot edit (post-approval only) adds trims, J/L cuts, room tone/footsteps — silent samples carry none yet.

GPU use this benchmark ≈ 5.1 h generation time (wave1 2.18 h + wave2 1.60 h + VACE 1.29 h; failures extra),
of 12 h/week free quota. Exact remaining quota: Kaggle web UI (no CLI quota endpoint).

## Decisions requested from founder

- [ ] A: approve 720p CU standard, or 480p CU (E4-style) to halve GPU cost?
- [ ] D: TI2V reach or VACE pickup-sit? (check grasp contact + first 0.5s pop)
- [ ] C: two-shot with voice-over dialogue acceptable, or redesign to frontal singles + lip-sync?
- [ ] E1: wide-shot life/motion sufficient?
- [ ] No-blink limitation accepted for pilot v2 (mitigate via cut length)?
- [ ] Overall workflow approved → commission 50–60s NEXUS Cinema pilot with Adi/Meera
      (ASTRA v1 remains preserved/rejected; separate series decision)?

Licences: Wan2.2-TI2V-5B + Wan2.1-VACE-1.3B = Apache-2.0. Keyframe models
RealVisXL-V5.0 / Juggernaut-XL-v9 — re-verify HF cards before monetisation.
Kernels: `nexus-bench-ti2v-v2`, `nexus-bench-ti2v-wave2-v2`, `nexus-bench-vace-v2` (v4) — all COMPLETE.
