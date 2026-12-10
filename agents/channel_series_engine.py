"""Multi-channel profile management and persistent 30-50 episode series/season bible intelligence."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode


DEFAULT_FIVE_CHANNELS: List[Dict[str, Any]] = [
    {
        "slug": "knowledgestream_ai",
        "name": "KnowledgeStream AI",
        "niche": "Company promotion, AI education, AI products, engineering workflows, and practical tutorials",
        "tagline": "Practical AI systems built for real workflows.",
        "branding": {
            "primary_color": "#0EA5E9",
            "accent_color": "#38BDF8",
            "font_style": "Clean Geometric Sans",
            "watermark": "KNOWLEDGESTREAM AI",
            "thumbnail_template": "bold_tech_split",
        },
        "default_language": "en",
        "supported_languages": ["en", "te", "hi"],
        "audience_classification": "general",
        "made_for_kids_default": False,
        "visual_style_default": "photorealistic_humans",
        "voice_preferences": {"primary": "host_male", "secondary": "scientist_female", "narrator": "narrator_warm"},
        "music_style_default": "uplifting_minimal_tech",
        "publishing_schedule": {"days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "time_ist": "18:30", "cadence": "7x/week", "weekly_target_videos": 7, "ready_buffer_target": 5, "supported_weekly_targets": [3, 5, 7, 10, 14]},
        "metadata_defaults": {
            "youtube_handle": "@KnowledgeStreamAI",
            "handle_verified": True,
            "category_id": "28",
            "tags": [
                "KnowledgeStream AI",
                "AI tools",
                "open source AI",
                "local LLM",
                "ONNX TTS",
                "AI video automation",
                "Virtual Teacher",
                "Codexa",
                "NEXUS AI Studio",
                "machine learning workflows",
            ],
            "playlists": [
                "Season 1: Autonomous AI Architecture",
                "Local ONNX Voice & Audio Engineering",
                "Zero-Cost Open-Source GPU Workflows",
            ],
            "channel_description": (
                "KnowledgeStream AI (@KnowledgeStreamAI) explores practical, transparent open-source AI engineering — "
                "from offline ONNX voice pipelines and local LLMs to zero-cost neural video orchestration and real "
                "NEXUS AI Studio / Virtual Teacher / Codexa workflows.\n\n"
                "All episodes distinguish verified implemented capabilities from planned modules and cite measured local benchmarks."
            ),
            "claim_policy": "verified_implemented_vs_planned_product_features",
            "verified_products": ["Virtual Teacher", "CodexaAI-Engine", "NEXUS AI Studio", "NEXUS Mobile (Planned Companion App)"],
        },
        "credential_env_prefix": "YT_KNOWLEDGESTREAM",
        "daily_quota_limit": 2,
    },
    {
        "slug": "nexus_cinema",
        "name": "NEXUS Cinema",
        "niche": "Love, comedy, breakup, motivation, family drama, thriller, and emotional short films",
        "tagline": "Stories that stay long after the final frame.",
        "branding": {
            "primary_color": "#E11D48",
            "accent_color": "#F59E0B",
            "font_style": "Editorial Serif",
            "watermark": "NEXUS CINEMA",
            "thumbnail_template": "dramatic_closeup_duo",
        },
        "default_language": "en",
        "supported_languages": ["en", "hi", "te"],
        "audience_classification": "general",
        "made_for_kids_default": False,
        "visual_style_default": "photorealistic_humans",
        "voice_preferences": {"primary": "hero_male", "secondary": "hero_female", "elder": "elder_wise"},
        "music_style_default": "emotional_strings_piano",
        "publishing_schedule": {"days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "time_ist": "20:00", "cadence": "7x/week", "weekly_target_videos": 7, "ready_buffer_target": 5, "supported_weekly_targets": [3, 5, 7, 10, 14]},
        "metadata_defaults": {
            "youtube_handle": "@NEXUSCinema-i4h",
            "handle_verified": True,
            "category_id": "1",
            "tags": [
                "NEXUS Cinema",
                "AI short film",
                "emotional short film",
                "cinematic drama",
                "Crossroad Letters",
                "micro short film",
                "romantic short film",
                "motivational story",
                "indie drama",
                "vertical cinema",
            ],
            "playlists": [
                "Season 1: Crossroad Letters",
                "60-Second Emotional Short Films",
                "Drama, Romance & Suspense Shorts",
            ],
            "channel_description": (
                "NEXUS Cinema (@NEXUSCinema-i4h) presents original 45-180s AI-crafted emotional short films across love, "
                "comedy, breakup, family drama, suspense, and resilience — beginning with Season 1: Crossroad Letters.\n\n"
                "Transparency: Original fictional characters and synthetic AI-assisted visual/voice production."
            ),
            "claim_policy": "original_fictional_drama",
        },
        "credential_env_prefix": "YT_NEXUS_CINEMA",
        "daily_quota_limit": 2,
    },
    {
        "slug": "origins_uncovered",
        "name": "Origins Uncovered",
        "niche": "Human evolution, ancient history, inventions, discoveries, civilizations, and science",
        "tagline": "From spark to civilization — evidence first.",
        "branding": {
            "primary_color": "#D97706",
            "accent_color": "#FDE68A",
            "font_style": "Classical Display Serif",
            "watermark": "ORIGINS UNCOVERED",
            "thumbnail_template": "ancient_relic_contrast",
        },
        "default_language": "en",
        "supported_languages": ["en", "hi", "te"],
        "audience_classification": "general",
        "made_for_kids_default": False,
        "visual_style_default": "historical_reconstruction",
        "voice_preferences": {"primary": "host_male", "secondary": "scientist_female", "narrator": "host_male"},
        "music_style_default": "ambient_archaeological_pulse",
        "publishing_schedule": {"days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "time_ist": "19:00", "cadence": "7x/week", "weekly_target_videos": 7, "ready_buffer_target": 5, "supported_weekly_targets": [3, 5, 7, 10, 14]},
        "metadata_defaults": {
            "youtube_handle": "@OriginsUncovered-v9l",
            "handle_verified": True,
            "category_id": "27",
            "tags": [
                "Origins Uncovered",
                "human evolution",
                "ancient history",
                "archaeology documentary",
                "science history",
                "ancient inventions",
                "civilization origins",
                "controlled fire",
                "educational shorts",
                "evidence first",
            ],
            "playlists": [
                "Season 1: Sparks Before Empires",
                "Human Evolution & Prehistory",
                "Ancient Inventions & Science Milestones",
            ],
            "channel_description": (
                "Origins Uncovered (@OriginsUncovered-v9l) traces human evolution, ancient discoveries, metallurgy, "
                "cooking, money, and early civilization through an evidence-first lens.\n\n"
                "Transparency: Visual reconstructions accompany cited peer-reviewed archaeological and scientific sources."
            ),
            "claim_policy": "evidence_plus_dramatization_disclosure",
        },
        "credential_env_prefix": "YT_ORIGINS_UNCOVERED",
        "daily_quota_limit": 2,
    },
    {
        "slug": "wildheart_stories",
        "name": "WildHeart Tales",
        "niche": "Cinematic fictional animal adventures, unlikely friendships, and emotional wilderness tales",
        "tagline": "Gentle courage across golden forests and open skies.",
        "branding": {
            "primary_color": "#10B981",
            "accent_color": "#FBBF24",
            "font_style": "Warm Rounded Sans",
            "watermark": "WILDHEART TALES",
            "thumbnail_template": "golden_forest_duo",
        },
        "default_language": "en",
        "supported_languages": ["en", "te", "hi"],
        "audience_classification": "family_safe",
        "made_for_kids_default": True,
        "visual_style_default": "anthropomorphic_animals",
        "voice_preferences": {"primary": "narrator_warm", "secondary": "companion_bright", "narrator": "narrator_warm"},
        "music_style_default": "gentle_storybook_acoustic",
        "publishing_schedule": {"days": ["Wed", "Sat", "Sun"], "time_ist": "17:00", "cadence": "3x/week", "weekly_target_videos": 3, "ready_buffer_target": 3, "supported_weekly_targets": [3, 5, 7, 10, 14]},
        "metadata_defaults": {
            "youtube_handle": "@WildHeartTales-f2j",
            "handle_verified": True,
            "category_id": "15",
            "tags": [
                "WildHeart Tales",
                "animated animal stories",
                "heartwarming animal tale",
                "Tiki and Leo",
                "Lanterns of Cedar Hollow",
                "bedtime animal stories",
                "family friendly animation",
                "3D animal adventure",
                "AI animated story",
                "friendship stories",
            ],
            "playlists": [
                "Season 1: Lanterns of Cedar Hollow",
                "Tiki & Leo Woodland Adventures",
                "Heartwarming Bedtime & Family Tales",
            ],
            "channel_description": (
                "WildHeart Tales (@WildHeartTales-f2j) shares gentle, family-safe 3D animated animal adventures about "
                "friendship, kindness, and quiet courage — starting with Tiki & Leo in Season 1: Lanterns of Cedar Hollow.\n\n"
                "Transparency: AI-generated fictional animated animal stories (not real wildlife or rescue footage)."
            ),
            "claim_policy": "fictional_ai_animal_story_not_real_rescue",
        },
        "credential_env_prefix": "YT_WILDHEART",
        "daily_quota_limit": 2,
    },
    {
        "slug": "beyond_reality",
        "name": "Beyond Reality",
        "niche": "What-if scenarios, speculative science, future technology, astrophysics, and fictional worlds",
        "tagline": "Exploring the edge of known physics and imagined worlds.",
        "branding": {
            "primary_color": "#8B5CF6",
            "accent_color": "#22D3EE",
            "font_style": "Futuristic Wide Sans",
            "watermark": "BEYOND REALITY",
            "thumbnail_template": "cosmic_what_if_scale",
        },
        "default_language": "en",
        "supported_languages": ["en", "hi", "te"],
        "audience_classification": "general",
        "made_for_kids_default": False,
        "visual_style_default": "sci_fi_speculative",
        "voice_preferences": {"primary": "scientist_female", "secondary": "host_male", "narrator": "host_male"},
        "music_style_default": "deep_synth_cosmic",
        "publishing_schedule": {"days": ["Mon", "Wed", "Fri", "Sat", "Sun"], "time_ist": "21:00", "cadence": "Paused (5th channel deferred)", "weekly_target_videos": 5, "ready_buffer_target": 4, "supported_weekly_targets": [3, 5, 7, 10, 14], "scheduling_enabled": False},
        "metadata_defaults": {
            "category_id": "28",
            "tags": ["what if", "future tech", "science fiction", "cosmos"],
            "claim_policy": "label_speculation_vs_established_science",
        },
        "credential_env_prefix": "YT_BEYOND_REALITY",
        "daily_quota_limit": 2,
    },
]


_SEASON_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "knowledgestream_ai": {
        "title": "Season 1: Autonomous AI Architecture in Practice",
        "premise": "Engineers Aria and Dev demonstrate transparent, zero-cost open-source AI workflows from data ingestion to verified production output.",
        "characters": [
            {"id": "aria", "name": "Aria Rao", "role": "AI Architect", "appearance": "South Asian woman in late 20s, dark shoulder-length hair, round glasses", "clothing": "navy crewneck blazer over crisp white tee", "voice_id": "scientist_female"},
            {"id": "dev", "name": "Dev Nair", "role": "Systems Engineer", "appearance": "young bearded engineer in early 30s, focused warm expression", "clothing": "charcoal zip hoodie over olive shirt", "voice_id": "host_male"},
        ],
        "locations": ["Clean minimalist glass engineering lab", "Server telemetry studio desk"],
        "relationships": ["Aria leads architecture reviews; Dev benchmarks hardware limits and cost guardrails."],
        "arcs": ["Hardware & Model Selection", "Multi-Agent Orchestration", "Quality Gates & Cost Audits", "Zero-Cost GPU Scaling"],
        "topics": [
            "Why Local ONNX Voices Beat Cloud Latency",
            "Running 5B Video Models on 15GB Free GPUs",
            "Virtual Teacher Live Attendance & SCERT Classroom Grounding",
            "Codexa Local Curriculum Library Without Cloud Fees",
            "NEXUS Mobile Planned Companion vs Live Web Dashboard (Honest Scope)",
            "Preventing AI Hallucinations with Semantic & Visual Diversity Gates",
            "Apache-2.0 vs Open RAIL Licenses Explained",
            "Building Crash-Safe Checkpoints & Windows DPAPI OAuth Vaults",
            "Sidechain Audio Ducking in Automated FFmpeg",
            "Auditing Model Provenance & IP-Adapter Conditioning",
        ],
    },
    "nexus_cinema": {
        "title": "Season 1: Crossroad Letters",
        "premise": "Connected 45-90s love, comedy, breakup, friendship, family, suspense, motivation, and sci-fi short films set across an evening railway cafe and city rooftops.",
        "characters": [
            {"id": "kabir", "name": "Kabir Sen", "role": "Quiet illustrator", "appearance": "expressive young man late 20s, warm brown eyes, messy dark hair", "clothing": "charcoal wool overshirt over crisp white crew tee (locked signature wardrobe)", "voice_id": "hero_male"},
            {"id": "meera", "name": "Meera Iyer", "role": "Sound archivist", "appearance": "young woman late 20s, solid jet-black braided hair (no silver streaks), amber eyes", "clothing": "emerald knit sweater over cream collar blouse (locked signature wardrobe)", "voice_id": "hero_female"},
            {"id": "rajan", "name": "Master Rajan", "role": "Cafe owner", "appearance": "kindly elderly man with silver mustache and round glasses", "clothing": "warm brown canvas apron over striped collar shirt", "voice_id": "elder_wise"},
        ],
        "locations": ["Platform 4 Midnight Tea Cafe", "Rain-slicked metro overpass terrace", "Golden-hour botanical conservatory"],
        "relationships": ["Kabir and Meera parted gracefully a year ago; Master Rajan keeps unmailed postcards on the counter wall."],
        "arcs": ["Love & Unspoken Goodbyes", "Comedy & Friendship of Missed Trains", "Family Pride, Breakup & Forgiveness", "Suspense, Motivation & Sci-Fi Horizon"],
        "topics": [
            "The Coffee Cup Left Warm",
            "Two Umbrellas at Platform Four",
            "Midnight Comedy: Wrong Birthday Cake",
            "The Breakup Voicemail Never Sent",
            "Friendship Promise on the Overpass",
            "Father's Unopened Toolbox (Family)",
            "The Locked Suitcase Mystery (Suspense)",
            "Second Attempt After Failure (Motivation)",
            "Tomorrow's Memory Archive (Sci-Fi Short)",
        ],
    },
    "origins_uncovered": {
        "title": "Season 1: Sparks Before Empires",
        "premise": "Curiosity-driven 45-90s evidence-backed reconstructions tracing human evolution, fire, cooking, fried food, clothing, inventions, money, electricity, and civilization.",
        "characters": [
            {"id": "narrator", "name": "Dr. Julian Vance", "role": "Documentary Host", "appearance": "historian mid-40s, neat brown hair, short trimmed beard", "clothing": "khaki linen field shirt with leather satchel (locked)", "voice_id": "host_male"},
            {"id": "elena", "name": "Dr. Elena Morales", "role": "Archaeobotanist", "appearance": "scientist mid-30s with dark tied-back curly hair and field notebook", "clothing": "olive canvas vest over slate henley (locked)", "voice_id": "scientist_female"},
        ],
        "locations": ["Sunlit excavation trench overlooking river valley", "Warm-lit historical kitchen & craft diorama"],
        "relationships": ["Julian narrates broad archaeological context while Elena highlights empirical dating evidence and reconstructs open hypotheses carefully."],
        "arcs": ["Evolution, Fire & Early Cooking", "Stitched Clothing & Metallurgy", "Invention of Money & Trade", "Harnessing Electricity & Civilization"],
        "topics": [
            "How Ash Chemistry Revealed Controlled Fire",
            "When Did Humans First Invent Fried Food and Cooking Oil?",
            "How Sewn Clothing Survived Ice-Age Migrations",
            "From Cowrie Shells to Stamped Electrum Coins (Money)",
            "Baghdad Clay Jars vs Leyden Jars (History of Electricity)",
            "Why Pottery Boiling Revolutionized Human Lifespan",
            "Indus Valley Urban Drainage Precision",
            "The Copper Smelting Kilns of Early Settlers",
            "The First Loom: Binary Logic in Ancient Silk",
        ],
    },
    "wildheart_stories": {
        "title": "Season 1: Lanterns of Cedar Hollow",
        "premise": "Heartwarming fictional animal adventures with persistent characters, friendship, courage, kindness, mild suspense, and gentle uplifting resolutions.",
        "characters": [
            {"id": "tiki", "name": "Tiki", "role": "Brave baby monkey", "appearance": "tiny realistic baby monkey, soft cinnamon brown fur, large warm eyes, closed-smile natural mouth", "clothing": "soft rolled-sleeve cream cotton shirt with small brown knit vest (locked signature wardrobe)", "voice_id": "companion_bright"},
            {"id": "leo", "name": "Leo", "role": "Young lion cub", "appearance": "small golden-furred lion cub, rounded ears, warm amber eyes", "clothing": "natural golden cub fur with small woven vine collar", "voice_id": "narrator_warm"},
        ],
        "locations": ["Sunlit emerald moss forest", "Crystal pebble brook", "Golden clover sunset meadow"],
        "relationships": ["Tiki always encourages timid Leo; together they help smaller woodland neighbors safely."],
        "arcs": ["Friendship in Moss Hollow", "Courage Across Whispering Brook", "Kindness During Autumn Storm", "Homecoming Under Firefly Skies"],
        "topics": [
            "The Echo Under the Cedar Root",
            "Sharing the Last Golden Berry",
            "Stepping Stones Over Silver Creek",
            "Tiki's Folded Leaf Umbrella",
            "The Lost Baby Owl's Feather Trail",
            "Bravery Before First Thunder",
            "Lantern Bugs of Meadow Ridge",
            "Warm Den Before Starlight",
        ],
    },
    "beyond_reality": {
        "title": "Season 1: Threshold Hypotheses",
        "premise": "Curiosity-driven scientific what-if scenarios, space engineering, future tech, and speculative worlds distinguishing established physics from fictional hypotheses.",
        "characters": [
            {"id": "nova", "name": "Commander Nova Lin", "role": "Mission Specialist", "appearance": "calm astronaut engineer in dark-slate hair pinned neat", "clothing": "charcoal & cyan EVA jacket with mission patch (locked)", "voice_id": "scientist_female"},
            {"id": "atlas", "name": "Dr. Aris Thorne", "role": "Theoretical Physicist", "appearance": "observatory scientist with warm rim light and holographic star charts", "clothing": "minimal black turtleneck under grey coat (locked)", "voice_id": "host_male"},
        ],
        "locations": ["Orbital observatory viewport looking at Earth curvature", "Volumetric deep-space simulation bridge"],
        "relationships": ["Atlas frames peer-reviewed physics boundaries while Nova models speculative hypotheses cleanly."],
        "arcs": ["Planetary What-Ifs", "Space Megastructures", "Future Biotech & Quantum Time", "Speculative Exoplanet Worlds"],
        "topics": [
            "What If Earth's Rotation Halved Gradually",
            "Inside a Tidally Locked Ocean Exoplanet",
            "Physics Limits of Orbital Skyhooks",
            "Why Dyson Swarms Beat Solid Shells",
            "What If Humans Saw Infrared Light Naturally?",
            "Communicating Across Light-Minute Delays",
            "Designing Closed-Loop Biospheres on Europa",
            "Time Dilation Near Intermediate Black Holes",
        ],
    },
}


def serialize_channel(ch: ChannelProfile) -> Dict[str, Any]:
    return {
        "id": ch.id,
        "slug": ch.slug,
        "name": ch.name,
        "niche": ch.niche,
        "tagline": ch.tagline,
        "branding": json.loads(ch.branding_json or "{}"),
        "default_language": ch.default_language,
        "supported_languages": json.loads(ch.supported_languages_json or '["en"]'),
        "audience_classification": ch.audience_classification,
        "made_for_kids_default": ch.made_for_kids_default,
        "visual_style_default": ch.visual_style_default,
        "voice_preferences": json.loads(ch.voice_preferences_json or "{}"),
        "music_style_default": ch.music_style_default,
        "publishing_schedule": json.loads(ch.publishing_schedule_json or "{}"),
        "metadata_defaults": json.loads(ch.metadata_defaults_json or "{}"),
        "youtube_channel_ref": ch.youtube_channel_ref,
        "credential_env_prefix": ch.credential_env_prefix,
        "daily_quota_limit": ch.daily_quota_limit,
        "emergency_stopped": ch.emergency_stopped,
        "is_active": ch.is_active,
    }


def serialize_series(sr: SeriesBible) -> Dict[str, Any]:
    return {
        "id": sr.id,
        "channel_id": sr.channel_id,
        "season_number": sr.season_number,
        "title": sr.title,
        "premise": sr.premise,
        "planned_episode_count": sr.planned_episode_count,
        "season_outline": json.loads(sr.season_outline_json or "{}"),
        "story_bible": json.loads(sr.story_bible_json or "{}"),
        "character_registry": json.loads(sr.character_registry_json or "[]"),
        "relationships": json.loads(sr.relationships_json or "[]"),
        "locations": json.loads(sr.locations_json or "[]"),
        "timeline": json.loads(sr.timeline_json or "[]"),
        "emotional_arcs": json.loads(sr.emotional_arcs_json or "[]"),
        "continuity_rules": json.loads(sr.continuity_rules_json or "[]"),
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def compute_episode_media_checksums(ep: SeriesEpisode) -> Dict[str, Any]:
    """Compute live video + audio/MLA checksums and verify whether any recorded human approval matches current files."""
    qr = json.loads(ep.quality_report_json or "{}")
    v_path = Path(ep.pilot_video_path) if ep.pilot_video_path else None
    v_exists = bool(v_path and v_path.exists() and v_path.is_file())
    cur_video_sha = _sha256_file(v_path) if v_exists and v_path is not None else None

    audio_h = hashlib.sha256()
    audio_files_hashed: List[str] = []
    if v_exists and v_path is not None:
        pilot_dir = v_path.parent
        candidates = [
            pilot_dir / "mixed_master.wav",
            pilot_dir / "localization" / "en" / "audio_track_en_48k.m4a",
            pilot_dir / "localization" / "te" / "audio_track_te_48k.m4a",
        ]
        for ap in candidates:
            if ap.exists() and ap.is_file():
                fsha = _sha256_file(ap)
                audio_h.update(f"{ap.name}:{fsha}\n".encode("utf-8"))
                audio_files_hashed.append(ap.name)
    cur_audio_sha = audio_h.hexdigest() if audio_files_hashed else "no_audio_files"
    bundle_sha = hashlib.sha256(f"{cur_video_sha or 'none'}|{cur_audio_sha}".encode("utf-8")).hexdigest()

    app_video_sha = qr.get("approved_video_sha256")
    app_audio_sha = qr.get("approved_audio_sha256")
    is_defective = (
        ep.status == "NEEDS_REPAIR"
        or qr.get("overall_passed") is False
        or qr.get("public_publish_cleared") is False
    )

    invalidation_reasons: List[str] = []
    if ep.approval_status == "approved":
        if not v_exists or not cur_video_sha:
            invalidation_reasons.append("Pilot video missing on disk.")
        elif ep.pilot_video_sha256 and cur_video_sha != ep.pilot_video_sha256:
            invalidation_reasons.append("Live video checksum changed relative to database pilot_video_sha256.")
        elif app_video_sha and cur_video_sha != app_video_sha:
            invalidation_reasons.append("Video updated since last approval — re-approval required.")
        if app_audio_sha and cur_audio_sha != app_audio_sha:
            invalidation_reasons.append("Audio or localized MLA tracks updated since last approval — re-approval required.")
        if is_defective:
            invalidation_reasons.append("Episode failed quality/identity checks and cannot remain approved.")

    return {
        "video_exists": v_exists,
        "current_video_sha256": cur_video_sha,
        "recorded_video_sha256": ep.pilot_video_sha256,
        "current_audio_sha256": cur_audio_sha,
        "audio_files_hashed": audio_files_hashed,
        "media_bundle_sha256": bundle_sha,
        "approved_video_sha256": app_video_sha,
        "approved_audio_sha256": app_audio_sha,
        "is_defective": is_defective,
        "approval_valid": ep.approval_status == "approved" and not invalidation_reasons,
        "invalidation_reasons": invalidation_reasons,
        "rollback_original_path": qr.get("rollback_original_path"),
    }


def sync_and_invalidate_stale_approval(db: Session, ep: SeriesEpisode) -> bool:
    """Automatically invalidate prior approval if video or audio content changed or episode became defective."""
    if ep.approval_status != "approved":
        return False
    checks = compute_episode_media_checksums(ep)
    if not checks["invalidation_reasons"]:
        return False
    ep.approval_status = "pending"
    ep.status = "NEEDS_REPAIR" if checks["is_defective"] else "PILOT_READY"
    reason_str = "; ".join(checks["invalidation_reasons"])
    prev_notes = (ep.approval_notes or "").strip()
    invalidation_note = f"[Auto-invalidated: {reason_str}]"
    ep.approval_notes = f"{prev_notes} {invalidation_note}".strip()
    db.add(ep)
    db.commit()
    return True


def serialize_episode(ep: SeriesEpisode) -> Dict[str, Any]:
    return {
        "id": ep.id,
        "series_id": ep.series_id,
        "channel_id": ep.channel_id,
        "episode_number": ep.episode_number,
        "title": ep.title,
        "summary": ep.summary,
        "cliffhanger": ep.cliffhanger,
        "emotional_beat": ep.emotional_beat,
        "continuity_tags": json.loads(ep.continuity_tags_json or "[]"),
        "target_duration_seconds": ep.target_duration_seconds,
        "status": ep.status,
        "has_script": bool(ep.screenplay_json and ep.screenplay_json != "{}"),
        "screenplay": json.loads(ep.screenplay_json or "{}"),
        "story_project_id": ep.story_project_id,
        "pilot_video_path": ep.pilot_video_path,
        "pilot_video_sha256": ep.pilot_video_sha256,
        "thumbnail_paths": json.loads(ep.thumbnail_paths_json or "[]"),
        "quality_report": json.loads(ep.quality_report_json or "{}"),
        "licensing_report": json.loads(ep.licensing_report_json or "{}"),
        "approval_status": ep.approval_status,
        "approved_by": ep.approved_by,
        "approval_notes": ep.approval_notes,
        "media_checksums": compute_episode_media_checksums(ep),
    }


class MultiChannelSeriesManager:
    """Manages the 5 independent editable channels and persistent 30-50 episode series memory."""

    def seed_default_channels_and_seasons(self, db: Session, default_episodes_per_season: int = 44) -> Dict[str, Any]:
        """Ensure all 5 channels exist with 1 proposed 30-50 episode season outline each (lazy scripts)."""
        ep_count = max(30, min(50, int(default_episodes_per_season)))
        created_channels = 0
        created_series = 0

        for ch_cfg in DEFAULT_FIVE_CHANNELS:
            ch = db.query(ChannelProfile).filter(ChannelProfile.slug == ch_cfg["slug"]).first()
            if ch is None:
                ch = ChannelProfile(
                    id=str(uuid.uuid4()),
                    slug=ch_cfg["slug"],
                    name=ch_cfg["name"],
                    niche=ch_cfg["niche"],
                    tagline=ch_cfg["tagline"],
                    branding_json=json.dumps(ch_cfg["branding"]),
                    default_language=ch_cfg["default_language"],
                    supported_languages_json=json.dumps(ch_cfg["supported_languages"]),
                    audience_classification=ch_cfg["audience_classification"],
                    made_for_kids_default=ch_cfg["made_for_kids_default"],
                    visual_style_default=ch_cfg["visual_style_default"],
                    voice_preferences_json=json.dumps(ch_cfg["voice_preferences"]),
                    music_style_default=ch_cfg["music_style_default"],
                    publishing_schedule_json=json.dumps(ch_cfg["publishing_schedule"]),
                    metadata_defaults_json=json.dumps(ch_cfg["metadata_defaults"]),
                    youtube_channel_ref=f"UNBOUND_{ch_cfg['credential_env_prefix']}",
                    credential_env_prefix=ch_cfg["credential_env_prefix"],
                    daily_quota_limit=ch_cfg["daily_quota_limit"],
                )
                db.add(ch)
                db.flush()
                created_channels += 1

            existing_sr = db.query(SeriesBible).filter(SeriesBible.channel_id == ch.id).first()
            if existing_sr is None:
                self.create_proposed_season(db, ch, episode_count=ep_count, season_number=1)
                created_series += 1

        db.commit()
        return {"created_channels": created_channels, "created_series": created_series}

    def create_proposed_season(
        self,
        db: Session,
        channel: ChannelProfile,
        episode_count: int = 44,
        season_number: int = 1,
        custom_title: Optional[str] = None,
    ) -> SeriesBible:
        """Create a persistent 30-50 episode season outline + story bible WITHOUT generating heavy scripts."""
        count = max(30, min(50, int(episode_count)))
        tmpl = _SEASON_TEMPLATES.get(channel.slug, _SEASON_TEMPLATES["wildheart_stories"])
        title = custom_title or tmpl["title"]
        topics = tmpl["topics"]
        arcs = tmpl["arcs"]
        locs = tmpl["locations"]

        timeline = [
            f"Arc {idx + 1} (Episodes {idx * max(1, count // 4) + 1}-{min(count, (idx + 1) * max(1, count // 4))}): {arc}"
            for idx, arc in enumerate(arcs)
        ]
        continuity_rules = [
            "Preserve exact character clothing, proportions, and speaker voice_id across every episode unless explicitly explained in script.",
            "Do not repeat primary conflict keywords or identical cliffhangers within the same season.",
            f"Enforce channel claim policy: {json.loads(channel.metadata_defaults_json or '{}').get('claim_policy', 'truthful_disclosed')}.",
            "Generate detailed screenplay JSON lazily only for selected/scheduled episodes (never all 30-50 upfront).",
        ]

        sr = SeriesBible(
            id=str(uuid.uuid4()),
            channel_id=channel.id,
            season_number=season_number,
            title=title,
            premise=tmpl["premise"],
            planned_episode_count=count,
            season_outline_json=json.dumps({"arcs": arcs, "planned_episodes": count, "lazy_scripting": True}),
            story_bible_json=json.dumps({
                "niche": channel.niche,
                "visual_style": channel.visual_style_default,
                "tone": channel.tagline,
                "character_identities": {c["id"]: c["appearance"] for c in tmpl["characters"]},
                "costumes": {c["id"]: c["clothing"] for c in tmpl["characters"]},
                "unresolved_mysteries": [f"Mystery threaded across {arc}" for arc in arcs[:2]],
                "previous_episode_summaries": [],
                "future_story_arcs": arcs[1:],
            }),
            character_registry_json=json.dumps(tmpl["characters"]),
            relationships_json=json.dumps(tmpl["relationships"]),
            locations_json=json.dumps(locs),
            timeline_json=json.dumps(timeline),
            emotional_arcs_json=json.dumps(arcs),
            continuity_rules_json=json.dumps(continuity_rules),
        )
        db.add(sr)
        db.flush()

        durations = [45, 60, 60, 90, 60, 45, 180]
        emotions = ["curiosity", "wonder", "tension", "empathy", "triumph", "warmth", "reflection"]
        chars = tmpl["characters"]

        for ep_num in range(1, count + 1):
            arc_idx = min(len(arcs) - 1, (ep_num - 1) * len(arcs) // count)
            topic = topics[(ep_num - 1) % len(topics)]
            chapter_suffix = f" (Part {((ep_num - 1) // len(topics)) + 1})" if ep_num > len(topics) else ""
            ep_title = f"{topic}{chapter_suffix}"
            loc = locs[(ep_num - 1) % len(locs)]
            main_char = chars[(ep_num - 1) % len(chars)]["name"]
            ep = SeriesEpisode(
                id=str(uuid.uuid4()),
                series_id=sr.id,
                channel_id=channel.id,
                episode_number=ep_num,
                title=ep_title,
                summary=f"Arc '{arcs[arc_idx]}': {main_char} navigates '{topic}' at {loc}, building directly on Episode {max(1, ep_num - 1)} continuity.",
                cliffhanger=f"Next episode hint: a new signal emerges near {locs[ep_num % len(locs)]}." if ep_num < count else "Season finale resolution.",
                emotional_beat=emotions[(ep_num - 1) % len(emotions)],
                continuity_tags_json=json.dumps([arcs[arc_idx], loc, f"ep:{ep_num}"]),
                target_duration_seconds=durations[(ep_num - 1) % len(durations)],
                status="OUTLINE_ONLY",
                screenplay_json="{}",
            )
            db.add(ep)

        db.flush()
        return sr

    def update_channel(self, db: Session, channel_id: str, updates: Dict[str, Any]) -> ChannelProfile:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise KeyError("Channel not found.")
        if "name" in updates and str(updates["name"]).strip():
            ch.name = str(updates["name"]).strip()[:120]
        if "tagline" in updates:
            ch.tagline = str(updates["tagline"])[:240]
        if "niche" in updates and str(updates["niche"]).strip():
            ch.niche = str(updates["niche"]).strip()[:120]
        if "default_language" in updates:
            ch.default_language = str(updates["default_language"])[:10]
        if "audience_classification" in updates:
            ch.audience_classification = str(updates["audience_classification"])[:32]
        if "made_for_kids_default" in updates:
            ch.made_for_kids_default = bool(updates["made_for_kids_default"])
        if "visual_style_default" in updates:
            ch.visual_style_default = str(updates["visual_style_default"])[:64]
        if "music_style_default" in updates:
            ch.music_style_default = str(updates["music_style_default"])[:64]
        if "daily_quota_limit" in updates:
            ch.daily_quota_limit = max(1, min(10, int(updates["daily_quota_limit"])))
        if "emergency_stopped" in updates:
            ch.emergency_stopped = bool(updates["emergency_stopped"])
        if "youtube_channel_ref" in updates:
            ch.youtube_channel_ref = str(updates["youtube_channel_ref"])[:128]
        for json_key, attr in [
            ("branding", "branding_json"),
            ("supported_languages", "supported_languages_json"),
            ("voice_preferences", "voice_preferences_json"),
            ("publishing_schedule", "publishing_schedule_json"),
            ("metadata_defaults", "metadata_defaults_json"),
        ]:
            if json_key in updates and updates[json_key] is not None:
                setattr(ch, attr, json.dumps(updates[json_key]))
        db.commit()
        db.refresh(ch)
        return ch

    def validate_episode_continuity(
        self, db: Session, series: SeriesBible, episode: SeriesEpisode, screenplay: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check episode screenplay against series character registry, clothing, voice IDs, and prior titles."""
        issues: List[str] = []
        reg = {c["id"]: c for c in json.loads(series.character_registry_json or "[]") if "id" in c}
        lines = screenplay.get("dialogue_lines") or []
        for ln in lines:
            spk = ln.get("speaker_id")
            if spk and spk != "narrator" and spk in reg:
                expected_voice = reg[spk].get("voice_id")
                if expected_voice and ln.get("voice_id") != expected_voice:
                    issues.append(f"Speaker '{spk}' voice_id mismatch: got '{ln.get('voice_id')}', expected '{expected_voice}'.")

        prior_eps = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.series_id == series.id, SeriesEpisode.episode_number < episode.episode_number)
            .all()
        )
        prior_titles = {p.title.lower().strip() for p in prior_eps}
        if episode.title.lower().strip() in prior_titles:
            issues.append(f"Duplicate episode title in same season: '{episode.title}'.")

        return {
            "continuity_passed": len(issues) == 0,
            "checked_characters": list(reg.keys()),
            "issues": issues,
        }

    SUPPORTED_WEEKLY_TARGETS = (3, 5, 7, 10, 14)

    @classmethod
    def update_weekly_frequency(
        cls,
        db: Session,
        channel: ChannelProfile,
        weekly_target_videos: int,
        ready_buffer_target: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Configure adaptive weekly target (3, 5, 7, 10, or 14/wk) without forcing quota overflow."""
        target = int(weekly_target_videos)
        if target not in cls.SUPPORTED_WEEKLY_TARGETS:
            raise ValueError(f"weekly_target_videos must be one of {cls.SUPPORTED_WEEKLY_TARGETS}.")
        sched = json.loads(channel.publishing_schedule_json or "{}")
        sched["weekly_target_videos"] = target
        sched["cadence"] = f"{target}x/week"
        if ready_buffer_target is not None:
            sched["ready_buffer_target"] = max(2, min(14, int(ready_buffer_target)))
        else:
            sched.setdefault("ready_buffer_target", min(7, max(3, target // 2 + 2)))
        sched["supported_weekly_targets"] = list(cls.SUPPORTED_WEEKLY_TARGETS)
        channel.publishing_schedule_json = json.dumps(sched)
        db.commit()
        db.refresh(channel)
        return sched

    @classmethod
    def recommend_adaptive_frequency(
        cls,
        db: Session,
        channel: ChannelProfile,
        latest_snapshot: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Recommend weekly target changes cleanly using REAL retention/engagement metrics + free quota caps."""
        sched = json.loads(channel.publishing_schedule_json or "{}")
        current_target = int(sched.get("weekly_target_videos") or 7)
        buffer_target = int(sched.get("ready_buffer_target") or 5)
        approved_ready = (
            db.query(SeriesEpisode)
            .filter(
                SeriesEpisode.channel_id == channel.id,
                SeriesEpisode.pilot_video_path.is_not(None),
                SeriesEpisode.approval_status == "approved",
            )
            .count()
        )
        # Capacity ceiling per model type within 30 hrs/wk free Kaggle quota
        max_quota_weekly = 14 if channel.slug == "knowledgestream_ai" else (5 if channel.slug == "wildheart_stories" else 10)
        if not latest_snapshot or not getattr(latest_snapshot, "is_verified_live", False):
            return {
                "channel_slug": channel.slug,
                "current_weekly_target": current_target,
                "recommended_weekly_target": min(current_target, max_quota_weekly),
                "ready_buffer_approved_count": approved_ready,
                "ready_buffer_target": buffer_target,
                "quota_safe_ceiling_per_week": max_quota_weekly,
                "analytics_connected": False,
                "rationale": "YouTube Analytics not connected yet; hold quota-safe baseline (target 7/wk where GPU allows) and connect OAuth before scaling to 10-14/wk.",
            }

        tb = json.loads(getattr(latest_snapshot, "traffic_sources_json", "{}") or "{}")
        ret = getattr(latest_snapshot, "retention_pct", None)
        viewed_vs_swiped = tb.get("viewed_vs_swiped_away_pct")
        returning_viewers = tb.get("returning_viewers")
        subs = getattr(latest_snapshot, "subscribers_gained", 0) or 0
        rec_target = current_target
        reasons: List[str] = []

        if ret is not None and ret >= 65.0 and (viewed_vs_swiped is None or viewed_vs_swiped >= 68.0):
            rec_target = min(max_quota_weekly, 10 if current_target < 10 else 14)
            reasons.append(f"Strong retention ({ret}%) supports scaling frequency within free quota cap ({max_quota_weekly}/wk).")
        elif ret is not None and ret < 45.0:
            rec_target = 3 if current_target > 3 else 3
            reasons.append(f"Low retention ({ret}%) detected: slow cadence to {rec_target}/wk and upgrade opening 3s hook quality first.")
        else:
            rec_target = min(7, max_quota_weekly)
            reasons.append(f"Hold balanced cadence at {rec_target}/wk (returning_viewers={returning_viewers}, subs_gained={subs}).")

        return {
            "channel_slug": channel.slug,
            "current_weekly_target": current_target,
            "recommended_weekly_target": rec_target,
            "ready_buffer_approved_count": approved_ready,
            "ready_buffer_target": buffer_target,
            "quota_safe_ceiling_per_week": max_quota_weekly,
            "analytics_connected": True,
            "metrics_used": {
                "retention_pct": ret,
                "viewed_vs_swiped_away_pct": viewed_vs_swiped,
                "returning_viewers": returning_viewers,
                "subscribers_gained": subs,
            },
            "rationale": " ".join(reasons),
        }

    @staticmethod
    def get_telugu_channel_blueprints(db: Session) -> List[Dict[str, Any]]:
        """Provide optional future Telugu channel blueprints WITHOUT creating 5 duplicate DB channels automatically."""
        base_channels = db.query(ChannelProfile).order_by(ChannelProfile.slug).all()
        return [
            {
                "primary_channel_slug": ch.slug,
                "future_telugu_slug": f"{ch.slug}_te",
                "suggested_name": f"{ch.name} Telugu",
                "default_language": "te",
                "audience_classification": ch.audience_classification,
                "made_for_kids_default": ch.made_for_kids_default,
                "voice_profile": "telugu_narrator (CC BY 4.0 AI4Bharat IndicVoices-R)",
                "auto_created": False,
                "notes": "Blueprint only — activate separately when Telugu Multi-Language Audio telemetry validates dedicated channel split.",
            }
            for ch in base_channels
        ]
