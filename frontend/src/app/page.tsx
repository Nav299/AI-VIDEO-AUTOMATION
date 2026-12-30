"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import MultiChannelMasterHub from "../components/MultiChannelMasterHub";
import BenchmarkSamplesV2 from "../components/BenchmarkSamplesV2";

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
  visual_style?: string;
  render_quality?: string;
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
  ram_available_gb: number;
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

interface VisualStyleProfile {
  id: string;
  label: string;
  category?: string;
  available: boolean;
  rendering_engine: string;
  recommended_models?: string;
  gpu_requirements?: string;
  estimated_cost_per_clip_usd?: number;
  is_real_3d: boolean;
  is_neural_video: boolean;
  estimated_seconds_per_10s_clip?: number | null;
  status: string;
  notes: string;
}

interface NeuralPlanResult {
  execution_status: string;
  execution_available: boolean;
  blocker_reason?: string | null;
  story_package: {
    title: string;
    visual_style: string;
    continuity_anchor: string;
    recommended_t2i_model: string;
    recommended_i2v_model: string;
    recommended_consistency_model: string;
    shots: Array<{
      scene_number: number;
      title: string;
      t2i_reference_prompt: string;
      i2v_motion_prompt: string;
      negative_prompt: string;
      lighting: string;
      camera_motion: string;
    }>;
  };
  free_gpu_and_min_cost: {
    minimum_cost_alternatives: Array<{
      option: string;
      stack: string;
      estimated_cost_per_60s_story: string;
      requires: string;
    }>;
  };
}

interface CharacterAssetItem {
  character_key: string;
  name: string;
  category: string;
  species: string;
  rig_type: string;
  animation_capabilities: string[];
  facial_controls: string[];
  available_emotions: string[];
  commercial_use_license: string;
  is_verified_ready: boolean;
}

interface ProviderCapsResponse {
  capabilities: {
    local_engines: Record<string, { available: boolean; provider: string; reason?: string | null; model?: string }>;
    neural_adapters: Array<{ provider: string; available: boolean; workflows: string[]; reason?: string | null }>;
  };
  voices: Record<string, { label: string; length_scale: number; pitch_semitones: number }>;
}

interface Scene3DResult {
  test_id: string;
  video_url: string;
  blender_script_url: string;
  sample_frame_urls: string[];
  lip_sync: { method: string; voice_profile: string; phoneme_count: number; total_duration_s: number };
  render_metrics: {
    rendering_engine: string;
    width: number;
    height: number;
    fps: number;
    total_frames: number;
    duration_seconds: number;
    render_time_seconds: number;
    peak_memory_mb: number;
    output_size_bytes: number;
  };
  blender_status: { available: boolean; blocker_reason?: string | null };
}

interface FreeNeuralRunItem {
  id: string;
  title: string;
  provider: string;
  visual_style: string;
  aspect_ratio: string;
  resolution: string;
  scene_count: number;
  premise: string;
  narration_text: string;
  state: string;
  ref_image_path?: string | null;
  ref_image_sha256?: string | null;
  imported_video_path?: string | null;
  imported_video_sha256?: string | null;
  composed_video_path?: string | null;
  composed_video_sha256?: string | null;
  thumbnail_path?: string | null;
  captions_srt_path?: string | null;
  provenance?: Record<string, unknown>;
  logs?: string[];
  error_message?: string | null;
  created_at?: string | null;
}

interface FreeQuotaStatus {
  budget_inr: number;
  paid_services_disabled: boolean;
  credentials: {
    kaggle_cli_installed: boolean;
    kaggle_json_configured: boolean;
    kaggle_ready_for_cli_push: boolean;
    hf_token_configured: boolean;
    colab_ready_via_browser: boolean;
  };
  quota_ledger: {
    kaggle_weekly_gpu_hours_limit: number;
    kaggle_weekly_gpu_hours_used: number;
    kaggle_paused: boolean;
    colab_daily_sessions_used: number;
    hf_zero_gpu_requests_today: number;
    hf_zero_gpu_paused: boolean;
    hf_zero_gpu_pause_reason?: string | null;
  };
  providers: Array<{
    id: string;
    name: string;
    cost: string;
    execution_mode: string;
    auto_paused: boolean;
    pause_reason?: string | null;
    notes: string;
  }>;
  audited_repos: Array<{
    repo: string;
    url: string;
    code_license: string;
    target_platform: string;
    recommended_model: string;
    est_runtime: string;
    security_audit: string;
  }>;
}

interface StorySceneItem {
  id: string;
  scene_index: number;
  title: string;
  target_duration_seconds: number;
  narration_text: string;
  emotion: string;
  action_type: string;
  seed: number;
  conditioning_mode: string;
  ref_image_path?: string | null;
  ref_image_sha256?: string | null;
  video_clip_path?: string | null;
  video_clip_sha256?: string | null;
  video_width?: number | null;
  video_height?: number | null;
  video_duration_seconds?: number | null;
  generation_time_seconds: number;
  model_t2i?: string | null;
  model_i2v?: string | null;
  status: string;
  quality_check?: { passed?: boolean; motion_diff?: number; std_dev?: number; reasons?: string[] };
  error_message?: string | null;
}

interface CinematicStoryProjectItem {
  id: string;
  title: string;
  mode: string;
  premise: string;
  visual_style: string;
  provider: string;
  aspect_ratio: string;
  target_duration_seconds: number;
  scene_count: number;
  completed_scenes: number;
  paused_scenes: number;
  rejected_scenes: number;
  state: string;
  character_bible: Array<{ name: string; species: string; appearance: string; clothing: string }>;
  consistency_sheet_path?: string | null;
  composed_video_path?: string | null;
  composed_video_sha256?: string | null;
  composed_meta?: {
    scenes_included?: number;
    scenes_total?: number;
    native_neural_resolution?: string;
    upscaled_output_resolution?: string;
    max_freeze_hold_seconds?: number;
    final_duration_seconds?: number;
  };
  captions_srt_path?: string | null;
  total_generation_seconds: number;
  logs: string[];
  error_message?: string | null;
  scenes: StorySceneItem[];
}

const EMOTIONS = [
  "happy", "sad", "fearful", "surprised", "excited", "curious", "angry", "calm", "crying", "laughing",
];

