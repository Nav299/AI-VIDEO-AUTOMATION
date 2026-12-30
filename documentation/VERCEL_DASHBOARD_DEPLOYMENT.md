# NEXUS AI Studio — Vercel 5-Channel Upload Dashboard Architecture

Budget: **₹0** (Vercel Hobby Free Tier + Next.js 15 App Router + Direct Resumable YouTube Upload).

## Architecture Overview

1. **Root Next.js App (`frontend/`):**
   - `frontend/vercel.json` configures Next.js framework deployment on Vercel Hobby with `no-store` cache headers on `/api/studio/*`.
   - Route `/` displays the Studio Dashboard (`MultiChannelMasterHub` + links to `/upload`).
   - Route `/upload` hosts [`VercelUploadDashboard.tsx`](../frontend/src/components/VercelUploadDashboard.tsx), providing:
     - **5 Channel Selectors:** KnowledgeStream AI, NEXUS Cinema, Origins Uncovered, WildHeart Tales, Beyond Reality Studio.
     - **Laptop File Selection:** Browser `<input type="file">` for MP4 video (with client SHA-256 + video preview) and custom Thumbnail image (`<= 2 MB`, resolution preview).
     - **Metadata Editor:** Title, description, tags, category, playlist, `selfDeclaredMadeForKids`, `containsSyntheticMedia`, optional schedule timestamp, and post-upload metadata updates (`videos.update`).
     - **Resumable Uploads Without Vercel's 4.5 MB Limit:** Video binaries are **not** proxied through Vercel serverless functions. `/api/studio/resumable-init` (or local FastAPI `/api/channels/{id}/resumable-upload/init`) exchanges the channel's isolated server-side OAuth credentials and returns only a single-video Google `session_uri` (`Location`), after which the browser streams `4 MiB` `Content-Range` chunks directly to YouTube (`Pause`, `Resume`, `Cancel` supported).
     - **Approval-Only Publishing Guard:** Requires explicit human approval + licensing confirmation checkboxes and locks visibility strictly to `private` unless `NEXUS_AUTO_PUBLISH_ENABLED=true`.

2. **Deploying `frontend/` to Vercel (Free Hobby Plan):**
   - Connect the private GitHub repository in Vercel and set **Root Directory** to `frontend`.
   - Set environment variables in Vercel Project Settings (keep all secrets server-side only):
     - `NEXUS_AUTO_PUBLISH_ENABLED=false`
     - `NEXUS_STUDIO_ADMIN_TOKEN=<random-secret-at-least-32-chars>` (protects `/api/studio/resumable-init`, `/api/studio/metadata`, `/api/studio/thumbnail` via `HttpOnly` signed session cookie or `X-Nexus-Admin-Token`)
     - `YT_KNOWLEDGESTREAM_CLIENT_ID`, `YT_KNOWLEDGESTREAM_CLIENT_SECRET`, `YT_KNOWLEDGESTREAM_REFRESH_TOKEN`
     - `YT_NEXUS_CINEMA_CLIENT_ID`, `YT_NEXUS_CINEMA_CLIENT_SECRET`, `YT_NEXUS_CINEMA_REFRESH_TOKEN`
     - `YT_ORIGINS_UNCOVERED_CLIENT_ID`, `YT_ORIGINS_UNCOVERED_CLIENT_SECRET`, `YT_ORIGINS_UNCOVERED_REFRESH_TOKEN`
     - `YT_WILDHEART_CLIENT_ID`, `YT_WILDHEART_CLIENT_SECRET`, `YT_WILDHEART_REFRESH_TOKEN`
     - `YT_BEYOND_REALITY_CLIENT_ID`, `YT_BEYOND_REALITY_CLIENT_SECRET`, `YT_BEYOND_REALITY_REFRESH_TOKEN`
     - `META_APP_SECRET` (optional, for `/api/meta/data-deletion` signed_request verification)
   - Never expose tokens with a `NEXT_PUBLIC_*` prefix.
   - **Local Backend & Production Isolation:** Keep FastAPI (`127.0.0.1:8000`), SQLite (`storage/db/nexus_studio.db`), Windows DPAPI vaults (`storage/oauth_tokens/*.json`), and FFmpeg/Kokoro/Kaggle workers strictly on your local workstation (never port-forward `127.0.0.1:8000` publicly). The Vercel deployment operates in standalone mode using server-side env vars and direct browser-to-YouTube resumable PUTs.
