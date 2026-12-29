# NEXUS AI Studio — Laptop Storage Recovery Report

**Date:** 2026-12-29  
**Host Free Space (Baseline):** 17,746,034,688 bytes (~16.53 GB free; 491,976,192,000 bytes used on `C:\`)  
**Policy:** Zero irreversible bulk deletion. Do not empty Recycle Bin. No local project file may be deleted until its remote copy is verified, SHA-256 integrity checks pass, a clean restore test succeeds, and the founder approves the exact deletion list.

---

## Classification

### Class A — Safe to Remove AFTER Verified Remote Backup + Restore Test + Founder Approval

| Category | Exact Local Path | Item Count | Measured Size | Condition Before Removal |
|---|---|---:|---:|---|
| Re-downloadable HuggingFace model cache | `C:\Users\navee\.cache\huggingface\hub` (`bart-large-cnn`, `flan-t5-base`, `Kokoro-82M`, `distilbert`, `faster-whisper-base`, `all-MiniLM-L6-v2`) | 116 files (blobs) | 3,290.32 MB | Re-downloadable on demand from HuggingFace |
| Re-downloadable PyTorch cache | `C:\Users\navee\.cache\torch` | 192 files | 3.31 MB | Re-downloadable on demand |
| Re-buildable Next.js build & packages | `NEXUS-AI-STUDIO\frontend\.next` & `frontend\node_modules` | 9,354 files | 442.43 MB | Re-install via `npm ci && npm run build` |
| Re-creatable Python virtualenv | `NEXUS-AI-STUDIO\.venv` | 11,167 files | 400.17 MB | Re-install via `pip install -r requirements.txt` |
| Verified SHA-256 duplicate media inside storage | `storage\multi_channel\**` & `storage\free_workflow\**` (`*.mp4.backup`, `*_rollback_*.mp4`, `kaggle_output\` duplicates) | 173 dup groups (≥1 MB) | 827.84 MB | Included in Kaggle remote backup bundles; safe to deduplicate first |
| Desktop intermediate/render media & unpacked folders | `C:\Users\navee\Desktop\dialogue\`, `wan22_shots\`, `scene*.mp4`, `nexus_*.mp4`, `NEXUS_CINEMA_EP01_35s_INTERMEDIATE.mp4`, etc. | 57 items | 1,057.59 MB | Only after `nexus-backup-human-cinema-v1` is uploaded, SHA-256 verified, and restore-tested |
| WildHeart media & evidence | `storage\multi_channel\wildheart_stories\`, `storage\upgrade_evidence\wildheart_*`, `wh_origins_*` | 628 files | 1,390.75 MB | Only after `nexus-backup-wildheart-v1` is SHA-256 verified & restore-tested |
| Human NEXUS Cinema storage & evidence | `storage\multi_channel\nexus_cinema\`, `storage\upgrade_evidence\nexus_cinema*`, `cinema_*` | ~2,505 files | ~1,472 MB | Only after `nexus-backup-human-cinema-v1` is SHA-256 verified & restore-tested |
| Other channels & runtime DB/jobs | `storage\multi_channel\{origins_uncovered,knowledgestream_ai,beyond_reality}`, `storage\character_packs`, `storage\jobs`, `storage\free_workflow` | ~2,222 files | ~3,092 MB | Only after `nexus-backup-multichannel-db-v1` is SHA-256 verified & restore-tested |
| Kaggle package build outputs | `storage\kaggle_packages\` (notebook builders already preserved in Git under `NEXUS_ANIMAL_CHANNEL\notebooks\`) | 427 files | 334.73 MB | After verifying any unique outputs are in Kaggle datasets |

**Potential Recoverable Space (total across Class A):** **~11.4 GB** (excluding overlap between duplicate media and channel folders; ~6.9 GB inside `NEXUS-AI-STUDIO\storage`, ~3.29 GB in `~/.cache/huggingface`, ~1.06 GB on Desktop NEXUS media, ~0.84 GB in rebuildable `.venv`/`node_modules`/`.next`).

---

### Class B — Must Be Preserved Remotely and Verified

| Asset Group | Local Source | Remote Destination | Verification Status |
|---|---|---|---|
| Source code, docs, screenplay, notebook builders, orchestrator, tests, SHA-256 manifests | `C:\Users\navee\Desktop\NEXUS-AI-STUDIO` (tracked files) | Private GitHub `https://github.com/NaveenRoman/NEXUS-AI-STUDIO` (`master`) | **PUSHED & VERIFIED** (`git ls-remote origin master`) |
| WildHeart Tales episodes & evidence | `storage/multi_channel/wildheart_stories/` + WildHeart `upgrade_evidence` | Private Kaggle dataset `naveen321nrom/nexus-backup-wildheart-v1` | **UPLOADED + LIVE RESTORE PASSED (629/629 SHA-256)** |
| NEXUS Cinema deliverables & Desktop renders | `storage/multi_channel/nexus_cinema/`, `wan22_shots/`, `NEXUS_CINEMA_EP01_FINAL.mp4`, thumbnail, reports | Private Kaggle datasets `nexus-backup-cinema-deliv-p1-v1` & `nexus-backup-cinema-deliv-p2-v1` | **p1 LIVE RESTORE PASSED (271/271 SHA-256); p2 VERIFIED (666/666)** |
| NEXUS Cinema raw evidence & Desktop dialogue | `storage/upgrade_evidence/nexus_cinema/` & `Desktop/dialogue/` | Private Kaggle datasets `nexus-backup-cinema-evidence-v1` & `nexus-backup-cinema-dialogue-v1` | **UPLOADED & VERIFIED (915/915 & 751/751)** |
| Origins Uncovered, KnowledgeStream AI, Beyond Reality, `character_packs`, `nexus_studio.db`, `jobs`, `free_workflow` | `storage/multi_channel/*`, `storage/db/`, `storage/jobs/`, `storage/free_workflow/` | Private Kaggle dataset `naveen321nrom/nexus-backup-multichannel-db-v1` | **UPLOADED & VERIFIED (2,778 non-zip exact size match + 9 extracted zips)** |
| Permanent animal character references (Chintu, Amma, Raja, Sheru) | `NEXUS_ANIMAL_CHANNEL/character_packs/` | Kaggle kernel `naveen321nrom/nexus-little-hero-charrefs-v1` | **v3 COMPLETE (24/24 images SHA-256 verified); v4 QUEUED (costume/turnaround polish)** |

---

### Class C — Must NEVER Be Deleted as Part of This Task

- Windows OS / system files and Recycle Bin contents.
- Unrelated Desktop folders & archives (`AI Video Automation System`, `Algonive_task*`, `call center`, `CodexaAI-Engine`, `JARVIS*`, `KnowledgeStream Startup`, `NEXUS-CINEGEN-AI`, `NEXUS-TRADER-AI`, `NRI*`, `KSAI_FINAL.zip`, `EDUfinal.zip`, resumes, personal PDFs/PPTs, etc.).
- Local credentials & private auth configs:
  - `C:\Users\navee\Desktop\NEXUS-AI-STUDIO\.env`
  - `C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\oauth_tokens\`
  - `C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\.studio_admin_token`
  - `C:\Users\navee\.kaggle\kaggle.json`
  - Windows Credential Manager GitHub credentials and `C:\Users\navee\.ssh\`
- `C:\Users\navee\Desktop\NEXUS-AI-STUDIO\models\weights\` (371.43 MB, Piper ONNX voice models for zero-GPU TTS) unless explicitly requested.
- Any unique or unverified project file whose remote backup has not passed SHA-256 + restore testing.
