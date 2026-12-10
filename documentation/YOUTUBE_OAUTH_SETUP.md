# NEXUS AI Studio — Multi-Channel YouTube & Google Cloud OAuth Setup Guide

Budget: **₹0** (YouTube Data API v3 and YouTube Analytics API v2 provide free quota tiers via Google Cloud Console without paid plans).

Public publishing remains strictly **DISABLED** (`NEXUS_AUTO_PUBLISH_ENABLED=false`) until you intentionally authorize channels, review private uploads, and flip the switch.

### Minimum 4-Step User Action Checklist (Connect All 4 Active Channels, ₹0)
1. **Create one Google Cloud project without billing** -> enable **YouTube Data API v3** and **YouTube Analytics API** -> create one **Desktop app OAuth 2.0 Client ID** (`Client ID` + `Client Secret`), add your channel Google emails as OAuth Test Users.
2. **Authorize each YouTube channel separately** using the InstalledAppFlow script below (or Tab 7 Local OAuth Wizard), selecting that specific **Brand Account / Channel** in Google's chooser (`@KnowledgeStreamAI`, `@NEXUSCinema-i4h`, `@OriginsUncovered-v9l`, `@WildHeartTales-f2j` — **never** a personal channel like Naveen Roman) so each channel gets its own isolated `REFRESH_TOKEN`.
3. **Save isolated env vars via `setx`** (`YT_KNOWLEDGESTREAM_*`, `YT_NEXUS_CINEMA_*`, `YT_ORIGINS_UNCOVERED_*`, `YT_WILDHEART_*`, `YT_BEYOND_REALITY_*`) + optional `YOUTUBE_DATA_API_KEY`. Restart NEXUS backend.
4. **Verify identity & private upload gate** cleanly: call `GET /api/channels/{channel_id}/verify-identity` (confirms exact bound channel title/ID without exposing secrets) and enqueue `privacy_status: "private"` upload.

---

## 1. Per-Channel Environment Variables (Strict Channel Isolation)

Each NEXUS AI Studio channel uses its own prefix so a video destined for `wildheart_stories` can **never** accidentally upload to `nexus_cinema`:

| Channel | Env Prefix | Audience Setting (`madeForKids`) | Category ID |
|---|---|---|---|
| **KnowledgeStream AI** (`@KnowledgeStreamAI`) | `YT_KNOWLEDGESTREAM` | `false` (`general`) | `28` (Science & Tech) |
| **NEXUS Cinema** (`@NEXUSCinema-i4h`) | `YT_NEXUS_CINEMA` | `false` (`general`) | `1` (Film & Animation) |
| **Origins Uncovered** (`@OriginsUncovered-v9l`) | `YT_ORIGINS_UNCOVERED` | `false` (`general`) | `27` (Education) |
| **WildHeart Tales** (`@WildHeartTales-f2j`) | `YT_WILDHEART` | Configurable (`family` / `madeForKids` default `true`) | `15` / `1` (Pets & Animals / Film) |
| **Beyond Reality** *(Temporarily Paused)* | `YT_BEYOND_REALITY` | `false` (`general`) | `28` (Science & Tech) |

Each channel expects:
- `<PREFIX>_CLIENT_ID`
- `<PREFIX>_CLIENT_SECRET`
- `<PREFIX>_REFRESH_TOKEN`

Optional shared trend read key (read-only public charts, zero upload access):
- `YOUTUBE_DATA_API_KEY`

---

## 2. One-Time Free Google Cloud Setup

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a project (e.g., `nexus-ai-studio-publisher`). **Do not** attach billing (stays ₹0).
2. Under **APIs & Services → Library**, enable:
   - **YouTube Data API v3**
   - **YouTube Analytics API**
3. Under **APIs & Services → OAuth consent screen**:
   - Choose **External** (Testing mode is completely free and avoids third-party app verification while you are the creator).
   - Add your 5 YouTube Studio Google account emails under **Test users**.
   - Scopes needed:
     - `https://www.googleapis.com/auth/youtube.upload`
     - `https://www.googleapis.com/auth/youtube.readonly`
     - `https://www.googleapis.com/auth/yt-analytics.readonly`
4. Under **APIs & Services → Credentials**, create an **OAuth 2.0 Client ID** (Application type: **Desktop app**).
   - Note the `Client ID` and `Client Secret`.

---

## 3. Generating an Isolated Refresh Token per Channel

When authorizing each channel in a browser, **explicitly select that Brand Account / YouTube Channel** in the Google account chooser:

