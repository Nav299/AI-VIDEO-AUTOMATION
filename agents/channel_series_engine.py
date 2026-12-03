"""Multi-channel profile management and persistent 30-50 episode series/season bible intelligence."""

from __future__ import annotations

import json
import uuid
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
        "publishing_schedule": {"days": ["Mon", "Wed", "Fri"], "time_ist": "18:30", "cadence": "3x/week"},
        "metadata_defaults": {
            "category_id": "28",
            "tags": ["AI tools", "automation", "NEXUS AI Studio", "product walkthrough"],
            "claim_policy": "verified_product_capabilities_only",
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
        "publishing_schedule": {"days": ["Tue", "Thu", "Sat"], "time_ist": "20:00", "cadence": "3x/week"},
        "metadata_defaults": {
            "category_id": "1",
            "tags": ["short film", "emotional story", "drama", "cinematic"],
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
        "publishing_schedule": {"days": ["Mon", "Thu", "Sun"], "time_ist": "19:00", "cadence": "3x/week"},
        "metadata_defaults": {
            "category_id": "27",
            "tags": ["history", "human evolution", "science", "discoveries"],
            "claim_policy": "evidence_plus_dramatization_disclosure",
        },
        "credential_env_prefix": "YT_ORIGINS_UNCOVERED",
        "daily_quota_limit": 2,
    },
    {
        "slug": "wildheart_stories",
        "name": "WildHeart Stories",
        "niche": "Cinematic fictional animal adventures, unlikely friendships, and emotional wilderness tales",
        "tagline": "Gentle courage across golden forests and open skies.",
        "branding": {
            "primary_color": "#10B981",
            "accent_color": "#FBBF24",
            "font_style": "Warm Rounded Sans",
            "watermark": "WILDHEART STORIES",
            "thumbnail_template": "golden_forest_duo",
        },
        "default_language": "en",
        "supported_languages": ["en", "te", "hi"],
        "audience_classification": "family_safe",
        "made_for_kids_default": True,
        "visual_style_default": "anthropomorphic_animals",
        "voice_preferences": {"primary": "narrator_warm", "secondary": "companion_bright", "narrator": "narrator_warm"},
        "music_style_default": "gentle_storybook_acoustic",
        "publishing_schedule": {"days": ["Wed", "Sat", "Sun"], "time_ist": "17:00", "cadence": "3x/week"},
        "metadata_defaults": {
            "category_id": "15",
            "tags": ["animal story", "heartwarming", "wildlife fiction", "friendship"],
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
        "publishing_schedule": {"days": ["Tue", "Fri", "Sun"], "time_ist": "21:00", "cadence": "3x/week"},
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
            "Preventing AI Hallucinations with Quality Gates",
            "Apache-2.0 vs Open RAIL Licenses Explained",
            "Building Resumable Job Checkpoints in SQLite",
            "Sidechain Audio Ducking in Automated FFmpeg",
            "Designing Deterministic LLM Schemas on CPU",
            "Auditing ModelProvenance Before Publishing",
        ],
    },
    "nexus_cinema": {
        "title": "Season 1: Crossroad Letters",
        "premise": "Connected 45-180s human drama, comedy, breakup, and second-chance short films set across an evening railway cafe and city rooftops.",
        "characters": [
            {"id": "kabir", "name": "Kabir Sen", "role": "Quiet illustrator", "appearance": "expressive young man late 20s, warm brown eyes, messy dark hair", "clothing": "sandstone linen overshirt with rolled sleeves", "voice_id": "hero_male"},
            {"id": "meera", "name": "Meera Iyer", "role": "Sound archivist", "appearance": "young woman late 20s, expressive amber-lit eyes, braided hair", "clothing": "burgundy knit cardigan over cream blouse", "voice_id": "hero_female"},
            {"id": "rajan", "name": "Master Rajan", "role": "Cafe owner", "appearance": "kindly elderly man with silver mustache and reading glasses", "clothing": "warm brown apron over striped collar shirt", "voice_id": "elder_wise"},
        ],
        "locations": ["Platform 4 Midnight Tea Cafe", "Rain-slicked metro overpass terrace", "Golden-hour botanical conservatory"],
        "relationships": ["Kabir and Meera parted gracefully a year ago; Master Rajan keeps unmailed postcards on the counter wall."],
        "arcs": ["Unspoken Goodbyes", "Comedy of Missed Trains", "Family Pride & Forgiveness", "Thriller: The Last Voice Note"],
        "topics": [
            "The Coffee Cup Left Warm",
            "Two Umbrellas at Platform Four",
            "Father's Unopened Toolbox",
            "The Voicemail Never Sent",
            "Midnight Comedy: Wrong Birthday Cake",
            "Before the Final Bus Leaves",
            "When Silence Speaks Louder",
            "The Locked Suitcase Mystery",
        ],
    },
    "origins_uncovered": {
        "title": "Season 1: Sparks Before Empires",
        "premise": "Evidence-backed 45-180s reconstructions tracing pivotal human inventions, early migrations, and forgotten scientific breakthroughs.",
        "characters": [
            {"id": "narrator", "name": "Dr. Julian Vance", "role": "Documentary Host", "appearance": "historian mid-40s in linen field shirt beside museum artifacts", "clothing": "khaki field shirt with leather satchel", "voice_id": "host_male"},
            {"id": "elena", "name": "Dr. Elena Morales", "role": "Archaeobotanist", "appearance": "scientist mid-30s with pinned curly hair and field notebook", "clothing": "olive canvas vest over slate henley", "voice_id": "scientist_female"},
        ],
        "locations": ["Sunlit excavation trench overlooking river valley", "Warm-lit historical workshop diorama"],
        "relationships": ["Julian narrates broad archaeological context while Elena highlights empirical dating evidence and open uncertainties."],
        "arcs": ["Early Fire & Stone Precision", "Origins of Metallurgy & Trade", "Ancient Hydraulic Engineering", "Forgotten Navigational Astronomy"],
        "topics": [
            "How Ash Chemistry Revealed Controlled Fire",
            "The Copper Smelting Kilns of Early Settlers",
            "Polynesian Star Compasses Before Magnetic Needles",
            "How Roman Pozzolana Concrete Healed Sea Cracks",
            "Lost Mesopotamian Lens Craftsmanship",
            "Indus Valley Urban Drainage Precision",
            "The First Loom: Binary Logic in Ancient Silk",
            "Dating Ice-Age Flute Acoustics",
        ],
    },
    "wildheart_stories": {
        "title": "Season 1: Lanterns of Cedar Hollow",
        "premise": "Heartwarming fictional animated-realism adventures following gentle forest companions helping lost creatures find safety.",
        "characters": [
            {"id": "tiki", "name": "Tiki", "role": "Brave baby monkey", "appearance": "tiny realistic baby monkey, soft cinnamon brown fur, large warm eyes", "clothing": "soft rolled-sleeve cream cotton button-up shirt", "voice_id": "companion_bright"},
            {"id": "leo", "name": "Leo", "role": "Young lion cub", "appearance": "small golden-furred lion cub, rounded ears, warm amber eyes", "clothing": "natural golden cub fur", "voice_id": "narrator_warm"},
        ],
        "locations": ["Sunlit emerald moss forest", "Crystal pebble brook", "Golden clover sunset meadow"],
        "relationships": ["Tiki always encourages timid Leo; together they help smaller woodland neighbors without losing kindness."],
        "arcs": ["Found in the Moss", "Crossing Whispering Brook", "Winter Acorn Promise", "Firefly Bridge Home"],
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
        "premise": "Speculative science-fiction and what-if thought experiments grounded cleanly against known astrophysics and engineering limits.",
        "characters": [
            {"id": "nova", "name": "Commander Nova Lin", "role": "Mission Specialist", "appearance": "calm astronaut engineer in structured dark-slate EVA collar suit", "clothing": "charcoal & cyan flight jacket with clean mission patch", "voice_id": "scientist_female"},
            {"id": "atlas", "name": "Dr. Aris Thorne", "role": "Theoretical Physicist", "appearance": "observatory scientist with warm rim light and holographic star charts", "clothing": "minimal black turtleneck under grey coat", "voice_id": "host_male"},
        ],
        "locations": ["Orbital observatory viewport looking at Earth curvature", "Volumetric deep-space simulation bridge"],
        "relationships": ["Atlas frames peer-reviewed physics boundaries while Nova visualizes speculative mission scenarios."],
        "arcs": ["Planetary What-Ifs", "Extreme Megastructures", "Quantum Time Thought Experiments", "Synthetic Worlds Beyond Proxima"],
        "topics": [
            "What If Earth's Rotation Halved Gradually",
            "Inside a Tidally Locked Ocean Exoplanet",
            "Physics Limits of Orbital Skyhooks",
            "Why Dyson Swarms Beat Solid Shells",
            "Could Silicate Dust Clouds Form Living Rings",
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
            story_bible_json=json.dumps({"niche": channel.niche, "visual_style": channel.visual_style_default, "tone": channel.tagline}),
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
