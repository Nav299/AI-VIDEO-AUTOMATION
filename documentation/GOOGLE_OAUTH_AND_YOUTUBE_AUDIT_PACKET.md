# Google OAuth Verification & YouTube API Compliance Audit Packet

## 1. Project & Hosting Details
- **Google Cloud Project ID:** `nexus-ai-studio-516618` (OAuth Client prefix `688512096575`)
- **Publishing Status / User Type:** `In production` / `External`
- **Hosted Policy Routes (`frontend/src/app/`):**
  - Privacy Policy: `/privacy-policy` (`frontend/src/app/privacy-policy/page.tsx`)
  - Terms of Service: `/terms` (`frontend/src/app/terms/page.tsx`)
  - Upload Dashboard: `/upload` (`frontend/src/app/upload/page.tsx`)
- **Isolation:** Uses dedicated repository `Nav299/AI-VIDEO-AUTOMATION` and standalone Vercel project (`frontend/` root directory) with `NEXUS_STUDIO_ADMIN_TOKEN` protecting server API routes.

---

## 2. OAuth Scope Hygiene (Required Before Submitting OAuth Verification)
Current local tokens request:
- `https://www.googleapis.com/auth/youtube.upload`
- `https://www.googleapis.com/auth/youtube.readonly`
- `https://www.googleapis.com/auth/yt-analytics.readonly`
- `https://www.googleapis.com/auth/youtube.force-ssl`

**Verification Rule:** Because `youtube.force-ssl` is a superset of `youtube.upload` and `youtube.readonly`, Google OAuth Verification flags requesting both `youtube.upload` and `youtube.force-ssl` together as redundant.
- **Target Scope Set Before Submission:** Standardize wizard, credentials refresh, and vault scopes to `youtube.force-ssl` + `yt-analytics.readonly` (or `youtube.upload` + `youtube.readonly` + `yt-analytics.readonly` if `.srt` captions are uploaded manually in YouTube Studio).

---

## 3. Google OAuth Verification Submission Checklist
1. Confirm Privacy Policy (`/privacy-policy`) and Terms (`/terms`) URLs on the authorized production domain match OAuth Consent Screen entries.
2. Record an unlisted YouTube walkthrough showing:
   - App OAuth login screen displaying visible OAuth Client ID (`688512096575-...`).
   - Selecting a Brand Channel and granting consent.
   - Resulting channel verification (`/api/channels/{id}/verify-identity`) and private upload/localization flow.
3. Submit OAuth Verification in Google Cloud Console -> *APIs & Services -> OAuth consent screen*.

---

## 4. YouTube API Services Compliance Audit Checklist
For API projects created after July 28, 2020, `videos.insert` uploads are locked to **`private`** viewing mode until passing the **YouTube API Services - Audit and Quota Extension Form**.
- **Privacy & Creator Disclosure Controls Already Enforced in Code:**
  - `NEXUS_AUTO_PUBLISH_ENABLED=false` global kill switch and `require_human_approval=true`
  - `containsSyntheticMedia=true` disclosure set on upload
  - Per-channel DPAPI-encrypted OAuth vaults (`storage/oauth_tokens/<slug>.json`) and strict Brand Channel ID/handle match blocking personal or duplicate bindings
  - `madeForKids` explicit per-channel classification (`true`/`false`)
  - Mandatory open-weight / `CC BY 4.0` attribution footers
- **Channel Feature Eligibility Note (Observed Live on `ZGJWj-0DJcg`):**
  - Enable phone verification / **Intermediate Features** (for API `thumbnails.set`) and **Advanced Features** (for YouTube Studio multi-language `.m4a` audio tracks) in each Brand Channel's *YouTube Studio -> Settings -> Channel -> Feature eligibility*.
