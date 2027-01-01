"""Music Director Agent & full model/voice/provider commercial license auditor."""

from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.db_models import MusicTrackEntry
from engines.multi_voice_audio import COMMERCIAL_VOICE_CATALOG


DEFAULT_COPYRIGHT_SAFE_TRACKS: List[Dict[str, Any]] = [
    {
        "title": "Sunlit Cedar Canopy (NEXUS Original Stem)",
        "source": "NEXUS Procedural Music Engine (pentatonic_storybook_v2)",
        "license_name": "MIT (100% Original Synthesized Audio)",
        "attribution_required": False,
        "attribution_text": "",
        "commercial_use_allowed": True,
        "platform_restriction": "any_platform",
        "mood": "warm_wonder",
        "bpm": 88,
        "usage_notes": "Safe for YouTube Shorts, Long-Form, Instagram Reels, Facebook Reels with zero Content ID risk.",
    },
    {
        "title": "Minimal Horizon Pulse (NEXUS Original Tech Stem)",
        "source": "NEXUS Procedural Music Engine (ambient_tech_v1)",
        "license_name": "MIT (100% Original Synthesized Audio)",
        "attribution_required": False,
        "attribution_text": "",
        "commercial_use_allowed": True,
        "platform_restriction": "any_platform",
        "mood": "uplifting_minimal_tech",
        "bpm": 106,
        "usage_notes": "Clean corporate & AI explainer bed safe for monetization across all channels.",
    },
    {
        "title": "Obsidian Horizon (NEXUS Original Sci-Fi Pad)",
        "source": "NEXUS Procedural Music Engine (deep_synth_cosmic_v1)",
        "license_name": "MIT (100% Original Synthesized Audio)",
        "attribution_required": False,
        "attribution_text": "",
        "commercial_use_allowed": True,
        "platform_restriction": "any_platform",
        "mood": "deep_synth_cosmic",
        "bpm": 82,
        "usage_notes": "Wide atmospheric synth bed for Beyond Reality and Origins Uncovered.",
    },
    {
        "title": "Morning Mandolin (YouTube Audio Library Placeholder Reference)",
        "source": "YouTube Audio Library (https://studio.youtube.com -> Audio Library)",
        "license_name": "YouTube Audio Library Standard License (Check per-track attribution badge)",
        "attribution_required": False,
        "attribution_text": "Download official MP3/WAV inside YouTube Studio Audio Library; never scrape third-party copies.",
        "commercial_use_allowed": True,
        "platform_restriction": "any_platform",
        "mood": "emotional_strings_piano",
        "bpm": 92,
        "usage_notes": "Download genuine file directly from YouTube Studio Audio Library before embedding.",
    },
    {
        "title": "Native YouTube Shorts Trending Sound Workflow",
        "source": "YouTube Shorts In-App Audio Picker",
        "license_name": "YouTube Shorts Platform-Licensed Audio (Native Editor Only)",
        "attribution_required": False,
        "attribution_text": "Must be attached manually inside the YouTube Shorts app/uploader at publish time.",
        "commercial_use_allowed": True,
        "platform_restriction": "youtube_shorts_native_only",
        "mood": "trending_shorts",
        "bpm": 120,
        "usage_notes": "Do NOT download/rip copyrighted audio into local MP4s or cross-post platform-licensed Shorts audio to other platforms.",
    },
]


