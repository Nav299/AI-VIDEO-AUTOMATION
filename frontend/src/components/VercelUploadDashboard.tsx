"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { STUDIO_FIVE_CHANNELS, type StudioChannelSpec } from "@/lib/youtubeChannels";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";
const CHUNK_SIZE_BYTES = 4 * 1024 * 1024; // 4 MiB chunks (Vercel 4.5 MB safe & smooth resumable progress)
const LOCAL_HISTORY_KEY = "nexus_vercel_upload_history_v1";

interface PublishJobItem {
  id: string;
  channel_id: string;
  target_channel_slug: string;
  verified_channel_match: boolean;
  privacy_status: string;
  title: string;
  description: string;
  tags: string[];
  playlist_name: string;
  scheduled_for?: string | null;
  made_for_kids: boolean;
  contains_synthetic_media: boolean;
  content_hash: string;
  status: string;
  external_video_id?: string | null;
  blocker_reason?: string | null;
  audit_log?: string[];
  created_at?: string | null;
  updated_at?: string | null;
  file_name?: string;
}

const CATEGORY_OPTIONS = [
  { id: "28", label: "28 — Science & Technology" },
  { id: "1", label: "1 — Film & Animation" },
  { id: "27", label: "27 — Education" },
  { id: "15", label: "15 — Pets & Animals" },
  { id: "22", label: "22 — People & Blogs" },
];

