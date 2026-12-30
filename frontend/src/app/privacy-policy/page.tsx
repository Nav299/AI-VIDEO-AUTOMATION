import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Privacy Policy — NEXUS AI Studio & KnowledgeStream AI",
  description:
    "Privacy Policy covering NEXUS AI Studio OAuth tokens, YouTube API permissions, resumable uploads, retention, and deletion rights.",
};

export default function NexusPrivacyPolicyPage() {
  return (
    <main className="container" style={{ maxWidth: 920 }}>
      <header className="header">
        <div>
          <h1 style={{ margin: 0, fontSize: "1.5rem" }}>Privacy Policy — NEXUS AI Studio</h1>
          <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.86rem" }}>
            Effective Date: December 29, 2026 &bull; Contact:{" "}
            <a href="mailto:admin@knowledgestreamai.com" style={{ color: "var(--accent-2)" }}>
              admin@knowledgestreamai.com
            </a>
          </p>
        </div>
        <div className="row">
          <Link href="/" style={{ textDecoration: "none" }}>
            <button type="button" className="secondary">← Studio Hub</button>
          </Link>
          <Link href="/upload" style={{ textDecoration: "none" }}>
            <button type="button" className="secondary">Upload Dashboard</button>
          </Link>
          <Link href="/terms" style={{ textDecoration: "none" }}>
            <button type="button" className="secondary">Terms of Service →</button>
          </Link>
        </div>
      </header>

      <article className="card" style={{ lineHeight: 1.68, fontSize: "0.94rem" }}>
        <h2>1. Data Collected &amp; Processed</h2>
        <ul>
          <li>
            <strong>Channel Identity Metadata:</strong> Authorized YouTube channel ID, channel title, custom handle, audience settings (<code>madeForKids</code>), and channel category defaults.
          </li>
          <li>
            <strong>Staged Media &amp; Upload Records:</strong> Video filename, byte size, SHA-256 checksum for duplicate prevention, video title, description, tags, playlist, thumbnail metadata, and YouTube publish/analytics responses.
          </li>
          <li>
            <strong>OAuth Credentials:</strong> Isolated per-channel OAuth client ID, client secret, refresh token, and short-lived access token used strictly to authenticate with official Google/YouTube endpoints.
          </li>
          <li>
            <strong>Browser Local Storage (Standalone Upload Mode):</strong> When operating without the local backend API, staged upload history metadata (job IDs, titles, SHA-256 checksums, and publish statuses—never OAuth tokens) is persisted locally in your browser&apos;s <code>localStorage</code> under <code>nexus_vercel_upload_history_v1</code>.
          </li>
          <li>
            <strong>Planned Meta Integrations (Pending Setup):</strong> When Meta Business Login (Facebook Pages and Instagram Professional accounts) is configured by an administrator, NEXUS AI Studio stores isolated per-channel Meta Page/IG IDs and tokens using the same DPAPI / <code>0600</code> vault mechanism and supports signed deletion requests at <code>/api/meta/data-deletion</code>.
          </li>
        </ul>

        <h2>2. Google OAuth Scopes &amp; YouTube Integration</h2>
        <ul>
          <li><code>https://www.googleapis.com/auth/youtube.upload</code> — Used for human-approved private resumable uploads, custom thumbnail assignment, and metadata updates.</li>
          <li><code>https://www.googleapis.com/auth/youtube.readonly</code> — Used to verify the exact authorized channel ID and prevent cross-channel upload mismatches.</li>
          <li><code>https://www.googleapis.com/auth/yt-analytics.readonly</code> — Used to read verified channel and video analytics without synthetic metric fabrication.</li>
        </ul>
        <p>
          NEXUS AI Studio uses YouTube API Services subject to{" "}
          <a href="https://www.youtube.com/t/terms" target="_blank" rel="noopener noreferrer" style={{ color: "var(--accent-2)" }}>
            YouTube Terms of Service
          </a>{" "}
          and{" "}
          <a href="https://policies.google.com/privacy" target="_blank" rel="noopener noreferrer" style={{ color: "var(--accent-2)" }}>
            Google Privacy Policy
          </a>
          . Google user data is never sold or shared with third-party advertisers.
        </p>

        <h2>3. Token Storage &amp; Channel Isolation</h2>
        <p>
          Local Windows deployments isolate credentials into separate per-channel vault JSON files protected using Windows DPAPI (<code>CryptProtectData</code> scoped to the current OS user; POSIX hosts use owner-only <code>0600</code> file permissions). Hosted Vercel deployments read per-channel environment variables strictly on the server side and do not expose refresh or access tokens to browsers.
        </p>

        <h2>4. Retention, Revocation &amp; Deletion</h2>
        <p>
          Short-lived Google access tokens expire per Google policy (~1 hour); Google Testing-mode refresh tokens expire after 7 days; Production-mode tokens persist until revoked or unused for 6 months. You can disconnect channels in the Studio UI, revoke access anytime via{" "}
          <a href="https://myaccount.google.com/permissions" target="_blank" rel="noopener noreferrer" style={{ color: "var(--accent-2)" }}>
            Google Security Permissions
          </a>
          , or request full deletion via{" "}
          <a href="mailto:admin@knowledgestreamai.com" style={{ color: "var(--accent-2)" }}>
            admin@knowledgestreamai.com
          </a>
          .
        </p>
      </article>
    </main>
  );
}