MODEL_LICENSE_MATRIX: Dict[str, Dict[str, Any]] = {
    "black-forest-labs/FLUX.1-schnell": {
        "license": "Apache-2.0",
        "commercial_ok": True,
        "notes": "Open weights, commercial output permitted (check ZeroGPU fair-use limits when using hosted HF Spaces).",
    },
    "black-forest-labs/FLUX.1-dev": {
        "license": "FLUX.1-dev Non-Commercial License",
        "commercial_ok": False,
        "notes": "BLOCKED FOR COMMERCIAL MONETIZATION unless separate commercial license is obtained from Black Forest Labs. Replace FLUX.1-dev keyframes with FLUX.1-schnell or RealVisXL_V4.0 before publishing.",
    },
    "SG161222/RealVisXL_V4.0": {
        "license": "CreativeML Open RAIL++-M",
        "commercial_ok": True,
        "notes": "Commercial output permitted subject to standard ethical RAIL-M use clauses.",
    },
    "Wan-AI/Wan2.2-TI2V-5B-Diffusers": {
        "license": "Apache-2.0",
        "commercial_ok": True,
        "notes": "Official open weights & code; commercial output permitted.",
    },
    "Wan-AI/Wan2.1-T2V-1.3B-Diffusers": {
        "license": "Apache-2.0",
        "commercial_ok": True,
        "notes": "Lightweight 1.3B commercial-safe T2V open weights.",
    },
    "Lightricks/LTX-Video-0.9.5": {
        "license": "LTX Video 2B Open RAIL-M",
        "commercial_ok": True,
        "notes": "Perpetual royalty-free commercial copyright grant subject to Attachment A lawful-use restrictions.",
    },
    "h94/IP-Adapter (ip-adapter-plus_sdxl_vit-h)": {
        "license": "Apache-2.0",
        "commercial_ok": True,
        "notes": "OpenCLIP ViT-H reference conditioning without InsightFace biometric weights; commercial use permitted.",
    },
    "h94/IP-Adapter-FaceID (InsightFace)": {
        "license": "Non-Commercial Research (InsightFace Dependency)",
        "commercial_ok": False,
        "notes": "BLOCKED FOR COMMERCIAL MONETIZATION due to InsightFace non-commercial model weights.",
    },
    "cbensimon/wan2-2-fp8da-aoti-preview2 (HF ZeroGPU Space)": {
        "license": "Apache-2.0 weights / HF Public ZeroGPU Terms",
        "commercial_ok": False,
        "notes": "Experimental free demo tier (~2-5 min/day). Do not rely on hosted ZeroGPU for heavy commercial batching; run Apache-2.0 weights on Kaggle/user GPUs instead.",
    },
    "ResembleAI/chatterbox": {
        "license": "MIT",
        "commercial_ok": True,
        "notes": "MIT expressive emotion voice engine (paired strictly with original synthetic character voice prompts).",
    },
    "ResembleAI/chatterbox-turbo": {
        "license": "MIT",
        "commercial_ok": True,
        "notes": "MIT paralinguistic voice engine supporting [sigh]/[chuckle] and breathing cues.",
    },
    "hexgrad/Kokoro-82M": {
        "license": "Apache-2.0",
        "commercial_ok": True,
        "notes": "Apache-2.0 compact multi-voice neural TTS supporting English & Hindi locally at zero cost.",
    },
    "parler-tts/parler-tts-mini-v1": {
        "license": "Apache-2.0",
        "commercial_ok": True,
        "notes": "Ungated Apache-2.0 instruction-controlled emotional speech model.",
    },
    "ai4bharat/indic-parler-tts": {
        "license": "Apache-2.0",
        "commercial_ok": True,
        "notes": "Apache-2.0 Indic multilingual TTS (requires HF gated terms acceptance + HF_TOKEN).",
    },
    "SWivid/F5-TTS": {
        "license": "CC-BY-NC-4.0 (Emilia Dataset)",
        "commercial_ok": False,
        "notes": "BLOCKED FOR COMMERCIAL USE: Emilia pretrained weights carry NC clause.",
    },
    "TMElyralab/MuseTalk": {
        "license": "MIT (MuseTalk v1.5 + Whisper-Tiny + SD-VAE-ft-MSE + BSD-3 face-alignment)",
        "commercial_ok": True,
        "notes": "Commercial-clean neural lip-sync running MediaPipe/face-alignment detector with zero InsightFace weights.",
    },
    "ByteDance/LatentSync-1.6": {
        "license": "Apache-2.0 (Code) + OpenRAIL++ (Weights)",
        "commercial_ok": True,
        "notes": "Permitted for lawful commercial content with MediaPipe face alignment (InsightFace excluded).",
    },
    "NEXUS-Software3DRasterizer-Physics-v2": {
        "license": "MIT / Apache-2.0 (First-party CPU 3D + OpenCV + NumPy)",
        "commercial_ok": True,
        "notes": "100% local commercial-clean mathematical physics solver & CPU 3D mesh rasterizer (zero non-commercial weights).",
    },
    "Blender-Cycles-CPU": {
        "license": "GPL-3.0 (Blender Foundation — rendered outputs permitted commercially)",
        "commercial_ok": True,
        "notes": "Open-source Cycles/Eevee 3D renderer; Blender's GPL applies to binary, not rendered videos/artwork.",
    },
}


