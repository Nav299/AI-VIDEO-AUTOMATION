"""Realism Quality Inspector: 12-dimension automated + visual/listening evidence audit & selective scene retry tracker.

Extended with pre-generation quality gates (story concept, hook, screenplay, character, storyboard, shot plan)
and post-generation quality gates (character identity, facial realism, action-script correspondence, lip sync, audio-visual sync).
"""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image, ImageStat

from agents.music_director import MusicDirectorAgent
from engines.character_consistency import CharacterConsistencyManager
from engines.human_voice_engine import analyze_audio_realism_metrics


REALISM_DIMENSIONS: List[str] = [
    "voice_naturalness",
    "emotional_delivery",
    "lipsync_accuracy",
    "character_consistency",
    "facial_realism",
    "body_movement",
    "temporal_stability",
    "scene_continuity",
    "audio_clarity",
    "story_engagement",
    "commercial_rights",
    "technical_quality",
]


# ============================================================================
# PRE-GENERATION QUALITY GATES
# ============================================================================

def _norm_slug(channel_slug: str) -> str:
    # DB slug is wildheart_stories; gate tables historically used wildheart_tales.
    return "wildheart_tales" if channel_slug == "wildheart_stories" else channel_slug


def validate_story_concept(concept: Dict[str, Any], channel_slug: str) -> Dict[str, Any]:
    """Pre-generation gate: Validate story concept meets channel requirements."""
    channel_slug = _norm_slug(channel_slug)
    defects = []
    required_fields = ["logline", "theme", "emotional_beats", "target_duration", "hook", "cliffhanger"]
    
    for field in required_fields:
        if not concept.get(field):
            defects.append({"field": field, "issue": "missing_required_field", "severity": "critical"})
    
    # Channel-specific validations
    if channel_slug == "nexus_cinema":
        if "character_arc" not in concept:
            defects.append({"field": "character_arc", "issue": "missing_cinema_character_arc", "severity": "critical"})
        if concept.get("target_duration", 0) < 45:
            defects.append({"field": "target_duration", "issue": "below_45s_minimum", "severity": "critical"})
    
    elif channel_slug == "wildheart_tales":
        if "animal_protagonist" not in concept:
            defects.append({"field": "animal_protagonist", "issue": "missing_animal_protagonist", "severity": "critical"})
        if "educational_moment" not in concept:
            defects.append({"field": "educational_moment", "issue": "missing_educational_moment", "severity": "major"})
    
    elif channel_slug == "knowledgestream_ai":
        if "learning_objectives" not in concept:
            defects.append({"field": "learning_objectives", "issue": "missing_learning_objectives", "severity": "critical"})
        if "key_takeaways" not in concept:
            defects.append({"field": "key_takeaways", "issue": "missing_key_takeaways", "severity": "major"})
    
    elif channel_slug == "origins_uncovered":
        if "historical_period" not in concept:
            defects.append({"field": "historical_period", "issue": "missing_historical_period", "severity": "critical"})
        if "key_question" not in concept:
            defects.append({"field": "key_question", "issue": "missing_driving_question", "severity": "critical"})
        if "primary_sources" not in concept:
            defects.append({"field": "primary_sources", "issue": "missing_primary_sources", "severity": "major"})
    
    return {
        "gate": "story_concept",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": max(0, 10 - len(defects) * 1.5),
    }


def validate_hook(hook: Dict[str, Any], channel_slug: str) -> Dict[str, Any]:
    """Pre-generation gate: Validate hook has visual, audio, and curiosity gap."""
    defects = []
    required = ["visual_hook", "audio_hook", "curiosity_gap", "duration"]
    
    for field in required:
        if not hook.get(field):
            defects.append({"field": field, "issue": "missing_hook_component", "severity": "critical"})
    
    if hook.get("duration", 0) > 4.0:
        defects.append({"field": "duration", "issue": "hook_too_long_max_4s", "severity": "major"})
    
    return {
        "gate": "hook",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": max(0, 10 - len(defects) * 2),
    }


def validate_screenplay(screenplay: Dict[str, Any], channel_slug: str) -> Dict[str, Any]:
    """Pre-generation gate: Validate screenplay quality."""
    defects = []
    dialogue_lines = screenplay.get("dialogue_lines") or []
    
    if not dialogue_lines:
        defects.append({"field": "dialogue_lines", "issue": "no_dialogue", "severity": "critical"})
    else:
        # Check for acting markers
        acting_markers = sum(
            1 for d in dialogue_lines
            if any(m in str(d.get("text") or "").lower() for m in ("...", "[sigh]", "[pause]", "[breath]", "—", "?"))
        )
        if acting_markers < len(dialogue_lines) * 0.3:
            defects.append({"field": "acting_markers", "issue": "insufficient_emotional_markers", "severity": "major"})
        
        # Check emotion variety
        emotions = [str(d.get("emotion") or "neutral").lower() for d in dialogue_lines]
        if len(set(emotions)) < 3:
            defects.append({"field": "emotion_variety", "issue": "less_than_3_distinct_emotions", "severity": "major"})
        
        # Check for repetitive lines
        texts = [str(d.get("text") or "").strip().lower() for d in dialogue_lines]
        unique_ratio = len(set(texts)) / float(max(1, len(texts)))
        if unique_ratio < 0.7:
            defects.append({"field": "dialogue_uniqueness", "issue": "repetitive_dialogue", "severity": "major"})
    
    # Channel-specific
    if channel_slug == "nexus_cinema":
        if not screenplay.get("cliffhanger"):
            defects.append({"field": "cliffhanger", "issue": "missing_cinema_cliffhanger", "severity": "critical"})
    
    return {
        "gate": "screenplay",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": max(0, 10 - len(defects) * 1.2),
    }


