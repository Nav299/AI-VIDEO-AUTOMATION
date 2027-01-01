"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import RealismQualityLab from "./RealismQualityLab";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

interface ChannelProfile {
  id: string;
  slug: string;
  name: string;
  niche: string;
  tagline: string;
  branding: Record<string, string>;
  default_language: string;
  supported_languages: string[];
  audience_classification: string;
  made_for_kids_default: boolean;
  visual_style_default: string;
  voice_preferences: Record<string, string>;
  music_style_default: string;
  publishing_schedule: { days?: string[]; time_ist?: string; cadence?: string };
  youtube_channel_ref: string;
  credential_env_prefix: string;
  daily_quota_limit: number;
  emergency_stopped: boolean;
  series_count: number;
  episodes_planned: number;
  episodes_ready: number;
  is_active?: boolean;
  metadata_defaults?: {
    youtube_handle?: string;
    handle_verified?: boolean;
    tags?: string[];
    playlists?: string[];
    channel_description?: string;
  };
  credentials?: {
    oauth_configured?: boolean;
    youtube_channel_ref?: string;
    credential_env_prefix?: string;
    expected_youtube_handle?: string;
    verified_channel_id?: string | null;
    verified_channel_title?: string | null;
    verified_channel_handle?: string | null;
  };
  meta_credentials?: {
    oauth_configured?: boolean;
    page_connected?: boolean;
    instagram_connected?: boolean;
    bound_page_id?: string | null;
    bound_page_name?: string | null;
    bound_ig_user_id?: string | null;
    bound_ig_username?: string | null;
  };
}

interface SeriesBibleItem {
  id: string;
  title: string;
  premise: string;
  season_number: number;
  planned_episode_count: number;
  character_registry: Array<{ id: string; name: string; role: string; appearance: string; clothing: string; voice_id: string }>;
  relationships: string[];
  locations: string[];
  timeline: string[];
  emotional_arcs: string[];
  continuity_rules: string[];
}

interface SeriesEpisodeItem {
  id: string;
  episode_number: number;
  title: string;
  summary: string;
  cliffhanger: string;
  emotional_beat: string;
  target_duration_seconds: number;
  status: string;
  has_script: boolean;
  screenplay?: Record<string, unknown>;
  pilot_video_path?: string | null;
  pilot_video_sha256?: string | null;
  thumbnail_paths?: string[];
  quality_report?: { overall_passed?: boolean; blockers?: string[]; rollback_original_path?: string };
  approval_status: string;
  media_checksums?: {
    current_video_sha256?: string | null;
    current_audio_sha256?: string;
    approval_valid?: boolean;
    invalidation_reasons?: string[];
    is_defective?: boolean;
    rollback_original_path?: string | null;
  };
}

interface TrendSignalItem {
  id: string;
  source_name: string;
  source_url: string;
  category: string;
  topic: string;
  suggested_idea: string;
  confidence_score: number;
  priority_score: number;
  feasibility_score: number;
  is_live_verified: boolean;
  retrieved_at: string;
}

interface GpuBenchmarkItem {
  id: string;
  provider: string;
  model_id: string;
  optimization_profile: string;
  native_resolution: string;
  inference_seconds: number;
  peak_vram_gb: number;
  host_ram_free_gb?: number | null;
  consistency_rating: string;
  motion_rating: string;
  failure_rate: number;
  free_quota_note: string;
  cost_inr: number;
  license_name: string;
  commercial_ok: boolean;
}

