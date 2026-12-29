# Exact Proposed Deletion List (Requires Founder Approval Before Any Deletion)

**Date:** 2026-12-29  
**Current C: Free Space:** 17,746,034,688 bytes (~16.53 GB)  
**Safety Status:** **NO FILES DELETED YET.** Recycle Bin untouched. Awaiting founder approval.

---

## Pre-Deletion Gate Status

1. **GitHub source push:** `https://github.com/NaveenRoman/NEXUS-AI-STUDIO` (private, `master`) — verified.
2. **Remote Kaggle private dataset backups verified:**
   - `naveen321nrom/nexus-backup-wildheart-v1` (629 files, `1,460,142,080` bytes, `tar_sha256: af2bc4f3ab4e8440ecfc3eefc7287fd292083cdf4de3ecb316e890188164be6e`) — **LIVE RESTORE PASSED (629/629 SHA-256)**
   - `naveen321nrom/nexus-backup-cinema-deliv-p1-v1` (271 files, `825,630,720` bytes, `tar_sha256: 4e21403da1bc21dad4354dfe963cd61120e2bc48dc3ce05ade20e0e0a7a872e0`) — **LIVE RESTORE PASSED (271/271 SHA-256)**
   - `naveen321nrom/nexus-backup-cinema-deliv-p2-v1` (666 files, `724,039,680` bytes, `tar_sha256: 3d48a60b2888237dec06d3ffa1948834670d5e82cc2fb51b6e645468cc9c0f72`) — **REMOTE FILE COUNT/SIZE VERIFIED (666/666)**
   - `naveen321nrom/nexus-backup-cinema-evidence-v1` (915 files, `741,376,000` bytes, `tar_sha256: 2e70d3d9db580136fb4bcea81819d2c8cc28b7145e5b86dce614239c735ec93d`) — **REMOTE FILE COUNT/SIZE VERIFIED (915/915)**
   - `naveen321nrom/nexus-backup-cinema-dialogue-v1` (751 files, `521,379,840` bytes) — **REMOTE FILE COUNT/SIZE VERIFIED (751/751)**
   - `naveen321nrom/nexus-backup-multichannel-db-v1` (2,787 files, `3,747,389,440` bytes, `tar_sha256: 1972d962619e77dfcf5ae16e6e8611eaa3d7dbbe4e566d2c4510d547c9d2a5f6`) — **REMOTE VERIFIED (2,778 non-zip exact size match + 9 auto-extracted zips)**

---

## Tier 1 — Immediate Safe Cache & Duplicate Cleanup (Non-Destructive to Unique Data)

| Item | Exact Path | Size | Reason Safe |
|---|---|---:|---|
| HuggingFace hub cache (6 re-downloadable models) | `C:\Users\navee\.cache\huggingface\hub` | 3,290.32 MB | Re-downloadable on demand from HuggingFace |
| PyTorch cache | `C:\Users\navee\.cache\torch` | 3.31 MB | Re-downloadable |
| Verified SHA-256 duplicate files in `storage/` (`.backup`, `_rollback_`, `kaggle_output\` dupes) | 173 exact duplicate groups inside `NEXUS-AI-STUDIO\storage\` | 827.84 MB | Byte-identical copies already backed up in Kaggle datasets |
| Next.js build cache | `NEXUS-AI-STUDIO\frontend\.next` | 100.84 MB | Rebuilt via `npm run build` |

**Tier 1 Subtotal:** **~4,222.3 MB (~4.12 GB)**

---

## Tier 2 — Backed-Up Media & Intermediate Cleanup (Only With Founder Approval)

| Item | Exact Path | Size | Remote Backup Dataset |
|---|---|---:|---|
| Desktop intermediate/render media & unpacked folders | `C:\Users\navee\Desktop\dialogue\`, `wan22_shots\`, `scene*.mp4`, `nexus_*.mp4`, `NEXUS_CINEMA_EP01_35s_INTERMEDIATE.mp4` (keep `NEXUS_CINEMA_EP01_FINAL.mp4`, `NEXUS_CINEMA_EP01_THUMBNAIL.jpg`, `NEXUS_LITTLE_HERO_CHARREFS/` locally if desired) | ~961 MB | `cinema-dialogue-v1`, `cinema-deliv-p1-v1`, `cinema-deliv-p2-v1` |
| WildHeart local storage & evidence | `NEXUS-AI-STUDIO\storage\multi_channel\wildheart_stories\`, `storage\upgrade_evidence\wildheart_*`, `wh_origins_*` | 1,390.75 MB | `nexus-backup-wildheart-v1` (live restore passed) |
| NEXUS Cinema local storage & evidence | `NEXUS-AI-STUDIO\storage\multi_channel\nexus_cinema\`, `storage\upgrade_evidence\nexus_cinema*`, `cinema_*` | ~1,472 MB | `cinema-deliv-p1-v1`, `cinema-deliv-p2-v1`, `cinema-evidence-v1` |
| Origins Uncovered, KnowledgeStream AI, Beyond Reality, jobs, free_workflow | `NEXUS-AI-STUDIO\storage\multi_channel\{origins_uncovered,knowledgestream_ai,beyond_reality,_ep1_repairs_*}`, `storage\jobs\`, `storage\free_workflow\` | ~3,080 MB | `nexus-backup-multichannel-db-v1` |
| Unpacked Kaggle package outputs | `NEXUS-AI-STUDIO\storage\kaggle_packages\` (builders already committed in Git under `NEXUS_ANIMAL_CHANNEL\notebooks\`) | 334.73 MB | GitHub + Kaggle kernels |

**Tier 2 Subtotal (excluding duplicates already counted in Tier 1):** **~6,410 MB (~6.26 GB)**  
**Combined Recoverable (Tier 1 + Tier 2):** **~10.38 GB** (plus `.venv` 400 MB and `frontend\node_modules` 342 MB if full project offload is desired = **~11.1 GB**).

---

## Explicitly Retained Locally (Never Included in Deletion List)

- `.env`, `storage\oauth_tokens\`, `storage\.studio_admin_token`, `C:\Users\navee\.kaggle\kaggle.json`
- `NEXUS_ANIMAL_CHANNEL\character_packs\nexus_cinema\` (pending animal production completion)
- `storage\db\nexus_studio.db` (keep active SQLite DB locally until project offload)
- `models\weights\` (`371.43 MB` Piper ONNX TTS weights)
- All unrelated Desktop projects & archives (`AI Video Automation System`, `KSAI_FINAL.zip`, `EDUfinal.zip`, `NEXUS-CINEGEN-AI`, `NEXUS-TRADER-AI`, `NRI*`, `call center`, etc.)
- `NEXUS_PHASE_4_*.zip` on Desktop (left untouched until explicitly reviewed by founder)
