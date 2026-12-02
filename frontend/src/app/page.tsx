"use client";

import { useCallback, useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

interface ScenePlan {
  scene_number: number;
  title: string;
  duration_seconds: number;
  camera_motion: string;
  forest_backdrop: string;
  character_action: string;
  expression: string;
  narration_text: string;
}

interface StoryPlan {
  title: string;
  logline: string;
  moral_lesson: string;
  total_duration_seconds: number;
  generation_mode?: string;
  llm_blocker_reason?: string | null;
  scenes: ScenePlan[];
}

interface JobDetail {
  id: string;
  title: string;
  mode: string;
  language: string;
  target_format: string;
  user_prompt?: string | null;
  state: string;
  rendering_mode: string;
  approval_status: string;
  approved_by?: string | null;
  output_video_path?: string | null;
  thumbnail_path?: string | null;
  contact_sheet_path?: string | null;
  narration_wav_path?: string | null;
  captions_srt_path?: string | null;
  content_hash?: string | null;
  error_message?: string | null;
  generation_logs?: string[];
  state_history?: Array<{ from: string; to: string; note: string; timestamp: string }>;
  story_plan?: StoryPlan | null;
  render_manifest?: Record<string, unknown> | null;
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
  const [jobs, setJobs] = useState<JobDetail[]>([]);
  const [selectedJob, setSelectedJob] = useState<JobDetail | null>(null);

  const [mode, setMode] = useState<"autonomous" | "user_prompt">("user_prompt");
  const [language, setLanguage] = useState<"en" | "te" | "hi">("en");
  const [targetFormat, setTargetFormat] = useState<
    "youtube_short" | "youtube_long" | "instagram_reel" | "facebook_reel"
  >("youtube_short");
  const [userPrompt, setUserPrompt] = useState("The Little Rabbit and the Lost Elephant");
  const [allowDuplicate, setAllowDuplicate] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");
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
      if (jobsRes.ok) {
        const list: JobDetail[] = await jobsRes.json();
        setJobs(list);
      }
      setErrorMsg("");
    } catch {
      setErrorMsg("Backend API not reachable on http://127.0.0.1:8000. Start FastAPI first.");
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  async function inspectJob(jobId: string) {
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}`);
    if (res.ok) {
      setSelectedJob(await res.json());
    }
  }

  async function handleCreateAndRun(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("Step 1/2: Creating production job...");
    try {
      const createRes = await fetch(`${API_BASE}/api/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode,
          language,
          target_format: targetFormat,
          user_prompt: mode === "user_prompt" ? userPrompt : null,
          auto_run: false,
          allow_duplicate: allowDuplicate,
        }),
      });
      const created = await createRes.json();
      if (!createRes.ok) {
        setErrorMsg(created.detail || "Failed to create job.");
        setStatusMsg("");
        return;
      }

      setSelectedJob(created);
      setStatusMsg(
        `Step 2/2: Running story brain, Piper TTS narration, 2D layered animation & FFmpeg render for job ${created.id.slice(0, 8)}...`
      );

      const runRes = await fetch(`${API_BASE}/api/jobs/${created.id}/run`, {
        method: "POST",
      });
      const completed = await runRes.json();
      if (!runRes.ok) {
        setErrorMsg(completed.detail || "Pipeline execution failed.");
      } else {
        setSelectedJob(completed);
        setStatusMsg(
          `Job ${completed.id.slice(0, 8)} completed in state: ${completed.state} (${completed.rendering_mode})`
        );
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function approveJob(jobId: string) {
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reviewer: "studio_operator", notes: "Approved via dashboard" }),
    });
    const data = await res.json();
    if (res.ok) {
      setSelectedJob(data);
      setStatusMsg(`Job ${jobId.slice(0, 8)} approved.`);
    } else {
      setErrorMsg(data.detail || "Approval failed.");
    }
    await refreshAll();
  }

  async function rejectJob(jobId: string) {
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}/reject`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reviewer: "studio_operator", notes: "Rejected via dashboard review" }),
    });
    const data = await res.json();
    if (res.ok) {
      setSelectedJob(data);
      setStatusMsg(`Job ${jobId.slice(0, 8)} rejected.`);
    } else {
      setErrorMsg(data.detail || "Rejection failed.");
    }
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
    setStatusMsg(`Publish dry-run (${platform}): ${data.status} ${data.error_message || ""}`);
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
            Public Auto-Publish: {security?.auto_publish_enabled ? "ENABLED" : "DISABLED (Safe Default)"}
          </span>
          <button className="secondary" onClick={refreshAll}>
            Refresh
          </button>
        </div>
      </header>

      {statusMsg && (
        <div className="card" style={{ marginBottom: 16, borderColor: "var(--ok)" }}>
          <strong>Status:</strong> {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div className="card" style={{ marginBottom: 16, borderColor: "var(--err)" }}>
          <strong>Error:</strong> {errorMsg}
        </div>
      )}

      <section className="grid">
        <div className="card">
          <h2>New Story Production</h2>
          <form onSubmit={handleCreateAndRun}>
            <label htmlFor="story-mode">Story Mode</label>
            <select
              id="story-mode"
              value={mode}
              onChange={(e) => setMode(e.target.value as "autonomous" | "user_prompt")}
            >
              <option value="user_prompt">User-Provided Story Prompt</option>
              <option value="autonomous">Autonomous Topic Selection</option>
            </select>

            <label htmlFor="story-lang">Language</label>
            <select
              id="story-lang"
              value={language}
              onChange={(e) => setLanguage(e.target.value as "en" | "te" | "hi")}
            >
              <option value="en">English (en) — Piper Public Domain TTS</option>
              <option value="te">Telugu (te) — Interface Ready</option>
              <option value="hi">Hindi (hi) — Interface Ready</option>
            </select>

            <label htmlFor="story-format">Target Format</label>
            <select
              id="story-format"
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
              <option value="youtube_short">YouTube Shorts (1080×1920)</option>
              <option value="youtube_long">YouTube Long-Form (1920×1080)</option>
              <option value="instagram_reel">Instagram Reels (1080×1920)</option>
              <option value="facebook_reel">Facebook Reels (1080×1920)</option>
            </select>

            {mode === "user_prompt" && (
              <>
                <label htmlFor="story-prompt">Story Title / Idea</label>
                <textarea
                  id="story-prompt"
                  rows={3}
                  value={userPrompt}
                  onChange={(e) => setUserPrompt(e.target.value)}
                />
                <label style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
                  <input
                    type="checkbox"
                    checked={allowDuplicate}
                    onChange={(e) => setAllowDuplicate(e.target.checked)}
                    style={{ width: "auto", margin: 0 }}
                  />
                  Allow regenerating an existing prompt
                </label>
              </>
            )}

            <button type="submit" disabled={busy}>
              {busy ? "Rendering Story Video..." : "Generate Story & Render Video"}
            </button>
          </form>
        </div>

        <div className="card">
          <h2>Hardware &amp; Pipeline Engine</h2>
          {hardware ? (
            <div style={{ fontSize: "0.86rem", lineHeight: 1.7 }}>
              <div><strong>CPU:</strong> {hardware.cpu_name}</div>
              <div><strong>RAM:</strong> {hardware.ram_total_gb} GB | <strong>Disk Free:</strong> {hardware.disk_free_gb} GB</div>
              <div><strong>GPU:</strong> {hardware.gpu_name}</div>
              <div><strong>CUDA:</strong> {hardware.cuda_available ? "Available" : "Not Available"} | <strong>FFmpeg:</strong> {hardware.ffmpeg_available ? "Ready" : "Missing"}</div>
              <div style={{ marginTop: 8 }}>
                <span className="badge warn">
                  Visual: procedural_layered_2d_animation (Not Neural Video)
                </span>
              </div>
            </div>
          ) : (
            <p style={{ color: "var(--muted)" }}>Loading hardware profile...</p>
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
            <p style={{ color: "var(--muted)" }}>Loading metrics...</p>
          )}
        </div>
      </section>

      <section className="card" style={{ marginBottom: 20 }}>
        <h2>Production Jobs</h2>
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Lang</th>
              <th>Format</th>
              <th>State</th>
              <th>Engine Mode</th>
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
                    <>
                      <button onClick={() => approveJob(job.id)}>Approve</button>
                      <button className="danger" onClick={() => rejectJob(job.id)}>Reject</button>
                    </>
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
                  No production jobs yet. Submit a story above to run the full pipeline.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      {selectedJob && (
        <section className="card">
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
            <h2 style={{ margin: 0 }}>{selectedJob.title} ({selectedJob.state})</h2>
            <div className="row">
              {selectedJob.output_video_path && (
                <a href={`${API_BASE}/api/jobs/${selectedJob.id}/video?download=1`} download>
                  <button className="secondary">Download MP4</button>
                </a>
              )}
              {selectedJob.captions_srt_path && (
                <a href={`${API_BASE}/api/jobs/${selectedJob.id}/captions`} download>
                  <button className="secondary">Download SRT</button>
                </a>
              )}
              {selectedJob.narration_wav_path && (
                <a href={`${API_BASE}/api/jobs/${selectedJob.id}/narration`} download>
                  <button className="secondary">Download WAV</button>
                </a>
              )}
            </div>
          </div>

          {selectedJob.story_plan?.llm_blocker_reason && (
            <div style={{ marginBottom: 12, color: "var(--warn)", fontSize: "0.84rem" }}>
              <strong>Content Brain Mode:</strong> {selectedJob.story_plan.generation_mode} — {selectedJob.story_plan.llm_blocker_reason}
            </div>
          )}

          {selectedJob.output_video_path && (
            <div className="grid" style={{ marginBottom: 16 }}>
              <div>
                <label>Rendered Video Playback (1080×1920)</label>
                <video
                  key={selectedJob.id}
                  controls
                  style={{ width: "100%", maxHeight: 480, borderRadius: 8, background: "#000" }}
                  src={`${API_BASE}/api/jobs/${selectedJob.id}/video`}
                />
              </div>
              {selectedJob.thumbnail_path && (
                <div>
                  <label>Generated Thumbnail</label>
                  <img
                    alt="Story thumbnail"
                    src={`${API_BASE}/api/jobs/${selectedJob.id}/thumbnail`}
                    style={{ width: "100%", maxHeight: 480, objectFit: "contain", borderRadius: 8 }}
                  />
                </div>
              )}
            </div>
          )}

          {selectedJob.story_plan?.scenes && (
            <div style={{ marginBottom: 16 }}>
              <h3>8-Scene Storyboard ({selectedJob.story_plan.total_duration_seconds}s)</h3>
              <table>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Scene</th>
                    <th>Duration</th>
                    <th>Action / Expression</th>
                    <th>Backdrop</th>
                    <th>Narration</th>
                  </tr>
                </thead>
                <tbody>
                  {selectedJob.story_plan.scenes.map((sc) => (
                    <tr key={sc.scene_number}>
                      <td>{sc.scene_number}</td>
                      <td>{sc.title}</td>
                      <td>{sc.duration_seconds}s</td>
                      <td>{sc.character_action} / {sc.expression}</td>
                      <td>{sc.forest_backdrop}</td>
                      <td>{sc.narration_text}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="grid">
            <div>
              <h3>Generation Logs</h3>
              <pre>{(selectedJob.generation_logs || []).join("\n") || "No logs yet."}</pre>
            </div>
            <div>
              <h3>State Transitions &amp; Render Manifest</h3>
              <pre>{JSON.stringify({ state_history: selectedJob.state_history, render_manifest: selectedJob.render_manifest }, null, 2)}</pre>
            </div>
          </div>
        </section>
      )}
    </main>
  );
}
