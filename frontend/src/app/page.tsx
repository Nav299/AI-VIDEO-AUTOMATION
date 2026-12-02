"use client";

import { useCallback, useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

interface JobSummary {
  id: string;
  title: string;
  mode: string;
  language: string;
  target_format: string;
  state: string;
  rendering_mode: string;
  approval_status: string;
  output_video_path?: string | null;
  thumbnail_path?: string | null;
  content_hash?: string | null;
  error_message?: string | null;
}

interface HardwareInfo {
  os: string;
  cpu_name: string;
  ram_total_gb: number;
  gpu_name: string;
  cuda_available: boolean;
  disk_free_gb: number;
  ffmpeg_available: boolean;
  local_fallback_active: boolean;
}

interface SecurityStatus {
  auto_publish_enabled: boolean;
  require_human_approval: boolean;
  daily_publish_limit: number;
  default_made_for_kids: boolean;
  default_synthetic_media_disclosure: boolean;
  credentials_configured: Record<string, boolean>;
}

interface AnalyticsSummary {
  total_jobs: number;
  total_api_cost_usd: number;
  publishing: {
    remaining_daily_quota: number;
    daily_limit: number;
    dry_run_validations_total: number;
  };
  provenance: {
    total_tracked_assets: number;
    non_commercial_assets: number;
    all_clear_for_commercial: boolean;
  };
}

export default function StudioDashboard() {
  const [hardware, setHardware] = useState<HardwareInfo | null>(null);
  const [security, setSecurity] = useState<SecurityStatus | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [selectedJob, setSelectedJob] = useState<Record<string, unknown> | null>(null);

  const [mode, setMode] = useState<"autonomous" | "user_prompt">("autonomous");
  const [language, setLanguage] = useState<"en" | "te" | "hi">("en");
  const [targetFormat, setTargetFormat] = useState<
    "youtube_short" | "youtube_long" | "instagram_reel" | "facebook_reel"
  >("youtube_short");
  const [userPrompt, setUserPrompt] = useState("");
  const [statusMsg, setStatusMsg] = useState<string>("");
  const [busy, setBusy] = useState(false);

  const refreshAll = useCallback(async () => {
    try {
      const [hwRes, secRes, anaRes, jobsRes] = await Promise.all([
        fetch(`${API_BASE}/api/system/hardware`),
        fetch(`${API_BASE}/api/security/status`),
        fetch(`${API_BASE}/api/analytics/summary`),
        fetch(`${API_BASE}/api/jobs`),
      ]);
      if (hwRes.ok) setHardware(await hwRes.json());
      if (secRes.ok) setSecurity(await secRes.json());
      if (anaRes.ok) setAnalytics(await anaRes.json());
      if (jobsRes.ok) setJobs(await jobsRes.json());
    } catch {
      setStatusMsg("Backend API not reachable on http://127.0.0.1:8000. Start FastAPI with uvicorn backend.main:app.");
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  async function handleCreateAndRun(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setStatusMsg("Creating and executing production job...");
    try {
      const res = await fetch(`${API_BASE}/api/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode,
          language,
          target_format: targetFormat,
          user_prompt: mode === "user_prompt" ? userPrompt : null,
          auto_run: true,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setStatusMsg(`Error: ${data.detail || "Failed to create job"}`);
      } else {
        setSelectedJob(data);
        setStatusMsg(`Job ${data.id} finished in state: ${data.state}`);
        await refreshAll();
      }
    } finally {
      setBusy(false);
    }
  }

  async function inspectJob(jobId: string) {
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}`);
    if (res.ok) setSelectedJob(await res.json());
  }

  async function approveJob(jobId: string) {
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reviewer: "studio_operator", notes: "Approved via dashboard" }),
    });
    const data = await res.json();
    setSelectedJob(data);
    await refreshAll();
  }

  async function dryRunPublish(jobId: string, platform: "youtube" | "instagram" | "facebook") {
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}/publish`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        platform,
        execute_live_api: false,
        made_for_kids: true,
        synthetic_media_disclosed: true,
      }),
    });
    const data = await res.json();
    setStatusMsg(`Publish (${platform}): ${data.status} ${data.error_message || ""}`);
    await refreshAll();
  }

  return (
    <main className="container">
      <header className="header">
        <div>
          <h1 style={{ margin: 0, fontSize: "1.6rem" }}>NEXUS AI Studio</h1>
          <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.9rem" }}>
            Autonomous Animated Children&apos;s Story Creation &amp; Compliant Publishing Control Center
          </p>
        </div>
        <div className="row">
          <span className="badge ok">Made-for-Kids Enforced</span>
          <span className="badge warn">
            Auto-Publish: {security?.auto_publish_enabled ? "ENABLED" : "DISABLED (Safe Default)"}
          </span>
          <button className="secondary" onClick={refreshAll}>
            Refresh
          </button>
        </div>
      </header>

      {statusMsg && (
        <div className="card" style={{ marginBottom: 16, borderColor: "var(--accent)" }}>
          <strong>Status:</strong> {statusMsg}
        </div>
      )}

      <section className="grid">
        <div className="card">
          <h2>New Story Production</h2>
          <form onSubmit={handleCreateAndRun}>
            <label>Story Mode</label>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as "autonomous" | "user_prompt")}
            >
              <option value="autonomous">Autonomous Topic Selection</option>
              <option value="user_prompt">User-Provided Story Prompt</option>
            </select>

            <label>Language</label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value as "en" | "te" | "hi")}
            >
              <option value="en">English (en)</option>
              <option value="te">Telugu (te)</option>
              <option value="hi">Hindi (hi)</option>
            </select>

            <label>Target Format</label>
            <select
              value={targetFormat}
              onChange={(e) =>
                setTargetFormat(
                  e.target.value as
                    | "youtube_short"
                    | "youtube_long"
                    | "instagram_reel"
                    | "facebook_reel"
                )
              }
            >
              <option value="youtube_short">YouTube Shorts (9:16)</option>
              <option value="youtube_long">YouTube Long-Form (16:9)</option>
              <option value="instagram_reel">Instagram Reels (9:16)</option>
              <option value="facebook_reel">Facebook Reels (9:16)</option>
            </select>

            {mode === "user_prompt" && (
              <>
                <label>Story Idea / Prompt</label>
                <textarea
                  rows={3}
                  placeholder="e.g. A shy little turtle learns to share seashells with river friends"
                  value={userPrompt}
                  onChange={(e) => setUserPrompt(e.target.value)}
                />
              </>
            )}

            <button type="submit" disabled={busy}>
              {busy ? "Producing..." : "Generate Story & Render Video"}
            </button>
          </form>
        </div>

        <div className="card">
          <h2>Hardware &amp; Rendering Mode</h2>
          {hardware ? (
            <div style={{ fontSize: "0.86rem", lineHeight: 1.7 }}>
              <div><strong>CPU:</strong> {hardware.cpu_name}</div>
              <div><strong>RAM:</strong> {hardware.ram_total_gb} GB | <strong>Disk Free:</strong> {hardware.disk_free_gb} GB</div>
              <div><strong>GPU:</strong> {hardware.gpu_name}</div>
              <div><strong>CUDA:</strong> {hardware.cuda_available ? "Available" : "Not Available"} | <strong>FFmpeg:</strong> {hardware.ffmpeg_available ? "Ready" : "Missing"}</div>
              <div style={{ marginTop: 8 }}>
                <span className="badge warn">
                  {hardware.local_fallback_active
                    ? "Mode: layered_2d_motion_fallback (Honest 2D Fallback)"
                    : "Mode: Local GPU Diffusion"}
                </span>
              </div>
            </div>
          ) : (
            <p style={{ color: "var(--muted)" }}>Connect FastAPI backend to load hardware audit.</p>
          )}
        </div>

        <div className="card">
          <h2>Compliance, Quota &amp; Cost</h2>
          {analytics && security ? (
            <div style={{ fontSize: "0.86rem", lineHeight: 1.7 }}>
              <div><strong>Total Jobs:</strong> {analytics.total_jobs}</div>
              <div><strong>Total API Spend:</strong> ${analytics.total_api_cost_usd.toFixed(4)}</div>
              <div><strong>Daily Quota Remaining:</strong> {analytics.publishing.remaining_daily_quota} / {analytics.publishing.daily_limit}</div>
              <div><strong>Tracked Assets:</strong> {analytics.provenance.total_tracked_assets} (Non-commercial: {analytics.provenance.non_commercial_assets})</div>
              <div><strong>Human Approval Gate:</strong> {security.require_human_approval ? "Required" : "Optional"}</div>
              <div><strong>Dry-Run Validations:</strong> {analytics.publishing.dry_run_validations_total}</div>
            </div>
          ) : (
            <p style={{ color: "var(--muted)" }}>Loading studio metrics...</p>
          )}
        </div>
      </section>

      <section className="card" style={{ marginBottom: 20 }}>
        <h2>Production Queue</h2>
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Lang</th>
              <th>Format</th>
              <th>State</th>
              <th>Rendering Mode</th>
              <th>Approval</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((job) => (
              <tr key={job.id}>
                <td>{job.title}</td>
                <td>{job.language.toUpperCase()}</td>
                <td>{job.target_format}</td>
                <td><span className="badge">{job.state}</span></td>
                <td>{job.rendering_mode}</td>
                <td>{job.approval_status}</td>
                <td className="row">
                  <button className="secondary" onClick={() => inspectJob(job.id)}>
                    Inspect
                  </button>
                  {job.state === "READY_FOR_REVIEW" && (
                    <button onClick={() => approveJob(job.id)}>Approve</button>
                  )}
                  {job.approval_status === "approved" && (
                    <button className="secondary" onClick={() => dryRunPublish(job.id, "youtube")}>
                      Dry-Run YT
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {jobs.length === 0 && (
              <tr>
                <td colSpan={7} style={{ color: "var(--muted)" }}>
                  No production jobs yet. Create a story above to run the full pipeline.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      {selectedJob && (
        <section className="card">
          <h2>Job Inspector &amp; Structured Storyboard JSON</h2>
          <pre>{JSON.stringify(selectedJob, null, 2)}</pre>
        </section>
      )}
    </main>
  );
}
