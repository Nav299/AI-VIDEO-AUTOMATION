# NEXUS AI Studio — Final Handover, Security, Licensing & Operations Guide

## 1. Quick Windows Startup, Shutdown & Recovery (₹0 Budget)

### Startup (3 terminals or PowerShell jobs inside `C:\Users\navee\Desktop\NEXUS-AI-STUDIO`)
1. **Optional Local LLM (Ollama):**
   ```powershell
   ollama serve
   ```
2. **Backend API (FastAPI + SQLite + Security Guard on `127.0.0.1:8000`):**
   ```powershell
   cd "C:\Users\navee\Desktop\NEXUS-AI-STUDIO"
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
3. **Dashboard UI (Next.js production build on `127.0.0.1:3000`):**
   ```powershell
   cd "C:\Users\navee\Desktop\NEXUS-AI-STUDIO\frontend"
   npx next start -H 127.0.0.1 -p 3000
   ```
   Open **http://127.0.0.1:3000** in your browser.

### Clean Shutdown
- Press `Ctrl+C` in each terminal (stops Next.js, awaits FastAPI `lifespan` cleanup of `MultiChannelPeriodicRunner`, and leaves database + atomic checkpoints intact).
- Before shutting down manually if a cycle ran concurrently, confirm no active lock remains on `storage\.scheduler.lock` (OS advisory locks release automatically on process exit).

### Crash & Failed-Job Recovery
- **Interrupted local/cloud episode:** Check `storage\scheduler_state.json` (`in_flight_episode`) and `storage\multi_channel\<slug>\ep_<NN>\scene_jobs.json`. Calling `POST /api/scheduler/multi-channel/execute` automatically resumes from the last `CLIP_READY` scene without re-rendering finished scenes or re-submitting duplicate Kaggle kernels.
- **Failed remote GPU job:** If Kaggle returns `ERROR` / `CANCELLED`, `execute_cycle` logs the error under `failed_kernels` in `scheduler_state.json`, clears the active kernel lock so the episode does not stay wedged, and marks it `retry_eligible: true`.
- **OAuth token expiration (7-day Testing mode):** Open **Tab 7 (`Publishing & Analytics`)**, click **Refresh Token** (or re-click **1. Prepare Google Auth Link** -> **2. Authorize Google Account**).

---

## 2. Periodic Production & Publishing Kill Switches

- **Safe Defaults:**
  - `NEXUS_MULTI_CHANNEL_PERIODIC_ENABLED=false` (periodic generation **DISABLED** by default)
  - `NEXUS_AUTO_PUBLISH_ENABLED=false` (public auto-publishing **DISABLED** by default)
- **Enabling/Disabling In-Process Periodic Execution:**
  - Startup flag: set `NEXUS_MULTI_CHANNEL_PERIODIC_ENABLED=true` and `NEXUS_MULTI_CHANNEL_PERIODIC_INTERVAL_S=300` before launching `uvicorn`.
  - Runtime API toggle (requires local `X-Nexus-Admin-Token`):
    ```powershell
    $tok = (Invoke-RestMethod http://127.0.0.1:8000/api/security/session-token).admin_token
    Invoke-RestMethod -Method Post -Headers @{ "X-Nexus-Admin-Token" = $tok } "http://127.0.0.1:8000/api/scheduler/multi-channel/periodic-toggle?enabled=true&interval_seconds=300"
    ```
  - **Honest Scope Note:** `MultiChannelPeriodicRunner` runs in-process inside the FastAPI server (`in_process_while_backend_running`). It does **not** survive Windows reboots or shell shutdowns unless registered via Windows Task Scheduler / a persistent service wrapper.

---

## 3. Verified Model, Voice, Music & Hosting License Audit Matrix

Commercial publishing is **blocked automatically** whenever any weight, voice, music stem, or execution host lacks explicit clearance.

| Asset / Provider | License / Terms | Commercial Cleared? | Attribution / Condition |
|---|---|---|---|
| **Wan-AI/Wan2.2-TI2V-5B-Diffusers** | `Apache-2.0` | **Yes** | Open weights & commercial outputs permitted. |
| **Wan-AI/Wan2.1-T2V-1.3B-Diffusers** | `Apache-2.0` | **Yes** | Open weights & commercial outputs permitted. |
| **Lightricks/LTX-Video-0.9.5** | `LTX Video 2B Open RAIL-M` | **Yes (Revenue Cap)** | Royalty-free commercial use within Lightricks Community License terms & Attachment A use clauses. |
| **SG161222/RealVisXL_V4.0** | `CreativeML Open RAIL++-M` | **Yes** | Commercial output permitted under Open RAIL++-M ethical clauses. |
| **black-forest-labs/FLUX.1-schnell** | `Apache-2.0` | **Yes (weights)** | Open weights; hosted ZeroGPU Spaces remain blocked for commercial batching below. |
| **black-forest-labs/FLUX.1-dev** | `FLUX.1-dev Non-Commercial` | **NO (BLOCKED)** | Non-commercial weights; blocked unless separate BFL license obtained. |
| **hexgrad/Kokoro-82M (`kokoro-onnx`)** | `Apache-2.0` | **Yes** | English (`af_heart`, `am_michael`) & Hindi (`hf_alpha`, `hm_omega`). |
| **Piper `en_US-ljspeech` / `en_US-joe`** | `GPL-3.0` + Public Domain / `CC0` | **Yes** | Audio outputs cleared commercially; no dataset attribution required. |
| **Piper `en_US-libritts_r` / `te_IN-venkatesh`** | `CC BY 4.0` (LibriTTS-R / AI4Bharat) | **Yes (Attribution)** | Auto-appended attribution footer (`CC BY 4.0`) required in description. |
| **NEXUS Procedural Music Engine** | `MIT (100% Original Audio)` | **Yes** | Original stems (`Minimal Horizon Pulse`, `Sunlit Cedar Canopy`, `Obsidian Horizon`). |
| **Kaggle Free Notebooks (`T4 x2`)** | Kaggle Platform Terms (Free 30h/wk tier) | **Yes (within quota)** | Permitted for legitimate open-weight inference without multi-account evasion or DoS. |
| **HF Public ZeroGPU Demo Spaces** | Fair-use Public Demo Space Terms | **NO (BLOCKED)** | Demo preview quota only; blocked for commercial channel monetization. |

---

## 4. Concise User Workflow Guide (`http://127.0.0.1:3000`)

1. **Single-Story Studio (`/` top panels):** Enter a **manual story prompt/topic**, choose language/style/duration, click **Create Story Job**, monitor progress in **Live Jobs**, preview video/audio/captions/contact sheet, and click **Approve** or **Reject**.
2. **Multi-Channel Autonomous Growth Hub (4 Active Priority Channels + 5th Deferred):**
   - **Select Channel & Edit Branding (`Tab 1`):** Switch between `KnowledgeStream AI` (`@KnowledgeStreamAI`), `NEXUS Cinema` (`@NEXUSCinema-i4h`), `Origins Uncovered` (`@OriginsUncovered-v9l`), `WildHeart Tales` (`@WildHeartTales-f2j`), and paused `Beyond Reality`; customize name/tagline and inspect logo/banner kits, channel descriptions, keywords, and playlists.
   - **Series & Language Planning (`Tab 2`):** Inspect 44-episode Season 1 outlines, character voices (`EN`, `TE`, `HI`), and episodic status.
   - **Script, Preview, Thumbnails & Approval (`Tab 3`):** Generate/edit JSON screenplays, preview rendered MP4s & `16:9` companions, compare 3 thumbnails (`A/B/C`), and click **Approve** / **Reject**.
   - **Autonomous Trend Discovery (`Tab 4`):** Select region (`IN`/`US`/`GLOBAL`) and click **Refresh Live Public Trends** (Hacker News, arXiv, Wikipedia, and YouTube `mostPopular` when `YOUTUBE_DATA_API_KEY` is configured).
   - **YouTube Connection, Private Upload Test & Analytics (`Tab 7`):** Paste Google OAuth Client ID/Secret or `client_secret.json` -> click **1. Prepare Google Auth Link** -> **2. Authorize Google Account** (loopback PKCE protected by Windows DPAPI + `X-Nexus-Admin-Token`) -> verify Channel ID -> run **Dry-Run / Private Test Upload** (`privacyStatus="private"`, `containsSyntheticMedia=true`) -> **Check Live YT Analytics** once connected.
