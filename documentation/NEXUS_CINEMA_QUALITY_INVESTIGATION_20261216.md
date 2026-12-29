# NEXUS Cinema — Quality Investigation (2026-12-16)

Baseline preserved in `documentation/NEXUS_CINEMA_BASELINE.md`. This note records defect causes and
single-variable fixes only. No model replacement. Fallback = approved 4-step Lightning workflow.

## Documented higher-quality Wan2.2-I2V-A14B configuration (sourced)
- Official Wan code config `wan_i2v_A14B.py`: 40 sample steps, CFG 3.5 (low/high), shift 5.0, boundary 0.900, no Lightning LoRA.
- ComfyUI native example template `video_wan2_2_14B_i2v`: 20-step default (CFG 4 class), shift 5 for I2V; template notes fp8_scaled 640×640 ≈536s vs +Lightning LoRA ≈97s on reference GPU.
- T4 measurements here: Lightning 4-step generation 922s at 576×832 (~70% sampling). A 20-step non-Lightning clip ≈ 60–75 min; 3-shot sequence ≈3.5h — exceeds the 2 GPU-hour experiment budget.
- Decision: sequence renders use the founder-approved Lightning baseline. A 20-step single-variable A/B on one already-approved start image may be run later only if founder approves the spend; adopted only if realism improves without new artifacts.

## Defect-by-defect (one variable at a time)
1. Feet leave frame (~f52): start image feet at y≈0.94 — almost no bottom margin; subject enlarges during walk. Fix: walking start compositions verified locally before render — headroom ≥10% of frame, feet y≤0.85, subject ≤80% frame height; sequence prompts add "full body remains fully in frame".
2. Progressive sharpness loss (lap-var 520→137): consistent with 4-step distillation + Q4_K_M. No param change now (would break approved baseline); candidate single-variable test = documented 20-step config above.
3. Colour desaturation (105→66): same distillation/quantization hypothesis as (2); no separate change.
4. Possible late grid artifacts (FFT cross-energy 0.122→0.165): monitor per shot via forensics; only escalate if founder sees it.
5. Unnatural hands/fingers: emphasise natural hands in prompts; verify in walking refs (pose landmarks incl. wrists); no structural change yet.
6. Identity drift: constant per-character seed + identical character description block in every prompt + approved refs as start images per shot.

Any change that harms realism is reverted to the 4-step baseline immediately.