export default function MultiChannelMasterHub() {
  const [channels, setChannels] = useState<ChannelProfile[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [seriesList, setSeriesList] = useState<SeriesBibleItem[]>([]);
  const [episodes, setEpisodes] = useState<SeriesEpisodeItem[]>([]);
  const [selectedEp, setSelectedEp] = useState<SeriesEpisodeItem | null>(null);
  const [trends, setTrends] = useState<TrendSignalItem[]>([]);
  const [benchmarks, setBenchmarks] = useState<GpuBenchmarkItem[]>([]);
  const [voiceInfo, setVoiceInfo] = useState<Record<string, unknown> | null>(null);
  const [musicRec, setMusicRec] = useState<Record<string, unknown> | null>(null);
  const [analyticsData, setAnalyticsData] = useState<Record<string, unknown> | null>(null);
  const [publishJobs, setPublishJobs] = useState<Array<Record<string, unknown>>>([]);
  const [subTab, setSubTab] = useState<"channels" | "series" | "script" | "trends" | "audio" | "benchmarks" | "publish" | "realism">("channels");
  const [mcStatus, setMcStatus] = useState<string>("");
  const [editName, setEditName] = useState<string>("");
  const [editTagline, setEditTagline] = useState<string>("");
  const [brandingKits, setBrandingKits] = useState<Record<string, Record<string, unknown>>>({});
  const [trendRegion, setTrendRegion] = useState<string>("IN");
  const [dialogueSample, setDialogueSample] = useState<Record<string, unknown> | null>(null);
  const [scriptDuration, setScriptDuration] = useState<number>(45);
  const [scriptText, setScriptText] = useState<string>("");
  const [oauthStatus, setOauthStatus] = useState<Record<string, unknown> | null>(null);
  const [oauthClientId, setOauthClientId] = useState<string>("");
  const [oauthClientSecret, setOauthClientSecret] = useState<string>("");
  const [oauthSecretJson, setOauthSecretJson] = useState<string>("");
  const [oauthAuthUrl, setOauthAuthUrl] = useState<string>("");
  const [metaStatus, setMetaStatus] = useState<Record<string, unknown> | null>(null);
  const [metaAppId, setMetaAppId] = useState<string>("");
  const [metaAppSecret, setMetaAppSecret] = useState<string>("");
  const [metaConfigId, setMetaConfigId] = useState<string>("");
  const [metaAuthUrl, setMetaAuthUrl] = useState<string>("");
  const [metaDiscoveredAccounts, setMetaDiscoveredAccounts] = useState<Array<Record<string, unknown>>>([]);
  const [metaSelectedPageId, setMetaSelectedPageId] = useState<string>("");
  const [metaPlatform, setMetaPlatform] = useState<"facebook" | "instagram">("instagram");
  const [metaTrackRestriction, setMetaTrackRestriction] = useState<"any_platform" | "youtube_shorts_native_only">("any_platform");
  const [metaPublishRecords, setMetaPublishRecords] = useState<Array<Record<string, unknown>>>([]);
  const [capacityData, setCapacityData] = useState<Record<string, unknown> | null>(null);
  const [hubMode, setHubMode] = useState<"local_backend" | "vercel_standalone" | "offline">("local_backend");
  const [busy, setBusy] = useState<boolean>(false);

  const selectedChannel = channels.find((c) => c.id === selectedId) || channels[0] || null;

  const loadChannelsAndGlobals = useCallback(async () => {
    try {
      const [cRes, bRes, vRes, kRes] = await Promise.all([
        fetch(`${API_BASE}/api/channels`),
        fetch(`${API_BASE}/api/benchmarks/gpu`),
        fetch(`${API_BASE}/api/audio/voices-and-lipsync`),
        fetch(`${API_BASE}/api/channels/branding-kits`),
      ]);
      if (cRes.ok) {
        const cData = await cRes.json();
        const chs: ChannelProfile[] = cData.channels || [];
        setChannels(chs);
        setHubMode("local_backend");
        if (!selectedId && chs.length > 0) {
          // Prefer channel with pilot ready if available, else first
          const withPilot = chs.find((x) => x.episodes_ready > 0) || chs[0];
          setSelectedId(withPilot.id);
          setEditName(withPilot.name);
          setEditTagline(withPilot.tagline);
        }
      }
      if (bRes.ok) {
        setBenchmarks((await bRes.json()).benchmarks || []);
      }
      if (vRes.ok) {
        setVoiceInfo(await vRes.json());
      }
      if (kRes.ok) {
        const kd = await kRes.json();
        const map: Record<string, Record<string, unknown>> = {};
        for (const item of kd.branding_kits || []) {
          map[String(item.slug)] = item;
        }
        setBrandingKits(map);
      }
    } catch {
      try {
        const vRes = await fetch("/api/studio/channels", { cache: "no-store" });
        if (vRes.ok) {
          const vd = await vRes.json();
          const mapped: ChannelProfile[] = (vd.channels || []).map((c: Record<string, unknown>) => ({
            id: String(c.id),
            slug: String(c.slug),
            name: String(c.name),
            niche: String(c.niche || ""),
            tagline: String(c.tagline || ""),
            branding: { primary_color: String(c.primary_color || "#38BDF8") },
            default_language: String(c.default_language || "en"),
            supported_languages: [String(c.default_language || "en")],
            audience_classification: String(c.audience_classification || "general"),
            made_for_kids_default: Boolean(c.made_for_kids_default),
            visual_style_default: "vercel_standalone_overview",
            voice_preferences: {},
            music_style_default: "original",
            publishing_schedule: { cadence: "Configured on Workstation" },
            youtube_channel_ref: String(c.youtube_channel_ref || ""),
            credential_env_prefix: String(c.credential_env_prefix || ""),
            daily_quota_limit: 2,
            emergency_stopped: false,
            series_count: 1,
            episodes_planned: 50,
            episodes_ready: 0,
            is_active: c.is_active !== false,
            metadata_defaults: {
              youtube_handle: String(c.youtube_handle || ""),
              tags: Array.isArray(c.tags) ? (c.tags as string[]) : [],
              playlists: Array.isArray(c.playlists) ? (c.playlists as string[]) : [],
            },
            credentials: {
              oauth_configured: Boolean(c.oauth_configured),
              youtube_channel_ref: String(c.youtube_channel_ref || ""),
              credential_env_prefix: String(c.credential_env_prefix || ""),
              expected_youtube_handle: String(c.youtube_handle || ""),
            },
            meta_credentials: {
              oauth_configured: Boolean(c.meta_oauth_configured),
              page_connected: Boolean(c.facebook_connected),
              instagram_connected: Boolean(c.instagram_connected),
            },
          }));
          setChannels(mapped);
          setHubMode("vercel_standalone");
          if (!selectedId && mapped.length > 0) {
            setSelectedId(mapped[0].id);
          }
          return;
        }
      } catch {
        // ignore
      }
      setHubMode("offline");
    }
  }, [selectedId]);

  const loadChannelDetails = useCallback(async (ch: ChannelProfile) => {
    setEditName(ch.name);
    setEditTagline(ch.tagline);
    if (hubMode !== "local_backend") {
      return;
    }
    try {
      const [sRes, tRes, mRes, aRes, pRes, oRes, capRes, moRes, mpRes] = await Promise.all([
        fetch(`${API_BASE}/api/channels/${ch.id}/series`),
        fetch(`${API_BASE}/api/trends?channel_id=${ch.id}`),
        fetch(`${API_BASE}/api/music/recommendations?channel_slug=${ch.slug}`),
        fetch(`${API_BASE}/api/channels/${ch.id}/analytics`),
        fetch(`${API_BASE}/api/channels/${ch.id}/publish-jobs`),
        fetch(`${API_BASE}/api/channels/${ch.id}/oauth/status`),
        fetch(`${API_BASE}/api/production/capacity`),
        fetch(`${API_BASE}/api/channels/${ch.id}/meta/oauth/status`),
        fetch(`${API_BASE}/api/channels/${ch.id}/meta/publish-records`),
      ]);
      if (sRes.ok) {
        const sd = await sRes.json();
        setSeriesList(sd.series || []);
        const eps: SeriesEpisodeItem[] = sd.episodes || [];
        setEpisodes(eps);
        const preferred = eps.find((e) => Boolean(e.pilot_video_path)) || eps[0] || null;
        setSelectedEp(preferred);
        if (preferred?.screenplay) {
          setScriptText(JSON.stringify(preferred.screenplay, null, 2));
        }
      }
      if (tRes.ok) setTrends((await tRes.json()).trends || []);
      if (mRes.ok) setMusicRec(await mRes.json());
      if (aRes.ok) setAnalyticsData(await aRes.json());
      if (pRes.ok) setPublishJobs((await pRes.json()).publish_jobs || []);
      if (oRes.ok) setOauthStatus(await oRes.json());
      if (capRes.ok) setCapacityData(await capRes.json());
      if (moRes.ok) {
        const md = await moRes.json();
        setMetaStatus(md);
        const accs = Array.isArray(md.discovered_accounts) ? (md.discovered_accounts as Array<Record<string, unknown>>) : [];
        setMetaDiscoveredAccounts(accs);
        if (md.bound_page_id) {
          setMetaSelectedPageId(String(md.bound_page_id));
        } else if (accs.length > 0) {
          setMetaSelectedPageId(String(accs[0].page_id || ""));
        } else {
          setMetaSelectedPageId("");
        }
      }
      if (mpRes.ok) setMetaPublishRecords((await mpRes.json()).records || []);
    } catch {
      // ignore transient reload
    }
  }, [hubMode]);

  useEffect(() => {
    loadChannelsAndGlobals();
  }, [loadChannelsAndGlobals]);

  useEffect(() => {
    if (selectedChannel) {
      loadChannelDetails(selectedChannel);
    }
  }, [selectedChannel, loadChannelDetails]);

  async function saveChannelProfile() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: editName, tagline: editTagline }),
      });
      if (res.ok) {
        setMcStatus(`Saved channel profile for ${editName}.`);
        await loadChannelsAndGlobals();
      }
    } finally {
      setBusy(false);
    }
  }

  async function toggleEmergencyStop(ch: ChannelProfile) {
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/channels/${ch.id}/emergency-stop`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stopped: !ch.emergency_stopped }),
      });
      if (res.ok) {
        setMcStatus(`${ch.name}: Emergency stop ${!ch.emergency_stopped ? "ACTIVATED" : "CLEARED"}.`);
        await loadChannelsAndGlobals();
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleGenerateScript(ep: SeriesEpisodeItem) {
    setBusy(true);
    setMcStatus(`Generating ${scriptDuration}s multi-character screenplay for Ep ${ep.episode_number}...`);
    try {
      const res = await fetch(`${API_BASE}/api/episodes/${ep.id}/generate-script`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target_duration_seconds: scriptDuration, use_live_llm: true }),
      });
      if (res.ok) {
        const updated = await res.json();
        setSelectedEp(updated);
        setScriptText(JSON.stringify(updated.screenplay || {}, null, 2));
        setMcStatus(`Script generated (${updated.screenplay?.generation_mode || "verified"}) for Ep ${ep.episode_number}.`);
        if (selectedChannel) await loadChannelDetails(selectedChannel);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveScript() {
    if (!selectedEp) return;
    setBusy(true);
    try {
      const parsed = JSON.parse(scriptText);
      const res = await fetch(`${API_BASE}/api/episodes/${selectedEp.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ screenplay: parsed }),
      });
      if (res.ok) {
        setMcStatus(`Saved manual edits to Episode ${selectedEp.episode_number} screenplay JSON.`);
        if (selectedChannel) await loadChannelDetails(selectedChannel);
      }
    } catch {
      setMcStatus("Invalid JSON in screenplay editor — please fix syntax before saving.");
    } finally {
      setBusy(false);
    }
  }

  async function handleApproveEp(ep: SeriesEpisodeItem, approved: boolean) {
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/episodes/${ep.id}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          approved,
          approved_by: "Studio Producer",
          notes: approved ? "Reviewed via Master Dashboard" : "Needs revisions",
          expected_video_sha256: ep.media_checksums?.current_video_sha256 || ep.pilot_video_sha256 || null,
        }),
      });
      if (res.ok) {
        setMcStatus(`Episode ${ep.episode_number} marked ${approved ? "APPROVED" : "REJECTED"} (SHA-256: ${(ep.pilot_video_sha256 || "").slice(0, 12)}).`);
        if (selectedChannel) await loadChannelDetails(selectedChannel);
      } else {
        const err = await res.json().catch(() => ({}));
        setMcStatus(`Approval blocked: ${err.detail || `HTTP ${res.status}`}`);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleRefreshTrends() {
    if (!selectedChannel) return;
    setBusy(true);
    setMcStatus(`Fetching live public trends for region=${trendRegion} (Hacker News, arXiv, Wikipedia, YouTube if configured)...`);
    try {
      const res = await fetch(`${API_BASE}/api/trends/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ channel_id: selectedChannel.id, region: trendRegion }),
      });
      if (res.ok) {
        const d = await res.json();
        setMcStatus(`Trends updated (${d.signals_saved} saved, region=${d.region || trendRegion}). YouTube API: ${d.source_status?.youtube_data_api?.ok ? "LIVE" : "Unconfigured (not fabricated)"}.`);
        await loadChannelDetails(selectedChannel);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleRunDialogueSample() {
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/audio/dialogue-sample`);
      if (res.ok) {
        const d = await res.json();
        setDialogueSample(d);
        setMcStatus(`2-speaker realistic human test synthesized cleanly (${d.total_duration_seconds}s, voices: ${(d.voices_used || []).join(", ")}).`);
      }
    } finally {
      setBusy(false);
    }
  }

  async function getAdminHeaders(): Promise<Record<string, string>> {
    try {
      const r = await fetch(`${API_BASE}/api/security/session-token`);
      if (r.ok) {
        const d = await r.json();
        if (d.admin_token) return { "X-Nexus-Admin-Token": String(d.admin_token) };
      }
    } catch {
      // fallback cleanly if session endpoint temporarily unavailable
    }
    return {};
  }

  async function handleDryRunPublish(ep: SeriesEpisodeItem, executeLivePrivateTest = false) {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const adminHdrs = await getAdminHeaders();
      const checks = (ep.quality_report as Record<string, unknown> | undefined)?.checks as Record<string, Record<string, unknown>> | undefined;
      const attrFooter = String(checks?.licensing?.attribution_footer || "");
      const baseDesc = ep.summary || "";
      const fullDesc = attrFooter && !baseDesc.includes(attrFooter) ? `${baseDesc}\n\n${attrFooter}` : baseDesc;
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/publish`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...adminHdrs },
        body: JSON.stringify({
          target_channel_slug: selectedChannel.slug,
          episode_id: ep.id,
          title: ep.title,
          description: fullDesc,
          content_hash: ep.pilot_video_sha256 || "no_video_hash",
          video_path: ep.pilot_video_path || null,
          privacy_status: "private",
          execute_live_private_test: executeLivePrivateTest,
          licensing_cleared: Boolean(ep.quality_report?.overall_passed),
          human_approved: ep.approval_status === "approved",
          attribution_footer: attrFooter || undefined,
        }),
      });
      if (res.ok) {
        const job = await res.json();
        setMcStatus(`${executeLivePrivateTest ? "Private test upload" : "Publish check"} -> ${job.status}${job.blocker_reason ? ` (${job.blocker_reason})` : ""}`);
        await loadChannelDetails(selectedChannel);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleRefreshAnalytics() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/analytics/refresh`, { method: "POST" });
      if (res.ok) {
        const snap = await res.json();
        setMcStatus(`Analytics checked: ${snap.source} (${snap.is_verified_live ? "LIVE" : "Unconnected — zero fake metrics"}).`);
        await loadChannelDetails(selectedChannel);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleStartOAuthWizard() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const adminHdrs = await getAdminHeaders();
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/oauth/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...adminHdrs },
        body: JSON.stringify({
          client_id: oauthClientId || undefined,
          client_secret: oauthClientSecret || undefined,
          client_secret_json: oauthSecretJson || undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setMcStatus(`OAuth Wizard error: ${data.detail || "Check client credentials"}`);
        return;
      }
      setOauthAuthUrl(String(data.authorize_url || ""));
      setOauthClientSecret("");
      setOauthSecretJson("");
      setMcStatus(`OAuth PKCE URL generated cleanly for ${selectedChannel.name} (loopback callback — no manual token copy needed).`);
      await loadChannelDetails(selectedChannel);
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyOAuth() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/verify-identity`);
      const data = await res.json();
      setMcStatus(`OAuth Identity (${selectedChannel.slug}): ${data.status}${data.actual_channel_id ? ` -> ${data.actual_channel_id}` : ""}`);
      await loadChannelDetails(selectedChannel);
    } finally {
      setBusy(false);
    }
  }

  async function handleRefreshOAuthToken() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const adminHdrs = await getAdminHeaders();
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/oauth/refresh`, { method: "POST", headers: adminHdrs });
      const data = await res.json();
      setMcStatus(`OAuth Token Refresh (${selectedChannel.slug}): ${data.status}`);
      await loadChannelDetails(selectedChannel);
    } finally {
      setBusy(false);
    }
  }

  async function handleDisconnectOAuth() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const adminHdrs = await getAdminHeaders();
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/oauth/disconnect`, { method: "DELETE", headers: adminHdrs });
      if (res.ok) {
        setOauthAuthUrl("");
        setMcStatus(`Disconnected YouTube OAuth token vault for ${selectedChannel.slug}. Other channels untouched.`);
        await loadChannelDetails(selectedChannel);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleStartMetaOAuth() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const adminHdrs = await getAdminHeaders();
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/meta/oauth/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...adminHdrs },
        body: JSON.stringify({
          app_id: metaAppId || undefined,
          app_secret: metaAppSecret || undefined,
          config_id: metaConfigId || undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setMcStatus(`Meta OAuth error: ${data.detail || "Check Meta App ID & App Secret"}`);
        return;
      }
      setMetaAuthUrl(String(data.authorize_url || ""));
      setMetaAppSecret("");
      setMcStatus(`Meta Business Login URL prepared for ${selectedChannel.name} (loopback callback).`);
      await loadChannelDetails(selectedChannel);
    } finally {
      setBusy(false);
    }
  }

  async function handleDiscoverMetaAccounts() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/meta/accounts`);
      const data = await res.json();
      if (!res.ok) {
        setMcStatus(`Meta discovery error: ${data.detail || res.status}`);
        return;
      }
      const accs = Array.isArray(data.accounts) ? (data.accounts as Array<Record<string, unknown>>) : [];
      setMetaDiscoveredAccounts(accs);
      if (accs.length > 0 && !metaSelectedPageId) {
        setMetaSelectedPageId(String(accs[0].page_id || ""));
      }
      setMcStatus(
        accs.length > 0
          ? `Discovered ${accs.length} Facebook Page / Instagram asset(s) for ${selectedChannel.slug}.`
          : String(data.message || "No Facebook Pages discovered yet.")
      );
      await loadChannelDetails(selectedChannel);
    } finally {
      setBusy(false);
    }
  }

  async function handleBindMetaAssets() {
    if (!selectedChannel || !metaSelectedPageId) return;
    setBusy(true);
    try {
      const chosen = metaDiscoveredAccounts.find((a) => String(a.page_id) === metaSelectedPageId);
      const adminHdrs = await getAdminHeaders();
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/meta/select-assets`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...adminHdrs },
        body: JSON.stringify({
          page_id: metaSelectedPageId,
          ig_user_id: chosen?.ig_user_id ? String(chosen.ig_user_id) : undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setMcStatus(`Meta asset binding blocked: ${data.detail || res.status}`);
        return;
      }
      setMcStatus(
        `Bound FB Page '${data.bound_page_name || data.bound_page_id}'` +
          (data.bound_ig_user_id ? ` + IG @${data.bound_ig_username || data.bound_ig_user_id}` : "") +
          ` to ${selectedChannel.slug}.`
      );
      await Promise.all([loadChannelDetails(selectedChannel), loadChannelsAndGlobals()]);
    } finally {
      setBusy(false);
    }
  }

  async function handleDisconnectMetaOAuth() {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const adminHdrs = await getAdminHeaders();
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/meta/oauth/disconnect`, {
        method: "DELETE",
        headers: adminHdrs,
      });
      if (res.ok) {
        setMetaAuthUrl("");
        setMetaDiscoveredAccounts([]);
        setMetaSelectedPageId("");
        setMcStatus(`Disconnected Meta vault for ${selectedChannel.slug}. YouTube & other channels untouched.`);
        await Promise.all([loadChannelDetails(selectedChannel), loadChannelsAndGlobals()]);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleStageOrPublishMetaReel(ep: SeriesEpisodeItem, executeLivePublish: boolean) {
    if (!selectedChannel) return;
    setBusy(true);
    try {
      const adminHdrs = await getAdminHeaders();
      const tags = (selectedChannel.metadata_defaults?.tags || []).slice(0, 5).map((t) => `#${t.replace(/[^a-zA-Z0-9]/g, "")}`);
      const caption = `${ep.title}\n\n${ep.summary}\n\nAI-generated disclosure: Original synthetic/animated production by ${selectedChannel.name}.\n${tags.join(" ")}`.trim();
      const res = await fetch(`${API_BASE}/api/channels/${selectedChannel.id}/meta/stage-reel`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...adminHdrs },
        body: JSON.stringify({
          target_channel_slug: selectedChannel.slug,
          platform: metaPlatform,
          caption,
          video_path: ep.pilot_video_path || null,
          content_hash: ep.pilot_video_sha256 || "no_video_hash",
          thumb_offset_ms: 1000,
          share_to_feed: true,
          track_restriction: metaTrackRestriction,
          human_approved: ep.approval_status === "approved",
          licensing_cleared: Boolean(ep.quality_report?.overall_passed),
          execute_live_publish: executeLivePublish,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setMcStatus(`Meta Reels error: ${data.detail || res.status}`);
        return;
      }
      const blockers = Array.isArray(data.blockers) && data.blockers.length > 0 ? ` (${data.blockers.join("; ")})` : "";
      setMcStatus(`Meta ${metaPlatform.toUpperCase()} Reel -> ${data.status}${data.external_post_id ? ` [id=${data.external_post_id}]` : ""}${blockers}`);
      await loadChannelDetails(selectedChannel);
    } finally {
      setBusy(false);
    }
  }

  const primarySeries = seriesList[0] || null;
  const voicesData = (voiceInfo || {}) as {
    installed_commercial_voices?: Array<{ voice_id: string; label: string; language: string; license: string; commercial_ok: boolean }>;
    hindi_note?: string;
    lipsync_audit?: Array<{ engine: string; license: string; commercial_ok: boolean; status: string; notes: string }>;
  };

  return (
    <section className="card" style={{ marginBottom: 22, borderColor: "#0EA5E9", background: "linear-gradient(180deg, #0b1324 0%, #09101f 100%)" }}>
      <div className="row" style={{ justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
        <div>
          <h2 style={{ margin: 0, color: "#38BDF8" }}>NEXUS Multi-Channel Autonomous Studio &amp; Growth Hub (₹0 Policy)</h2>
          <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.84rem" }}>
            5 Independent Editable YouTube Channels • 30-50 Episode Memory • Multi-Character Audio • License &amp; Quality Gates •{" "}
            {hubMode === "local_backend" ? "Local Studio Engine Connected" : hubMode === "vercel_standalone" ? "Vercel Standalone Overview (Use /upload for Resumable Uploads)" : "Offline"}
          </p>
        </div>
        {selectedChannel && (
          <div className="row" style={{ gap: 8 }}>
            <Link href="/upload" style={{ textDecoration: "none" }}>
              <button type="button" className="secondary">Vercel Upload Dashboard →</button>
            </Link>
            <button
              className={selectedChannel.emergency_stopped ? "secondary" : "danger"}
              onClick={() => toggleEmergencyStop(selectedChannel)}
              disabled={busy}
            >
              {selectedChannel.emergency_stopped ? `Resume ${selectedChannel.name}` : `Emergency Stop (${selectedChannel.name})`}
            </button>
          </div>
        )}
      </div>

      {mcStatus && (
        <div className="card" style={{ marginBottom: 12, padding: "8px 12px", background: "#0e1b33", borderColor: "#38BDF8", fontSize: "0.82rem" }}>
          <strong>Multi-Channel Event:</strong> {mcStatus}
        </div>
      )}

      {/* 5 Channel Cards Selector */}
      <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 10, marginBottom: 14 }}>
        {channels.map((ch) => {
          const active = selectedChannel?.id === ch.id;
          const handleLabel = ch.credentials?.verified_channel_handle || ch.metadata_defaults?.youtube_handle || ch.credentials?.expected_youtube_handle || "";
          const pausedFifth = ch.is_active === false;
          return (
            <div
              key={ch.id}
              onClick={() => setSelectedId(ch.id)}
              className="card"
              style={{
                cursor: "pointer",
                padding: 10,
                opacity: pausedFifth ? 0.72 : 1,
                background: active ? "#112240" : "#0b1426",
                borderColor: ch.emergency_stopped ? "#EF4444" : active ? ch.branding?.primary_color || "#38BDF8" : "#1e293b",
              }}
            >
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                <strong style={{ fontSize: "0.88rem" }}>{ch.name}</strong>
                <span className={`badge ${pausedFifth ? "warn" : ch.emergency_stopped ? "err" : ch.episodes_ready > 0 ? "ok" : "warn"}`}>
                  {pausedFifth ? "PAUSED (PRESERVED)" : ch.emergency_stopped ? "STOPPED" : ch.episodes_ready > 0 ? "PILOT READY" : `${ch.episodes_planned} OUTLINES`}
                </span>
              </div>
              {handleLabel && (
                <div style={{ fontSize: "0.72rem", color: ch.credentials?.verified_channel_handle ? "#34D399" : "#38BDF8", marginBottom: 3 }}>
                  {handleLabel}
                </div>
              )}
              <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>
                <div>Style: {ch.visual_style_default}</div>
                <div>Audience: {ch.made_for_kids_default ? "Made-for-Kids" : ch.audience_classification} • Lang: {ch.default_language}</div>
                <div>YT Auth: {ch.credentials?.oauth_configured ? "Connected" : "Private/Unconfigured"}</div>
                <div>
                  Meta: FB {ch.meta_credentials?.page_connected ? "Ready" : "Unset"} • IG{" "}
                  {ch.meta_credentials?.instagram_connected ? "Ready" : "Unset"}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Master Dashboard Navigation Tabs */}
      <div className="row" style={{ gap: 6, marginBottom: 14, flexWrap: "wrap" }}>
        {[
          ["channels", "1. Branding & Profile"],
          ["series", "2. Series & Episodes (30-50)"],
          ["script", "3. Script, Pilot & Thumbnails"],
          ["trends", "4. Live Trend Research"],
          ["audio", "5. Voices, Music & Lip-Sync"],
          ["benchmarks", "6. GPU Speed & Quotas"],
          ["publish", "7. Publishing & Analytics"],
          ["realism", "8. Realism & Quality Lab"],
        ].map(([key, label]) => (
          <button
            key={key}
            type="button"
            className={subTab === key ? "" : "secondary"}
            style={{ padding: "6px 11px", fontSize: "0.78rem" }}
            onClick={() => setSubTab(key as typeof subTab)}
          >
            {label}
          </button>
        ))}
      </div>

      {/* SUBTAB 1: BRANDING */}
      {subTab === "channels" && selectedChannel && (() => {
        const kit = brandingKits[selectedChannel.slug] || null;
        const handles = (kit?.suggested_handles as string[] | undefined) || [];
        const playlists = (kit?.playlists as string[] | undefined) || [];
        const cat = (kit?.youtube_category as { id?: string; label?: string } | undefined) || {};
        return (
          <div className="card" style={{ background: "#091224", padding: 14 }}>
            <h3 style={{ marginTop: 0 }}>Channel Branding, Audience &amp; Launch Kit — {selectedChannel.name}</h3>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12 }}>
              <div>
                <label style={{ fontSize: "0.78rem" }}>Editable Channel Name</label>
                <input value={editName} onChange={(e) => setEditName(e.target.value)} />
                <label style={{ fontSize: "0.78rem", marginTop: 8, display: "block" }}>Channel Tagline</label>
                <input value={editTagline} onChange={(e) => setEditTagline(e.target.value)} />
                <button type="button" style={{ marginTop: 10 }} onClick={saveChannelProfile} disabled={busy}>
                  Save Editable Branding
                </button>
                {kit && (
                  <div style={{ marginTop: 12, fontSize: "0.74rem", color: "var(--muted)" }}>
                    <div>
                      <strong>{kit.handle_availability_verified ? "Verified Channel Handle:" : "Suggested Handles:"}</strong>{" "}
                      {String(kit.youtube_handle || handles.join(", "))}{" "}
                      <span className={`badge ${kit.handle_availability_verified ? "ok" : "warn"}`}>
                        {kit.handle_availability_verified ? "CREATED HANDLE" : "UNVERIFIED"}
                      </span>
                    </div>
                    <div style={{ marginTop: 4 }}>{String(kit.handle_availability_note || "")}</div>
                    <div style={{ marginTop: 6 }}>
                      <strong>YouTube Category:</strong> {cat.label || "General"} (id={cat.id}) • <strong>Playlists:</strong> {playlists.join(" | ")}
                    </div>
                    {Array.isArray(kit.keywords) && kit.keywords.length > 0 && (
                      <div style={{ marginTop: 6 }}>
                        <strong>Keywords:</strong> {(kit.keywords as string[]).join(", ")}
                      </div>
                    )}
                    {(Boolean(kit.editable_description_template) || Boolean(selectedChannel.metadata_defaults?.channel_description)) && (
                      <div style={{ marginTop: 6 }}>
                        <strong>Channel Description:</strong> {String(kit.editable_description_template || selectedChannel.metadata_defaults?.channel_description || "")}
                      </div>
                    )}
                    <div style={{ marginTop: 6 }}><strong>OAuth Setup Guide:</strong> <code>documentation/YOUTUBE_OAUTH_SETUP.md</code></div>
                  </div>
                )}
              </div>
              <div style={{ fontSize: "0.8rem", color: "var(--muted)", lineHeight: 1.55 }}>
                <div><strong>Slug (Cross-Channel Lock):</strong> <code>{selectedChannel.slug}</code></div>
                <div><strong>Credential Env Prefix:</strong> <code>{selectedChannel.credential_env_prefix}_*</code></div>
                <div><strong>Schedule:</strong> {(selectedChannel.publishing_schedule?.days || []).join(", ")} @ {selectedChannel.publishing_schedule?.time_ist || "18:30"} IST ({selectedChannel.publishing_schedule?.cadence})</div>
                <div><strong>Daily Quota Limit:</strong> {selectedChannel.daily_quota_limit} uploads/day</div>
                <div><strong>Branding Accent:</strong> {selectedChannel.branding?.primary_color} • Template: {selectedChannel.branding?.thumbnail_template}</div>
                {kit && (
                  <div className="row" style={{ gap: 10, marginTop: 10, alignItems: "center" }}>
                    <img src={`${API_BASE}/api/channels/branding-assets/${selectedChannel.slug}/logo`} alt="Logo" style={{ width: 72, height: 72, borderRadius: 8, border: "1px solid #1e293b" }} />
                    <img src={`${API_BASE}/api/channels/branding-assets/${selectedChannel.slug}/banner`} alt="Banner" style={{ width: 160, height: 90, borderRadius: 8, objectFit: "cover", border: "1px solid #1e293b" }} />
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })()}

      {/* SUBTAB 2: SERIES & EPISODE MEMORY */}
      {subTab === "series" && primarySeries && (
        <div className="card" style={{ background: "#091224", padding: 14 }}>
          <h3 style={{ marginTop: 0 }}>{primarySeries.title} ({primarySeries.planned_episode_count} Planned Outlines)</h3>
          <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>{primarySeries.premise}</p>
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 12 }}>
            <div className="card" style={{ padding: 10, background: "#0d172e" }}>
              <strong style={{ fontSize: "0.82rem" }}>Persistent Character Registry &amp; Voices</strong>
              {primarySeries.character_registry.map((c) => (
                <div key={c.id} style={{ fontSize: "0.75rem", marginTop: 6, color: "var(--muted)" }}>
                  <strong>{c.name}</strong> ({c.role}) • Voice: <code>{c.voice_id}</code><br />
                  Outfit: {c.clothing}
                </div>
              ))}
            </div>
            <div className="card" style={{ padding: 10, background: "#0d172e" }}>
              <strong style={{ fontSize: "0.82rem" }}>Season Timeline, Locations &amp; Continuity Rules</strong>
              <ul style={{ margin: "6px 0", paddingLeft: 16, fontSize: "0.74rem", color: "var(--muted)" }}>
                {primarySeries.timeline.map((t, i) => <li key={i}>{t}</li>)}
              </ul>
              <div style={{ fontSize: "0.73rem", color: "#38BDF8" }}>Locations: {primarySeries.locations.join(" • ")}</div>
            </div>
          </div>
          <div style={{ maxHeight: 260, overflowY: "auto", border: "1px solid #1e293b", borderRadius: 8, padding: 8 }}>
            {episodes.map((ep) => (
              <div
                key={ep.id}
                onClick={() => {
                  setSelectedEp(ep);
                  setScriptText(JSON.stringify(ep.screenplay || {}, null, 2));
                }}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  padding: "6px 8px",
                  cursor: "pointer",
                  borderBottom: "1px solid #142038",
                  background: selectedEp?.id === ep.id ? "#142648" : "transparent",
                  fontSize: "0.78rem",
                }}
              >
                <span><strong>Ep {ep.episode_number}:</strong> {ep.title} ({ep.target_duration_seconds}s)</span>
                <span className={`badge ${ep.pilot_video_path ? "ok" : ep.has_script ? "warn" : ""}`}>{ep.status} • {ep.approval_status}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* SUBTAB 3: SCRIPT, PILOT VIDEO & THUMBNAILS */}
      {subTab === "script" && selectedEp && (
        <div className="card" style={{ background: "#091224", padding: 14 }}>
          <div className="row" style={{ justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <h3 style={{ margin: 0 }}>Ep {selectedEp.episode_number}: {selectedEp.title}</h3>
            <div className="row" style={{ gap: 6 }}>
              <select value={scriptDuration} onChange={(e) => setScriptDuration(Number(e.target.value))} style={{ width: 95 }}>
                <option value={45}>45s</option>
                <option value={60}>60s</option>
                <option value={90}>90s</option>
                <option value={180}>180s</option>
              </select>
              <button type="button" onClick={() => handleGenerateScript(selectedEp)} disabled={busy}>Generate Script</button>
              <button type="button" className="secondary" onClick={handleSaveScript} disabled={busy}>Save JSON</button>
              <button
                type="button"
                onClick={() => handleApproveEp(selectedEp, true)}
                disabled={busy || Boolean(selectedEp.media_checksums?.is_defective) || selectedEp.quality_report?.overall_passed === false || selectedEp.status === "NEEDS_REPAIR"}
                title={selectedEp.quality_report?.overall_passed === false || selectedEp.status === "NEEDS_REPAIR" ? "Blocked until defects are repaired" : "Approve exact SHA-256 revision"}
              >
                Approve
              </button>
              <button type="button" className="danger" onClick={() => handleApproveEp(selectedEp, false)} disabled={busy}>Reject</button>
            </div>
          </div>
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <div>
              <strong style={{ fontSize: "0.78rem" }}>Multi-Character Dialogue &amp; Camera Script JSON</strong>
              <textarea
                rows={13}
                value={scriptText}
                onChange={(e) => setScriptText(e.target.value)}
                style={{ width: "100%", fontFamily: "monospace", fontSize: "0.73rem", marginTop: 6 }}
              />
            </div>
            <div>
              {selectedEp.pilot_video_path ? (
                <div>
                  <strong style={{ fontSize: "0.78rem", color: selectedEp.quality_report?.overall_passed ? "#10B981" : "#F59E0B" }}>
                    Pilot Episode Preview ({selectedEp.quality_report?.overall_passed ? "QUALITY & LICENSING PASSED" : "BLOCKED / INCOMPLETE — SEE GATES BELOW"})
                  </strong>
                  <div style={{ fontSize: "0.68rem", color: "var(--muted)", marginTop: 3 }}>
                    Active SHA-256: <code>{(selectedEp.media_checksums?.current_video_sha256 || selectedEp.pilot_video_sha256 || "none").slice(0, 12)}</code>
                    {selectedEp.media_checksums?.rollback_original_path ? " • Rollback original preserved" : ""}
                  </div>
                  {(selectedEp.quality_report?.blockers || []).length > 0 && (
                    <ul style={{ margin: "6px 0", paddingLeft: 16, fontSize: "0.72rem", color: "#FCA5A5" }}>
                      {(selectedEp.quality_report?.blockers || []).map((b, i) => <li key={i}>{b}</li>)}
                    </ul>
                  )}
                  <video
                    key={`${selectedEp.id}-${selectedEp.media_checksums?.current_video_sha256 || selectedEp.pilot_video_sha256 || "init"}`}
                    controls
                    style={{ width: "100%", maxHeight: 340, marginTop: 6, borderRadius: 8, background: "#000" }}
                    src={`${API_BASE}/api/episodes/${selectedEp.id}/pilot/video?v=${(selectedEp.media_checksums?.current_video_sha256 || selectedEp.pilot_video_sha256 || "latest").slice(0, 12)}`}
                  />
                  <div className="row" style={{ gap: 6, marginTop: 8, flexWrap: "wrap" }}>
                    <a href={`${API_BASE}/api/episodes/${selectedEp.id}/pilot/horizontal_video`} target="_blank" rel="noreferrer"><button type="button" className="secondary" style={{ fontSize: "0.72rem" }}>16:9 Companion</button></a>
                    <a href={`${API_BASE}/api/episodes/${selectedEp.id}/pilot/audio`} target="_blank" rel="noreferrer"><button type="button" className="secondary" style={{ fontSize: "0.72rem" }}>Mixed WAV</button></a>
                    <a href={`${API_BASE}/api/episodes/${selectedEp.id}/pilot/captions_srt`} target="_blank" rel="noreferrer"><button type="button" className="secondary" style={{ fontSize: "0.72rem" }}>Captions SRT</button></a>
                    <a href={`${API_BASE}/api/episodes/${selectedEp.id}/pilot/thumbnail_comparison`} target="_blank" rel="noreferrer"><button type="button" className="secondary" style={{ fontSize: "0.72rem" }}>Thumb A/B/C</button></a>
                    <a href={`${API_BASE}/api/episodes/${selectedEp.id}/pilot/contact_sheet`} target="_blank" rel="noreferrer"><button type="button" className="secondary" style={{ fontSize: "0.72rem" }}>Contact Sheet</button></a>
                  </div>
                </div>
              ) : (
                <div className="card" style={{ padding: 14, color: "var(--muted)", fontSize: "0.8rem" }}>
                  No pilot video rendered for Ep {selectedEp.episode_number} yet. Select an episode marked <strong>PILOT READY</strong> (e.g. WildHeart Tales Ep 1) or generate keyframes/clips in Kaggle batch mode.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* SUBTAB 4: LIVE TRENDS */}
      {subTab === "trends" && (
        <div className="card" style={{ background: "#091224", padding: 14 }}>
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
            <h3 style={{ margin: 0 }}>Public Trend Intelligence (Verified Sources Only — Zero Fabrication)</h3>
            <div className="row" style={{ gap: 6 }}>
              <select value={trendRegion} onChange={(e) => setTrendRegion(e.target.value)} style={{ width: 95 }}>
                <option value="IN">IN</option>
                <option value="US">US</option>
                <option value="GLOBAL">GLOBAL</option>
              </select>
              <button type="button" onClick={handleRefreshTrends} disabled={busy}>Refresh Live Public Trends</button>
            </div>
          </div>
          <div style={{ fontSize: "0.72rem", color: "#94A3B8", marginBottom: 8 }}>
            Shorts Music Rule: Never rip third-party MP3s; use YouTube Shorts Native Audio Library or embedded CC0/Apache-2.0/MIT stems.
          </div>
          {trends.map((t) => (
            <div key={t.id} style={{ padding: "8px 0", borderBottom: "1px solid #142038", fontSize: "0.78rem" }}>
              <div><strong>{t.topic}</strong> <span className="badge ok">conf {t.confidence_score} | prio {t.priority_score}</span></div>
              <div style={{ color: "#38BDF8" }}>{t.suggested_idea}</div>
              <div style={{ color: "var(--muted)", fontSize: "0.72rem" }}>{t.source_name} • {t.source_url} • {t.retrieved_at}</div>
            </div>
          ))}
        </div>
      )}

      {/* SUBTAB 5: VOICES, MUSIC & LIP-SYNC AUDIT */}
      {subTab === "audio" && (
        <div className="card" style={{ background: "#091224", padding: 14 }}>
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
            <h3 style={{ margin: 0 }}>Multi-Speaker Voices (EN / TE / HI), Lip-Sync Audit &amp; Music Director</h3>
            <button type="button" onClick={handleRunDialogueSample} disabled={busy}>Test 2-Speaker Human Dialogue</button>
          </div>
          {dialogueSample && (
            <div className="card" style={{ padding: 10, marginBottom: 10, background: "#0d172e", fontSize: "0.74rem", borderColor: "#10B981" }}>
              <strong>2-Speaker Realistic Dialogue Sample Verified:</strong> {String(dialogueSample.total_duration_seconds)}s • Speakers: {String(dialogueSample.speaker_count)} • Voices: {((dialogueSample.voices_used as string[]) || []).join(", ")} • Lip-Sync Mode: <code>{String(((dialogueSample.lipsync_capability as Record<string, unknown>) || {}).lipsync_mode)}</code>
            </div>
          )}
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <div className="card" style={{ padding: 10, background: "#0d172e" }}>
              <strong style={{ fontSize: "0.82rem" }}>Installed Commercial-Safe Piper ONNX Voices</strong>
              {(voicesData.installed_commercial_voices || []).map((v) => (
                <div key={v.voice_id} style={{ fontSize: "0.74rem", marginTop: 6, color: "var(--muted)" }}>
                  <strong>{v.voice_id}</strong> ({v.language}) — {v.label} <span className="badge ok">{v.license}</span>
                </div>
              ))}
              <div style={{ fontSize: "0.72rem", marginTop: 8, color: "#F59E0B" }}>{voicesData.hindi_note}</div>
            </div>
            <div className="card" style={{ padding: 10, background: "#0d172e" }}>
              <strong style={{ fontSize: "0.82rem" }}>Lip-Sync &amp; Music Rights Audit</strong>
              {(voicesData.lipsync_audit || []).map((l, i) => (
                <div key={i} style={{ fontSize: "0.73rem", marginTop: 5, color: "var(--muted)" }}>
                  <strong>{l.engine}:</strong> <span className={`badge ${l.commercial_ok ? "ok" : "err"}`}>{l.status}</span> — {l.license}
                </div>
              ))}
              {musicRec && (
                <div style={{ fontSize: "0.74rem", marginTop: 10, color: "#38BDF8" }}>
                  Recommended Stem: <strong>{String(musicRec.recommended_embedded_track || "")}</strong>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* SUBTAB 6: GPU BENCHMARKS */}
      {subTab === "benchmarks" && (
        <div className="card" style={{ background: "#091224", padding: 14 }}>
          <h3 style={{ marginTop: 0 }}>Measured ₹0 GPU Generation Benchmarks &amp; Speed Optimization</h3>
          <table style={{ width: "100%", fontSize: "0.76rem", borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ textAlign: "left", borderBottom: "1px solid #1e293b", color: "var(--muted)" }}>
                <th>Provider / GPU</th>
                <th>Model</th>
                <th>Profile</th>
                <th>Res</th>
                <th>Infer (s)</th>
                <th>Peak VRAM</th>
                <th>Commercial</th>
                <th>License</th>
              </tr>
            </thead>
            <tbody>
              {benchmarks.map((b) => (
                <tr key={b.id} style={{ borderBottom: "1px solid #142038" }}>
                  <td>{b.provider}</td>
                  <td><code>{b.model_id}</code></td>
                  <td>{b.optimization_profile}</td>
                  <td>{b.native_resolution}</td>
                  <td><strong>{b.inference_seconds}s</strong></td>
                  <td>{b.peak_vram_gb} GB</td>
                  <td><span className={`badge ${b.commercial_ok ? "ok" : "err"}`}>{b.commercial_ok ? "OK" : "BLOCKED"}</span></td>
                  <td>{b.license_name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* SUBTAB 7: PUBLISHING & ANALYTICS */}
      {subTab === "publish" && selectedChannel && (
        <div className="card" style={{ background: "#091224", padding: 14 }}>
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
            <h3 style={{ margin: 0 }}>YouTube Connection Wizard, Publishing &amp; Analytics — {selectedChannel.name}</h3>
            <div className="row" style={{ gap: 6 }}>
              {selectedEp && (
                <>
                  <button type="button" onClick={() => handleDryRunPublish(selectedEp, false)} disabled={busy}>
                    Dry-Run YT Check (Ep {selectedEp.episode_number})
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => handleDryRunPublish(selectedEp, true)}
                    disabled={busy || !selectedChannel.credentials?.oauth_configured || selectedEp.approval_status !== "approved"}
                    title="Uploads strictly with privacyStatus='private'. Requires channel OAuth and human episode approval."
                  >
                    Test Private Upload (YouTube)
                  </button>
                </>
              )}
              <button type="button" className="secondary" onClick={handleRefreshAnalytics} disabled={busy}>Check Live YT Analytics</button>
            </div>
          </div>
          <div className="card" style={{ padding: 10, marginBottom: 10, background: "#0f172a", borderColor: "#1e3a5f", fontSize: "0.76rem" }}>
            <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 6 }}>
              <span>
                <span className="badge warn" style={{ marginRight: 6 }}>Public Auto-Publish: DISABLED (Private Test Only)</span>
                <strong>Expected Handle:</strong> {selectedChannel.credentials?.expected_youtube_handle || selectedChannel.metadata_defaults?.youtube_handle || "Unset"}
                {selectedChannel.credentials?.verified_channel_id ? ` • Verified ID: ${selectedChannel.credentials.verified_channel_id} (${selectedChannel.credentials.verified_channel_handle || selectedChannel.credentials.verified_channel_title || ""})` : ""}
              </span>
              <span style={{ color: "#FBBF24" }}>Sequential OAuth Guard: Never select personal Naveen Roman channel</span>
            </div>
          </div>

          <div className="card" style={{ padding: 12, background: "#0d172e", marginBottom: 12, borderColor: "#1d4ed8", fontSize: "0.78rem" }}>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
              <strong>Local Google OAuth Connection Wizard ({selectedChannel.slug})</strong>
              <span className={`badge ${oauthStatus?.oauth_configured ? "ok" : "warn"}`}>
                {oauthStatus?.oauth_configured ? `CONNECTED (${String(oauthStatus.verified_channel_id || oauthStatus.credential_source)})` : "NOT CONNECTED"}
              </span>
            </div>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 8 }}>
              <input
                type="text"
                placeholder="Google OAuth Client ID (or reuse saved)"
                value={oauthClientId}
                onChange={(e) => setOauthClientId(e.target.value)}
                style={{ padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0" }}
              />
              <input
                type="password"
                placeholder="Google OAuth Client Secret (stored locally only)"
                value={oauthClientSecret}
                onChange={(e) => setOauthClientSecret(e.target.value)}
                style={{ padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0" }}
              />
            </div>
            <textarea
              rows={2}
              placeholder="Optional: paste downloaded Google OAuth client_secret.json here (parsed & saved strictly in local isolated vault; never committed)"
              value={oauthSecretJson}
              onChange={(e) => setOauthSecretJson(e.target.value)}
              style={{ width: "100%", padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0", marginBottom: 8 }}
            />
            <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
              <button type="button" onClick={handleStartOAuthWizard} disabled={busy}>1. Prepare Google Auth Link</button>
              {oauthAuthUrl && (
                <a href={oauthAuthUrl} target="_blank" rel="noreferrer" className="button" style={{ background: "#0284c7", color: "#fff", padding: "6px 10px", borderRadius: 6, textDecoration: "none" }}>
                  2. Authorize Google Account (Loopback)
                </a>
              )}
              <button type="button" className="secondary" onClick={handleVerifyOAuth} disabled={busy}>Verify Expected Channel ID</button>
              <button type="button" className="secondary" onClick={handleRefreshOAuthToken} disabled={busy}>Refresh Token</button>
              <button type="button" className="danger" onClick={handleDisconnectOAuth} disabled={busy}>Disconnect Channel</button>
            </div>
          </div>

          <div className="card" style={{ padding: 12, background: "#0d172e", marginBottom: 12, borderColor: "#7c3aed", fontSize: "0.78rem" }}>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 8, flexWrap: "wrap", gap: 6 }}>
              <strong>Meta Business Login (Facebook Pages &amp; Instagram Reels) — {selectedChannel.slug}</strong>
              <div className="row" style={{ gap: 6 }}>
                <span className={`badge ${metaStatus?.page_connected ? "ok" : "warn"}`}>
                  FB: {metaStatus?.page_connected ? String(metaStatus.bound_page_name || metaStatus.bound_page_id) : "NOT BOUND"}
                </span>
                <span className={`badge ${metaStatus?.instagram_connected ? "ok" : "warn"}`}>
                  IG: {metaStatus?.instagram_connected ? `@${String(metaStatus.bound_ig_username || metaStatus.bound_ig_user_id)}` : "NOT BOUND"}
                </span>
              </div>
            </div>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr 1fr", gap: 8, marginBottom: 8 }}>
              <input
                type="text"
                placeholder="Meta App ID (or reuse saved)"
                value={metaAppId}
                onChange={(e) => setMetaAppId(e.target.value)}
                style={{ padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0" }}
              />
              <input
                type="password"
                placeholder="Meta App Secret (DPAPI vault only)"
                value={metaAppSecret}
                onChange={(e) => setMetaAppSecret(e.target.value)}
                style={{ padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0" }}
              />
              <input
                type="text"
                placeholder="Optional Business Login Config ID"
                value={metaConfigId}
                onChange={(e) => setMetaConfigId(e.target.value)}
                style={{ padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0" }}
              />
            </div>
            <div className="row" style={{ gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
              <button type="button" onClick={handleStartMetaOAuth} disabled={busy}>1. Prepare Meta Auth Link</button>
              {metaAuthUrl && (
                <a href={metaAuthUrl} target="_blank" rel="noreferrer" className="button" style={{ background: "#7c3aed", color: "#fff", padding: "6px 10px", borderRadius: 6, textDecoration: "none" }}>
                  2. Authorize Meta Account (Loopback)
                </a>
              )}
              <button type="button" className="secondary" onClick={handleDiscoverMetaAccounts} disabled={busy}>Discover Pages &amp; IG</button>
              <button type="button" className="danger" onClick={handleDisconnectMetaOAuth} disabled={busy}>Disconnect Meta</button>
            </div>
            {metaDiscoveredAccounts.length > 0 && (
              <div className="row" style={{ gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
                <select
                  value={metaSelectedPageId}
                  onChange={(e) => setMetaSelectedPageId(e.target.value)}
                  style={{ flex: 1, minWidth: 260, padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0" }}
                >
                  {metaDiscoveredAccounts.map((acc) => (
                    <option key={String(acc.page_id)} value={String(acc.page_id)}>
                      FB: {String(acc.page_name || acc.page_id)} ({String(acc.page_id)})
                      {acc.ig_user_id ? ` -> IG: @${String(acc.ig_username || acc.ig_user_id)}` : " (No IG linked)"}
                    </option>
                  ))}
                </select>
                <button type="button" onClick={handleBindMetaAssets} disabled={busy || !metaSelectedPageId}>
                  Bind Page &amp; IG to {selectedChannel.slug}
                </button>
              </div>
            )}
            {selectedEp && (
              <div className="row" style={{ gap: 8, flexWrap: "wrap", borderTop: "1px solid #1e293b", paddingTop: 8 }}>
                <select
                  value={metaPlatform}
                  onChange={(e) => setMetaPlatform(e.target.value as "facebook" | "instagram")}
                  style={{ padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0" }}
                >
                  <option value="instagram">Instagram Reel</option>
                  <option value="facebook">Facebook Page Reel</option>
                </select>
                <select
                  value={metaTrackRestriction}
                  onChange={(e) => setMetaTrackRestriction(e.target.value as "any_platform" | "youtube_shorts_native_only")}
                  style={{ padding: 6, background: "#071020", border: "1px solid #334155", color: "#e2e8f0" }}
                >
                  <option value="any_platform">Audio Rights: Cleared Cross-Platform</option>
                  <option value="youtube_shorts_native_only">Audio Rights: YouTube Shorts Native Only (Blocks Meta)</option>
                </select>
                <button type="button" onClick={() => handleStageOrPublishMetaReel(selectedEp, false)} disabled={busy}>
                  Dry-Run Meta Reel (Ep {selectedEp.episode_number})
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => handleStageOrPublishMetaReel(selectedEp, true)}
                  disabled={
                    busy ||
                    selectedEp.approval_status !== "approved" ||
                    (metaPlatform === "facebook" ? !metaStatus?.page_connected : !metaStatus?.instagram_connected)
                  }
                  title="Requires human episode approval, bound FB Page / IG Professional account, and NEXUS_AUTO_PUBLISH_ENABLED=true."
                >
                  Publish {metaPlatform === "facebook" ? "Facebook" : "Instagram"} Reel
                </button>
              </div>
            )}
            {metaPublishRecords.length > 0 && (
              <div style={{ marginTop: 8, borderTop: "1px solid #1e293b", paddingTop: 6 }}>
                <strong>Meta Reels Staging &amp; Publish Records ({metaPublishRecords.length})</strong>
                {metaPublishRecords.slice(0, 5).map((r) => (
                  <div key={String(r.id)} style={{ marginTop: 4, color: "var(--muted)" }}>
                    <span className="badge">{String(r.platform).toUpperCase()}</span>{" "}
                    <span className={`badge ${r.status === "published" || r.status === "dry_run_validated" ? "ok" : "warn"}`}>
                      {String(r.status)}
                    </span>{" "}
                    {r.external_post_id ? <code>id={String(r.external_post_id)}</code> : null}{" "}
                    {r.error_message ? <span style={{ color: "#fca5a5" }}>{String(r.error_message)}</span> : null}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <div className="card" style={{ padding: 10, background: "#0d172e", fontSize: "0.76rem" }}>
              <strong>Publishing Queue &amp; Cross-Channel Audit ({publishJobs.length})</strong>
              {publishJobs.map((p, i) => (
                <div key={i} style={{ marginTop: 6, borderTop: "1px solid #1e293b", paddingTop: 4 }}>
                  <div><strong>{String(p.title)}</strong> <span className={`badge ${p.status === "DRY_RUN_VALIDATED" ? "ok" : "warn"}`}>{String(p.status)}</span></div>
                  <div style={{ color: "var(--muted)" }}>{String(p.blocker_reason || "Validated cleanly for private test upload")}</div>
                </div>
              ))}
              {capacityData && (
                <div style={{ marginTop: 10, borderTop: "1px solid #1e293b", paddingTop: 6, color: "var(--muted)" }}>
                  <strong>Free Production &amp; YouTube API Policy Summary:</strong>
                  <div>• Kaggle Weekly Quota: 30 hrs/wk (Est. Queue: ~6.3 hrs/wk for 14 eps/wk)</div>
                  <div>• Upload Cap: 100 `videos.insert` calls/day (`1` unit/call in dedicated bucket)</div>
                </div>
              )}
            </div>
            <div className="card" style={{ padding: 10, background: "#0d172e", fontSize: "0.76rem" }}>
              <strong>YouTube Analytics (Honest Live Verification)</strong>
              <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", fontSize: "0.72rem", color: "var(--muted)" }}>
                {JSON.stringify(
                  ((analyticsData as { snapshots?: unknown[]; recommendations?: unknown } | null)?.snapshots?.[0]) ||
                    (analyticsData as { recommendations?: unknown } | null)?.recommendations || { status: "Unconnected" },
                  null,
                  2
                )}
              </pre>
            </div>
          </div>
        </div>
      )}

      {/* SUBTAB 8: REALISM & QUALITY LAB */}
      {subTab === "realism" && (
        <RealismQualityLab onStatusUpdate={setMcStatus} />
      )}
    </section>
  );
}
