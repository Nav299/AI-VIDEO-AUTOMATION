import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Terms of Service — NEXUS AI Studio & KnowledgeStream AI",
  description:
    "Terms of Service for using NEXUS AI Studio creator automation and official API publishing tools.",
};

export default function NexusTermsPage() {
  return (
    <main className="container" style={{ maxWidth: 920 }}>
      <header className="header">
        <div>
          <h1 style={{ margin: 0, fontSize: "1.5rem" }}>Terms of Service — NEXUS AI Studio</h1>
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
          <Link href="/privacy-policy" style={{ textDecoration: "none" }}>
            <button type="button" className="secondary">Privacy Policy →</button>
          </Link>
        </div>
      </header>

      <article className="card" style={{ lineHeight: 1.68, fontSize: "0.94rem" }}>
        <h2>1. Authorized Creator Use</h2>
        <p>
          By using NEXUS AI Studio or connecting YouTube/social accounts, you agree to these Terms and our{" "}
          <Link href="/privacy-policy" style={{ color: "var(--accent-2)" }}>
            Privacy Policy
          </Link>
          . You confirm that you are authorized to manage every channel you connect.
        </p>

        <h2>2. Human-Approval Publishing &amp; YouTube Terms</h2>
        <p>
          YouTube integrations operate under the{" "}
          <a href="https://www.youtube.com/t/terms" target="_blank" rel="noopener noreferrer" style={{ color: "var(--accent-2)" }}>
            YouTube Terms of Service
          </a>
          . NEXUS AI Studio enforces explicit human review before initiating uploads and locks automated visibility to <code>private</code> unless separately authorized. Creators remain responsible for copyright clearance, accurate <code>madeForKids</code> flags, and synthetic media disclosures.
        </p>

        <h2>3. Availability &amp; External API Limits</h2>
        <p>
          The service is provided as-is. Upload quotas, verification status, token lifetimes, and platform policies are controlled by external providers (Google/YouTube and Meta).
        </p>

        <h2>4. Contact &amp; Termination</h2>
        <p>
          You may revoke OAuth permissions at any time or contact{" "}
          <a href="mailto:admin@knowledgestreamai.com" style={{ color: "var(--accent-2)" }}>
            admin@knowledgestreamai.com
          </a>{" "}
          to request deletion or support.
        </p>
      </article>
    </main>
  );
}
