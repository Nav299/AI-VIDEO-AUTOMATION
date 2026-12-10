"""Cinematic multi-character screenplay & dialogue engine (45s / 60s / 90s / 180s)."""

from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Optional

import httpx

from agents.multi_scene_story_engine import STYLE_DIRECTIVES, check_story_safety, detect_free_llm_backend


SUPPORTED_DURATIONS = (45, 60, 90, 180)


def _normalize_duration(target_seconds: int) -> int:
    val = max(45, int(target_seconds or 45))
    # Snap cleanly to supported profiles or keep >=45 in 5s steps
    for profile in SUPPORTED_DURATIONS:
        if val <= profile:
            return profile
    return 180


def _try_llm_dialogue(
    channel_slug: str,
    episode_title: str,
    premise: str,
    characters: List[Dict[str, Any]],
    scene_count: int,
    language: str = "en",
) -> tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    info = detect_free_llm_backend()
    if not info.get("available") or info.get("provider") != "ollama_local":
        return None, info

    lang_hint = (
        "Write all dialogue, hook, climax, and next-episode bridge in natural spoken Telugu script (తెలుగు) suitable for TTS."
        if language == "te"
        else "Write all dialogue in crisp, natural spoken English (<=14 words/line)."
    )
    char_names = ", ".join(f"{c['name']} (id={c['id']}, voice={c.get('voice_id', 'narrator_warm')})" for c in characters)
    schema = {
        "type": "object",
        "properties": {
            "hook": {"type": "string"},
            "climax": {"type": "string"},
            "cliffhanger": {"type": "string"},
            "scenes": {
                "type": "array",
                "minItems": 4,
                "maxItems": min(scene_count, 12),
                "items": {
                    "type": "object",
                    "properties": {
                        "speaker_id": {"type": "string"},
                        "dialogue": {"type": "string"},
                        "emotion": {"type": "string"},
                        "visual_action": {"type": "string"},
                        "camera": {"type": "string"},
                        "lighting": {"type": "string"},
                        "ambient_sound": {"type": "string"},
                    },
                    "required": ["speaker_id", "dialogue", "emotion", "visual_action", "camera", "lighting", "ambient_sound"],
                },
            },
        },
        "required": ["hook", "climax", "cliffhanger", "scenes"],
    }
    try:
        resp = httpx.post(
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": info["model"],
                "stream": False,
                "format": schema,
                "options": {"num_predict": 1400, "temperature": 0.35},
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Write original multi-character cinematic episode JSON with opening hook, meaningful development, "
                            "clear payoff, and natural next-episode bridge (no repetitive clickbait). "
                            f"{lang_hint} "
                            "Each scene has dialogue, speaker_id, emotion, visual_action, camera, lighting, ambient_sound."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Channel={channel_slug}. Episode='{episode_title}'. Premise={premise}. Characters: {char_names}. Scenes={min(scene_count, 10)}.",
                    },
                ],
            },
            timeout=120.0,
        )
        resp.raise_for_status()
        parsed = json.loads(resp.json()["message"]["content"])
        if isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 3:
            return parsed, info
    except Exception:
        pass
    return None, info


