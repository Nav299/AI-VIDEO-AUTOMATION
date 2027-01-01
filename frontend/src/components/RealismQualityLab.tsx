"use client";

import { useCallback, useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

interface VoiceEngineInfo {
  engine_id: string;
  model_id: string;
  license: string;
  commercial_ok: boolean;
  languages: string[];
  runtime: string;
  status: string;
  notes: string;
}

interface ChannelPilotSummary {
  channel_id: string;
  channel_slug: string;
  channel_name: string;
  episode_id: string | null;
  episode_title: string;
  approval_status: string;
  status: string;
  selected_voice_engine: string;
  has_baseline_video: boolean;
  baseline_video_url: string | null;
  upgraded_video_url: string | null;
  baseline_audio_url: string | null;
  upgraded_audio_url: string | null;
  contact_sheet_url: string | null;
  pilot_sha256: string | null;
  realism_report: Record<string, unknown> | null;
  quality_summary: { overall_passed?: boolean; blockers?: string[] };
  director_policy: Record<string, unknown>;
}

interface RealismOverview {
  voice_engines: VoiceEngineInfo[];
  local_voice_ab: {
    before_url: string | null;
    after_url: string | null;
    before_metrics: Record<string, unknown> | null;
    after_metrics: Record<string, unknown> | null;
  };
  gpu_voice_benchmark: Record<string, unknown> | null;
  gpu_video_plates: Array<Record<string, unknown>> | null;
  two_speaker_lipsync_proof: {
    report: Record<string, unknown> | null;
    video_url: string | null;
    grid_url: string | null;
    honest_capability: Record<string, unknown>;
  };
  channel_pilots: ChannelPilotSummary[];
  beyond_reality_paused?: boolean;
  nexus_cinema_paused?: boolean;
  auto_publish_enabled: boolean;
  expenditure_inr: number;
}

export default function RealismQualityLab({ onStatusUpdate }: { onStatusUpdate?: (msg: string) => void }) {
  const [data, setData] = useState<RealismOverview | null>(null);
  const [selectedSlug, setSelectedSlug] = useState<string>("origins_uncovered");
  const [kabirLine, setKabirLine] = useState<string>("[sigh] Wait... why is your coffee still warm on this table, Meera?");
  const [meeraLine, setMeeraLine] = useState<string>("Because... I came back ten minutes after you walked out.");
  const [retryScenesInput, setRetryScenesInput] = useState<string>("1");
  const [busy, setBusy] = useState<boolean>(false);
  const [msg, setMsg] = useState<string>("");
  const [audioBust, setAudioBust] = useState<number>(1);

  const reportMsg = (s: string) => {
    setMsg(s);
    if (onStatusUpdate) onStatusUpdate(s);
  };

  const loadOverview = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/realism/overview`);
      if (res.ok) {
        setData(await res.json());
      }
    } catch {
      // backend might be restarting cleanly
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  async function adminToken(): Promise<string> {
    const r = await fetch(`${API_BASE}/api/security/session-token`);
    const j = await r.json();
    return String(j.admin_token || "");
  }

  async function handleRunVoiceAB() {
    setBusy(true);
    reportMsg("Synthesizing before (Piper baseline) vs after (Kokoro Expressive blend + breath + -16 LUFS)...");
    try {
      const res = await fetch(`${API_BASE}/api/realism/voice-benchmark`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kabir_line: kabirLine, meera_line: meeraLine }),
      });
      if (res.ok) {
        setAudioBust((b) => b + 1);
        await loadOverview();
        reportMsg("Generated fresh playable Before & After human voice samples.");
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleSelectVoiceEngine(channelId: string, engineId: string) {
    setBusy(true);
    try {
      const tok = await adminToken();
      const res = await fetch(`${API_BASE}/api/realism/channels/${channelId}/select-voice-engine`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Nexus-Admin-Token": tok },
        body: JSON.stringify({ engine_id: engineId }),
      });
      if (res.ok) {
        await loadOverview();
        reportMsg(`Updated commercial voice engine to '${engineId}'.`);
      } else {
        const d = await res.json();
        reportMsg(`Engine change rejected: ${d.detail || res.statusText}`);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleInspectEpisode(epId: string) {
    setBusy(true);
    reportMsg("Running 12-dimension Realism Inspector...");
    try {
      const res = await fetch(`${API_BASE}/api/realism/episodes/${epId}/inspect`, { method: "POST" });
      if (res.ok) {
        await loadOverview();
        reportMsg("Realism inspection updated cleanly.");
      } else {
        const d = await res.json();
        reportMsg(`Inspection error: ${d.detail || res.statusText}`);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleSelectiveRetry(epId: string) {
    setBusy(true);
    try {
      const tok = await adminToken();
      const indices = retryScenesInput
        .split(",")
        .map((x) => Number(x.trim()))
        .filter((n) => Number.isFinite(n) && n >= 1);
      const res = await fetch(`${API_BASE}/api/realism/episodes/${epId}/regenerate-scenes`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Nexus-Admin-Token": tok },
        body: JSON.stringify({ scene_indices: indices.length ? indices : [1], reason: "lab_selective_retry" }),
      });
      const d = await res.json();
      if (res.ok) {
        await loadOverview();
        reportMsg(`Queued selective scene retry for scene(s) ${d.queued_scene_indices.join(", ")} (Budget used: ${d.retry_budget.retries_used}/${d.retry_budget.max_retries_per_episode}).`);
      } else {
        reportMsg(`Retry blocked: ${d.detail || res.statusText}`);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleHumanApprove(epId: string, expectedSha: string | null, approved: boolean) {
    setBusy(true);
    try {
      const tok = await adminToken();
      const res = await fetch(`${API_BASE}/api/episodes/${epId}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Nexus-Admin-Token": tok },
        body: JSON.stringify({
          approved,
          approved_by: "Naveen Roman",
          expected_video_sha256: expectedSha,
          notes: approved ? "Approved in Realism & Quality Lab" : "Needs further realism revision",
        }),
      });
      const d = await res.json();
      if (res.ok) {
        await loadOverview();
        reportMsg(approved ? "Human approval saved for exact SHA-256 revision." : "Marked episode rejected / pending review.");
      } else {
        reportMsg(`Approval failed: ${d.detail || res.statusText}`);
      }
    } finally {
      setBusy(false);
    }
  }

  if (!data) {
    return <div className="card" style={{ padding: 14, background: "#091224" }}>Loading Realism &amp; Quality Lab telemetry...</div>;
  }

  const activePilot = data.channel_pilots.find((p) => p.channel_slug === selectedSlug) || data.channel_pilots[0];
  const rr = (activePilot?.realism_report || {}) as Record<string, unknown>;
  const dimScores = (rr.dimension_scores || {}) as Record<string, number>;
  const checkStatuses = (rr.check_statuses || {}) as Record<string, string>;
  const defects = (rr.defects || []) as string[];
  const retryBudget = (rr.free_compute_retry_budget || {}) as Record<string, unknown>;
  const resDisc = (rr.resolution_disclosure || {}) as Record<string, unknown>;
  const gpuCands = ((data.gpu_voice_benchmark?.candidates || []) as Array<Record<string, unknown>>);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="card" style={{ background: "#091224", padding: 14, borderColor: "#0284c7" }}>
        <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
          <div>
            <h3 style={{ margin: 0 }}>8. Realism &amp; Quality Lab (Voice A/B, Neural Lip-Sync, 12-Dim Inspector)</h3>
            <div style={{ fontSize: "0.75rem", color: "#94a3b8", marginTop: 3 }}>
              Total Spend: <strong>₹{data.expenditure_inr}</strong> • NEXUS Cinema: <strong>{data.nexus_cinema_paused ?? true ? "PAUSED (Preserved)" : "ACTIVE"}</strong> • Beyond Reality: <strong>{data.beyond_reality_paused ? "PAUSED" : "ACTIVE"}</strong> • Auto-Publish: <strong>{data.auto_publish_enabled ? "ON" : "DISABLED"}</strong>
            </div>
          </div>
          <button type="button" onClick={loadOverview} disabled={busy}>Refresh Lab Metrics</button>
        </div>
        {msg && <div style={{ marginTop: 8, fontSize: "0.78rem", color: "#34D399" }}>{msg}</div>}
      </div>

      {/* SECTION A: BEFORE VS AFTER VOICE PLAYBACK & GPU BENCHMARK */}
      <div className="card" style={{ background: "#091224", padding: 14 }}>
        <h4 style={{ marginTop: 0 }}>Old Baseline Voice vs Upgraded Human Voice Playback</h4>
        <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 10 }}>
          <div>
            <label style={{ fontSize: "0.72rem", color: "#94a3b8" }}>Kabir Line (Acting Markers Supported)</label>
            <input value={kabirLine} onChange={(e) => setKabirLine(e.target.value)} />
          </div>
          <div>
            <label style={{ fontSize: "0.72rem", color: "#94a3b8" }}>Meera Response</label>
            <input value={meeraLine} onChange={(e) => setMeeraLine(e.target.value)} />
          </div>
        </div>
        <button type="button" onClick={handleRunVoiceAB} disabled={busy} style={{ marginBottom: 10 }}>
          Generate Before/After Comparison Audio
        </button>

        <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <div className="card" style={{ padding: 10, background: "#0d172e" }}>
            <strong style={{ fontSize: "0.8rem", color: "#F59E0B" }}>BEFORE: Legacy Piper Raw Baseline</strong>
            {data.local_voice_ab.before_url && (
              <audio key={`vb-${audioBust}`} controls style={{ width: "100%", marginTop: 6 }} src={`${API_BASE}${data.local_voice_ab.before_url}?t=${audioBust}`} />
            )}
            <pre style={{ fontSize: "0.7rem", color: "#94a3b8", marginTop: 6, whiteSpace: "pre-wrap" }}>
              {JSON.stringify(data.local_voice_ab.before_metrics, null, 2)}
            </pre>
          </div>
          <div className="card" style={{ padding: 10, background: "#0d172e", borderColor: "#10B981" }}>
            <strong style={{ fontSize: "0.8rem", color: "#34D399" }}>AFTER: Upgraded Kokoro Expressive Blends + Room Tone (-16 LUFS)</strong>
            {data.local_voice_ab.after_url && (
              <audio key={`va-${audioBust}`} controls style={{ width: "100%", marginTop: 6 }} src={`${API_BASE}${data.local_voice_ab.after_url}?t=${audioBust}`} />
            )}
            <pre style={{ fontSize: "0.7rem", color: "#cbd5e1", marginTop: 6, whiteSpace: "pre-wrap" }}>
              {JSON.stringify(data.local_voice_ab.after_metrics, null, 2)}
            </pre>
          </div>
        </div>

        {/* Commercial Voice Engine Evaluation & GPU T4 Samples */}
        {gpuCands.length > 0 && (
          <div style={{ marginTop: 12 }}>
            <strong style={{ fontSize: "0.78rem", color: "#38BDF8" }}>Kaggle T4 GPU Voice Benchmarks &amp; Playable Samples</strong>
            <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 10, marginTop: 6 }}>
              {gpuCands.map((c, idx) => {
                const files = (c.files || []) as Array<{ file: string; speaker: string; dur_s: number; infer_s: number }>;
                return (
                  <div key={idx} className="card" style={{ padding: 10, background: "#0d172e", fontSize: "0.74rem" }}>
                    <div><strong>{String(c.model_id)}</strong> <span className={`badge ${c.succeeded ? "ok" : "warn"}`}>{c.succeeded ? String(c.license) : "FAILED/SKIPPED"}</span></div>
                    <div style={{ color: "#94a3b8", marginTop: 3 }}>
                      Load: {String(c.load_s ?? "-")}s • Infer: {String(c.total_infer_s ?? "-")}s • Peak VRAM: {String(c.peak_vram_gb ?? "-")} GB
                    </div>
                    {files.slice(0, 2).map((f) => (
                      <div key={f.file} style={{ marginTop: 6 }}>
                        <div style={{ fontSize: "0.7rem" }}>{f.speaker} ({f.dur_s}s):</div>
                        <audio controls style={{ width: "100%", height: 30 }} src={`${API_BASE}/api/realism/gpu-audio/${f.file}`} />
                      </div>
                    ))}
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* SECTION B: 2-SPEAKER GENUINE NEURAL LIP-SYNC PROOF */}
      <div className="card" style={{ background: "#091224", padding: 14 }}>
        <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
          <h4 style={{ margin: 0 }}>Genuine 2-Speaker Neural Lip-Sync Proof (Speaker Mouth vs Silent Listener)</h4>
          <span className={`badge ${data.two_speaker_lipsync_proof.video_url ? "ok" : "warn"}`}>
            {data.two_speaker_lipsync_proof.video_url ? "NEURAL LIP-SYNC VERIFIED ON GPU" : "AWAITING KAGGLE LIP-SYNC ARTIFACT"}
          </span>
        </div>
        <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 10 }}>
          <div>
            {data.two_speaker_lipsync_proof.video_url ? (
              <video controls style={{ width: "100%", borderRadius: 8, background: "#000" }} src={`${API_BASE}${data.two_speaker_lipsync_proof.video_url}`} />
            ) : (
              <div style={{ padding: 20, background: "#0d172e", borderRadius: 8, fontSize: "0.76rem", color: "#94a3b8" }}>
                2-Speaker MuseTalk / LatentSync proof video is rendering cleanly on Kaggle Free T4...
              </div>
            )}
          </div>
          <div style={{ fontSize: "0.74rem", color: "#cbd5e1" }}>
            {data.two_speaker_lipsync_proof.grid_url && (
              <img src={`${API_BASE}${data.two_speaker_lipsync_proof.grid_url}`} alt="4-Turn Mouth Grid" style={{ width: "100%", borderRadius: 8, marginBottom: 8 }} />
            )}
            <pre style={{ whiteSpace: "pre-wrap", fontSize: "0.7rem", background: "#0d172e", padding: 8, borderRadius: 6 }}>
              {JSON.stringify(data.two_speaker_lipsync_proof.report || data.two_speaker_lipsync_proof.honest_capability, null, 2)}
            </pre>
          </div>
        </div>
      </div>

      {/* SECTION C: CHANNEL A/B ORIGINAL VS UPGRADED VIDEO + VOICE SELECTOR + 12-DIM INSPECTOR */}
      <div className="card" style={{ background: "#091224", padding: 14 }}>
        <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
          <h4 style={{ margin: 0 }}>Original vs Upgraded Pilot Comparison, Consistency &amp; Human Approval</h4>
          <select value={selectedSlug} onChange={(e) => setSelectedSlug(e.target.value)} style={{ width: 240 }}>
            {data.channel_pilots.map((cp) => (
              <option key={cp.channel_slug} value={cp.channel_slug}>{cp.channel_name} ({cp.status})</option>
            ))}
          </select>
        </div>

        {activePilot && (
          <>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 12 }}>
              <div className="card" style={{ padding: 10, background: "#0d172e" }}>
                <strong style={{ fontSize: "0.78rem", color: "#F59E0B" }}>ORIGINAL BASELINE VIDEO (Preserved Rollback)</strong>
                {activePilot.baseline_video_url ? (
                  <video controls style={{ width: "100%", maxHeight: 360, marginTop: 6, borderRadius: 8, background: "#000" }} src={`${API_BASE}${activePilot.baseline_video_url}`} />
                ) : (
                  <div style={{ padding: 14, color: "#94a3b8", fontSize: "0.74rem" }}>Baseline snapshot created right before upgrade runs.</div>
                )}
              </div>
              <div className="card" style={{ padding: 10, background: "#0d172e", borderColor: "#0EA5E9" }}>
                <strong style={{ fontSize: "0.78rem", color: "#38BDF8" }}>UPGRADED MASTER VIDEO ({activePilot.approval_status})</strong>
                {activePilot.upgraded_video_url && (
                  <video controls key={`${activePilot.episode_id}-${activePilot.pilot_sha256 || "cur"}`} style={{ width: "100%", maxHeight: 360, marginTop: 6, borderRadius: 8, background: "#000" }} src={`${API_BASE}${activePilot.upgraded_video_url}?v=${(activePilot.pilot_sha256 || "cur").slice(0, 10)}`} />
                )}
              </div>
            </div>

            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 12 }}>
              <div className="card" style={{ padding: 10, background: "#0d172e", fontSize: "0.76rem" }}>
                <strong>Voice Engine Routing &amp; Controls</strong>
                <div style={{ marginTop: 6 }}>
                  <label style={{ fontSize: "0.72rem", color: "#94a3b8" }}>Selected Commercial Voice Engine</label>
                  <select
                    value={activePilot.selected_voice_engine}
                    disabled={busy}
                    onChange={(e) => handleSelectVoiceEngine(activePilot.channel_id, e.target.value)}
                  >
                    {data.voice_engines.filter((v) => v.commercial_ok).map((v) => (
                      <option key={v.engine_id} value={v.engine_id}>{v.model_id} [{v.license}]</option>
                    ))}
                  </select>
                </div>
                {activePilot.episode_id && (
                  <div className="row" style={{ gap: 6, marginTop: 10, flexWrap: "wrap" }}>
                    <button type="button" onClick={() => handleInspectEpisode(activePilot.episode_id!)} disabled={busy}>
                      Run 12-Dim Realism Inspector
                    </button>
                    <input
                      value={retryScenesInput}
                      onChange={(e) => setRetryScenesInput(e.target.value)}
                      style={{ width: 90 }}
                      title="Comma-separated scene numbers to retry selectively"
                    />
                    <button type="button" className="secondary" onClick={() => handleSelectiveRetry(activePilot.episode_id!)} disabled={busy}>
                      Regenerate Scene(s) ({String(retryBudget.retries_used ?? 0)}/{String(retryBudget.max_retries_per_episode ?? 3)})
                    </button>
                  </div>
                )}
                {activePilot.episode_id && (
                  <div className="row" style={{ gap: 6, marginTop: 10 }}>
                    <button type="button" onClick={() => handleHumanApprove(activePilot.episode_id!, activePilot.pilot_sha256, true)} disabled={busy}>
                      Human Approve Ep 1
                    </button>
                    <button type="button" className="danger" onClick={() => handleHumanApprove(activePilot.episode_id!, activePilot.pilot_sha256, false)} disabled={busy}>
                      Reject / Hold
                    </button>
                  </div>
                )}
              </div>

              <div className="card" style={{ padding: 10, background: "#0d172e", fontSize: "0.75rem" }}>
                <strong>12-Dimension Realism Scorecard &amp; Defects</strong>
                {Object.keys(dimScores).length > 0 ? (
                  <div style={{ marginTop: 6 }}>
                    <div>
                      <strong>Overall:</strong> {String(rr.overall_realism_score ?? "-")}/10 •{" "}
                      <strong>Native Res:</strong> {String(resDisc.native_generation_resolution ?? "480x832")} →{" "}
                      <strong>Delivery:</strong> {String(resDisc.delivery_upscaled_resolution ?? "1080x1920")}
                    </div>
                    <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 4, marginTop: 6 }}>
                      {Object.entries(dimScores).map(([k, v]) => {
                        const st = checkStatuses[k];
                        const color = st === "not_checked" || st === "not_applicable" ? "#94A3B8" : (v >= 7.5 && st !== "failed" ? "#34D399" : "#FBBF24");
                        return (
                          <div key={k} style={{ color }}>
                            {k}: <strong>{st === "not_checked" || st === "not_applicable" ? st : `${v}/10`}</strong>
                            {st && st !== "not_checked" && st !== "not_applicable" ? ` (${st})` : ""}
                          </div>
                        );
                      })}
                    </div>
                    {defects.length > 0 && (
                      <ul style={{ margin: "6px 0 0", paddingLeft: 16, color: "#FCA5A5" }}>
                        {defects.map((d, i) => <li key={i}>{d}</li>)}
                      </ul>
                    )}
                  </div>
                ) : (
                  <div style={{ color: "#94a3b8", marginTop: 6 }}>Click &quot;Run 12-Dim Realism Inspector&quot; to audit all 12 metrics.</div>
                )}
              </div>
            </div>

            {activePilot.contact_sheet_url && (
              <div className="card" style={{ padding: 10, background: "#0d172e" }}>
                <strong style={{ fontSize: "0.78rem" }}>Character Consistency &amp; Scene Strip Preview</strong>
                <img src={`${API_BASE}${activePilot.contact_sheet_url}`} alt="Contact sheet" style={{ width: "100%", maxHeight: 360, objectFit: "contain", marginTop: 6, borderRadius: 8 }} />
              </div>
            )}
          </>
        )}
      </div>

      {/* SECTION D: COMMERCIAL RIGHTS MATRIX */}
      <div className="card" style={{ background: "#091224", padding: 14 }}>
        <h4 style={{ marginTop: 0 }}>Commercial License &amp; Checkpoint Rights Table (Strict ₹0 Policy)</h4>
        <table style={{ width: "100%", fontSize: "0.74rem", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ textAlign: "left", borderBottom: "1px solid #1e293b", color: "#94a3b8" }}>
              <th>Model / Engine</th>
              <th>License</th>
              <th>Commercial Status</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            {data.voice_engines.map((ve) => (
              <tr key={ve.engine_id} style={{ borderBottom: "1px solid #142038" }}>
                <td><code>{ve.model_id}</code></td>
                <td>{ve.license}</td>
                <td><span className={`badge ${ve.commercial_ok ? "ok" : "err"}`}>{ve.commercial_ok ? "PERMITTED" : "BLOCKED"}</span></td>
                <td style={{ color: "#94a3b8" }}>{ve.notes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