class MusicDirectorAgent:
    """Recommends channel/emotion-matched copyright-safe audio and performs strict license audits."""

    def seed_music_library(self, db: Session) -> int:
        if db.query(MusicTrackEntry).count() > 0:
            return 0
        for row in DEFAULT_COPYRIGHT_SAFE_TRACKS:
            db.add(MusicTrackEntry(id=str(uuid.uuid4()), **row))
        db.commit()
        return len(DEFAULT_COPYRIGHT_SAFE_TRACKS)

    def recommend_for_channel(self, db: Session, channel_slug: str, mood: str = "warm") -> Dict[str, Any]:
        self.seed_music_library(db)
        tracks = db.query(MusicTrackEntry).all()
        usable_local = [
            {
                "id": t.id,
                "title": t.title,
                "source": t.source,
                "license_name": t.license_name,
                "attribution_required": t.attribution_required,
                "attribution_text": t.attribution_text,
                "commercial_use_allowed": t.commercial_use_allowed,
                "platform_restriction": t.platform_restriction,
                "mood": t.mood,
                "bpm": t.bpm,
                "usage_notes": t.usage_notes,
            }
            for t in tracks
        ]
        pref = {
            "knowledgestream_ai": "Minimal Horizon Pulse (NEXUS Original Tech Stem)",
            "beyond_reality": "Obsidian Horizon (NEXUS Original Sci-Fi Pad)",
            "origins_uncovered": "Obsidian Horizon (NEXUS Original Sci-Fi Pad)",
            "wildheart_stories": "Sunlit Cedar Canopy (NEXUS Original Stem)",
            "nexus_cinema": "Sunlit Cedar Canopy (NEXUS Original Stem)",
        }.get(channel_slug, "Sunlit Cedar Canopy (NEXUS Original Stem)")

        return {
            "channel_slug": channel_slug,
            "requested_mood": mood,
            "recommended_embedded_track": pref,
            "native_shorts_workflow": {
                "title": "Native YouTube Shorts Trending Sound Workflow",
                "action_required": "Export dialogue+SFX+subtle-bed mix -> upload private Short -> attach trending audio inside YouTube Shorts app (never rip MP3s or cross-post platform audio).",
            },
            "catalog": usable_local,
        }

    @staticmethod
    def audit_project_licensing(
        models_used: List[str],
        voice_ids_used: List[str],
        execution_providers_used: Optional[List[str]] = None,
        track_restriction: str = "any_platform",
        track_commercial_ok: bool = True,
    ) -> Dict[str, Any]:
        """Verify commercial publishing readiness across visual models, hosted providers, voices & music rights."""
        blockers: List[str] = []
        attributions: List[str] = []
        model_details: List[Dict[str, Any]] = []
        provider_audit: List[Dict[str, Any]] = []

        for prov in sorted(set(p for p in (execution_providers_used or []) if p)):
            low_p = prov.lower()
            if any(tok in low_p for tok in ("hf_public_space", "hf_zerogpu", "zerogpu")):
                provider_audit.append({
                    "provider": prov,
                    "commercial_ok": False,
                    "notes": "HF Public ZeroGPU Spaces are experimental fair-use demo tiers, NOT cleared for commercial batch monetization.",
                })
                blockers.append(
                    f"Hosted execution provider '{prov}' is experimental fair-use demo only; re-render scenes on Kaggle/user GPU before commercial publishing."
                )
            elif any(tok in low_p for tok in ("kaggle", "colab", "local_cuda", "procedural", "software_3d", "blender")):
                provider_audit.append({
                    "provider": prov,
                    "commercial_ok": True,
                    "notes": "User-authorized GPU/local CPU 3D runtime running Apache-2.0 / MIT / Open RAIL-M / GPL-output-clean open tools.",
                })
            else:
                provider_audit.append({"provider": prov, "commercial_ok": False, "notes": "Unverified execution provider terms."})
                blockers.append(f"Unverified execution provider '{prov}' — manual terms verification required.")

        _aliases = {
            "flux.1-schnell": "black-forest-labs/FLUX.1-schnell",
            "flux.1-dev": "black-forest-labs/FLUX.1-dev",
            "wan2.2-ti2v-5b": "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
            "wan2.1-t2v-1.3b": "Wan-AI/Wan2.1-T2V-1.3B-Diffusers",
            "ltx-video-0.9.5": "Lightricks/LTX-Video-0.9.5",
            "tmelyralab/musetalk-v1.5": "TMElyralab/MuseTalk",
            "musetalk-v1.5": "TMElyralab/MuseTalk",
        }
        _voice_aliases = {
            "kabir": "kokoro_drama_male",
            "meera": "kokoro_drama_female",
        }
        for mid in sorted(set(m for m in models_used if m)):
            canonical = _aliases.get(mid.lower(), mid)
            info = MODEL_LICENSE_MATRIX.get(canonical)
            if not info:
                blockers.append(f"Unverified model license: '{mid}' — manual license clearance required before publishing.")
                model_details.append({"model_id": mid, "license": "UNVERIFIED", "commercial_ok": False})
            else:
                model_details.append({"model_id": mid, **info})
                if not info["commercial_ok"]:
                    blockers.append(f"Non-commercial/restricted asset '{mid}': {info['notes']}")

        for vid in sorted(set(v for v in voice_ids_used if v)):
            canonical_v = _voice_aliases.get(vid.lower(), vid)
            vinfo = COMMERCIAL_VOICE_CATALOG.get(canonical_v)
            if not vinfo:
                blockers.append(f"Unknown voice profile '{vid}' — license unverified.")
            else:
                if not vinfo["commercial_ok"]:
                    blockers.append(f"Voice '{vid}' is non-commercial ({vinfo['license']}).")
                if vinfo.get("attribution_required"):
                    attributions.append(f"Voice ({vid}): {vinfo['license']}")

        if not track_commercial_ok:
            blockers.append("Selected music track is not cleared for commercial use.")
        if track_restriction == "youtube_shorts_native_only":
            attributions.append("Music policy: attach platform-licensed Shorts track only natively inside YouTube Shorts uploader.")

        attribution_footer = "\n".join(f"Attribution: {a}" for a in attributions)
        return {
            "commercial_publish_cleared": len(blockers) == 0,
            "blockers": blockers,
            "attributions_required": attributions,
            "attribution_footer": attribution_footer,
            "model_audit": model_details,
            "provider_audit": provider_audit,
        }