def validate_character_consistency_pre(characters: Dict[str, Any], channel_slug: str) -> Dict[str, Any]:
    """Pre-generation gate: Validate character definitions are complete."""
    channel_slug = _norm_slug(channel_slug)
    defects = []
    required_char_fields = ["name", "appearance", "personality", "voice_id", "arc_stage"]
    
    for char_id, char in characters.items():
        for field in required_char_fields:
            if not char.get(field):
                defects.append({"character": char_id, "field": field, "issue": "missing_character_field", "severity": "critical"})
        
        # Visual consistency fields
        visual_fields = ["distinguishing_marks"] if channel_slug in ["wildheart_tales", "nexus_cinema"] else []
        for vf in visual_fields:
            if not char.get(vf):
                defects.append({"character": char_id, "field": vf, "issue": "missing_visual_consistency", "severity": "major"})
    
    return {
        "gate": "character_consistency_pre",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": max(0, 10 - len(defects) * 1.5),
    }


def validate_storyboard(storyboard: List[Dict[str, Any]], channel_slug: str) -> Dict[str, Any]:
    """Pre-generation gate: Validate storyboard has required shot variety."""
    channel_slug = _norm_slug(channel_slug)
    defects = []
    
    if not storyboard:
        defects.append({"issue": "empty_storyboard", "severity": "critical"})
        return {"gate": "storyboard", "passed": False, "defects": defects, "score": 0}
    
    shot_types = [s.get("shot_type") for s in storyboard if s.get("shot_type")]
    shot_type_set = set(shot_types)
    
    # Required shot types per channel
    required_by_channel = {
        "nexus_cinema": ["establishing", "wide", "full_body", "medium", "close_up", "over_shoulder", "reaction", "tracking_or_dolly"],
        "wildheart_tales": ["establishing_habitat", "wide_landscape", "full_body_action", "close_up_face", "pov_animal", "tracking_follow"],
        "knowledgestream_ai": ["establishing_studio", "host_desk", "screen_capture", "diagram_animation", "two_shot_host_expert"],
        "origins_uncovered": ["establishing_era", "recreation_wide", "expert_on_location", "artifact_detail", "cinematic_reenactment", "split_screen_then_now"],
    }
    
    required = required_by_channel.get(channel_slug, [])
    movements = {s.get("camera_movement") for s in storyboard}
    for req in required:
        satisfied = req in shot_type_set
        if not satisfied and req == "tracking_or_dolly":
            # Camera-movement requirement, not a shot_type: tracking/dolly/steadicam moves count.
            satisfied = bool(movements & {"tracking_left", "tracking_right", "dolly_in", "dolly_out", "steadicam", "tracking_follow", "tracking_parallel"})
        if not satisfied and req == "tracking_follow":
            satisfied = bool(movements & {"tracking_follow", "tracking_parallel", "tracking_left", "tracking_right"})
        if not satisfied and req == "two_shot_host_expert":
            # KS presenter + product/expert panel coverage: split-screen or virtual-studio frames count.
            satisfied = bool(shot_type_set & {"split_screen", "virtual_studio", "two_shot_host_expert"})
        if not satisfied:
            defects.append({"shot_type": req, "issue": "missing_required_shot_type", "severity": "critical" if req in ["full_body", "full_body_action", "recreation_wide"] else "major"})
    
    # Check close-up ratio
    closeup_count = sum(1 for s in storyboard if s.get("shot_type") in ["close_up", "extreme_close_up", "close_up_face"])
    if len(storyboard) > 0 and (closeup_count / len(storyboard)) > 0.4:
        defects.append({"issue": "excessive_closeup_ratio", "severity": "major"})
    
    # Check for full-body action shots
    action_shots = [s for s in storyboard if s.get("character_actions")]
    if len(action_shots) < 2:
        defects.append({"issue": "insufficient_action_shots", "severity": "critical"})
    
    return {
        "gate": "storyboard",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": max(0, 10 - len(defects) * 1.2),
    }


def validate_shot_plan(shot_plan: List[Dict[str, Any]], channel_slug: str) -> Dict[str, Any]:
    """Pre-generation gate: Validate detailed shot plan."""
    defects = []
    
    if not shot_plan:
        defects.append({"issue": "empty_shot_plan", "severity": "critical"})
        return {"gate": "shot_plan", "passed": False, "defects": defects, "score": 0}
    
    for idx, shot in enumerate(shot_plan):
        required_shot_fields = ["scene_number", "shot_number", "shot_type", "camera_angle", "camera_movement",
                               "character_positions", "character_actions", "environment", "lighting",
                               "visual_prompt", "negative_prompt", "duration_seconds"]
        
        for field in required_shot_fields:
            if field not in shot:
                defects.append({"shot_index": idx, "field": field, "issue": "missing_shot_field", "severity": "major"})
        
        # Validate visual prompt quality
        prompt = shot.get("visual_prompt", "")
        if len(prompt) < 50:
            defects.append({"shot_index": idx, "field": "visual_prompt", "issue": "prompt_too_short", "severity": "major"})
        
        # Check for identity markers in prompts for character shots
        if shot.get("character_positions") and "character" not in prompt.lower() and "face" not in prompt.lower():
            defects.append({"shot_index": idx, "field": "visual_prompt", "issue": "missing_character_reference_in_prompt", "severity": "minor"})
    
    return {
        "gate": "shot_plan",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": max(0, 10 - len(defects) * 0.8),
    }