async function sha256Hex(file: File): Promise<string> {
  if (typeof crypto === "undefined" || !crypto.subtle) {
    return `local_${file.size}_${file.lastModified}`;
  }
  const buf = await file.arrayBuffer();
  const digest = await crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function VercelUploadDashboard() {
  const [backendMode, setBackendMode] = useState<"backend" | "vercel">("vercel");
  const [autoPublishEnabled, setAutoPublishEnabled] = useState(false);
  const [channels, setChannels] = useState<StudioChannelSpec[]>(
    STUDIO_FIVE_CHANNELS.map((c) => ({ ...c, oauth_configured: false, is_active: true }))
  );
  const [selectedSlug, setSelectedSlug] = useState<string>("beyond_reality");
  const [history, setHistory] = useState<PublishJobItem[]>([]);

  // Selected files on laptop
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [videoPreviewUrl, setVideoPreviewUrl] = useState<string>("");
  const [videoHash, setVideoHash] = useState<string>("");
  const [thumbFile, setThumbFile] = useState<File | null>(null);
  const [thumbPreviewUrl, setThumbPreviewUrl] = useState<string>("");
  const [thumbDims, setThumbDims] = useState<string>("");
  const [captionFile, setCaptionFile] = useState<File | null>(null);
  const [captionLang, setCaptionLang] = useState<string>("en");

  // Metadata form
  const [title, setTitle] = useState<string>("");
  const [description, setDescription] = useState<string>("");
  const [tagsCsv, setTagsCsv] = useState<string>("");
  const [categoryId, setCategoryId] = useState<string>("28");
  const [playlistName, setPlaylistName] = useState<string>("Season 1: What-If Physics Scenarios");
  const [scheduledFor, setScheduledFor] = useState<string>("");
  const [madeForKids, setMadeForKids] = useState<boolean>(false);
  const [syntheticMedia, setSyntheticMedia] = useState<boolean>(true);
  const [privacyStatus, setPrivacyStatus] = useState<"private" | "unlisted" | "public">("private");

  // Approval-only compliance guard
  const [humanApproved, setHumanApproved] = useState<boolean>(false);
  const [approvedBy, setApprovedBy] = useState<string>("Naveen Roman");
  const [licensingCleared, setLicensingCleared] = useState<boolean>(false);

  // Resumable upload state
  const [uploadState, setUploadState] = useState<"idle" | "initializing" | "uploading" | "paused" | "completed" | "error">("idle");
  const [progressPct, setProgressPct] = useState<number>(0);
  const [uploadedBytes, setUploadedBytes] = useState<number>(0);
  const [currentJobId, setCurrentJobId] = useState<string>("");
  const [sessionUri, setSessionUri] = useState<string>("");
  const pauseRequestedRef = useRef<boolean>(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  // Edit History Metadata state
  const [editingJob, setEditingJob] = useState<PublishJobItem | null>(null);
  const [editTitle, setEditTitle] = useState<string>("");
  const [editDesc, setEditDesc] = useState<string>("");
  const [editTagsCsv, setEditTagsCsv] = useState<string>("");
  const [editPlaylist, setEditPlaylist] = useState<string>("");
  const [editMadeForKids, setEditMadeForKids] = useState<boolean>(false);
  const [editSyncYouTube, setEditSyncYouTube] = useState<boolean>(false);

  const [statusMsg, setStatusMsg] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [vercelAuthConfigured, setVercelAuthConfigured] = useState<boolean>(true);
  const [vercelAuthenticated, setVercelAuthenticated] = useState<boolean>(false);
  const [adminTokenInput, setAdminTokenInput] = useState<string>("");

  const selectedChannel = channels.find((c) => c.slug === selectedSlug) || channels[0];

  const loadLocalHistory = useCallback((): PublishJobItem[] => {
    if (typeof window === "undefined") return [];
    try {
      const raw = window.localStorage.getItem(LOCAL_HISTORY_KEY);
      return raw ? (JSON.parse(raw) as PublishJobItem[]) : [];
    } catch {
      return [];
    }
  }, []);

  const persistLocalHistory = useCallback((items: PublishJobItem[]) => {
    if (typeof window === "undefined") return;
    try {
      window.localStorage.setItem(LOCAL_HISTORY_KEY, JSON.stringify(items.slice(0, 60)));
    } catch {
      // ignore quota errors
    }
  }, []);

  const refreshState = useCallback(async () => {
    // Prefer local/configured FastAPI backend if reachable; cleanly degrade to Vercel Next.js API routes otherwise
    try {
      const [cRes, hRes] = await Promise.all([
        fetch(`${API_BASE}/api/channels`, { cache: "no-store" }),
        fetch(`${API_BASE}/api/publish-jobs?limit=50`, { cache: "no-store" }),
      ]);
      if (cRes.ok) {
        const cData = await cRes.json();
        setBackendMode("backend");
        setAutoPublishEnabled(Boolean(cData.global_auto_publish_enabled));
        const mapped: StudioChannelSpec[] = (cData.channels || []).map((c: Record<string, unknown>) => {
          const seed = STUDIO_FIVE_CHANNELS.find((s) => s.slug === c.slug);
          const meta = (c.metadata_defaults || {}) as Record<string, unknown>;
          const cred = (c.credentials || {}) as Record<string, unknown>;
          const branding = (c.branding || {}) as Record<string, unknown>;
          return {
            id: String(c.id),
            slug: String(c.slug),
            name: String(c.name),
            niche: String(c.niche || seed?.niche || ""),
            tagline: String(c.tagline || seed?.tagline || ""),
            credential_env_prefix: String(c.credential_env_prefix || seed?.credential_env_prefix || ""),
            category_id: String(meta.category_id || seed?.category_id || "22"),
            audience_classification: (c.audience_classification as "general" | "made_for_kids") || "general",
            made_for_kids_default: Boolean(c.made_for_kids_default),
            default_language: String(c.default_language || "en"),
            primary_color: String(branding.primary_color || seed?.primary_color || "#38BDF8"),
            youtube_handle: String(cred.verified_channel_handle || meta.youtube_handle || seed?.youtube_handle || ""),
            youtube_channel_ref: String(cred.verified_channel_id || c.youtube_channel_ref || seed?.youtube_channel_ref || ""),
            tags: Array.isArray(meta.tags) ? (meta.tags as string[]) : seed?.tags || [],
            playlists: Array.isArray(meta.playlists) ? (meta.playlists as string[]) : seed?.playlists || ["Season 1"],
            oauth_configured: Boolean(cred.oauth_configured),
            is_active: c.is_active !== false,
          };
        });
        if (mapped.length > 0) setChannels(mapped);
        if (hRes.ok) {
          const hj = await hRes.json();
          setHistory(hj.publish_jobs || []);
        }
        return;
      }
    } catch {
      // Fallback to Vercel standalone Next.js API routes below
    }

    try {
      const [vRes, aRes] = await Promise.all([
        fetch("/api/studio/channels", { cache: "no-store" }),
        fetch("/api/studio/auth", { cache: "no-store" }),
      ]);
      if (vRes.ok) {
        const vd = await vRes.json();
        setBackendMode("vercel");
        setAutoPublishEnabled(Boolean(vd.global_auto_publish_enabled));
        if (Array.isArray(vd.channels) && vd.channels.length > 0) {
          setChannels(vd.channels);
        }
      }
      if (aRes.ok) {
        const ad = await aRes.json();
        setVercelAuthConfigured(Boolean(ad.auth_configured));
        setVercelAuthenticated(Boolean(ad.authenticated));
      }
    } catch {
      setBackendMode("vercel");
    }
    setHistory(loadLocalHistory());
  }, [loadLocalHistory]);

  useEffect(() => {
    refreshState();
  }, [refreshState]);

  // Populate channel defaults when switching channels
  useEffect(() => {
    if (!selectedChannel) return;
    setCategoryId(selectedChannel.category_id || "22");
    setMadeForKids(Boolean(selectedChannel.made_for_kids_default));
    setPlaylistName(selectedChannel.playlists[0] || "Season 1");
    if (!tagsCsv) {
      setTagsCsv((selectedChannel.tags || []).join(", "));
    }
  }, [selectedChannel, tagsCsv]);

  useEffect(() => {
    return () => {
      if (videoPreviewUrl) URL.revokeObjectURL(videoPreviewUrl);
      if (thumbPreviewUrl) URL.revokeObjectURL(thumbPreviewUrl);
    };
  }, [videoPreviewUrl, thumbPreviewUrl]);

  async function getAdminHeaders(): Promise<Record<string, string>> {
    if (backendMode !== "backend") return {};
    try {
      const r = await fetch(`${API_BASE}/api/security/session-token`);
      if (r.ok) {
        const d = await r.json();
        if (d.admin_token) return { "X-Nexus-Admin-Token": String(d.admin_token) };
      }
    } catch {
      // ignore
    }
    return {};
  }

  async function unlockVercelAdmin() {
    setErrorMsg("");
    try {
      const r = await fetch("/api/studio/auth", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: adminTokenInput }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) {
        setErrorMsg(String(d.detail || `Admin unlock failed (${r.status}).`));
        return;
      }
      setAdminTokenInput("");
      setVercelAuthenticated(true);
      setStatusMsg("Studio Admin session unlocked (HttpOnly signed cookie).");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    }
  }

  async function lockVercelAdmin() {
    await fetch("/api/studio/auth", { method: "DELETE" });
    setVercelAuthenticated(false);
    setStatusMsg("Studio Admin session locked.");
  }

  function handleSelectChannel(ch: StudioChannelSpec) {
    setSelectedSlug(ch.slug);
    setCategoryId(ch.category_id || "22");
    setMadeForKids(Boolean(ch.made_for_kids_default));
    setPlaylistName(ch.playlists[0] || "Season 1");
    setTagsCsv((ch.tags || []).join(", "));
    if (!autoPublishEnabled) setPrivacyStatus("private");
    setStatusMsg(`Selected Channel: ${ch.name} (${ch.youtube_handle || ch.slug})`);
  }

  async function handleVideoPicked(file: File | null) {
    if (videoPreviewUrl) URL.revokeObjectURL(videoPreviewUrl);
    setVideoFile(file);
    setProgressPct(0);
    setUploadedBytes(0);
    setUploadState("idle");
    setSessionUri("");
    setCurrentJobId("");
    if (!file) {
      setVideoPreviewUrl("");
      setVideoHash("");
      return;
    }
    setVideoPreviewUrl(URL.createObjectURL(file));
    if (!title) {
      setTitle(file.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").slice(0, 98));
    }
    const hex = await sha256Hex(file);
    setVideoHash(hex);
  }

  function handleThumbPicked(file: File | null) {
    if (thumbPreviewUrl) URL.revokeObjectURL(thumbPreviewUrl);
    setThumbFile(file);
    setThumbDims("");
    if (!file) {
      setThumbPreviewUrl("");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setErrorMsg(`Thumbnail '${file.name}' is ${formatBytes(file.size)} — YouTube limits custom thumbnails to 2 MB max.`);
    } else {
      setErrorMsg("");
    }
    const url = URL.createObjectURL(file);
    setThumbPreviewUrl(url);
    const img = new window.Image();
    img.onload = () => setThumbDims(`${img.naturalWidth}×${img.naturalHeight}`);
    img.src = url;
  }

  async function startOrResumeUpload() {
    setErrorMsg("");
    if (!selectedChannel) return;
    if (!videoFile) {
      setErrorMsg("Select a local MP4 video file from your laptop first.");
      return;
    }
    if (!humanApproved || !licensingCleared) {
      setErrorMsg("Approval-Only Gate: Check both Human Approval and Licensing/Attribution clearance before uploading.");
      return;
    }
    if (!autoPublishEnabled && privacyStatus !== "private") {
      setErrorMsg("Public/unlisted publishing is disabled. Keep Privacy on 'private' (approval-only).");
      return;
    }

    pauseRequestedRef.current = false;
    const ac = new AbortController();
    abortControllerRef.current = ac;

    let activeJobId = currentJobId;
    let activeSessionUri = sessionUri;
    let offset = uploadState === "paused" ? uploadedBytes : 0;

    try {
      const adminHdrs = await getAdminHeaders();

      // Step 1: Create or reuse Resumable Upload Session URI
      if (!activeSessionUri) {
        setUploadState("initializing");
        setStatusMsg(`Initiating isolated resumable session for ${selectedChannel.name}...`);
        const tags = tagsCsv.split(",").map((s) => s.trim()).filter(Boolean);

        const initEndpoint =
          backendMode === "backend"
            ? `${API_BASE}/api/channels/${selectedChannel.id}/resumable-upload/init`
            : "/api/studio/resumable-init";

        const initRes = await fetch(initEndpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json", ...adminHdrs },
          body: JSON.stringify({
            target_channel_slug: selectedChannel.slug,
            title: title || videoFile.name,
            description,
            tags,
            category_id: categoryId,
            playlist_name: playlistName,
            scheduled_for: scheduledFor || null,
            privacy_status: autoPublishEnabled ? privacyStatus : "private",
            made_for_kids: madeForKids,
            contains_synthetic_media: syntheticMedia,
            file_name: videoFile.name,
            file_size_bytes: videoFile.size,
            content_type: videoFile.type || "video/mp4",
            content_hash: videoHash,
            human_approved: humanApproved,
            licensing_cleared: licensingCleared,
            approved_by: approvedBy,
          }),
          signal: ac.signal,
        });
        const initData = await initRes.json();
        if (!initRes.ok || !initData.session_uri) {
          const reason = initData?.job?.blocker_reason || initData.detail || "Could not initialize resumable YouTube session.";
          throw new Error(reason);
        }
        activeSessionUri = String(initData.session_uri);
        activeJobId = String(initData.job?.id || `vercel_${Date.now()}`);
        setSessionUri(activeSessionUri);
        setCurrentJobId(activeJobId);

        if (backendMode === "vercel") {
          const staged: PublishJobItem = {
            id: activeJobId,
            channel_id: selectedChannel.id,
            target_channel_slug: selectedChannel.slug,
            verified_channel_match: true,
            privacy_status: "private",
            title: title || videoFile.name,
            description,
            tags,
            playlist_name: playlistName,
            scheduled_for: scheduledFor || null,
            made_for_kids: madeForKids,
            contains_synthetic_media: syntheticMedia,
            content_hash: videoHash,
            status: "UPLOADING",
            file_name: videoFile.name,
            created_at: new Date().toISOString(),
          };
          const updatedHist = [staged, ...history];
          setHistory(updatedHist);
          persistLocalHistory(updatedHist);
        }
      }

      // Step 2: Stream file in 4 MB Content-Range chunks
      setUploadState("uploading");
      const total = videoFile.size;
      let externalVideoId = "";

      while (offset < total) {
        if (pauseRequestedRef.current) {
          setUploadState("paused");
          setStatusMsg(`Resumable upload paused at ${Math.round((offset / total) * 100)}% (${formatBytes(offset)} / ${formatBytes(total)}).`);
          return;
        }
        const nextEnd = Math.min(offset + CHUNK_SIZE_BYTES, total);
        const blobSlice = videoFile.slice(offset, nextEnd);

        let chunkOk = false;
        // Prefer direct Google Resumable PUT (bypasses Vercel 4.5 MB function limit cleanly); fallback to FastAPI chunk proxy if running locally
        if (backendMode === "vercel") {
          const putRes = await fetch(activeSessionUri, {
            method: "PUT",
            headers: {
              "Content-Type": videoFile.type || "video/mp4",
              "Content-Range": `bytes ${offset}-${nextEnd - 1}/${total}`,
            },
            body: blobSlice,
            signal: ac.signal,
          });
          if (putRes.status === 200 || putRes.status === 201) {
            const ytDone = (await putRes.json().catch(() => ({}))) as { id?: string };
            externalVideoId = String(ytDone.id || "");
            chunkOk = true;
          } else if (putRes.status === 308) {
            chunkOk = true;
          } else {
            throw new Error(`YouTube chunk upload returned HTTP ${putRes.status}.`);
          }
        } else {
          const relayRes = await fetch(
            `${API_BASE}/api/publish-jobs/${activeJobId}/chunk?start_byte=${offset}&total_bytes=${total}`,
            {
              method: "PUT",
              headers: { "Content-Type": "application/octet-stream", ...adminHdrs },
              body: blobSlice,
              signal: ac.signal,
            }
          );
          const relayJson = await relayRes.json();
          if (!relayRes.ok) {
            throw new Error(relayJson.detail || `Chunk relay failed (${relayRes.status}).`);
          }
          if (relayJson.external_video_id) {
            externalVideoId = String(relayJson.external_video_id);
          }
          chunkOk = true;
        }

        if (chunkOk) {
          offset = nextEnd;
          setUploadedBytes(offset);
          setProgressPct(Math.round((offset / total) * 100));
        }
      }

      // Step 3: Optional custom thumbnail upload (<= 2 MB)
      if (thumbFile && externalVideoId) {
        setStatusMsg(`Uploading custom thumbnail (${thumbFile.name}) for video ${externalVideoId}...`);
        const thumbEndpoint =
          backendMode === "backend"
            ? `${API_BASE}/api/publish-jobs/${activeJobId}/thumbnail`
            : `/api/studio/thumbnail?channel_slug=${encodeURIComponent(selectedChannel.slug)}&video_id=${encodeURIComponent(externalVideoId)}`;
        const tRes = await fetch(thumbEndpoint, {
          method: "POST",
          headers: { "Content-Type": thumbFile.type || "image/jpeg", ...adminHdrs },
          body: thumbFile,
        });
        if (!tRes.ok) {
          const td = await tRes.json().catch(() => ({}));
          setErrorMsg(`Video uploaded (${externalVideoId}), but thumbnail failed: ${td.detail || tRes.status}`);
        }
      }

      // Step 4: Optional SRT caption track upload (requires youtube.force-ssl)
      if (captionFile && externalVideoId) {
        setStatusMsg(`Uploading SRT captions (${captionLang.toUpperCase()}) for video ${externalVideoId}...`);
        const capEndpoint =
          backendMode === "backend"
            ? `${API_BASE}/api/publish-jobs/${activeJobId}/captions?language=${encodeURIComponent(captionLang)}`
            : `/api/studio/captions?channel_slug=${encodeURIComponent(selectedChannel.slug)}&video_id=${encodeURIComponent(externalVideoId)}&language=${encodeURIComponent(captionLang)}`;
        const cRes = await fetch(capEndpoint, {
          method: "POST",
          headers: { "Content-Type": "application/x-subrip", ...adminHdrs },
          body: captionFile,
        });
        if (!cRes.ok) {
          const cd = await cRes.json().catch(() => ({}));
          setErrorMsg(`Video uploaded (${externalVideoId}), but caption upload failed: ${cd.detail || cRes.status}`);
        }
      }

      if (backendMode === "vercel" && externalVideoId) {
        const nextHist = loadLocalHistory().map((h) =>
          h.id === activeJobId ? { ...h, status: "UPLOADED_PRIVATE", external_video_id: externalVideoId } : h
        );
        setHistory(nextHist);
        persistLocalHistory(nextHist);
      }

      setUploadState("completed");
      setSessionUri("");
      setStatusMsg(`Private resumable upload complete for ${selectedChannel.name} (video_id=${externalVideoId || "recorded"}).`);
      await refreshState();
    } catch (err) {
      if ((err as Error).name === "AbortError") {
        setUploadState("idle");
        setStatusMsg("Upload aborted.");
      } else {
        setUploadState("error");
        setErrorMsg(err instanceof Error ? err.message : String(err));
      }
      await refreshState();
    }
  }

  function handlePauseUpload() {
    pauseRequestedRef.current = true;
  }

  function handleAbortUpload() {
    abortControllerRef.current?.abort();
    pauseRequestedRef.current = false;
    setUploadState("idle");
    setProgressPct(0);
    setUploadedBytes(0);
    setSessionUri("");
    setCurrentJobId("");
  }

  function openEditModal(job: PublishJobItem) {
    setEditingJob(job);
    setEditTitle(job.title);
    setEditDesc(job.description || "");
    setEditTagsCsv((job.tags || []).join(", "));
    setEditPlaylist(job.playlist_name || "Season 1");
    setEditMadeForKids(Boolean(job.made_for_kids));
    setEditSyncYouTube(Boolean(job.external_video_id));
  }

  async function saveEditedMetadata() {
    if (!editingJob) return;
    setErrorMsg("");
    const tags = editTagsCsv.split(",").map((s) => s.trim()).filter(Boolean);
    try {
      const adminHdrs = await getAdminHeaders();
      if (backendMode === "backend") {
        const res = await fetch(`${API_BASE}/api/publish-jobs/${editingJob.id}/metadata`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json", ...adminHdrs },
          body: JSON.stringify({
            title: editTitle,
            description: editDesc,
            tags,
            playlist_name: editPlaylist,
            made_for_kids: editMadeForKids,
            sync_youtube: editSyncYouTube,
          }),
        });
        const d = await res.json();
        if (!res.ok) throw new Error(d.detail || `Metadata save failed (${res.status}).`);
      } else {
        if (editSyncYouTube && editingJob.external_video_id) {
          const res = await fetch("/api/studio/metadata", {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              channel_slug: editingJob.target_channel_slug,
              video_id: editingJob.external_video_id,
              title: editTitle,
              description: editDesc,
              tags,
              made_for_kids: editMadeForKids,
              privacy_status: "private",
            }),
          });
          const d = await res.json();
          if (!res.ok) throw new Error(d.detail || `YouTube metadata update failed (${res.status}).`);
        }
        const updated = loadLocalHistory().map((item) =>
          item.id === editingJob.id
            ? { ...item, title: editTitle, description: editDesc, tags, playlist_name: editPlaylist, made_for_kids: editMadeForKids }
            : item
        );
        setHistory(updated);
        persistLocalHistory(updated);
      }
      setStatusMsg(`Updated metadata for '${editTitle}'.`);
      setEditingJob(null);
      await refreshState();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <main className="container">
      <header className="header">
        <div>
          <h1 style={{ margin: 0, fontSize: "1.55rem" }}>NEXUS AI Studio — 5-Channel Upload Dashboard</h1>
          <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.88rem" }}>
            Resumable YouTube Uploads • Laptop MP4 &amp; Thumbnail Staging • Metadata Editor • Approval-Only Gate (₹0)
          </p>
        </div>
        <div className="row">
          <span className={`badge ${backendMode === "backend" ? "ok" : ""}`}>
            Mode: {backendMode === "backend" ? "Local FastAPI + DPAPI Vault" : "Vercel Standalone API"}
          </span>
          <span className="badge warn">
            Publishing: {autoPublishEnabled ? "AUTHORIZED" : "APPROVAL-ONLY (PRIVATE LOCK)"}
          </span>
          <Link href="/" style={{ textDecoration: "none" }}>
            <button type="button" className="secondary">← Back to Studio Hub</button>
          </Link>
        </div>
      </header>

      <div className="card" style={{ marginBottom: 16, borderColor: "#f59e0b", background: "#14182a" }}>
        <strong>Approval-Only Safeguard Active:</strong> Public auto-publishing is disabled (`private` lock enforced). Beyond Reality Studio Episode 001 is preserved locally and has <strong>not</strong> been auto-uploaded or published.
      </div>

      {backendMode === "vercel" && (
        <div className="card" style={{ marginBottom: 16, borderColor: vercelAuthenticated ? "var(--ok)" : "#3b82f6", background: "#0d162b" }}>
          <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
            <div>
              <strong>Vercel Publishing Endpoint Protection:</strong>{" "}
              {!vercelAuthConfigured
                ? "Unconfigured — set NEXUS_STUDIO_ADMIN_TOKEN (>=16 chars) in Vercel Env Vars."
                : vercelAuthenticated
                  ? "Unlocked (HttpOnly signed session active)."
                  : "Locked — enter NEXUS_STUDIO_ADMIN_TOKEN to unlock uploads & metadata edits."}
            </div>
            {vercelAuthenticated ? (
              <button type="button" className="secondary" onClick={lockVercelAdmin}>Lock Session</button>
            ) : (
              <div className="row" style={{ gap: 8 }}>
                <input
                  type="password"
                  placeholder="NEXUS_STUDIO_ADMIN_TOKEN"
                  value={adminTokenInput}
                  onChange={(e) => setAdminTokenInput(e.target.value)}
                  style={{ width: 240, margin: 0 }}
                />
                <button type="button" onClick={unlockVercelAdmin} disabled={!adminTokenInput.trim()}>
                  Unlock Studio
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {statusMsg && (
        <div className="card" style={{ marginBottom: 14, borderColor: "var(--ok)" }}>
          <strong>Status:</strong> {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div className="card" style={{ marginBottom: 14, borderColor: "var(--err)" }}>
          <strong>Error / Gate:</strong> {errorMsg}
        </div>
      )}

      {/* 1. FIVE CHANNEL SELECTORS */}
      <section className="card" style={{ marginBottom: 18 }}>
        <h2>1. Select Target YouTube Channel ({channels.length} / 5)</h2>
        <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 10, marginBottom: 0 }}>
          {channels.map((ch, idx) => {
            const selected = ch.slug === selectedSlug;
            return (
              <div
                key={ch.slug}
                onClick={() => handleSelectChannel(ch)}
                className="card"
                style={{
                  cursor: "pointer",
                  padding: 12,
                  background: selected ? "#162447" : "#0d1528",
                  borderColor: selected ? ch.primary_color : "var(--panel-border)",
                  borderWidth: selected ? 2 : 1,
                }}
              >
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                  <span className="badge">CH {idx + 1}</span>
                  <span className={`badge ${ch.oauth_configured ? "ok" : "warn"}`}>
                    {ch.oauth_configured ? "OAuth Ready" : "OAuth Needed"}
                  </span>
                </div>
                <strong style={{ fontSize: "0.95rem", display: "block", marginTop: 4 }}>{ch.name}</strong>
                <div style={{ fontSize: "0.75rem", color: "#38bdf8", marginTop: 2 }}>{ch.youtube_handle || ch.slug}</div>
                <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 4 }}>
                  ID: <code>{ch.youtube_channel_ref.slice(0, 22)}</code>
                </div>
                <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 2 }}>
                  Audience: {ch.made_for_kids_default ? "Made for Kids" : "General"} • Cat {ch.category_id}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* 2. LAPTOP FILE PICKERS & METADATA EDITOR */}
      <div className="grid" style={{ gridTemplateColumns: "1fr 1.25fr", gap: 16 }}>
        <section className="card">
          <h2>2. Select Laptop Video (MP4) &amp; Thumbnail</h2>
          <label htmlFor="mp4-picker">Video File (MP4 / Vertical or 16:9)</label>
          <input
            id="mp4-picker"
            type="file"
            accept="video/mp4,video/*"
            onChange={(e) => handleVideoPicked(e.target.files?.[0] || null)}
          />
          {videoFile && (
            <div style={{ fontSize: "0.78rem", color: "var(--muted)", marginBottom: 10 }}>
              <div><strong>File:</strong> {videoFile.name} ({formatBytes(videoFile.size)})</div>
              {videoHash && <div><strong>SHA-256:</strong> <code>{videoHash.slice(0, 20)}…</code></div>}
              {videoPreviewUrl && (
                <video
                  controls
                  src={videoPreviewUrl}
                  style={{ width: "100%", maxHeight: 280, borderRadius: 8, marginTop: 8, background: "#000" }}
                />
              )}
            </div>
          )}

          <label htmlFor="thumb-picker" style={{ marginTop: 8 }}>Custom Thumbnail (1280×720 JPG/PNG, max 2 MB)</label>
          <input
            id="thumb-picker"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) => handleThumbPicked(e.target.files?.[0] || null)}
          />
          {thumbFile && (
            <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
              <div><strong>Thumbnail:</strong> {thumbFile.name} ({formatBytes(thumbFile.size)}{thumbDims ? `, ${thumbDims}` : ""})</div>
              {thumbPreviewUrl && (
                <img
                  src={thumbPreviewUrl}
                  alt="Selected Thumbnail Preview"
                  style={{ width: "100%", maxHeight: 190, objectFit: "contain", borderRadius: 8, marginTop: 8, border: "1px solid var(--panel-border)" }}
                />
              )}
            </div>
          )}

          <label htmlFor="caption-picker" style={{ marginTop: 12 }}>Optional Subtitles (.srt, requires youtube.force-ssl)</label>
          <div className="row" style={{ gap: 8 }}>
            <input
              id="caption-picker"
              type="file"
              accept=".srt,text/plain,application/x-subrip"
              onChange={(e) => setCaptionFile(e.target.files?.[0] || null)}
              style={{ flex: 2 }}
            />
            <select
              aria-label="Caption Language"
              value={captionLang}
              onChange={(e) => setCaptionLang(e.target.value)}
              style={{ flex: 1 }}
            >
              <option value="en">EN</option>
              <option value="te">TE</option>
              <option value="hi">HI</option>
            </select>
          </div>
          {captionFile && (
            <div style={{ fontSize: "0.76rem", color: "var(--muted)" }}>
              <strong>Captions:</strong> {captionFile.name} ({formatBytes(captionFile.size)}, {captionLang.toUpperCase()})
            </div>
          )}
        </section>

        <section className="card">
          <h2>3. Video Metadata &amp; Approval-Only Gate</h2>
          <label htmlFor="meta-title">Title ({title.length}/100)</label>
          <input
            id="meta-title"
            maxLength={100}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. What If Earth Stopped Spinning for 5 Seconds? #shorts #science"
          />

          <label htmlFor="meta-desc">Description</label>
          <textarea
            id="meta-desc"
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Hypothetical science framing, verified facts, and synthetic media disclosure..."
          />

          <div className="row">
            <div style={{ flex: 1 }}>
              <label htmlFor="meta-tags">Tags (comma-separated)</label>
              <input id="meta-tags" value={tagsCsv} onChange={(e) => setTagsCsv(e.target.value)} />
            </div>
            <div style={{ flex: 1 }}>
              <label htmlFor="meta-cat">YouTube Category</label>
              <select id="meta-cat" value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
                {CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>{opt.label}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="row">
            <div style={{ flex: 1 }}>
              <label htmlFor="meta-pl">Playlist</label>
              <select id="meta-pl" value={playlistName} onChange={(e) => setPlaylistName(e.target.value)}>
                {(selectedChannel?.playlists || ["Season 1"]).map((pl) => (
                  <option key={pl} value={pl}>{pl}</option>
                ))}
              </select>
            </div>
            <div style={{ flex: 1 }}>
              <label htmlFor="meta-priv">Visibility (Approval-Only Lock)</label>
              <select
                id="meta-priv"
                value={autoPublishEnabled ? privacyStatus : "private"}
                disabled={!autoPublishEnabled}
                onChange={(e) => setPrivacyStatus(e.target.value as "private" | "unlisted" | "public")}
              >
                <option value="private">Private (Approval-Only Default)</option>
                <option value="unlisted">Unlisted (Requires Auto-Publish Auth)</option>
                <option value="public">Public (Disabled Until Approved)</option>
              </select>
            </div>
          </div>

          <div className="row" style={{ marginBottom: 10 }}>
            <div style={{ flex: 1 }}>
              <label htmlFor="meta-sched">Optional Scheduled Publish (ISO / local)</label>
              <input
                id="meta-sched"
                type="datetime-local"
                value={scheduledFor}
                onChange={(e) => setScheduledFor(e.target.value)}
              />
            </div>
            <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 6, paddingTop: 14 }}>
              <label style={{ display: "flex", alignItems: "center", gap: 8, margin: 0, cursor: "pointer" }}>
                <input type="checkbox" style={{ width: "auto", margin: 0 }} checked={madeForKids} onChange={(e) => setMadeForKids(e.target.checked)} />
                Self-declared Made for Kids
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: 8, margin: 0, cursor: "pointer" }}>
                <input type="checkbox" style={{ width: "auto", margin: 0 }} checked={syntheticMedia} onChange={(e) => setSyntheticMedia(e.target.checked)} />
                Contains Synthetic / Altered Media
              </label>
            </div>
          </div>

          <div className="card" style={{ background: "#0b1224", padding: 12, marginBottom: 12, borderColor: "#1d4ed8" }}>
            <div style={{ fontSize: "0.8rem", fontWeight: 700, marginBottom: 6 }}>Founder Approval Sign-Off (Required)</div>
            <label style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer" }}>
              <input type="checkbox" style={{ width: "auto", margin: 0 }} checked={humanApproved} onChange={(e) => setHumanApproved(e.target.checked)} />
              I confirm this video passed visual, audio, and factual review for {selectedChannel?.name}.
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer", marginTop: 4 }}>
              <input type="checkbox" style={{ width: "auto", margin: 0 }} checked={licensingCleared} onChange={(e) => setLicensingCleared(e.target.checked)} />
              Licensing &amp; synthetic disclosure verified (₹0 commercial clearance).
            </label>
            <div style={{ marginTop: 8 }}>
              <label htmlFor="approved-by">Reviewer</label>
              <input id="approved-by" value={approvedBy} onChange={(e) => setApprovedBy(e.target.value)} style={{ marginBottom: 0 }} />
            </div>
          </div>

          {/* Upload Progress & Resumable Controls */}
          <div style={{ marginBottom: 10 }}>
            <div className="row" style={{ justifyContent: "space-between", fontSize: "0.8rem", marginBottom: 4 }}>
              <span>Resumable Progress: <strong>{progressPct}%</strong> ({uploadState.toUpperCase()})</span>
              <span>{videoFile ? `${formatBytes(uploadedBytes)} / ${formatBytes(videoFile.size)}` : "No video selected"}</span>
            </div>
            <div style={{ width: "100%", height: 10, background: "#090f1d", borderRadius: 999, overflow: "hidden", border: "1px solid var(--panel-border)" }}>
              <div style={{ width: `${progressPct}%`, height: "100%", background: uploadState === "error" ? "var(--err)" : "#38bdf8", transition: "width 0.2s ease" }} />
            </div>
          </div>

          <div className="row">
            <button
              type="button"
              onClick={startOrResumeUpload}
              disabled={!videoFile || !humanApproved || !licensingCleared || uploadState === "uploading" || uploadState === "initializing"}
            >
              {uploadState === "paused" ? "Resume Resumable Upload" : "Start Private Resumable Upload"}
            </button>
            <button
              type="button"
              className="secondary"
              onClick={handlePauseUpload}
              disabled={uploadState !== "uploading"}
            >
              Pause
            </button>
            <button
              type="button"
              className="danger"
              onClick={handleAbortUpload}
              disabled={uploadState === "idle"}
            >
              Cancel / Reset
            </button>
          </div>
        </section>
      </div>

      {/* 4. UPLOAD HISTORY & POST-UPLOAD METADATA EDITOR */}
      <section className="card" style={{ marginTop: 18 }}>
        <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
          <h2 style={{ margin: 0 }}>4. Upload History &amp; Metadata Editing ({history.length})</h2>
          <button type="button" className="secondary" onClick={refreshState}>Refresh History</button>
        </div>

        {editingJob && (
          <div className="card" style={{ background: "#0a1329", borderColor: "#38bdf8", marginBottom: 14 }}>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
              <strong>Edit Metadata — {editingJob.target_channel_slug} ({editingJob.external_video_id || "staged"})</strong>
              <button type="button" className="secondary" onClick={() => setEditingJob(null)}>Close</button>
            </div>
            <label>Title</label>
            <input value={editTitle} maxLength={100} onChange={(e) => setEditTitle(e.target.value)} />
            <label>Description</label>
            <textarea rows={3} value={editDesc} onChange={(e) => setEditDesc(e.target.value)} />
            <div className="row">
              <div style={{ flex: 1 }}>
                <label>Tags (comma-separated)</label>
                <input value={editTagsCsv} onChange={(e) => setEditTagsCsv(e.target.value)} />
              </div>
              <div style={{ flex: 1 }}>
                <label>Playlist</label>
                <input value={editPlaylist} onChange={(e) => setEditPlaylist(e.target.value)} />
              </div>
            </div>
            <div className="row" style={{ marginBottom: 10 }}>
              <label style={{ display: "flex", alignItems: "center", gap: 8, margin: 0 }}>
                <input type="checkbox" style={{ width: "auto", margin: 0 }} checked={editMadeForKids} onChange={(e) => setEditMadeForKids(e.target.checked)} />
                Made for Kids
              </label>
              {editingJob.external_video_id && (
                <label style={{ display: "flex", alignItems: "center", gap: 8, margin: 0 }}>
                  <input type="checkbox" style={{ width: "auto", margin: 0 }} checked={editSyncYouTube} onChange={(e) => setEditSyncYouTube(e.target.checked)} />
                  Sync changes to YouTube Video ({editingJob.external_video_id})
                </label>
              )}
            </div>
            <button type="button" onClick={saveEditedMetadata}>Save Metadata Changes</button>
          </div>
        )}

        {history.length === 0 ? (
          <p style={{ color: "var(--muted)", fontSize: "0.84rem", margin: 0 }}>
            No upload jobs recorded yet. Staged and completed uploads across all 5 channels appear here with SHA-256 verification and metadata edit controls.
          </p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Channel</th>
                <th>Title</th>
                <th>Visibility</th>
                <th>Status</th>
                <th>YouTube Video ID</th>
                <th>Content Hash</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {history.map((job) => (
                <tr key={job.id}>
                  <td><code>{job.target_channel_slug}</code></td>
                  <td>{job.title}</td>
                  <td><span className="badge">{job.privacy_status}</span></td>
                  <td>
                    <span className={`badge ${job.status === "UPLOADED_PRIVATE" || job.status === "PUBLISHED" ? "ok" : job.status === "BLOCKED" ? "err" : "warn"}`}>
                      {job.status}
                    </span>
                    {job.blocker_reason && (
                      <div style={{ fontSize: "0.72rem", color: "#fca5a5", marginTop: 2 }}>{job.blocker_reason}</div>
                    )}
                  </td>
                  <td>{job.external_video_id ? <code>{job.external_video_id}</code> : "—"}</td>
                  <td><code>{(job.content_hash || "").slice(0, 12) || "—"}</code></td>
                  <td>
                    <button type="button" className="secondary" onClick={() => openEditModal(job)}>Edit Metadata</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <footer style={{ marginTop: 22, paddingTop: 14, borderTop: "1px solid var(--panel-border)", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, fontSize: "0.8rem", color: "var(--muted)" }}>
        <span>KnowledgeStream AI &amp; NEXUS AI Studio &bull; Approval-Only Creator Tools</span>
        <div className="row" style={{ gap: 14 }}>
          <Link href="/privacy-policy" style={{ color: "var(--accent-2)" }}>Privacy Policy</Link>
          <Link href="/terms" style={{ color: "var(--accent-2)" }}>Terms of Service</Link>
          <a href="mailto:admin@knowledgestreamai.com" style={{ color: "var(--accent-2)" }}>admin@knowledgestreamai.com</a>
        </div>
      </footer>
    </main>
  );
}
