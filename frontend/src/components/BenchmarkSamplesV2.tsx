"use client";

import { useCallback, useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

interface BenchProbe {
  width?: number;
  height?: number;
  r_frame_rate?: string;
  nb_frames?: string;
}

interface BenchMetrics {
  face_detect_rate?: number;
  drift_first_last?: number | null;
  sharpness_mean?: number;
  motion_mean?: number;
  blink_dip_runs_samples?: number[];
}

interface BenchSample {
  sample: string;
  label: string;
  audio?: string | null;
  probe?: BenchProbe | null;
  sha256?: string | null;
  video_url: string;
  contact_sheet_url?: string | null;
  metrics?: BenchMetrics | null;
}

interface BenchResponse {
  note?: string;
  gate?: string;
  expenditure_inr?: number;
  count: number;
  samples: BenchSample[];
}

export default function BenchmarkSamplesV2() {
  const [data, setData] = useState<BenchResponse | null>(null);
  const [error, setError] = useState<string>("");

  const load = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/benchmark/samples`);
      if (res.ok) {
        setData(await res.json());
        setError("");
      } else {
        setError(`Benchmark samples endpoint returned ${res.status}.`);
      }
    } catch {
      setError("Local workstation backend offline — benchmark MP4 samples are stored locally and not exposed over public Vercel hosting.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <section className="card" style={{ marginBottom: 20, borderColor: "var(--accent-2)" }}>
      <div className="row" style={{ justifyContent: "space-between", alignItems: "center", marginBottom: 8, flexWrap: "wrap" }}>
        <h2 style={{ margin: 0 }}>ASTRA v2 Benchmark Samples A–E — Founder Visual Review</h2>
        <div className="row">
          <span className="badge ok">Expenditure: ₹{data?.expenditure_inr ?? 0}</span>
          <span className="badge warn">Gate: Founder visual approval pending</span>
          <button type="button" className="secondary" onClick={load}>Refresh</button>
        </div>
      </div>
      <p style={{ margin: "0 0 12px", color: "var(--muted)", fontSize: "0.86rem" }}>
        Identity-conditioned character library (charlib v2) generation tests: Wan2.2-TI2V-5B tuned
        (25 steps) and Wan2.1-VACE-1.3B pose-control variant for sample D. Native resolution, video
        stream copied from Kaggle renders; only dialogue audio added where scripted. These samples are
        <strong> candidates for approval only</strong> — no pilot production is authorised until the founder
        visually approves. Programmatic metrics alone do not prove visual acceptance.
      </p>
      {error && <div style={{ color: "var(--warn)", fontSize: "0.84rem", marginBottom: 10 }}>{error}</div>}
      {!data && !error && <p style={{ color: "var(--muted)", fontSize: "0.84rem" }}>Loading benchmark samples…</p>}
      {data && (
        <div className="grid">
          {data.samples.map((s) => (
            <div key={s.sample} className="card" style={{ background: "#0e1528", padding: 12 }}>
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 6, flexWrap: "wrap" }}>
                <strong style={{ fontSize: "0.88rem" }}>{s.label}</strong>
                {s.probe?.width && s.probe?.height ? (
                  <span className="badge pending">{s.probe.width}×{s.probe.height}{s.probe.nb_frames ? ` • ${s.probe.nb_frames}f` : ""}</span>
                ) : null}
              </div>
              <video
                controls
                preload="metadata"
                style={{ width: "100%", maxHeight: 420, borderRadius: 8, background: "#000" }}
                src={`${API_BASE}${s.video_url}`}
              />
              <div style={{ fontSize: "0.76rem", color: "var(--muted)", marginTop: 8, lineHeight: 1.5 }}>
                {s.audio && <div><strong>Audio:</strong> {s.audio}</div>}
                {s.sha256 && <div><strong>SHA-256:</strong> <code>{s.sha256.slice(0, 16)}…</code></div>}
                {s.metrics && (
                  <div>
                    <strong>Metrics:</strong>{" "}
                    face-detect {s.metrics.face_detect_rate ?? "—"} • drift {s.metrics.drift_first_last ?? "—"} • sharpness{" "}
                    {s.metrics.sharpness_mean ?? "—"} • motion {s.metrics.motion_mean ?? "—"}
                  </div>
                )}
                <div><strong>Known limits:</strong> no measurable blink in any clip (EAR proxy); silent samples carry no ambience yet.</div>
              </div>
              {s.contact_sheet_url && (
                <img
                  src={`${API_BASE}${s.contact_sheet_url}`}
                  alt={`${s.label} contact sheet`}
                  style={{ width: "100%", borderRadius: 8, marginTop: 8, border: "1px solid var(--border)" }}
                />
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