# ============================================================================
# POST-GENERATION QUALITY GATES
# ============================================================================

def validate_character_identity_post(master_video_path: Path, characters: Dict[str, Any], 
                                      episode_dir: Path, channel_slug: str) -> Dict[str, Any]:
    """Post-generation gate: Validate character identity consistency in final video."""
    from agents.realism_inspector import _sample_clip_motion_and_sharpness
    
    defects = []
    norm_clips = sorted(episode_dir.glob("norm_*_1080x1920.mp4"))
    if not norm_clips:
        norm_clips = sorted(episode_dir.glob("clip_scene_*.mp4"))
    
    # Extract frames from final video for identity check
    inspect_frames_dir = episode_dir / "_inspect_frames_final"
    inspect_frames_dir.mkdir(parents=True, exist_ok=True)
    
    mid_pngs = []
    for idx_c, nc in enumerate(norm_clips[:12], start=1):
        fp = inspect_frames_dir / f"final_scene_{idx_c:02d}.png"
        if not fp.exists():
            try:
                subprocess.run(
                    ["ffmpeg", "-v", "quiet", "-y", "-ss", "1.5", "-i", str(nc), "-vframes", "1", str(fp)],
                    capture_output=True, timeout=15,
                )
            except Exception:
                pass
        if fp.exists():
            mid_pngs.append(fp)
    
    # Find reference character images
    storage_root = episode_dir.parent.parent.parent if episode_dir.parent.parent.name == "multi_channel" else episode_dir.parent.parent
    ref_candidates = []
    pack_dir = storage_root / "character_packs" / channel_slug
    if pack_dir.exists():
        for angle_name in ("front.png", "three_quarter.png", "side_profile.png", "full_body.png"):
            ref_candidates.extend(sorted(pack_dir.glob(f"*/{angle_name}")))
    
    identity_consistent = True
    if ref_candidates and mid_pngs:
        from engines.character_consistency import CharacterConsistencyManager
        cc_mgr = CharacterConsistencyManager(storage_root)
        primary_ref = ref_candidates[0]
        cc_res = cc_mgr.evaluate_scene_sequence(primary_ref, mid_pngs)
        identity_consistent = cc_res.get("identity_consistent", False)
        
        if not identity_consistent:
            defects.append({
                "issue": "character_identity_drift",
                "defective_scenes": cc_res.get("defective_scene_indices", []),
                "severity": "critical",
            })
    
    return {
        "gate": "character_identity_post",
        "passed": identity_consistent,
        "defects": defects,
        "score": 10.0 if identity_consistent else 3.0,
        "checked": bool(ref_candidates and mid_pngs),
    }