export default function StudioDashboard() {
  const [hardware, setHardware] = useState<HardwareInfo | null>(null);
  const [security, setSecurity] = useState<SecurityStatus | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [jobs, setJobs] = useState<JobDetail[]>([]);
  const [selectedJob, setSelectedJob] = useState<JobDetail | null>(null);
  const [styles, setStyles] = useState<VisualStyleProfile[]>([]);
  const [characters, setCharacters] = useState<CharacterAssetItem[]>([]);
  const [caps, setCaps] = useState<ProviderCapsResponse | null>(null);

  const [mode, setMode] = useState<"autonomous" | "user_prompt">("user_prompt");
  const [language, setLanguage] = useState<"en" | "te" | "hi">("en");
  const [targetFormat, setTargetFormat] = useState<
    "youtube_short" | "youtube_long" | "instagram_reel" | "facebook_reel"
  >("youtube_short");
  const [visualStyle, setVisualStyle] = useState("2d_layered_animation");
  const [renderQuality, setRenderQuality] = useState("standard_1080x1920");
  const [userPrompt, setUserPrompt] = useState("The Little Rabbit and the Lost Elephant");
  const [allowDuplicate, setAllowDuplicate] = useState(false);

  // 3D Scene Studio state
  const [char1, setChar1] = useState("clover_rabbit_3d");
  const [char2, setChar2] = useState("bobo_elephant_3d");
  const [emo1Start, setEmo1Start] = useState("curious");
  const [emo1End, setEmo1End] = useState("happy");
  const [emo2Start, setEmo2Start] = useState("sad");
  const [emo2End, setEmo2End] = useState("happy");
  const [envId, setEnvId] = useState("sunlit_forest_glade_env");
  const [voiceId, setVoiceId] = useState("clover_rabbit");
  const [quality3d, setQuality3d] = useState<"draft_540x960" | "hd_720x1280">("draft_540x960");
  const [dialogue3d, setDialogue3d] = useState(
    "Hello Bobo! Do not feel sad, let us follow the sunlit forest trail home together!"
  );
  const [scene3dResult, setScene3dResult] = useState<Scene3DResult | null>(null);
  const [neuralStyle, setNeuralStyle] = useState("anthropomorphic_animals");
  const [neuralPremise, setNeuralPremise] = useState(
    "A small realistic baby monkey wearing a simple shirt discovers a frightened lion cub near a forest path. The monkey approaches gently and comforts the cub."
  );
  const [neuralScenes, setNeuralScenes] = useState(1);
  const [neuralPlan, setNeuralPlan] = useState<NeuralPlanResult | null>(null);
  const [neuralBusy, setNeuralBusy] = useState(false);

  // Zero-Cost Free Execution Workflow state
  const [freeQuota, setFreeQuota] = useState<FreeQuotaStatus | null>(null);
  const [freeRuns, setFreeRuns] = useState<FreeNeuralRunItem[]>([]);
  const [selectedFreeRun, setSelectedFreeRun] = useState<FreeNeuralRunItem | null>(null);
  const [freeTitle, setFreeTitle] = useState("The Baby Monkey and the Frightened Lion Cub");
  const [freeProvider, setFreeProvider] = useState<"hf_public_space" | "kaggle_free_notebook" | "colab_free_notebook">("hf_public_space");
  const [freeAspect, setFreeAspect] = useState<"9:16" | "16:9">("9:16");
  const [freeNarration, setFreeNarration] = useState(
    "In the quiet morning woods, a kind little monkey in a soft shirt gently comforts a frightened lion cub until it feels safe."
  );
  const [freeBusy, setFreeBusy] = useState(false);

  // Multi-Scene (30-60s) Zero-Cost Story Production state
  const [stories, setStories] = useState<CinematicStoryProjectItem[]>([]);
  const [selectedStory, setSelectedStory] = useState<CinematicStoryProjectItem | null>(null);
  const [storyMode, setStoryMode] = useState<"user_prompt" | "autonomous">("user_prompt");
  const [storyStyle, setStoryStyle] = useState<
    "anthropomorphic_animals" | "photorealistic_animals" | "photorealistic_humans" | "cinematic_3d_cartoon"
  >("anthropomorphic_animals");
  const [storyScenesCount, setStoryScenesCount] = useState(6);
  const [storyProvider, setStoryProvider] = useState<"hf_public_space" | "kaggle_free_notebook" | "colab_free_notebook">("hf_public_space");
  const [storyPromptInput, setStoryPromptInput] = useState(
    "A realistic baby monkey wearing a simple cream cloth shirt discovers a frightened lion cub in a sunlit forest, comforts him warmly, walks together, and celebrates peacefully."
  );
  const [storyBusy, setStoryBusy] = useState(false);

  const [statusMsg, setStatusMsg] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [runtimeMode, setRuntimeMode] = useState<"checking" | "local_connected" | "vercel_standalone" | "offline">("checking");
  const [periodicStatus, setPeriodicStatus] = useState<{
    enabled?: boolean;
    running?: boolean;
    ticks_executed?: number;
    execution_mode?: string;
  } | null>(null);
  const [vercelInfo, setVercelInfo] = useState<{
    auth_configured: boolean;
    authenticated: boolean;
    global_auto_publish_enabled: boolean;
    channels_count: number;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [busy3d, setBusy3d] = useState(false);

  const refreshAll = useCallback(async () => {
    try {
      const [hwRes, secRes, anaRes, jobsRes, styRes, chRes, capRes, fqRes, frRes, stRes, perRes] = await Promise.all([
        fetch(`${API_BASE}/api/system/hardware`),
        fetch(`${API_BASE}/api/security/status`),
        fetch(`${API_BASE}/api/analytics/summary`),
        fetch(`${API_BASE}/api/jobs`),
        fetch(`${API_BASE}/api/styles`),
        fetch(`${API_BASE}/api/characters`),
        fetch(`${API_BASE}/api/providers/capabilities`),
        fetch(`${API_BASE}/api/free-workflow/quotas`),
        fetch(`${API_BASE}/api/free-workflow/jobs`),
        fetch(`${API_BASE}/api/stories`),
        fetch(`${API_BASE}/api/scheduler/multi-channel/periodic-status`),
      ]);
      if (!hwRes.ok) {
        throw new Error(`Local backend returned HTTP ${hwRes.status}`);
      }
      setHardware(await hwRes.json());
      if (secRes.ok) setSecurity(await secRes.json());
      if (anaRes.ok) setAnalytics(await anaRes.json());
      if (jobsRes.ok) setJobs(await jobsRes.json());
      if (styRes.ok) setStyles((await styRes.json()).styles || []);
      if (chRes.ok) setCharacters((await chRes.json()).characters || []);
      if (capRes.ok) setCaps(await capRes.json());
      if (fqRes.ok) setFreeQuota(await fqRes.json());
      if (frRes.ok) {
        const list = (await frRes.json()).runs || [];
        setFreeRuns(list);
        if (list.length > 0) {
          setSelectedFreeRun((prev) => (prev ? list.find((x: FreeNeuralRunItem) => x.id === prev.id) || list[0] : list[0]));
        }
      }
      if (stRes.ok) {
        const slist = (await stRes.json()).stories || [];
        setStories(slist);
        if (slist.length > 0) {
          setSelectedStory((prev) => (prev ? slist.find((x: CinematicStoryProjectItem) => x.id === prev.id) || slist[0] : slist[0]));
        }
      }
      if (perRes.ok) {
        setPeriodicStatus(await perRes.json());
      }
      setRuntimeMode("local_connected");
      setErrorMsg("");
    } catch {
      try {
        const [vChanRes, vAuthRes] = await Promise.all([
          fetch("/api/studio/channels", { cache: "no-store" }),
          fetch("/api/studio/auth", { cache: "no-store" }),
        ]);
        if (vChanRes.ok) {
          const vc = await vChanRes.json();
          const va = vAuthRes.ok ? await vAuthRes.json() : { auth_configured: false, authenticated: false };
          setVercelInfo({
            auth_configured: Boolean(va.auth_configured),
            authenticated: Boolean(va.authenticated),
            global_auto_publish_enabled: Boolean(vc.global_auto_publish_enabled),
            channels_count: Array.isArray(vc.channels) ? vc.channels.length : 0,
          });
          setRuntimeMode("vercel_standalone");
          setErrorMsg("");
          return;
        }
      } catch {
        // fall through to offline
      }
      setRuntimeMode("offline");
      setErrorMsg(`Local FastAPI backend unreachable on ${API_BASE} and Vercel standalone API unavailable.`);
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const selectedStyleObj = styles.find((s) => s.id === visualStyle);
  const estTimeText =
    selectedStyleObj?.estimated_seconds_per_10s_clip != null
      ? `~${Math.round(selectedStyleObj.estimated_seconds_per_10s_clip * 6)}s for 60s output`
      : "Unavailable on current hardware/assets";

  async function inspectJob(jobId: string) {
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}`);
    if (res.ok) setSelectedJob(await res.json());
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
          visual_style: visualStyle,
          render_quality: renderQuality,
          character_ids: [char1, char2],
          environment_id: envId,
          voice_id: voiceId,
        }),
      });
      const created = await createRes.json();
      if (!createRes.ok) {
        setErrorMsg(created.detail || "Failed to create job.");
        setStatusMsg("");
        return;
      }
      setSelectedJob(created);
      setStatusMsg(`Step 2/2: Executing production pipeline for job ${created.id.slice(0, 8)}...`);
      const runRes = await fetch(`${API_BASE}/api/jobs/${created.id}/run`, { method: "POST" });
      const completed = await runRes.json();
      if (!runRes.ok) {
        setErrorMsg(completed.detail || "Pipeline execution failed.");
      } else {
        setSelectedJob(completed);
        setStatusMsg(`Job ${completed.id.slice(0, 8)} completed: ${completed.state} (${completed.rendering_mode})`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleRun3DTest(e: React.FormEvent) {
    e.preventDefault();
    setBusy3d(true);
    setErrorMsg("");
    setStatusMsg("Rendering genuine 3D articulated scene + Piper phoneme lip-sync...");
    try {
      const res = await fetch(`${API_BASE}/api/scenes/3d-test`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          visual_style: "stylized_3d_software_rasterizer",
          character_1_id: char1,
          character_2_id: char2,
          character_1_emotion_start: emo1Start,
          character_1_emotion_end: emo1End,
          character_2_emotion_start: emo2Start,
          character_2_emotion_end: emo2End,
          environment_id: envId,
          voice_id: voiceId,
          dialogue_text: dialogue3d,
          render_quality: quality3d,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || "3D test render failed.");
        setStatusMsg("");
      } else {
        setScene3dResult(data);
        setStatusMsg(
          `3D Scene ${data.test_id} rendered (${data.render_metrics.width}x${data.render_metrics.height}, ${data.render_metrics.duration_seconds}s in ${data.render_metrics.render_time_seconds}s).`
        );
      }
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setBusy3d(false);
    }
  }

  async function handlePlanNeuralBenchmark(e: React.FormEvent) {
    e.preventDefault();
    setNeuralBusy(true);
    setErrorMsg("");
    try {
      const res = await fetch(`${API_BASE}/api/neural/benchmark-plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          visual_style: neuralStyle,
          premise: neuralPremise,
          scene_count: neuralScenes,
          aspect_ratio: "9:16",
        }),
      });
      const data: NeuralPlanResult = await res.json();
      setNeuralPlan(data);
      setStatusMsg(
        data.execution_available
          ? "Neural benchmark prompts & provider ready."
          : `Neural benchmark prompts prepared — execution status: ${data.execution_status}`
      );
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setNeuralBusy(false);
    }
  }

  async function handleCreateFreeRun(e: React.FormEvent) {
    e.preventDefault();
    setFreeBusy(true);
    setErrorMsg("");
    setStatusMsg("Creating ₹0 neural workflow package (prompts + Kaggle/Colab notebooks)...");
    try {
      const res = await fetch(`${API_BASE}/api/free-workflow/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: freeTitle,
          provider: freeProvider,
          visual_style: neuralStyle,
          premise: neuralPremise,
          narration_text: freeNarration,
          scene_count: 1,
          aspect_ratio: freeAspect,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || "Failed to create free workflow package.");
      } else {
        setSelectedFreeRun(data);
        setStatusMsg(`Free execution package ${data.id.slice(0, 8)} ready (₹0 budget).`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setFreeBusy(false);
    }
  }

  async function handleRunHfFreeSpace(runId: string) {
    setFreeBusy(true);
    setErrorMsg("");
    setStatusMsg("Submitting authorized 480p request to public HF ZeroGPU Space...");
    try {
      const res = await fetch(`${API_BASE}/api/free-workflow/jobs/${runId}/run-hf`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || "HF Space execution error.");
      } else {
        setSelectedFreeRun(data);
        setStatusMsg(`HF Space state: ${data.state}${data.error_message ? ` — ${data.error_message}` : ""}`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setFreeBusy(false);
    }
  }

  async function handleImportFreeAsset(runId: string, kind: "import-reference-image" | "import-video", file: File) {
    setFreeBusy(true);
    setErrorMsg("");
    setStatusMsg(`Uploading ${file.name} to NEXUS Free Workflow...`);
    try {
      const res = await fetch(`${API_BASE}/api/free-workflow/jobs/${runId}/${kind}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/octet-stream",
          "x-filename": file.name,
        },
        body: file,
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || `Failed to import ${file.name}`);
      } else {
        setSelectedFreeRun(data);
        setStatusMsg(`Imported ${file.name} cleanly (${data.state}).`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setFreeBusy(false);
    }
  }

  async function handleComposeFreeRun(runId: string) {
    setFreeBusy(true);
    setErrorMsg("");
    setStatusMsg("Composing final Short with Piper TTS narration, ducked music, SFX & subtitles...");
    try {
      const res = await fetch(`${API_BASE}/api/free-workflow/jobs/${runId}/compose`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          target_width: selectedFreeRun?.aspect_ratio === "16:9" ? 1280 : 720,
          target_height: selectedFreeRun?.aspect_ratio === "16:9" ? 720 : 1280,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || "Composition failed.");
      } else {
        setSelectedFreeRun(data);
        setStatusMsg(`Final neural Short ready: ${data.id.slice(0, 8)} (COMPOSED_READY).`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setFreeBusy(false);
    }
  }

  async function handleCreateStory(e: React.FormEvent) {
    e.preventDefault();
    setStoryBusy(true);
    setErrorMsg("");
    setStatusMsg("Creating 6-12 scene zero-cost screenplay & checkpoints...");
    try {
      const res = await fetch(`${API_BASE}/api/stories`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode: storyMode,
          visual_style: storyStyle,
          provider: storyProvider,
          aspect_ratio: "9:16",
          scene_count: storyScenesCount,
          user_prompt: storyMode === "user_prompt" ? storyPromptInput : null,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || "Failed to create story screenplay.");
      } else {
        setSelectedStory(data);
        setStatusMsg(`Story screenplay '${data.title}' created (${data.scene_count} scenes, ${data.target_duration_seconds}s target).`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setStoryBusy(false);
    }
  }

  async function handleRunStory(projectId: string, batch: number = 12) {
    setStoryBusy(true);
    setErrorMsg("");
    setStatusMsg("Running checkpointed neural scenes on free tier (auto-pauses cleanly on quota limit)...");
    try {
      const res = await fetch(`${API_BASE}/api/stories/${projectId}/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ max_scenes_this_batch: batch }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || "Story run error.");
      } else {
        setSelectedStory(data);
        setStatusMsg(`Story ${data.id.slice(0, 8)} state: ${data.state} (${data.completed_scenes}/${data.scene_count} scenes ready).`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setStoryBusy(false);
    }
  }

  async function handlePauseStory(projectId: string) {
    const res = await fetch(`${API_BASE}/api/stories/${projectId}/pause`, { method: "POST" });
    if (res.ok) {
      const d = await res.json();
      setSelectedStory(d);
      setStatusMsg(`Paused story '${d.title}' — ${d.completed_scenes} scenes checkpointed.`);
    }
    await refreshAll();
  }

  async function handleRegenerateScene(projectId: string, sceneIndex: number) {
    setStoryBusy(true);
    setErrorMsg("");
    setStatusMsg(`Regenerating Scene ${sceneIndex}...`);
    try {
      const res = await fetch(`${API_BASE}/api/stories/${projectId}/scenes/${sceneIndex}/regenerate`, { method: "POST" });
      const d = await res.json();
      if (!res.ok) {
        setErrorMsg(d.detail || `Failed to regenerate scene ${sceneIndex}.`);
      } else {
        setSelectedStory(d);
        setStatusMsg(`Scene ${sceneIndex} updated (${d.state}).`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setStoryBusy(false);
    }
  }

  async function handleImportStorySceneClip(projectId: string, sceneIndex: number, file: File) {
    setStoryBusy(true);
    setErrorMsg("");
    try {
      const res = await fetch(`${API_BASE}/api/stories/${projectId}/scenes/${sceneIndex}/import-clip`, {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream", "x-filename": file.name },
        body: file,
      });
      const d = await res.json();
      if (!res.ok) {
        setErrorMsg(d.detail || `Import failed for Scene ${sceneIndex}.`);
      } else {
        setSelectedStory(d);
        setStatusMsg(`Imported clip into Scene ${sceneIndex}.`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setStoryBusy(false);
    }
  }

  async function handleComposeStory(projectId: string) {
    setStoryBusy(true);
    setErrorMsg("");
    setStatusMsg("Composing final 9:16 story MP4 (1080×1920 upscaled, tightly synced narration, music & captions)...");
    try {
      const res = await fetch(`${API_BASE}/api/stories/${projectId}/compose`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target_width: 1080, target_height: 1920 }),
      });
      const d = await res.json();
      if (!res.ok) {
        setErrorMsg(d.detail || "Composition failed.");
      } else {
        setSelectedStory(d);
        setStatusMsg(`Composed final story MP4 (${d.composed_meta?.final_duration_seconds || 0}s)!`);
      }
      await refreshAll();
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setStoryBusy(false);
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
    }
    await refreshAll();
  }

  async function rejectJob(jobId: string) {
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}/reject`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reviewer: "studio_operator", notes: "Rejected via dashboard" }),
    });
    const data = await res.json();
    if (res.ok) {
      setSelectedJob(data);
      setStatusMsg(`Job ${jobId.slice(0, 8)} rejected.`);
    }
    await refreshAll();
  }

  async function dryRunPublish(jobId: string, platform: "youtube" | "instagram" | "facebook") {
    let adminHdrs: Record<string, string> = {};
    try {
      const sr = await fetch(`${API_BASE}/api/security/session-token`);
      if (sr.ok) {
        const sd = await sr.json();
        if (sd.admin_token) adminHdrs = { "X-Nexus-Admin-Token": String(sd.admin_token) };
      }
    } catch {
      // ignore if offline
    }
    const res = await fetch(`${API_BASE}/api/jobs/${jobId}/publish`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...adminHdrs },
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

  const animalAndFantasyChars = characters.filter((c) => c.category !== "environment");
  const envAssets = characters.filter((c) => c.category === "environment");

  return (
    <main className="container">
      <header className="header">
        <div>
          <h1 style={{ margin: 0, fontSize: "1.6rem" }}>NEXUS AI Studio — Multi-Style 2D/3D Studio</h1>
          <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.9rem" }}>
            Cinematic Children&apos;s Story Creation, Character Intelligence, 3D/2D Rendering &amp; Compliant Publishing
          </p>
        </div>
        <div className="row">
          <Link href="/upload" style={{ textDecoration: "none" }}>
            <button type="button">5-Channel Upload Dashboard →</button>
          </Link>
          <span className="badge ok">Audience: Per-Channel Enforced (1 Kids / 4 General)</span>
          <span className="badge warn">
            Public Auto-Publish:{" "}
            {(runtimeMode === "local_connected" ? security?.auto_publish_enabled : vercelInfo?.global_auto_publish_enabled)
              ? "ENABLED"
              : "DISABLED (Safe Default)"}
          </span>
          <button className="secondary" onClick={refreshAll}>Refresh</button>
        </div>
      </header>

      <div
        className="card"
        style={{
          marginBottom: 16,
          borderColor: runtimeMode === "local_connected" ? "var(--ok)" : runtimeMode === "vercel_standalone" ? "#38BDF8" : "var(--warn)",
          background: "#0c1426",
          fontSize: "0.84rem",
        }}
      >
        <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
          <div>
            <strong>Runtime Connectivity:</strong>{" "}
            <span className={`badge ${runtimeMode === "local_connected" ? "ok" : runtimeMode === "vercel_standalone" ? "" : "err"}`}>
              {runtimeMode === "local_connected"
                ? "LOCAL FASTAPI CONNECTED"
                : runtimeMode === "vercel_standalone"
                  ? "VERCEL STANDALONE (CLOUD CONTROL PLANE)"
                  : runtimeMode === "checking"
                    ? "CHECKING..."
                    : "OFFLINE"}
            </span>{" "}
            {runtimeMode === "local_connected" && (
              <>
                <span className={`badge ${periodicStatus?.running ? "ok" : "warn"}`}>
                  Periodic Worker: {periodicStatus?.running ? `RUNNING (${periodicStatus.ticks_executed ?? 0} ticks)` : "STANDBY (On-Demand)"}
                </span>{" "}
                <span style={{ color: "var(--muted)" }}>
                  SQLite DB, DPAPI vaults &amp; FFmpeg/Kokoro/Kaggle engines active on 127.0.0.1:8000.
                </span>
              </>
            )}
            {runtimeMode === "vercel_standalone" && (
              <span style={{ color: "var(--muted)" }}>
                Local FastAPI, SQLite, DPAPI vaults &amp; FFmpeg/Kokoro workers remain private on your Windows workstation (never exposed publicly).{" "}
                Vercel Auth:{" "}
                <strong>{vercelInfo?.auth_configured ? (vercelInfo.authenticated ? "Unlocked" : "Locked (Token Configured)") : "Unconfigured (503 Fail-Closed)"}</strong>.
              </span>
            )}
          </div>
          <div className="row" style={{ gap: 8 }}>
            <Link href="/upload" style={{ color: "#38BDF8" }}>5-Channel Upload Console</Link>
            <Link href="/privacy-policy" style={{ color: "var(--muted)" }}>Privacy</Link>
            <Link href="/terms" style={{ color: "var(--muted)" }}>Terms</Link>
          </div>
        </div>
      </div>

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

      <MultiChannelMasterHub />

      <BenchmarkSamplesV2 />

      <section className="card" style={{ marginBottom: 20, borderColor: "var(--accent-2)" }}>
        <h2>Cinematic Generative AI Video Studio (Primary Target)</h2>
        <p style={{ margin: "0 0 12px", color: "var(--muted)", fontSize: "0.86rem" }}>
          Genuine AI video generation (FLUX.1-schnell + Wan 2.2 + VACE). Unavailable neural providers are strictly marked BLOCKED on non-CUDA hardware.
        </p>

        <div className="grid" style={{ marginBottom: 14 }}>
          {styles
            .filter((s) => s.category === "cinematic_generative_ai" || s.id === "2d_layered_animation")
            .map((s) => (
              <div key={s.id} className="card" style={{ background: "#0e1528", padding: 12 }}>
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                  <strong style={{ fontSize: "0.88rem" }}>{s.label}</strong>
                  <span className={`badge ${s.available ? "ok" : "err"}`}>
                    {s.available ? (s.is_neural_video ? "READY" : "FALLBACK READY") : "BLOCKED"}
                  </span>
                </div>
                <div style={{ fontSize: "0.78rem", color: "var(--muted)", lineHeight: 1.5 }}>
                  <div><strong>Models:</strong> {s.recommended_models || s.rendering_engine}</div>
                  <div><strong>GPU Req:</strong> {s.gpu_requirements}</div>
                  <div><strong>Est. Cost/Clip:</strong> ${Number(s.estimated_cost_per_clip_usd || 0).toFixed(2)}</div>
                </div>
              </div>
            ))}
        </div>

        <form onSubmit={handlePlanNeuralBenchmark}>
          <div className="row">
            <div style={{ flex: 2 }}>
              <label htmlFor="neural-style">Cinematic AI Style</label>
              <select id="neural-style" value={neuralStyle} onChange={(e) => setNeuralStyle(e.target.value)}>
                <option value="anthropomorphic_animals">Anthropomorphic Animals (Clothed, Human Activities)</option>
                <option value="photorealistic_animals">Photorealistic Animals &amp; Rescue Stories</option>
                <option value="photorealistic_humans">Photorealistic Fictional Humans</option>
                <option value="cinematic_3d_cartoon">Cinematic 3D Cartoon Characters</option>
              </select>
            </div>
            <div style={{ flex: 1 }}>
              <label htmlFor="neural-scenes">Connected Scenes</label>
              <select id="neural-scenes" value={neuralScenes} onChange={(e) => setNeuralScenes(Number(e.target.value))}>
                <option value={1}>1 Benchmark Clip (5-10s)</option>
                <option value={4}>4 Connected Story Scenes</option>
              </select>
            </div>
          </div>
          <label htmlFor="neural-premise">Cinematic Scene / Story Premise</label>
          <textarea
            id="neural-premise"
            rows={2}
            value={neuralPremise}
            onChange={(e) => setNeuralPremise(e.target.value)}
          />
          <button type="submit" disabled={neuralBusy}>
            {neuralBusy ? "Building Prompts..." : "Generate Cinematic Prompts & Check Neural Provider"}
          </button>
        </form>

        {neuralPlan && (
          <div style={{ marginTop: 14 }}>
            <div style={{ marginBottom: 8 }}>
              <span className={`badge ${neuralPlan.execution_available ? "ok" : "err"}`}>
                Neural Execution: {neuralPlan.execution_status}
              </span>
              {neuralPlan.blocker_reason && (
                <span style={{ marginLeft: 10, fontSize: "0.84rem", color: "var(--warn)" }}>
                  {neuralPlan.blocker_reason}
                </span>
              )}
            </div>
            <div className="grid">
              <div>
                <label>T2I Reference Image &amp; I2V Motion Prompts</label>
                <pre>{JSON.stringify(neuralPlan.story_package.shots, null, 2)}</pre>
              </div>
              <div>
                <label>Minimum-Cost Approved GPU Alternatives</label>
                <pre>{JSON.stringify(neuralPlan.free_gpu_and_min_cost.minimum_cost_alternatives, null, 2)}</pre>
              </div>
            </div>
          </div>
        )}
      </section>

      <section className="card" style={{ marginBottom: 20, borderColor: "var(--accent)" }}>
        <div className="row" style={{ justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <h2 style={{ margin: 0 }}>Complete Zero-Cost Multi-Scene Story Production (30–60s)</h2>
          <div className="row">
            <span className="badge ok">Budget: ₹0 Strictly</span>
            <span className={`badge ${freeQuota?.quota_ledger.hf_zero_gpu_paused ? "warn" : "ok"}`}>
              HF ZeroGPU: {freeQuota?.quota_ledger.hf_zero_gpu_paused ? "PAUSED_QUOTA" : "READY"} ({freeQuota?.quota_ledger.hf_zero_gpu_requests_today || 0} calls today)
            </span>
          </div>
        </div>
        <p style={{ margin: "0 0 12px", color: "var(--muted)", fontSize: "0.86rem" }}>
          Story → Screenplay → 6–12 Checkpointed Scenes → Character Consistency Comparison → Tightly Synced 9:16 Video (Native 480×832 neural upscaled cleanly to 1080×1920). Preserves completed scenes automatically when free GPU quota pauses.
        </p>

        <form onSubmit={handleCreateStory} style={{ marginBottom: 16 }}>
          <div className="row">
            <div style={{ flex: 1 }}>
              <label htmlFor="story-prod-mode">Story Mode</label>
              <select id="story-prod-mode" value={storyMode} onChange={(e) => setStoryMode(e.target.value as "user_prompt" | "autonomous")}>
                <option value="user_prompt">Custom Story Prompt</option>
                <option value="autonomous">Autonomous Story Generation</option>
              </select>
            </div>
            <div style={{ flex: 1.4 }}>
              <label htmlFor="story-prod-style">Visual Style</label>
              <select
                id="story-prod-style"
                value={storyStyle}
                onChange={(e) =>
                  setStoryStyle(
                    e.target.value as "anthropomorphic_animals" | "photorealistic_animals" | "photorealistic_humans" | "cinematic_3d_cartoon"
                  )
                }
              >
                <option value="anthropomorphic_animals">Anthropomorphic Animals (Clothed)</option>
                <option value="photorealistic_animals">Realistic Animals</option>
                <option value="photorealistic_humans">Fictional Humans</option>
                <option value="cinematic_3d_cartoon">Cinematic 3D Cartoon Characters</option>
              </select>
            </div>
            <div style={{ flex: 1 }}>
              <label htmlFor="story-prod-duration">Target Duration (6–12 Clips)</label>
              <select id="story-prod-duration" value={storyScenesCount} onChange={(e) => setStoryScenesCount(Number(e.target.value))}>
                <option value={6}>6 Scenes (~30s)</option>
                <option value={8}>8 Scenes (~40s)</option>
                <option value={10}>10 Scenes (~50s)</option>
                <option value={12}>12 Scenes (~60s)</option>
              </select>
            </div>
            <div style={{ flex: 1 }}>
              <label htmlFor="story-prod-provider">Free Provider</label>
              <select
                id="story-prod-provider"
                value={storyProvider}
                onChange={(e) => setStoryProvider(e.target.value as "hf_public_space" | "kaggle_free_notebook" | "colab_free_notebook")}
              >
                <option value="hf_public_space">HF Public ZeroGPU (FLUX + Wan 2.2)</option>
                <option value="kaggle_free_notebook">Kaggle Free T4 Package</option>
                <option value="colab_free_notebook">Google Colab T4 Package</option>
              </select>
            </div>
          </div>
          {storyMode === "user_prompt" && (
            <>
              <label htmlFor="story-prod-prompt">Story Prompt / Premise</label>
              <textarea id="story-prod-prompt" rows={2} value={storyPromptInput} onChange={(e) => setStoryPromptInput(e.target.value)} />
            </>
          )}
          <button type="submit" disabled={storyBusy}>
            {storyBusy ? "Working..." : "Create 6–12 Scene Story Screenplay & Checkpoints"}
          </button>
        </form>

        {stories.length > 0 && (
          <div className="row" style={{ marginBottom: 12, flexWrap: "wrap" }}>
            {stories.slice(0, 6).map((st) => (
              <button
                key={st.id}
                type="button"
                className={selectedStory?.id === st.id ? "" : "secondary"}
                onClick={() => setSelectedStory(st)}
                style={{ fontSize: "0.78rem" }}
              >
                {st.title.slice(0, 28)} ({st.completed_scenes}/{st.scene_count} • {st.state})
              </button>
            ))}
          </div>
        )}

        {selectedStory && (
          <div className="card" style={{ background: "#0b1122", padding: 14 }}>
            <div className="row" style={{ justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <div>
                <strong>{selectedStory.title}</strong>{" "}
                <span className="muted" style={{ fontSize: "0.78rem" }}>
                  ({selectedStory.visual_style} | {selectedStory.completed_scenes}/{selectedStory.scene_count} scenes ready | {selectedStory.total_generation_seconds}s GPU work)
                </span>
              </div>
              <span className={`badge ${selectedStory.state === "COMPOSED_READY" ? "ok" : selectedStory.state.includes("PAUSED") ? "warn" : "pending"}`}>
                {selectedStory.state}
              </span>
            </div>

            {selectedStory.error_message && (
              <div style={{ color: "var(--warn)", fontSize: "0.82rem", marginBottom: 10 }}>
                Quota / Checkpoint Notice: {selectedStory.error_message}
              </div>
            )}

            <div className="row" style={{ flexWrap: "wrap", marginBottom: 12 }}>
              <button type="button" onClick={() => handleRunStory(selectedStory.id, 12)} disabled={storyBusy}>
                Run / Resume Pending Scenes (Free HF)
              </button>
              <button type="button" className="secondary" onClick={() => handlePauseStory(selectedStory.id)}>
                Pause
              </button>
              <button
                type="button"
                className="secondary"
                onClick={() => handleComposeStory(selectedStory.id)}
                disabled={storyBusy || selectedStory.completed_scenes < 1}
              >
                Compose 9:16 Video ({selectedStory.completed_scenes} Ready Clips)
              </button>
              <a href={`${API_BASE}/api/stories/${selectedStory.id}/download/package_zip?download=true`} className="badge pending">
                Download Multi-Scene Notebook ZIP
              </a>
            </div>

            <div className="grid" style={{ marginBottom: 14 }}>
              <div>
                <label>Character Reference Bible</label>
                <pre>{JSON.stringify(selectedStory.character_bible, null, 2)}</pre>
                {selectedStory.consistency_sheet_path && (
                  <div style={{ marginTop: 10 }}>
                    <label>Character Consistency Comparison Sheet</label>
                    <img
                      src={`${API_BASE}/api/stories/${selectedStory.id}/download/consistency_sheet`}
                      alt="Character consistency comparison"
                      style={{ width: "100%", borderRadius: 8, border: "1px solid var(--border)" }}
                    />
                  </div>
                )}
              </div>
              <div>
                {selectedStory.composed_video_path ? (
                  <>
                    <label>
                      Final Story Preview (Native: {selectedStory.composed_meta?.native_neural_resolution || "480x832"} → Upscaled: {selectedStory.composed_meta?.upscaled_output_resolution || "1080x1920"})
                    </label>
                    <video
                      key={selectedStory.composed_video_path}
                      controls
                      preload="metadata"
                      style={{ width: "100%", maxHeight: 420, borderRadius: 8, background: "#000" }}
                      src={`${API_BASE}/api/stories/${selectedStory.id}/download/composed_video`}
                    />
                    <div className="row" style={{ marginTop: 8 }}>
                      <a href={`${API_BASE}/api/stories/${selectedStory.id}/download/composed_video?download=true`} className="badge ok">
                        Download Final 9:16 MP4
                      </a>
                      {selectedStory.captions_srt_path && (
                        <a href={`${API_BASE}/api/stories/${selectedStory.id}/download/captions?download=true`} className="badge pending">
                          Download .SRT
                        </a>
                      )}
                      <span className="badge ok">Max Freeze Pad: {selectedStory.composed_meta?.max_freeze_hold_seconds ?? 0}s</span>
                    </div>
                  </>
                ) : (
                  <>
                    <label>Checkpointed Production Logs</label>
                    <pre>{(selectedStory.logs || []).join("\n")}</pre>
                  </>
                )}
              </div>
            </div>

            <label>Scene Checkpoints ({selectedStory.completed_scenes}/{selectedStory.scene_count})</label>
            <div className="grid">
              {selectedStory.scenes.map((sc) => (
                <div key={sc.id} className="card" style={{ background: "#0e1528", padding: 10 }}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                    <strong style={{ fontSize: "0.82rem" }}>Scene {sc.scene_index}: {sc.title}</strong>
                    <span className={`badge ${sc.status === "CLIP_READY" ? "ok" : sc.status.includes("PAUSED") || sc.status.includes("REJECT") ? "warn" : "pending"}`}>
                      {sc.status}
                    </span>
                  </div>
                  <div style={{ fontSize: "0.74rem", color: "var(--muted)", marginBottom: 6 }}>
                    <div><strong>Emotion/Action:</strong> {sc.emotion} / {sc.action_type} | <strong>Seed:</strong> {sc.seed}</div>
                    <div><strong>Narration:</strong> {sc.narration_text}</div>
                    {sc.video_width && <div><strong>Native Neural:</strong> {sc.video_width}×{sc.video_height} ({sc.video_duration_seconds}s) | diff={sc.quality_check?.motion_diff}</div>}
                  </div>
                  {sc.ref_image_path && (
                    <img
                      src={`${API_BASE}/api/stories/${selectedStory.id}/scenes/${sc.scene_index}/ref_image`}
                      alt={`Scene ${sc.scene_index} keyframe`}
                      style={{ width: "100%", maxWidth: 160, borderRadius: 6, marginBottom: 6 }}
                    />
                  )}
                  <div className="row" style={{ flexWrap: "wrap" }}>
                    <button type="button" className="secondary" style={{ fontSize: "0.72rem", padding: "4px 8px" }} onClick={() => handleRegenerateScene(selectedStory.id, sc.scene_index)} disabled={storyBusy}>
                      Regenerate
                    </button>
                    <label style={{ fontSize: "0.7rem", cursor: "pointer", margin: 0 }}>
                      Import MP4
                      <input
                        type="file"
                        accept="video/mp4,video/*"
                        style={{ display: "none" }}
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) handleImportStorySceneClip(selectedStory.id, sc.scene_index, f);
                        }}
                      />
                    </label>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <section className="card" style={{ marginBottom: 20, borderColor: "var(--ok)" }}>
        <div className="row" style={{ justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <h2 style={{ margin: 0 }}>Zero-Cost Neural Video Execution Workflow (₹0 Strictly)</h2>
          <div className="row">
            <span className="badge ok">Budget: ₹0 / Free Only</span>
            <span className={`badge ${freeQuota?.quota_ledger.hf_zero_gpu_paused ? "warn" : "ok"}`}>
              HF ZeroGPU: {freeQuota?.quota_ledger.hf_zero_gpu_paused ? "PAUSED (Quota)" : "AVAILABLE"}
            </span>
          </div>
        </div>
        <p style={{ margin: "0 0 12px", color: "var(--muted)", fontSize: "0.86rem" }}>
          Generates 480p neural clips using Hugging Face Public ZeroGPU Spaces (FLUX.1-schnell + Wan 2.2), Kaggle Free GPU notebooks (30 hrs/wk), or Google Colab Free T4 notebooks — then composes Piper narration, music, SFX &amp; captions locally via FFmpeg.
        </p>

        {freeQuota && (
          <div className="grid" style={{ marginBottom: 14 }}>
            {freeQuota.providers.map((p) => (
              <div key={p.id} className="card" style={{ background: "#0e1528", padding: 12 }}>
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                  <strong style={{ fontSize: "0.84rem" }}>{p.name}</strong>
                  <span className={`badge ${p.auto_paused ? "warn" : "ok"}`}>{p.execution_mode}</span>
                </div>
                <div style={{ fontSize: "0.76rem", color: "var(--muted)" }}>
                  <div><strong>Cost:</strong> {p.cost}</div>
                  <div>{p.notes}</div>
                </div>
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleCreateFreeRun} style={{ marginBottom: 16 }}>
          <div className="row">
            <div style={{ flex: 2 }}>
              <label htmlFor="free-title">Zero-Cost Story Clip Title</label>
              <input id="free-title" value={freeTitle} onChange={(e) => setFreeTitle(e.target.value)} />
            </div>
            <div style={{ flex: 1 }}>
              <label htmlFor="free-provider">Execution Path</label>
              <select
                id="free-provider"
                value={freeProvider}
                onChange={(e) => setFreeProvider(e.target.value as "hf_public_space" | "kaggle_free_notebook" | "colab_free_notebook")}
              >
                <option value="hf_public_space">HF Public ZeroGPU Space (FLUX + Wan 2.2)</option>
                <option value="kaggle_free_notebook">Kaggle Free T4/P100 Package (.ipynb)</option>
                <option value="colab_free_notebook">Google Colab Free T4 Package (.ipynb)</option>
              </select>
            </div>
            <div style={{ flex: 1 }}>
              <label htmlFor="free-aspect">480p Aspect</label>
              <select id="free-aspect" value={freeAspect} onChange={(e) => setFreeAspect(e.target.value as "9:16" | "16:9")}>
                <option value="9:16">9:16 Shorts (480×832)</option>
                <option value="16:9">16:9 Landscape (832×480)</option>
              </select>
            </div>
          </div>
          <label htmlFor="free-narration">English Voiceover &amp; Subtitle Line (Piper TTS)</label>
          <textarea id="free-narration" rows={2} value={freeNarration} onChange={(e) => setFreeNarration(e.target.value)} />
          <button type="submit" disabled={freeBusy}>
            {freeBusy ? "Working..." : "Export 480p Prompt Bundle + Kaggle/Colab Notebooks"}
          </button>
        </form>

        {freeRuns.length > 0 && (
          <div className="row" style={{ marginBottom: 12, flexWrap: "wrap" }}>
            {freeRuns.slice(0, 6).map((r) => (
              <button
                key={r.id}
                type="button"
                className={selectedFreeRun?.id === r.id ? "" : "secondary"}
                onClick={() => setSelectedFreeRun(r)}
                style={{ fontSize: "0.78rem" }}
              >
                {r.title.slice(0, 26)} ({r.state})
              </button>
            ))}
          </div>
        )}

        {selectedFreeRun && (
          <div className="card" style={{ background: "#0b1122", padding: 14 }}>
            <div className="row" style={{ justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <div>
                <strong>{selectedFreeRun.title}</strong>{" "}
                <span className="muted" style={{ fontSize: "0.78rem" }}>({selectedFreeRun.resolution} | {selectedFreeRun.provider})</span>
              </div>
              <span className={`badge ${selectedFreeRun.state === "COMPOSED_READY" ? "ok" : selectedFreeRun.state.includes("PAUSED") ? "warn" : "pending"}`}>
                {selectedFreeRun.state}
              </span>
            </div>

            <div className="row" style={{ flexWrap: "wrap", marginBottom: 12 }}>
              <a href={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/package_zip?download=true`} className="badge ok">Download Notebook ZIP</a>
              <a href={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/kaggle_notebook?download=true`} className="badge pending">Kaggle .ipynb</a>
              <a href={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/colab_notebook?download=true`} className="badge pending">Colab .ipynb</a>
              <a href={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/prompt_bundle?download=true`} className="badge pending">Prompts JSON</a>
              <button type="button" onClick={() => handleRunHfFreeSpace(selectedFreeRun.id)} disabled={freeBusy}>
                Run on HF ZeroGPU (Free)
              </button>
              <button
                type="button"
                className="secondary"
                onClick={() => handleComposeFreeRun(selectedFreeRun.id)}
                disabled={freeBusy || !selectedFreeRun.imported_video_path}
              >
                Compose Final Short (Piper + FFmpeg)
              </button>
            </div>

            <div className="grid" style={{ marginBottom: 12 }}>
              <div>
                <label htmlFor="upload-ref-img">Import Reference Image (PNG / WebP from Notebook)</label>
                <input
                  id="upload-ref-img"
                  type="file"
                  accept="image/*"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleImportFreeAsset(selectedFreeRun.id, "import-reference-image", f);
                  }}
                />
              </div>
              <div>
                <label htmlFor="upload-raw-vid">Import Generated Neural MP4 Clip</label>
                <input
                  id="upload-raw-vid"
                  type="file"
                  accept="video/mp4,video/*"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleImportFreeAsset(selectedFreeRun.id, "import-video", f);
                  }}
                />
              </div>
            </div>

            <div className="grid">
              <div>
                {selectedFreeRun.ref_image_path && (
                  <div style={{ marginBottom: 10 }}>
                    <label>Generated / Imported Reference Keyframe (FLUX.1-schnell)</label>
                    <img
                      src={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/ref_image`}
                      alt="Reference neural keyframe"
                      style={{ width: "100%", maxWidth: 260, borderRadius: 8, border: "1px solid var(--border)" }}
                    />
                  </div>
                )}
                <label>Execution &amp; Quota Audit Log</label>
                <pre>{(selectedFreeRun.logs || []).join("\n")}</pre>
              </div>
              <div>
                {selectedFreeRun.composed_video_path ? (
                  <>
                    <label>Final Composed Neural Short (Piper Narration + Music + Subtitles)</label>
                    <video
                      key={selectedFreeRun.composed_video_path}
                      controls
                      preload="metadata"
                      style={{ width: "100%", maxHeight: 420, borderRadius: 8, background: "#000" }}
                      src={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/composed_video`}
                    />
                    <div className="row" style={{ marginTop: 8 }}>
                      <a href={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/composed_video?download=true`} className="badge ok">
                        Download Final MP4
                      </a>
                      {selectedFreeRun.captions_srt_path && (
                        <a href={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/captions?download=true`} className="badge pending">
                          Download Captions .SRT
                        </a>
                      )}
                    </div>
                  </>
                ) : selectedFreeRun.imported_video_path ? (
                  <>
                    <label>Raw Neural Clip (Ready to Compose)</label>
                    <video
                      key={selectedFreeRun.imported_video_path}
                      controls
                      preload="metadata"
                      style={{ width: "100%", maxHeight: 380, borderRadius: 8, background: "#000" }}
                      src={`${API_BASE}/api/free-workflow/jobs/${selectedFreeRun.id}/download/raw_video`}
                    />
                  </>
                ) : (
                  <p className="muted" style={{ fontSize: "0.84rem" }}>
                    Run via HF Public Space (Free) or download the Kaggle/Colab notebook package, generate your 480p clip, and upload the MP4 here.
                  </p>
                )}
              </div>
            </div>
          </div>
        )}
      </section>

      <section className="grid">
        <div className="card">
          <h2>Multi-Style Story Production</h2>
          <form onSubmit={handleCreateAndRun}>
            <label htmlFor="visual-style">Visual Production Profile</label>
            <select
              id="visual-style"
              value={visualStyle}
              onChange={(e) => setVisualStyle(e.target.value)}
            >
              {styles.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label} — {s.available ? "READY" : "UNAVAILABLE"}
                </option>
              ))}
            </select>
            <div style={{ fontSize: "0.78rem", color: selectedStyleObj?.available ? "var(--ok)" : "var(--warn)", marginBottom: 10 }}>
              Est. Time: {estTimeText} | {selectedStyleObj?.notes}
            </div>

            <label htmlFor="story-mode">Story Mode</label>
            <select
              id="story-mode"
              value={mode}
              onChange={(e) => setMode(e.target.value as "autonomous" | "user_prompt")}
            >
              <option value="user_prompt">User-Provided Story Prompt</option>
              <option value="autonomous">Autonomous Topic Selection</option>
            </select>

            <div className="row">
              <div style={{ flex: 1 }}>
                <label htmlFor="story-lang">Language</label>
                <select
                  id="story-lang"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as "en" | "te" | "hi")}
                >
                  <option value="en">English (Piper TTS)</option>
                  <option value="te">Telugu (Interface)</option>
                  <option value="hi">Hindi (Interface)</option>
                </select>
              </div>
              <div style={{ flex: 1 }}>
                <label htmlFor="story-format">Format</label>
                <select
                  id="story-format"
                  value={targetFormat}
                  onChange={(e) =>
                    setTargetFormat(
                      e.target.value as "youtube_short" | "youtube_long" | "instagram_reel" | "facebook_reel"
                    )
                  }
                >
                  <option value="youtube_short">YouTube Shorts</option>
                  <option value="youtube_long">YouTube Long</option>
                  <option value="instagram_reel">Instagram Reels</option>
                  <option value="facebook_reel">Facebook Reels</option>
                </select>
              </div>
            </div>

            <label htmlFor="render-quality">Render Quality</label>
            <select id="render-quality" value={renderQuality} onChange={(e) => setRenderQuality(e.target.value)}>
              <option value="standard_1080x1920">Standard 1080×1920 (24 fps)</option>
              <option value="hd_720x1280">Fast 720×1280 (24 fps)</option>
              <option value="draft_540x960">Draft 540×960 (24 fps)</option>
            </select>

            {mode === "user_prompt" && (
              <>
                <label htmlFor="story-prompt">Story Title / Idea</label>
                <textarea id="story-prompt" rows={2} value={userPrompt} onChange={(e) => setUserPrompt(e.target.value)} />
                <label style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
                  <input
                    type="checkbox"
                    checked={allowDuplicate}
                    onChange={(e) => setAllowDuplicate(e.target.checked)}
                    style={{ width: "auto", margin: 0 }}
                  />
                  Allow regenerating existing prompt
                </label>
              </>
            )}

            <button type="submit" disabled={busy || (selectedStyleObj ? !selectedStyleObj.available : false)}>
              {busy ? "Rendering Story..." : "Generate Story & Render Video"}
            </button>
          </form>
        </div>

        <div className="card">
          <h2>Resource Monitor &amp; Provider Capabilities</h2>
          {hardware && (
            <div style={{ fontSize: "0.84rem", lineHeight: 1.65, marginBottom: 10 }}>
              <div><strong>CPU:</strong> {hardware.cpu_name}</div>
              <div><strong>RAM:</strong> {hardware.ram_available_gb} GB free / {hardware.ram_total_gb} GB | <strong>Disk Free:</strong> {hardware.disk_free_gb} GB</div>
              <div><strong>GPU:</strong> {hardware.gpu_name} | <strong>CUDA:</strong> {hardware.cuda_available ? "Yes" : "No"}</div>
            </div>
          )}
          {caps && (
            <div style={{ fontSize: "0.8rem" }}>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>Local &amp; Neural Engine Status:</div>
              {Object.entries(caps.capabilities.local_engines).map(([k, v]) => (
                <div key={k} style={{ marginBottom: 3 }}>
                  <span className={`badge ${v.available ? "ok" : "err"}`} style={{ marginRight: 6 }}>
                    {v.available ? "READY" : "UNAVAILABLE"}
                  </span>
                  <strong>{k}</strong>: {v.reason || v.provider}
                </div>
              ))}
              {caps.capabilities.neural_adapters.map((na) => (
                <div key={na.provider} style={{ marginBottom: 3 }}>
                  <span className={`badge ${na.available ? "ok" : "warn"}`} style={{ marginRight: 6 }}>
                    {na.available ? "READY" : "BLOCKED"}
                  </span>
                  <strong>{na.provider}</strong> ({(na.workflows || []).join(", ")}): {na.reason}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <h2>Compliance, Quota &amp; Cost</h2>
          {analytics && security ? (
            <div style={{ fontSize: "0.85rem", lineHeight: 1.7 }}>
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
        <h2>3D Character Studio &amp; Real Lip-Sync Scene Test (Phase 3)</h2>
        <form onSubmit={handleRun3DTest}>
          <div className="grid">
            <div>
              <label htmlFor="char-1">Character 1 (Animal / Human)</label>
              <select id="char-1" value={char1} onChange={(e) => setChar1(e.target.value)}>
                {animalAndFantasyChars.map((c) => (
                  <option key={c.character_key} value={c.character_key}>
                    {c.name} [{c.category}/{c.rig_type}] {c.is_verified_ready ? "✓" : "(Unverified)"}
                  </option>
                ))}
              </select>
              <div className="row">
                <div style={{ flex: 1 }}>
                  <label>Start Emotion</label>
                  <select value={emo1Start} onChange={(e) => setEmo1Start(e.target.value)}>
                    {EMOTIONS.map((em) => <option key={em} value={em}>{em}</option>)}
                  </select>
                </div>
                <div style={{ flex: 1 }}>
                  <label>End Emotion</label>
                  <select value={emo1End} onChange={(e) => setEmo1End(e.target.value)}>
                    {EMOTIONS.map((em) => <option key={em} value={em}>{em}</option>)}
                  </select>
                </div>
              </div>
            </div>

            <div>
              <label htmlFor="char-2">Character 2 (Interacting)</label>
              <select id="char-2" value={char2} onChange={(e) => setChar2(e.target.value)}>
                {animalAndFantasyChars.map((c) => (
                  <option key={c.character_key} value={c.character_key}>
                    {c.name} [{c.category}/{c.rig_type}] {c.is_verified_ready ? "✓" : "(Unverified)"}
                  </option>
                ))}
              </select>
              <div className="row">
                <div style={{ flex: 1 }}>
                  <label>Start Emotion</label>
                  <select value={emo2Start} onChange={(e) => setEmo2Start(e.target.value)}>
                    {EMOTIONS.map((em) => <option key={em} value={em}>{em}</option>)}
                  </select>
                </div>
                <div style={{ flex: 1 }}>
                  <label>End Emotion</label>
                  <select value={emo2End} onChange={(e) => setEmo2End(e.target.value)}>
                    {EMOTIONS.map((em) => <option key={em} value={em}>{em}</option>)}
                  </select>
                </div>
              </div>
            </div>

            <div>
              <label htmlFor="env-select">3D Environment &amp; Voice</label>
              <select id="env-select" value={envId} onChange={(e) => setEnvId(e.target.value)}>
                {envAssets.map((env) => (
                  <option key={env.character_key} value={env.character_key}>{env.name}</option>
                ))}
              </select>
              <div className="row">
                <div style={{ flex: 1 }}>
                  <label>Character Voice</label>
                  <select value={voiceId} onChange={(e) => setVoiceId(e.target.value)}>
                    {caps && Object.entries(caps.voices).map(([k, v]) => (
                      <option key={k} value={k}>{v.label}</option>
                    ))}
                  </select>
                </div>
                <div style={{ flex: 1 }}>
                  <label>3D Resolution</label>
                  <select value={quality3d} onChange={(e) => setQuality3d(e.target.value as "draft_540x960" | "hd_720x1280")}>
                    <option value="draft_540x960">540×960 Benchmark</option>
                    <option value="hd_720x1280">720×1280 HD</option>
                  </select>
                </div>
              </div>
            </div>
          </div>

          <label htmlFor="dialogue-3d">Character Dialogue (Synchronized with 3D Mouth Visemes)</label>
          <input id="dialogue-3d" value={dialogue3d} onChange={(e) => setDialogue3d(e.target.value)} />

          <button type="submit" disabled={busy3d}>
            {busy3d ? "Rendering 3D Animation..." : "Render 3D Animated Scene Test"}
          </button>
        </form>

        {scene3dResult && (
          <div style={{ marginTop: 18 }}>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
              <strong>
                3D Result ({scene3dResult.render_metrics.rendering_engine}):{" "}
                {scene3dResult.render_metrics.width}×{scene3dResult.render_metrics.height} |{" "}
                {scene3dResult.render_metrics.duration_seconds}s rendered in{" "}
                {scene3dResult.render_metrics.render_time_seconds}s | Peak RAM:{" "}
                {scene3dResult.render_metrics.peak_memory_mb} MB
              </strong>
              <a href={`${API_BASE}${scene3dResult.blender_script_url}`} download>
                <button className="secondary" type="button">Download Blender Script (.py)</button>
              </a>
            </div>
            <div className="grid">
              <div>
                <label>3D Animated MP4 Playback (with Lip-Sync &amp; Cast Shadows)</label>
                <video
                  key={scene3dResult.test_id}
                  controls
                  style={{ width: "100%", maxHeight: 440, borderRadius: 8, background: "#000" }}
                  src={`${API_BASE}${scene3dResult.video_url}`}
                />
              </div>
              <div>
                <label>Lip-Sync &amp; Blender Capability Telemetry</label>
                <pre>{JSON.stringify({ lip_sync: scene3dResult.lip_sync, render_metrics: scene3dResult.render_metrics, blender_status: scene3dResult.blender_status }, null, 2)}</pre>
              </div>
            </div>
          </div>
        )}
      </section>

      <section className="card" style={{ marginBottom: 20 }}>
        <h2>Intelligent Character &amp; Asset Registry</h2>
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Category / Rig</th>
              <th>Verified Controls</th>
              <th>License</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {characters.map((ch) => (
              <tr key={ch.character_key}>
                <td>{ch.name}</td>
                <td>{ch.category} / {ch.rig_type}</td>
                <td>{ch.facial_controls.length ? ch.facial_controls.join(", ") : "None verified"}</td>
                <td>{ch.commercial_use_license}</td>
                <td>
                  <span className={`badge ${ch.is_verified_ready ? "ok" : "warn"}`}>
                    {ch.is_verified_ready ? "VERIFIED READY" : "UNVERIFIED SLOT"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card" style={{ marginBottom: 20 }}>
        <h2>Production Jobs</h2>
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Style</th>
              <th>Lang</th>
              <th>State</th>
              <th>Engine</th>
              <th>Approval</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((job) => (
              <tr key={job.id}>
                <td>{job.title}</td>
                <td>{job.visual_style || "2d_layered_animation"}</td>
                <td>{job.language.toUpperCase()}</td>
                <td><span className="badge">{job.state}</span></td>
                <td>{job.rendering_mode}</td>
                <td>{job.approval_status}</td>
                <td className="row">
                  <button className="secondary" onClick={() => inspectJob(job.id)}>Inspect</button>
                  {job.state === "READY_FOR_REVIEW" && (
                    <>
                      <button onClick={() => approveJob(job.id)}>Approve</button>
                      <button className="danger" onClick={() => rejectJob(job.id)}>Reject</button>
                    </>
                  )}
                  {job.approval_status === "approved" && (
                    <button className="secondary" onClick={() => dryRunPublish(job.id, "youtube")}>Dry-Run YT</button>
                  )}
                </td>
              </tr>
            ))}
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

          {selectedJob.output_video_path && (
            <div className="grid" style={{ marginBottom: 16 }}>
              <div>
                <label>Rendered Video Playback</label>
                <video
                  key={selectedJob.id}
                  controls
                  style={{ width: "100%", maxHeight: 440, borderRadius: 8, background: "#000" }}
                  src={`${API_BASE}/api/jobs/${selectedJob.id}/video`}
                />
              </div>
              {selectedJob.thumbnail_path && (
                <div>
                  <label>Generated Thumbnail</label>
                  <img
                    alt="Story thumbnail"
                    src={`${API_BASE}/api/jobs/${selectedJob.id}/thumbnail`}
                    style={{ width: "100%", maxHeight: 440, objectFit: "contain", borderRadius: 8 }}
                  />
                </div>
              )}
            </div>
          )}

          <div className="grid">
            <div>
              <h3>Generation Logs</h3>
              <pre>{(selectedJob.generation_logs || []).join("\n") || "No logs yet."}</pre>
            </div>
            <div>
              <h3>Render Manifest</h3>
              <pre>{JSON.stringify(selectedJob.render_manifest, null, 2)}</pre>
            </div>
          </div>
        </section>
      )}
    </main>
  );
}