```powershell
# Run locally using the Google OAuth installed-app flow (free, offline refresh token)
python -c "
from google_auth_oauthlib.flow import InstalledAppFlow
flow = InstalledAppFlow.from_client_secrets_file(
    'client_secret.json',
    scopes=[
        'https://www.googleapis.com/auth/youtube.upload',
        'https://www.googleapis.com/auth/youtube.readonly',
        'https://www.googleapis.com/auth/yt-analytics.readonly',
    ],
)
creds = flow.run_local_server(port=8085, prompt='consent')
print('REFRESH_TOKEN:', creds.refresh_token)
"
```

Store the resulting credentials in your Windows user environment (or `.env`, which is `.gitignore`d — **never commit `.env` or `client_secret*.json`**):

```powershell
setx YT_WILDHEART_CLIENT_ID "your-client-id"
setx YT_WILDHEART_CLIENT_SECRET "your-client-secret"
setx YT_WILDHEART_REFRESH_TOKEN "your-wildheart-refresh-token"
```

Repeat selecting each respective Brand Account for the other 4 channels.

---

## 4. Private Upload Gate Verification

1. Before testing any live upload, run `/api/license-audit` and confirm `commercial_publish_cleared == true`.
2. Ensure human approval is recorded for the episode (`/api/episodes/{id}/approve`).
3. Call `/api/channels/{id}/publish` with `privacy_status: "private"` and `execute_live_private_test: true`.
4. Confirm in YouTube Studio that:
   - The video landed on the **matching channel only** as **Private**.
   - `containsSyntheticMedia` disclosure flag is set cleanly.
   - Required `CC BY 4.0` attributions (such as AI4Bharat IndicVoices-R or LibriTTS-R) appear in the description footer.

---

## 5. Google OAuth Test-User Token Expiration & API Upload Restrictions

Keep these official free-tier Google Cloud and YouTube Data API v3 constraints in mind before switching from private tests to live channel operations:

- **7-Day Refresh Token Expiry (OAuth "Testing" Mode):** While your Google Cloud OAuth consent screen remains in *Testing* status, Google automatically revokes issued refresh tokens after **7 days**. Use the built-in NEXUS Local OAuth Wizard (`/api/channels/{id}/oauth/start` -> `Refresh Token` / `Authorize Google Account`) in **Tab 7 (Publishing & Analytics)** — no manual refresh-token copy/paste is required.
- **Unverified Apps & Safety Default:** Under current official YouTube Data API v3 documentation, videos uploaded via `videos.insert` from unverified API projects are no longer restricted exclusively to `privacyStatus="private"`; an **API Compliance Audit** is only required when requesting quota increases (>100 uploads/day or >10,000 units/day) or during periodic YouTube reviews. **NEXUS AI Studio strictly enforces `privacyStatus="private"` locally** via `NEXUS_AUTO_PUBLISH_ENABLED=false` until explicit human approval.
- **Dedicated `videos.insert` Daily Quota Bucket vs General Quota:** Google separates upload calls from read/metadata calls:
  - **`videos.insert` dedicated bucket:** Default **100 calls/day** at **1 unit/call** across your Google Cloud project unless extended via audit (superseding the legacy 1,600-unit rule).
  - **General Data API quota:** **10,000 units/day** for read/write endpoints such as `channels.list` and `videos.list`, plus **100 calls/day** dedicated for `search.list`.
- **YPP Monetization & Synthetic Content Compliance:**
  - Eligibility requires **1,000 subscribers + 4,000 valid public watch hours (12 months)** OR **1,000 subscribers + 10M valid public Shorts views (90 days)** (Shorts feed views do not count toward long-form watch hours).
  - YouTube mandates **`containsSyntheticMedia=true`** disclosure for realistic altered/synthetic scenes AND enforces the **Inauthentic Content Policy** — channels must deliver original human-reviewed creative value rather than mass-templated automation.

---

## 6. Regional Trends, Channel Topics, and Audio Attribution Notes

- **Supported Regional Video Signals:** NEXUS AI Studio's trend discovery uses official public category/region feeds (`videos.list` with `chart=mostPopular` and `regionCode`), paired cleanly with each channel's configured niche topics (`KnowledgeStream AI`, `NEXUS Cinema`, `Origins Uncovered`, `WildHeart Tales`, `Beyond Reality`).
- **YouTube Music / Trending Audio Distinction:** YouTube Data API v3 does **not** expose an official standalone "YouTube Music Trending Songs" audio-track endpoint for automated BGM extraction, and creator music rights differ per track. NEXUS AI Studio therefore keeps background music strictly grounded in locally verified royalty-free / `CC0` / cleared synth & acoustic stems rather than scraping or redistributing third-party YouTube Music tracks.