def validate_facial_realism_post(master_video_path: Path, episode_dir: Path, channel_slug: str) -> Dict[str, Any]:
    """Post-generation gate: Validate facial realism quality for human characters."""
    defects = []
    
    # Only applies to channels with human faces
    if channel_slug not in ["nexus_cinema", "knowledgestream_ai"]:
        return {"gate": "facial_realism_post", "passed": True, "defects": [], "score": 10.0, "note": "not_applicable"}
    
    # Analyze frames for facial quality
    norm_clips = sorted(episode_dir.glob("norm_*_1080x1920.mp4"))
    if not norm_clips:
        norm_clips = sorted(episode_dir.glob("clip_scene_*.mp4"))
    
    inspect_frames_dir = episode_dir / "_inspect_frames_face"
    inspect_frames_dir.mkdir(parents=True, exist_ok=True)
    
    face_frames = []
    for idx_c, nc in enumerate(norm_clips[:12], start=1):
        fp = inspect_frames_dir / f"face_scene_{idx_c:02d}.png"
        if not fp.exists():
            try:
                subprocess.run(
                    ["ffmpeg", "-v", "quiet", "-y", "-ss", "1.5", "-i", str(nc), "-vframes", "1", str(fp)],
                    capture_output=True, timeout=15,
                )
            except Exception:
                pass
        if fp.exists():
            face_frames.append(fp)
    
    # Simple heuristic checks
    issues = []
    for fp in face_frames:
        try:
            im = Image.open(fp).convert("RGB")
            arr = np.asarray(im, dtype=np.float32)
            
            # Check for common artifacts
            gray = np.asarray(im.convert("L"), dtype=np.float32)
            
            # Blur detection via Laplacian variance
            lap = (-4.0 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:])
            lap_var = float(np.var(lap))
            
            if lap_var < 45.0:
                issues.append("blurry")
            
            # Check for plastic/waxy skin (low frequency variation in skin regions)
            # Sample center region where face likely is
            h, w = gray.shape
            face_region = gray[h//3:2*h//3, w//3:2*w//3]
            face_var = float(np.var(face_region))
            if face_var < 100.0:
                issues.append("plastic_skin")
                
        except Exception:
            issues.append("unreadable")
    
    if issues:
        defect_types = set(issues)
        for dt in defect_types:
            count = issues.count(dt)
            defects.append({
                "issue": dt,
                "affected_frames": count,
                "severity": "critical" if dt in ["plastic_skin", "blurry"] else "major",
            })
    
    return {
        "gate": "facial_realism_post",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": max(0, 10 - len(defects) * 2),
        "frames_analyzed": len(face_frames),
    }


def validate_action_script_correspondence(screenplay: Dict[str, Any], shot_plan: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Post-generation gate: Validate visual actions match script actions."""
    defects = []
    
    dialogue_lines = screenplay.get("dialogue_lines") or []
    script_actions = []
    for d in dialogue_lines:
        text = str(d.get("text") or "")
        # Extract action cues
        for marker in ["[sigh]", "[breath]", "[pause]", "[hesitate]", "[laugh]", "[whisper]"]:
            if marker in text:
                script_actions.append(marker)
    
    shot_actions = []
    for shot in shot_plan:
        actions = shot.get("character_actions", {})
        for char, action in actions.items():
            shot_actions.append(action.lower())
    
    # Check that script actions are reflected in shots
    for script_action in script_actions:
        clean_action = script_action.strip("[]")
        found = any(clean_action in sa for sa in shot_actions)
        if not found and clean_action in ["sigh", "breath", "pause", "hesitate", "laugh"]:
            defects.append({
                "script_action": script_action,
                "issue": "action_not_reflected_in_visuals",
                "severity": "major",
            })
    
    return {
        "gate": "action_script_correspondence",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": max(0, 10 - len(defects) * 1.5),
    }


def validate_lip_sync_post(master_video_path: Path, lipsync_report: Dict[str, Any], channel_slug: str) -> Dict[str, Any]:
    """Post-generation gate: Validate lip sync accuracy."""
    defects = []
    
    ls_engine_str = str(lipsync_report.get("lipsync_engine") or lipsync_report.get("mode") or "").lower()
    genuine_neural_engine = any(k in ls_engine_str for k in ("musetalk", "latentsync"))
    is_neural_ls = bool(
        (lipsync_report.get("is_neural_lipsync") or lipsync_report.get("succeeded"))
        and (genuine_neural_engine or not ls_engine_str)
    )
    silent_guard = bool(lipsync_report.get("silent_listener_verified") or lipsync_report.get("silent_listener_h264_only"))
    requires_talking_head_ls = channel_slug in {"nexus_cinema"}
    
    if requires_talking_head_ls:
        if not is_neural_ls:
            defects.append({
                "issue": "talking_head_requires_neural_lipsync",
                "engine_found": lipsync_report.get("lipsync_engine", "none"),
                "severity": "critical",
            })
        elif not silent_guard:
            defects.append({
                "issue": "lip_sync_missing_silent_listener_verification",
                "severity": "major",
            })
    
    return {
        "gate": "lip_sync_post",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": 10.0 if (is_neural_ls and silent_guard) else (5.0 if not requires_talking_head_ls else 0.0),
    }


def validate_audio_visual_sync(master_video_path: Path, audio_path: Path) -> Dict[str, Any]:
    """Post-generation gate: Validate audio-visual sync."""
    defects = []
    
    # Use ffprobe to check sync
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_streams", str(master_video_path),
    ]
    try:
        out = subprocess.check_output(cmd, text=True, timeout=30)
        data = json.loads(out)
        v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
        a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
        
        v_start = float(v_stream.get("start_time") or 0)
        a_start = float(a_stream.get("start_time") or 0)
        
        sync_diff = abs(v_start - a_start)
        if sync_diff > 0.1:  # 100ms threshold
            defects.append({
                "issue": "audio_video_sync_drift",
                "drift_ms": round(sync_diff * 1000),
                "severity": "critical" if sync_diff > 0.3 else "major",
            })
    except Exception:
        defects.append({"issue": "sync_check_failed", "severity": "major"})
    
    return {
        "gate": "audio_visual_sync",
        "passed": len([d for d in defects if d["severity"] == "critical"]) == 0,
        "defects": defects,
        "score": 10.0 if not defects else (5.0 if not any(d["severity"] == "critical" for d in defects) else 0.0),
    }


def run_all_pre_generation_gates(episode_plan: Dict[str, Any], channel_slug: str) -> Dict[str, Any]:
    """Run all pre-generation quality gates."""
    gates = [
        validate_story_concept(episode_plan.get("concept", {}), channel_slug),
        validate_hook(episode_plan.get("hook", {}), channel_slug),
        validate_screenplay(episode_plan.get("screenplay", {}), channel_slug),
        validate_character_consistency_pre(episode_plan.get("characters", {}), channel_slug),
        validate_storyboard(episode_plan.get("storyboard", []), channel_slug),
        validate_shot_plan(episode_plan.get("shot_plan", []), channel_slug),
    ]
    
    all_passed = all(g["passed"] for g in gates)
    critical_defects = [d for g in gates for d in g["defects"] if d.get("severity") == "critical"]
    
    return {
        "all_passed": all_passed,
        "gates": gates,
        "critical_defects_count": len(critical_defects),
        "ready_for_generation": all_passed and len(critical_defects) == 0,
    }


def run_all_post_generation_gates(
    master_video_path: Path,
    episode_dir: Path,
    screenplay: Dict[str, Any],
    shot_plan: List[Dict[str, Any]],
    lipsync_report: Dict[str, Any],
    audio_path: Path,
    characters: Dict[str, Any],
    channel_slug: str,
) -> Dict[str, Any]:
    """Run all post-generation quality gates."""
    gates = [
        validate_character_identity_post(master_video_path, characters, episode_dir, channel_slug),
        validate_facial_realism_post(master_video_path, episode_dir, channel_slug),
        validate_action_script_correspondence(screenplay, shot_plan),
        validate_lip_sync_post(master_video_path, lipsync_report, channel_slug),
        validate_audio_visual_sync(master_video_path, audio_path),
    ]
    
    all_passed = all(g["passed"] for g in gates)
    critical_defects = [d for g in gates for d in g["defects"] if d.get("severity") == "critical"]
    
    return {
        "all_passed": all_passed,
        "gates": gates,
        "critical_defects_count": len(critical_defects),
        "ready_for_publish": all_passed and len(critical_defects) == 0,
    }


def _ffprobe_video_audio(video_path: Path) -> Dict[str, Any]:
    if not video_path.exists():
        return {"exists": False}
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path),
    ]
    try:
        out = subprocess.check_output(cmd, text=True, timeout=30)
        data = json.loads(out)
    except Exception:
        return {"exists": True, "corrupted_or_unreadable": True, "width": 0, "height": 0, "has_audio": False, "duration_s": 0.0}
    v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    return {
        "exists": True,
        "duration_s": round(float(data.get("format", {}).get("duration") or 0.0), 3),
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "fps": v_stream.get("r_frame_rate"),
        "v_codec": v_stream.get("codec_name"),
        "has_audio": a_stream is not None,
        "a_codec": (a_stream or {}).get("codec_name"),
        "a_sample_rate": int((a_stream or {}).get("sample_rate") or 0),
    }


def _sample_clip_motion_and_sharpness(clip_path: Path) -> Dict[str, Any]:
    """Extract 5 evenly spaced frames from a clip via ffmpeg pipe to inspect motion stability & sharpness."""
    probe = _ffprobe_video_audio(clip_path)
    dur = max(0.8, float(probe.get("duration_s") or 4.0))
    frames: List[np.ndarray] = []
    lumas: List[float] = []
    lap_vars: List[float] = []
    center_laps: List[float] = []

    for frac in (0.12, 0.32, 0.52, 0.72, 0.88):
        ts = max(0.05, dur * frac)
        try:
            raw = subprocess.check_output(
                ["ffmpeg", "-v", "quiet", "-ss", f"{ts:.2f}", "-i", str(clip_path), "-vframes", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                timeout=15,
            )
            im = Image.open(io.BytesIO(raw)).convert("RGB").resize((180, 320), Image.Resampling.BILINEAR)
            arr = np.asarray(im, dtype=np.float32)
            frames.append(arr)
            lumas.append(float(ImageStat.Stat(im.convert("L")).mean[0]))
            # 2D discrete Laplacian proxy for crispness (full + center ROI excluding top/bottom overlay banners)
            gray = np.asarray(im.convert("L"), dtype=np.float32)
            lap = (
                -4.0 * gray[1:-1, 1:-1]
                + gray[:-2, 1:-1] + gray[2:, 1:-1]
                + gray[1:-1, :-2] + gray[1:-1, 2:]
            )
            lap_vars.append(float(np.var(lap)))
            c_gray = gray[70:250, 30:150]
            c_lap = (
                -4.0 * c_gray[1:-1, 1:-1]
                + c_gray[:-2, 1:-1] + c_gray[2:, 1:-1]
                + c_gray[1:-1, :-2] + c_gray[1:-1, 2:]
            )
            center_laps.append(float(np.var(c_lap)))
        except Exception:
            continue

    if len(frames) < 2:
        return {"clip": clip_path.name, "frames_sampled": len(frames), "motion_delta": 0.0, "temporal_jitter": 0.0, "sharpness": 0.0, "center_sharpness_lap_var": 0.0, "mean_luma": 0.0}

    diffs = [float(np.mean(np.abs(frames[i] - frames[i - 1]))) for i in range(1, len(frames))]
    return {
        "clip": clip_path.name,
        "frames_sampled": len(frames),
        "motion_delta_mean": round(float(np.mean(diffs)), 3),
        "motion_delta_max": round(float(np.max(diffs)), 3),
        "temporal_luma_std": round(float(np.std(lumas)), 2),
        "sharpness_lap_var": round(float(np.mean(lap_vars)), 2),
        "center_sharpness_lap_var": round(float(np.mean(center_laps)), 2) if center_laps else 0.0,
        "mean_luma": round(float(np.mean(lumas)), 2),
    }


class RealismInspector:
    """Evaluates episode realism across 12 human-quality dimensions without ever auto-approving."""

    FREE_COMPUTE_SCENE_RETRY_BUDGET = 3

    @classmethod
    def inspect_episode_realism(
        cls,
        channel_slug: str,
        episode_dir: Path,
        master_video_path: Path,
        screenplay: Dict[str, Any],
        models_used: List[str],
        voice_ids_used: List[str],
        native_generation_resolution: str = "480x832",
        lipsync_report: Optional[Dict[str, Any]] = None,
        reference_portrait_path: Optional[Path] = None,
        retry_count_used: int = 0,
    ) -> Dict[str, Any]:
        """Run full 12-dimension technical + perceptual realism inspection with honest defect reporting."""
        probe = _ffprobe_video_audio(master_video_path)
        dialogue_lines = screenplay.get("dialogue_lines") or []

        # 1 & 9. Voice naturalness & audio clarity
        audio_candidate = next(
            (p for p in [episode_dir / "dialogue_full.wav", episode_dir / "mixed_master.wav"] if p.exists()),
            None,
        )
        audio_metrics = analyze_audio_realism_metrics(audio_candidate) if audio_candidate else {"exists": False}
        voice_backends = set(str(d.get("voice_backend") or d.get("engine") or "piper_or_kokoro") for d in dialogue_lines)
        has_upgraded_voice = any(
            k in " ".join(voice_backends).lower()
            for k in ("chatterbox", "kokoro", "indic_parler", "parler")
        )
        zero_sil = float(audio_metrics.get("dead_digital_silence_ratio") or 0.0)
        clip_r = float(audio_metrics.get("clipping_ratio") or 0.0)

        voice_score = 8.4 if has_upgraded_voice else 5.2
        if zero_sil > 0.12:
            voice_score -= 1.4
        if clip_r > 0.002:
            voice_score -= 1.2
        voice_score = round(max(1.0, min(10.0, voice_score)), 2)

        # 2. Emotional delivery
        emotions = [str(d.get("emotion") or "neutral").lower() for d in dialogue_lines]
        unique_emotions = len(set(emotions))
        acting_markers = sum(
            1 for d in dialogue_lines
            if any(m in str(d.get("text") or "").lower() for m in ("...", "[sigh]", "[pause]", "[breath]", "—", "?"))
        )
        emo_score = round(min(10.0, 4.5 + unique_emotions * 0.9 + min(2.5, acting_markers * 0.45)), 2)

        # 3. Lip-Sync accuracy (strictly never conflates procedural/timed audio with neural lip-sync!)
        ls_rep = dict(lipsync_report or {})
        ls_engine_str = str(ls_rep.get("lipsync_engine") or ls_rep.get("mode") or "").lower()
        genuine_neural_engine = any(k in ls_engine_str for k in ("musetalk", "latentsync"))
        is_neural_ls = bool(
            (ls_rep.get("is_neural_lipsync") or ls_rep.get("succeeded"))
            and (genuine_neural_engine or not ls_engine_str)
        )
        if not is_neural_ls:
            ls_rep["is_neural_lipsync"] = False
        silent_guard = bool(ls_rep.get("silent_listener_verified") or ls_rep.get("silent_listener_h264_only"))
        requires_talking_head_ls = channel_slug in {"nexus_cinema"}
        if is_neural_ls and silent_guard:
            ls_score = 8.7
            ls_status = "passed"
        elif is_neural_ls:
            ls_score = 7.9
            ls_status = "passed"
        elif requires_talking_head_ls:
            ls_score = 3.2
            ls_status = "failed"
        else:
            ls_score = 5.0
            ls_status = "not_applicable"

        # 4-8. Per-scene clip analysis (motion, temporal stability, sharpness, continuity, consistency)
        norm_clips = sorted(episode_dir.glob("norm_*_1080x1920.mp4"))
        if not norm_clips:
            norm_clips = sorted(episode_dir.glob("clip_scene_*.mp4"))
        clip_stats = [_sample_clip_motion_and_sharpness(c) for c in norm_clips[:12]]

        defective_scenes: List[Dict[str, Any]] = []
        motion_vals = [c["motion_delta_mean"] for c in clip_stats if c.get("frames_sampled", 0) >= 2]
        sharp_vals = [c["sharpness_lap_var"] for c in clip_stats if c.get("frames_sampled", 0) >= 2]
        luma_vals = [c["mean_luma"] for c in clip_stats if c.get("frames_sampled", 0) >= 2]

        for idx, cs in enumerate(clip_stats, start=1):
            flags: List[str] = []
            if cs["motion_delta_mean"] < 0.30:
                flags.append("near_static_slideshow")
            if cs["motion_delta_max"] > 38.0 or (cs["motion_delta_max"] > 28.0 and cs["temporal_luma_std"] > 5.0):
                flags.append("temporal_flicker_or_morph_jump")
            if cs["sharpness_lap_var"] < 45.0 or (cs.get("center_sharpness_lap_var", 999.0) < 35.0 and cs["sharpness_lap_var"] < 320.0):
                flags.append("soft_blurry_frames")
            if cs["temporal_luma_std"] > 22.0:
                flags.append("exposure_flicker")
            if flags:
                defective_scenes.append({"scene_index": idx, "clip": cs["clip"], "flags": flags})

        # Character pack evaluation: discover actual character reference assets when not passed explicitly
        storage_root = episode_dir.parent.parent.parent if episode_dir.parent.parent.name == "multi_channel" else episode_dir.parent.parent
        ref_candidates: List[Path] = []
        if reference_portrait_path and Path(reference_portrait_path).exists():
            ref_candidates.append(Path(reference_portrait_path))
        pack_dir = storage_root / "character_packs" / channel_slug
        if pack_dir.exists():
            for angle_name in ("front.png", "three_quarter.png", "side_profile.png", "full_body.png"):
                ref_candidates.extend(sorted(pack_dir.glob(f"*/{angle_name}")))
        if not ref_candidates:
            ref_candidates.extend(sorted((storage_root / "upgrade_evidence").glob(f"**/anchor_*.png")))

        mid_pngs = sorted(episode_dir.glob("ref_scene_*.png"))[:12]
        if not mid_pngs and norm_clips:
            inspect_frames_dir = episode_dir / "_inspect_frames"
            inspect_frames_dir.mkdir(parents=True, exist_ok=True)
            for idx_c, nc in enumerate(norm_clips[:12], start=1):
                fp = inspect_frames_dir / f"mid_scene_{idx_c:02d}.png"
                if not fp.exists():
                    try:
                        subprocess.run(
                            ["ffmpeg", "-v", "quiet", "-y", "-ss", "1.5", "-i", str(nc), "-vframes", "1", str(fp)],
                            capture_output=True, timeout=15,
                        )
                    except Exception:
                        pass
                if fp.exists():
                    mid_pngs.append(fp)

        char_consistency_detail: Dict[str, Any] = {"checked": False, "status": "not_checked"}
        char_score = 5.0  # Do NOT award passing score (>=7.0) when not checked
        char_status = "not_checked"
        if channel_slug in {"knowledgestream_ai", "origins_uncovered"} and not reference_portrait_path:
            char_consistency_detail = {
                "checked": False,
                "status": "not_applicable",
                "reason": f"{channel_slug} uses UI walkthroughs or varied historical/archaeological subjects rather than a fixed recurring actor pack.",
            }
            char_score = 5.0
            char_status = "not_applicable"
        elif ref_candidates and mid_pngs:
            cc_mgr = CharacterConsistencyManager(storage_root)
            primary_ref = ref_candidates[0]
            cc_res = cc_mgr.evaluate_scene_sequence(primary_ref, mid_pngs)
            angles_checked = [p.stem for p in ref_candidates if p.stem in {"front", "three_quarter", "side_profile", "full_body"}]
            cc_res["checked"] = True
            cc_res["angles_checked"] = sorted(set(angles_checked)) or ["anchor_primary"]
            cc_res["status"] = "passed" if cc_res.get("identity_consistent") else "failed"
            char_consistency_detail = cc_res
            for idx in cc_res.get("defective_scene_indices", []):
                defective_scenes.append({"scene_index": idx, "clip": f"scene_{idx:02d}", "flags": ["character_identity_or_hair_drift"]})
            char_score = 8.6 if cc_res.get("identity_consistent") else 4.5
            char_status = cc_res["status"]

        avg_sharp = float(np.mean(sharp_vals)) if sharp_vals else 0.0
        avg_motion = float(np.mean(motion_vals)) if motion_vals else 0.0
        max_luma_jump = float(np.max(luma_vals) - np.min(luma_vals)) if len(luma_vals) >= 2 else 0.0

        # Real end-frame-to-start-frame scene continuity & channel motion audit
        continuity_audit = CharacterConsistencyManager.audit_scene_continuity_sequence(
            norm_clips[:12],
            channel_slug=channel_slug,
            dialogue_lines=dialogue_lines,
        )
        existing_bad = {int(d["scene_index"]) for d in defective_scenes}
        for cr in continuity_audit.get("clip_reports") or []:
            c_idx = int(cr.get("scene_index") or 0)
            c_flags = list(cr.get("flags") or [])
            if c_flags:
                if c_idx in existing_bad:
                    for ds in defective_scenes:
                        if int(ds["scene_index"]) == c_idx:
                            ds["flags"] = sorted(set([*ds["flags"], *c_flags]))
                else:
                    defective_scenes.append({"scene_index": c_idx, "clip": cr.get("clip", f"scene_{c_idx:02d}"), "flags": c_flags})
                    existing_bad.add(c_idx)

        facial_score = round(min(10.0, max(3.0, 5.5 + (avg_sharp / 140.0) * 3.5)), 2) if clip_stats else 5.0
        body_score = round(min(10.0, max(3.0, 8.6 if 0.6 <= avg_motion <= 22.0 else 5.8)), 2) if clip_stats else 5.0
        temporal_score = round(min(10.0, max(3.0, 8.6 - len(defective_scenes) * 0.9)), 2) if clip_stats else 5.0
        min_sim = float(continuity_audit.get("min_transition_similarity", 1.0)) if continuity_audit.get("checked") else 1.0
        mean_sim = float(continuity_audit.get("mean_transition_similarity", 1.0)) if continuity_audit.get("checked") else 1.0
        if len(luma_vals) >= 2 and continuity_audit.get("checked"):
            raw_cont = 3.0 + (min_sim * 3.2) + (mean_sim * 3.8) - max(0.0, max_luma_jump - 55.0) * 0.04
            continuity_score = round(min(10.0, max(2.5, raw_cont)), 2)
        elif len(luma_vals) >= 2:
            continuity_score = round(min(10.0, max(3.5, 8.8 - max(0.0, max_luma_jump - 45.0) * 0.05)), 2)
        else:
            continuity_score = 5.0
        audio_clarity_score = round(9.0 if (probe.get("has_audio") and clip_r < 0.002 and zero_sil < 0.10) else 6.2, 2)

        # 10. Story engagement (unique non-repetitive lines + opening hook + duration >= 45s)
        texts = [str(d.get("text") or "").strip().lower() for d in dialogue_lines if str(d.get("text") or "").strip()]
        unique_ratio = (len(set(texts)) / float(max(1, len(texts)))) if texts else 0.0
        dur_ok = float(probe.get("duration_s") or 0.0) >= 45.0
        story_score = round(min(10.0, (4.0 if dur_ok else 1.5) + unique_ratio * 4.0 + (1.2 if screenplay.get("cliffhanger") else 0.0)), 2)

        # 11. Commercial rights
        lic = MusicDirectorAgent.audit_project_licensing(models_used=models_used, voice_ids_used=voice_ids_used)
        rights_score = 10.0 if lic.get("commercial_publish_cleared") else 0.0

        # 12. Technical video quality (honest native vs upscaled resolution disclosure)
        tech_ok = bool(probe.get("exists") and probe.get("width", 0) >= 1080 and probe.get("has_audio") and dur_ok)
        tech_score = 9.0 if tech_ok else 4.5

        check_statuses = {
            "voice_naturalness": "passed" if (audio_metrics.get("exists") and voice_score >= 7.0) else ("failed" if audio_metrics.get("exists") else "not_checked"),
            "emotional_delivery": "passed" if (dialogue_lines and emo_score >= 7.0) else ("failed" if dialogue_lines else "not_checked"),
            "lipsync_accuracy": ls_status,
            "character_consistency": char_status,
            "facial_realism": "passed" if (clip_stats and facial_score >= 7.0) else ("failed" if clip_stats else "not_checked"),
            "body_movement": "passed" if (clip_stats and body_score >= 7.0) else ("failed" if clip_stats else "not_checked"),
            "temporal_stability": "passed" if (clip_stats and not defective_scenes) else ("failed" if clip_stats else "not_checked"),
            "scene_continuity": "passed" if (len(luma_vals) >= 2 and continuity_score >= 7.0) else ("failed" if len(luma_vals) >= 2 else "not_checked"),
            "audio_clarity": "passed" if (probe.get("has_audio") and audio_clarity_score >= 7.0) else ("failed" if probe.get("exists") else "not_checked"),
            "story_engagement": "passed" if (dialogue_lines and dur_ok and story_score >= 7.0) else ("failed" if dialogue_lines else "not_checked"),
            "commercial_rights": "passed" if lic.get("commercial_publish_cleared") else "failed",
            "technical_quality": "passed" if tech_ok else "failed",
        }

        scores = {
            "voice_naturalness": voice_score,
            "emotional_delivery": emo_score,
            "lipsync_accuracy": ls_score,
            "character_consistency": char_score,
            "facial_realism": facial_score,
            "body_movement": body_score,
            "temporal_stability": temporal_score,
            "scene_continuity": continuity_score,
            "audio_clarity": audio_clarity_score,
            "story_engagement": story_score,
            "commercial_rights": rights_score,
            "technical_quality": tech_score,
        }
        overall = round(sum(scores.values()) / float(len(scores)), 2)

        defects: List[str] = []
        if not is_neural_ls and requires_talking_head_ls:
            defects.append("Talking-head drama uses timed cuts without neural face lip-sync (MuseTalk/LatentSync required).")
        if zero_sil > 0.12:
            defects.append(f"High dead digital silence ratio ({zero_sil}) in voice track.")
        if not lic.get("commercial_publish_cleared"):
            defects.extend(lic.get("blockers", []))
        if not dur_ok:
            defects.append(f"Master duration {probe.get('duration_s')}s is below 45.0s minimum.")
        for ds in defective_scenes:
            defects.append(f"Scene {ds['scene_index']} ({ds['clip']}): {', '.join(ds['flags'])}")

        remaining_retries = max(0, cls.FREE_COMPUTE_SCENE_RETRY_BUDGET - int(retry_count_used))
        return {
            "channel_slug": channel_slug,
            "master_video_path": str(master_video_path),
            "master_sha256": hashlib.sha256(master_video_path.read_bytes()).hexdigest() if master_video_path.exists() else None,
            "resolution_disclosure": {
                "native_generation_resolution": native_generation_resolution,
                "delivery_upscaled_resolution": f"{probe.get('width', 0)}x{probe.get('height', 0)}",
                "is_upscaled_from_lower_native": native_generation_resolution != f"{probe.get('width', 0)}x{probe.get('height', 0)}",
            },
            "dimension_scores": scores,
            "check_statuses": check_statuses,
            "overall_realism_score": overall,
            "lipsync_status": ls_rep or {"is_neural_lipsync": False, "mode": "timed_dialogue_no_neural_lipsync"},
            "audio_metrics": audio_metrics,
            "clip_metrics": clip_stats,
            "scene_continuity_audit": continuity_audit,
            "character_consistency": char_consistency_detail,
            "commercial_rights": lic,
            "defective_scenes": defective_scenes,
            "defects": defects,
            "free_compute_retry_budget": {
                "max_retries_per_episode": cls.FREE_COMPUTE_SCENE_RETRY_BUDGET,
                "retries_used": int(retry_count_used),
                "retries_remaining": remaining_retries,
                "selective_retry_recommended_indices": sorted({int(d["scene_index"]) for d in defective_scenes})[:remaining_retries],
            },
            "automated_checks_only_note": "Automated metrics require founder visual + listening review before approval.",
            "human_listening_acceptance": "pending_founder_playback",
            "human_visual_acceptance": "pending_founder_review",
            "auto_approve_allowed": False,
            "human_approval_required": True,
        }