def build_dialogue_screenplay(
    channel_slug: str,
    channel_name: str,
    visual_style: str,
    episode_title: str,
    premise: str,
    characters: List[Dict[str, Any]],
    locations: List[str],
    target_duration_seconds: int = 45,
    language: str = "en",
    use_live_llm: bool = True,
    seed_root: int = 5100,
) -> Dict[str, Any]:
    """Generate structured multi-character screenplay JSON (>=45s) with explicit fallback provenance."""
    check_story_safety(f"{episode_title}. {premise}")
    duration_s = _normalize_duration(target_duration_seconds)
    # 5s per neural clip cleanly hits exact 45s (9 scenes), 60s (12), 90s (18), 180s (36)
    scene_count = max(9, int(math.ceil(duration_s / 5.0)))
    clip_dur = round(duration_s / float(scene_count), 3)

    char_list = characters or [
        {
            "id": "narrator",
            "name": "Storyteller",
            "role": "Narrator",
            "appearance": "warm expressive host",
            "clothing": "simple linen attire",
            "voice_id": "narrator_warm",
        }
    ]
    char_by_id = {c["id"]: c for c in char_list}
    style_directive = STYLE_DIRECTIVES.get(visual_style, STYLE_DIRECTIVES["photorealistic_humans"])

    llm_data: Optional[Dict[str, Any]] = None
    llm_info: Dict[str, Any] = {"available": False, "provider": "deterministic_dialogue_composer", "blocker": "Live LLM disabled"}
    if use_live_llm:
        llm_data, llm_info = _try_llm_dialogue(channel_slug, episode_title, premise, char_list, scene_count, language=language)

    generation_mode = "live_llm" if llm_data else "deterministic_dialogue_composer"
    llm_provider_used = llm_info.get("provider", "deterministic_dialogue_composer") if llm_data else "deterministic_dialogue_composer"

    disclosure = (
        "AI-generated fictional animal story — not real rescue footage."
        if channel_slug == "wildheart_stories"
        else (
            "Includes evidence-backed historical reconstruction & clearly labeled plausible reconstruction."
            if channel_slug == "origins_uncovered"
            else (
                "Speculative science scenario — clearly separates established physics from fictional hypotheses."
                if channel_slug == "beyond_reality"
                else (
                    "Original AI-generated cinema — fictional characters & voices."
                    if channel_slug == "nexus_cinema"
                    else "Product & engineering walkthrough — explicitly distinguishes verified live features from planned companion modules."
                )
            )
        )
    )

    default_beats = [
        ("Opening Hook", "curious", "dolly push-in toward primary subject", "warm golden rim light", "soft forest breeze"),
        ("Rising Discovery", "hopeful", "medium tracking shot alongside subject", "dappled sunlit canopy", "gentle footsteps"),
        ("Unexpected Obstacle", "tense", "subtle handheld low-angle push", "cool blue-amber contrast", "distant wind gust"),
        ("Dialogue Exchange", "empathetic", "over-the-shoulder two-shot", "soft key light on faces", "quiet ambient room tone"),
        ("Turning Insight", "determined", "slow orbit around characters", "crisp golden backlight", "subtle resonant chime"),
        ("Climax Moment", "intense", "dramatic medium close-up reveal", "warm high-contrast chiaroscuro", "rising ambient swell"),
        ("Relief & Connection", "warm", "steady medium-wide breathing frame", "balanced sunset glow", "calm nature bed"),
        ("Quiet Reflection", "reflective", "gentle pull-back revealing environment", "twilight amber hue", "soft twilight crickets"),
        ("Cliffhanger / Closer", "wondrous", "slow upward tilt toward horizon", "glowing horizon light", "lingering harmonic tone"),
    ]

    llm_scenes = (llm_data or {}).get("scenes") or []
    scenes: List[Dict[str, Any]] = []
    dialogue_lines: List[Dict[str, Any]] = []
    cursor = 0.0

    for idx in range(scene_count):
        base = default_beats[idx % len(default_beats)]
        loc = locations[idx % len(locations)] if locations else "cinematic sunlit environment"
        c_primary = char_list[idx % len(char_list)]
        c_partner = char_list[(idx + 1) % len(char_list)]

        if llm_scenes:
            ls = llm_scenes[idx % len(llm_scenes)]
            raw_spk = str(ls.get("speaker_id") or c_primary["id"])
            spk_char = char_by_id.get(raw_spk, c_primary)
            text = str(ls.get("dialogue") or f"{spk_char['name']} moves closer toward {loc}.").strip()
            emotion = str(ls.get("emotion") or base[1])
            action = str(ls.get("visual_action") or f"{c_primary['name']} reacts with {emotion} expression alongside {c_partner['name']}")
            camera = str(ls.get("camera") or base[2])
            lighting = str(ls.get("lighting") or base[3])
            ambient = str(ls.get("ambient_sound") or base[4])
        else:
            spk_char = c_primary
            emotion = base[1]
            camera = base[2]
            lighting = base[3]
            ambient = base[4]
            if language == "te":
                beat_templates = [
                    f"{episode_title} — ఇక్కడే అసలు కథ మొదలవుతుంది, గమనించండి.",
                    f"{c_partner['name']}, {loc} వద్ద ఈ మార్పును జాగ్రత్తగా చూడండి.",
                    f"{loc} లోని ప్రతి ఆధారం మన ముఖ్య ప్రశ్న వైపే చూపిస్తోంది.",
                    "మొదటి పరిశీలన స్పష్టంగా నమోదు చేసేవరకు కొద్దిగా ఆగండి.",
                    "మనం ఊహించిన దానికి, నిజంగా జరుగుతున్న దానికి తేడా చూడండి.",
                    f"తొందరపడకండి — {loc} పై వెలుతురు ఎలా పడుతుందో చూడండి.",
                    "ఈ కీలక మలుపు మొత్తం సన్నివేశాన్ని కొత్త కోణంలో చూపిస్తుంది.",
                    "రెండు కీలక అంశాలు ఇక్కడ ఒకేసారి కలుస్తున్నాయి, గమనించండి.",
                    f"{c_primary['name']} ఎందుకు మళ్లీ పరిశీలించమన్నారో ఇప్పుడు అర్థమైంది.",
                    "తర్వాతి సన్నివేశానికి ముందు ప్రతి చిన్న వివరమూ స్పష్టంగా ఉంచుదాం.",
                    "శబ్దం తగ్గిన తర్వాత సహజమైన స్పష్టత ఎంత బాగుందో చూడండి.",
                    f"{loc} అవతల ఇంకా ఎన్నో ఆసక్తికరమైన ప్రశ్నలు వేచి ఉన్నాయి.",
                ]
            else:
                beat_templates = [
                    f"Look closely at {loc} — something new is shifting in {episode_title}.",
                    f"{c_partner['name']}, check our timeline as we step across {loc}.",
                    f"Every trace inside {loc} points back toward our core premise.",
                    f"Hold position beside {loc} while I verify the first reading.",
                    f"Compare what we expected with what is actually changing right here.",
                    f"Do not rush — look at how the light settles along {loc}.",
                    f"This turning point changes everything we assumed at the start.",
                    f"Watch closely as both threads converge right in front of us.",
                    f"Now we see why {c_primary['name']} insisted on checking again.",
                    f"Keep recording every detail before the next transition arrives.",
                    f"Notice how calm follows once the noise clears across {loc}.",
                    f"Beyond the far ridge of {loc}, the next chapter is already waking.",
                ]
            text = beat_templates[idx % len(beat_templates)]
            action = f"{spk_char['name']} reacts with {emotion} expression near {loc} ({base[0]})"

        # Keep concise speech (<=14 words) so natural timing fits comfortably inside ~4.6-5.0s neural clip without freezes
        words = text.split()
        if len(words) > 14:
            text = " ".join(words[:14]).rstrip(",;:") + "."

        pause_before = 0.25
        pause_after = 0.35
        start_s = round(cursor + pause_before, 3)
        end_s = round(cursor + clip_dur - pause_after, 3)

        bible_block = ", ".join(
            f"{c['name']} ({c['appearance']}, wearing {c['clothing']})" for c in char_list[:2]
        )
        t2i_prompt = (
            f"{style_directive}, vertical 9:16 composition, {bible_block}, {action}, "
            f"setting: {loc}, {lighting}, {camera}, 35mm depth of field, ultra clean film grain"
        )
        i2v_prompt = (
            f"Natural continuous motion: {action}, expressive facial reaction ({emotion}), {camera}, "
            f"stable clothing and proportions, warm atmospheric light"
        )

        angles = ("front", "three_quarter", "side_profile", "full_body")
        camera_angle = angles[idx % len(angles)]
        is_reaction = bool(idx % 5 == 3)
        silence_hold_s = 0.45 if is_reaction else 0.0
        eff_voice_id = "telugu_narrator" if language == "te" else spk_char.get("voice_id", "narrator_warm")

        dialogue_lines.append({
            "line_id": f"line_{idx + 1:02d}",
            "scene_number": idx + 1,
            "speaker_id": spk_char["id"],
            "speaker_name": spk_char["name"],
            "voice_id": eff_voice_id,
            "language": language,
            "text": text,
            "emotion": emotion,
            "pause_before_s": pause_before,
            "pause_after_s": pause_after,
            "silence_hold_s": silence_hold_s,
            "is_reaction_shot": is_reaction,
            "is_interruption": bool(idx > 1 and idx % 4 == 2),
            "start_s": start_s,
            "end_s": end_s,
        })
        scenes.append({
            "scene_number": idx + 1,
            "title": f"{base[0]} ({idx + 1})",
            "duration_seconds": clip_dur,
            "camera_angle": camera_angle,
            "is_reaction_shot": is_reaction,
            "camera_direction": f"{camera} ({camera_angle} view)",
            "lighting": lighting,
            "ambient_sound": ambient,
            "sfx_cue": "sparkle" if "wonder" in emotion or idx == scene_count - 1 else "chime",
            "active_speakers": [spk_char["id"]],
            "t2i_prompt": t2i_prompt,
            "i2v_prompt": i2v_prompt,
            "negative_prompt": "blurry, deformed hands, extra limbs, distorted faces, text overlay, watermark, abrupt flicker",
            "seed": int(seed_root) + idx + 1,
            "narration_text": text,
            "emotion": emotion,
            "action_type": action[:60],
        })
        cursor += clip_dur

    screenplay = {
        "channel_slug": channel_slug,
        "channel_name": channel_name,
        "episode_title": episode_title,
        "premise": premise,
        "language": language,
        "target_duration_seconds": duration_s,
        "scene_count": scene_count,
        "generation_mode": generation_mode,
        "is_generic_fallback": not bool(llm_data),
        "llm_provider_used": llm_provider_used,
        "llm_blocker_reason": None if llm_data else llm_info.get("blocker"),
        "hook": str((llm_data or {}).get("hook") or dialogue_lines[0]["text"]),
        "climax": str((llm_data or {}).get("climax") or "Characters overcome tension together through calm collaboration."),
        "cliffhanger": str((llm_data or {}).get("cliffhanger") or dialogue_lines[-1]["text"]),
        "disclosure": disclosure,
        "characters": char_list,
        "dialogue_lines": dialogue_lines,
        "scenes": scenes,
    }
    if not llm_data:
        from agents.intelligent_film_director import enrich_screenplay_with_director_intelligence

        screenplay = enrich_screenplay_with_director_intelligence(screenplay, channel_slug, char_list)
    return screenplay
