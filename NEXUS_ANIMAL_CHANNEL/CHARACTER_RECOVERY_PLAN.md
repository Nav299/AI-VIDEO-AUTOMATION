# Character Generation Recovery & Visual Comparison Plan (Zero-GPU)

**Date:** 2026-12-29  
**Kernel:** `naveen321nrom/nexus-little-hero-charrefs-v1` (`kernelId: 153535529`)  
**Current v4 Status (checked once):** `QUEUED` (`failureMessage: null`)  
**Live Kaggle GPU Quota:** `744.857s` used / `21,600s` total (`~5.79h` remaining; `~2.79h` remaining of founder `3.00h` cap; refresh `2027-01-02T00:00:00.000Z`)

---

## 1. Preserved `v3` Baseline Inventory (Untouched)

All 24 `v3` images (`6` files × `4` characters) and their manifests are preserved intact and SHA-256 verified under `NEXUS_ANIMAL_CHANNEL/character_packs/nexus_cinema/`:

- `chintu/` (`front`, `three_quarter`, `side_profile`, `full_body`, `facial`, `turnaround_4angle_sheet`) — `founder_approved: false`
- `amma/` (`front`, `three_quarter`, `side_profile`, `full_body`, `facial`, `turnaround_4angle_sheet`) — `founder_approved: false`
- `raja/` (`front`, `three_quarter`, `side_profile`, `full_body`, `facial`, `turnaround_4angle_sheet`) — `founder_approved: false`
- `sheru/` (`front`, `three_quarter`, `side_profile`, `full_body`, `facial`, `turnaround_4angle_sheet`) — `founder_approved: false`

Backup copies also exist on Desktop under `C:\Users\navee\Desktop\NEXUS_LITTLE_HERO_CHARREFS\`.

---

## 2. Observed `v3` Visual Audit Findings (No False Acceptance)

Direct visual inspection of `all_characters_contact_sheet.png`, all 4 `turnaround_4angle_sheet.png` sheets, and all 4 `facial.png` portraits established:

| Character | What Passed | Visual / Continuity Defects Blocking Acceptance |
|---|---|---|
| **Chintu** | Realistic chocolate-brown macaque face, cream muzzle, amber-brown eyes, dark crown tuft, faded blue shirt, khaki-brown trousers | Framing is knees-up (bare feet cropped); `three_quarter`, `side_profile`, `full_body`, and `facial` are near-identical poses due to low-strength `img2img` (`0.45–0.65`) |
| **Amma** | Realistic adult macaque fur/face | **REJECTED:** Yellow/mustard sari drape with bare chest instead of modest emerald-green sari + fitted blouse + mustard border; turnaround views nearly identical |
| **Raja** | Crisp dark-grey fur, indigo velvet waistcoat, gold silk scarf | **REJECTED:** Missing trousers (exposed lower body); turnaround views nearly identical |
| **Sheru** | Realistic golden-fawn dog face, cream shirt, brown leather belt | **REJECTED:** Sitting quadrupedal instead of upright bipedal standing; turnaround views nearly identical |

---

## 3. Root-Cause Correction Already Queued in `v4`

[build_charref_notebook.py](file:///C:/Users/navee/Desktop/NEXUS-AI-STUDIO/NEXUS_ANIMAL_CHANNEL/notebooks/charrefs_v1/build_charref_notebook.py) (`v4`, queued at `kernelId: 153535529`) replaces low-strength `img2img` with **fresh `txt2img` per view** using identical `char_block` + locked per-character seeds (`9101`, `9202`, `9303`, `9404`), plus explicit negatives (`cropped feet, cropped legs, knees-up, bare chest, shirtless, naked, sitting, quadrupedal`):

1. **Chintu:** Full head-to-bare-feet framing + distinct `front`, `three_quarter`, `side_profile`, `full_body`, and `facial` portrait.
2. **Amma:** Modest dark emerald-green cotton sari with matching emerald-green fitted blouse, thin mustard-yellow border, pallu over right shoulder, full-length down to bare feet.
3. **Raja:** Tailored dark charcoal trousers covering legs down to bare feet under indigo velvet waistcoat + crisp white shirt + gold cravat/armband/ear cuff.
4. **Sheru:** Upright bipedal standing on two hind legs wearing cream shirt tucked into dark brown trousers with leather belt and brass collar tag.

---

## 4. Zero-GPU Staging & Side-by-Side Comparison Protocol (When `v4` Completes)

1. **Non-destructive download:** Download `v4` outputs into `NEXUS_ANIMAL_CHANNEL/character_packs/nexus_cinema/_v4_staging/` — **never overwrite `v3` files** before comparison and approval.
2. **Verify SHA-256 & run comparison script:**
   ```powershell
   .\.venv\Scripts\python.exe -c "
   from pathlib import Path
   from NEXUS_ANIMAL_CHANNEL.build_charref_comparison import build_side_by_side_comparison
   res = build_side_by_side_comparison(
       Path('NEXUS_ANIMAL_CHANNEL/character_packs/nexus_cinema'),
       Path('NEXUS_ANIMAL_CHANNEL/character_packs/nexus_cinema/_v4_staging/lh_character_packs'),
       Path('NEXUS_ANIMAL_CHANNEL/character_packs/nexus_cinema/_v4_comparison'),
   )
   print(res['report_path'])
   "
   ```
3. **Quantitative checks (`v3_vs_v4_comparison_report.json`):**
   - All 24 `v4` files non-empty, finite pixels, sharp.
   - `mean_inter_view_delta` increases cleanly vs `v3` baseline (confirming genuine `three_quarter`, `side_profile`, `full_body`, and `facial` differentiation rather than near-identical crops).
4. **Direct visual inspection:** View each `{chintu,amma,raja,sheru}_v3_vs_v4.png` sheet and `v4` `facial.png` / `full_body.png` directly before recording acceptance.
5. **Hard Gate before `S2-01`:**
   - Do **NOT** create `naveen321nrom/lh-chintu-ref-v1` or launch `nexus-little-hero-ep01-chintu-v1` (`S2-01`) until Chintu's reference receives explicit founder approval (`"founder_approved": true` in `character_pack_manifest.json`).
   - If `v4` fixes Amma/Raja/Sheru cleanly and Chintu's `v4` full-body + `v3` face are both compared, promote the approved pack cleanly and retain `v3` as an archive if needed.
