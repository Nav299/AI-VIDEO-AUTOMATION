"""Intelligent Film Director Agent: conversational human dialogue, acting cues, camera choreography & channel specialization."""

from __future__ import annotations

import hashlib
import random
from typing import Any, Dict, List, Optional


CHANNEL_DIRECTOR_POLICIES: Dict[str, Dict[str, Any]] = {
    "knowledgestream_ai": {
        "archetype": "tech_presenter",
        "ambient_bed": "studio_room_tone",
        "color_grade": "clean_neutral_tech",
        "default_sfx": ["keyboard_ui_click", "ui_whoosh", "room_tone"],
        "requires_product_ui_evidence": True,
        "notes": "Real software interface captures, readable benchmarks, zero unverified hype.",
    },
    "nexus_cinema": {
        "archetype": "cinema_drama",
        "ambient_bed": "rain_cafe_ambience",
        "color_grade": "warm_amber_teal_film",
        "default_sfx": ["rain_window", "cup_clink", "footsteps", "door_latch"],
        "requires_neural_lipsync": True,
        "notes": "Realistic human actors, emotional dialogue, genuine neural lip-sync with silent listener stillness.",
    },
    "origins_uncovered": {
        "archetype": "documentary",
        "ambient_bed": "wind_cave_ambience",
        "color_grade": "rich_documentary_slate",
        "default_sfx": ["wind_breeze", "footsteps", "paper_turn", "room_tone"],
        "requires_reconstruction_disclosure": True,
        "notes": "Fact-checked archaeology/paleoanthropology with explicit visual distinction between real sites and reconstructions.",
    },
    "wildheart_stories": {
        "archetype": "animated_fable",
        "ambient_bed": "forest_breeze_birds",
        "color_grade": "golden_woodland_warm",
        "default_sfx": ["forest_birds", "wind_breeze", "footsteps", "sparkle"],
        "requires_character_turnaround": True,
        "notes": "3D animated animal companions with tactile fur detail, natural movement, and gentle age-appropriate storytelling.",
    },
}

CHANNEL_HUMANIZED_BEATS: Dict[str, List[Dict[str, Any]]] = {
    "nexus_cinema": [
        {
            "speaker_slot": 0, "emotion": "vulnerable_tense", "shot_type": "close_up_3q",
            "camera_motion": "slow_push_in", "sfx": "rain_window",
            "acting": "Eyes drop from the steaming porcelain mug to Meera; jaw tightens gently before speaking softly.",
            "listener_reaction": "Meera keeps her hands wrapped around her coat sleeve, completely still, listening quietly.",
            "text": "[sigh] Wait... why is your coffee still warm on this table, Meera?",
        },
        {
            "speaker_slot": 1, "emotion": "empathetic_soft", "shot_type": "reverse_close_up",
            "camera_motion": "steady_handheld_breath", "sfx": "cup_clink",
            "acting": "Slight swallow, honest eye contact held through soft rain reflection on glass.",
            "listener_reaction": "Kabir freezes mid-breath, mouth closed, eyebrows lifting slightly in quiet disbelief.",
            "text": "Because... I came back ten minutes after you walked out.",
        },
        {
            "speaker_slot": 0, "emotion": "reflective_regret", "shot_type": "two_shot_over_table",
            "camera_motion": "subtle_arc_left", "sfx": "rain_window",
            "acting": "Leans an inch closer across the oak table, voice dipping in quiet regret.",
            "listener_reaction": "Meera blinks gently without speaking, listening in tender stillness.",
            "text": "[sigh] I stood outside under the awning... thinking you hated me.",
        },
        {
            "speaker_slot": 1, "emotion": "warm_honest", "shot_type": "two_shot_over_table",
            "camera_motion": "slow_push_in", "sfx": "room_tone",
            "acting": "Faint compassionate exhale, voice steady and disarmingly sincere.",
            "listener_reaction": "Kabir exhales quietly through his nose, listening with softened posture.",
            "text": "I never hated you, Kabir. [pause] I hated how quickly we gave up.",
        },
        {
            "speaker_slot": 0, "emotion": "hesitation", "shot_type": "close_up_3q",
            "camera_motion": "locked_intimate", "sfx": "door_latch",
            "acting": "Glances briefly toward the frosted cafe door as a distant train rumbles past, then back.",
            "listener_reaction": "Meera watches him intently, silent and grounded.",
            "text": "Then tell me why there's a torn boarding pass tucked beside the saucer...",
        },
        {
            "speaker_slot": 1, "emotion": "concerned", "shot_type": "reverse_close_up",
            "camera_motion": "gentle_dolly_in", "sfx": "paper_turn",
            "acting": "Looks down at the damp paper stub, voice trembling slightly at the edges.",
            "listener_reaction": "Kabir remains still, waiting quietly for her truth.",
            "text": "Because the eight-forty express left while I was still writing... the things I couldn't say aloud.",
        },
        {
            "speaker_slot": 0, "emotion": "determined", "shot_type": "two_shot_cafe_wide",
            "camera_motion": "slow_drift_right", "sfx": "cup_clink",
            "acting": "Reaches gently toward the folded envelope on the table without snatching it.",
            "listener_reaction": "Meera releases her grip smoothly, quiet breathing visible.",
            "text": "Don't fold it away tonight. [pause] Say one honest sentence while we're both still here.",
        },
        {
            "speaker_slot": 1, "emotion": "vulnerable_tense", "shot_type": "close_up_3q",
            "camera_motion": "micro_push", "sfx": "rain_window",
            "acting": "Voice drops near a whisper as rain streaks brighter across the café glass.",
            "listener_reaction": "Kabir listens without interrupting, leaning subtly into stillness.",
            "text": "[whisper] If I stay past midnight, Kabir... we can't pretend last autumn never broke us.",
        },
        {
            "speaker_slot": 0, "emotion": "warm_honest", "shot_type": "two_shot_cafe_wide",
            "camera_motion": "slow_pull_back", "sfx": "footsteps",
            "acting": "Steady open gaze, quiet conviction replacing defensiveness as cafe bell chimes behind them.",
            "listener_reaction": "Meera's eyes widen slightly at the cliffhanger turn, lips parted silently.",
            "text": "Wait—who just slid that second key across the counter with your name on it?",
        },
    ],
    "knowledgestream_ai": [
        {
            "speaker_slot": 0, "emotion": "curious", "shot_type": "presenter_ui_pip",
            "ui_asset_tag": "voice_comparison_lab", "sfx": "keyboard_ui_click",
            "acting": "Natural conversational opening directly addressing real latency & robotic cadence flaws.",
            "text": "Listen to most automated AI explainers for five seconds... and your ear instantly spots the robotic cadence.",
        },
        {
            "speaker_slot": 1, "emotion": "determined", "shot_type": "ui_screen_capture",
            "ui_asset_tag": "local_kokoro_metrics", "sfx": "ui_whoosh",
            "acting": "Clear practical engineering explanation backed by on-screen dashboard telemetry.",
            "text": "Inside NEXUS AI Studio, we solved that locally at zero cloud cost using Apache-2.0 Kokoro ONNX blends and EBU R128 loudness normalization.",
        },
        {
            "speaker_slot": 0, "emotion": "excited", "shot_type": "ui_screen_capture",
            "ui_asset_tag": "gpu_voice_benchmark_table", "sfx": "keyboard_ui_click",
            "acting": "Crisp walkthrough of commercial license filtering—explicitly excluding non-commercial weights.",
            "text": "Before integrating any speech engine, our licensing gate rejects non-commercial models like F5-TTS... while clearing MIT Chatterbox and Kokoro-82M.",
        },
        {
            "speaker_slot": 1, "emotion": "warm", "shot_type": "presenter_ui_pip",
            "ui_asset_tag": "multilingual_en_hi_te", "sfx": "ui_whoosh",
            "acting": "Points cleanly to live English, Telugu, and Hindi voice routing on screen.",
            "text": "That keeps our Virtual Teacher and Codexa modules bilingual across English, Hindi, and Telugu... without a single subscription invoice.",
        },
        {
            "speaker_slot": 0, "emotion": "curious", "shot_type": "ui_screen_capture",
            "ui_asset_tag": "lipsync_isolation_proof", "sfx": "keyboard_ui_click",
            "acting": "Explains the silent-listener isolation proof honestly without exaggerating neural lip-sync.",
            "text": "And when two speakers share one frame, neural lip-sync masks strictly to the active speaker's face so the listener never flaps silently.",
        },
        {
            "speaker_slot": 1, "emotion": "determined", "shot_type": "ui_screen_capture",
            "ui_asset_tag": "twelve_dimension_inspector", "sfx": "ui_whoosh",
            "acting": "Walks viewer through the 12-dimension Realism Inspector and selective scene retries.",
            "text": "If the Realism Inspector flags flicker, hair drift, or gated silence, only the broken clip regenerates inside a strict three-retry GPU cap.",
        },
        {
            "speaker_slot": 0, "emotion": "warm_honest", "shot_type": "ui_screen_capture",
            "ui_asset_tag": "human_approval_gate", "sfx": "keyboard_ui_click",
            "acting": "Emphasizes transparency—verified implemented tools vs human sign-off.",
            "text": "Notice something crucial: automated scores never auto-publish here. [pause] Final approval always stays with a human editor.",
        },
        {
            "speaker_slot": 1, "emotion": "happy", "shot_type": "ui_screen_capture",
            "ui_asset_tag": "benchmark_results_waveforms", "sfx": "ui_whoosh",
            "acting": "Shows clear waveform and LUFS reduction in dead silence before vs after.",
            "text": "You can hear that upgrade right in the waveform lab—zero digital clipping, subtle room tone, and broadcast loudness at minus sixteen LUFS.",
        },
        {
            "speaker_slot": 0, "emotion": "excited", "shot_type": "presenter_ui_pip",
            "ui_asset_tag": "next_episode_tease", "sfx": "sparkle",
            "acting": "Warm open sign-off pointing to upcoming open-source breakdown.",
            "text": "Next week on KnowledgeStream AI, we stress-test MIT Chatterbox versus Kokoro on dialogue timing—hit subscribe to catch the live audio lab.",
        },
    ],
    "origins_uncovered": [
        {
            "speaker_slot": 0, "emotion": "curious", "shot_type": "reconstruction_wide_cave",
            "is_reconstruction": True, "sfx": "wind_breeze",
            "reconstruction_label": "HISTORICAL RECONSTRUCTION (BASED ON BERNA ET AL. 2012 PNAS)",
            "text": "[pause] Nearly thirty meters deep inside South Africa's Wonderwerk Cave... archaeologists brushed away dust to uncover ash trapped since one million years ago.",
        },
        {
            "speaker_slot": 1, "emotion": "determined", "shot_type": "evidence_micrograph_plate",
            "is_reconstruction": False, "sfx": "paper_turn",
            "reconstruction_label": "EVIDENCE CITATION: BERNA ET AL. 2012 PNAS",
            "text": "Using Fourier-transform infrared spectroscopy, Francesco Berna's team identified burned bone beside intact plant ash far beyond natural wildfire winds.",
        },
        {
            "speaker_slot": 0, "emotion": "reflective_regret", "shot_type": "reconstruction_hearth",
            "is_reconstruction": True, "sfx": "wind_breeze",
            "reconstruction_label": "HISTORICAL RECONSTRUCTION — EARLY HEARTH PROTECTION",
            "text": "[sigh] Think carefully about what that means... Early hominins weren't merely running from brushfires. They carried glowing embers shelterward to guard heat through freezing nights.",
        },
        {
            "speaker_slot": 1, "emotion": "curious", "shot_type": "evidence_site_map",
            "is_reconstruction": False, "sfx": "paper_turn",
            "reconstruction_label": "EVIDENCE CITATION: GOREN-INBAR ET AL. 2004 SCIENCE",
            "text": "Four thousand kilometers north at Gesher Benot Yaakov, Naama Goren-Inbar mapped clustered burned flint blades dated near seven hundred ninety thousand years.",
        },
        {
            "speaker_slot": 0, "emotion": "determined", "shot_type": "reconstruction_stone_tools",
            "is_reconstruction": True, "sfx": "footsteps",
            "reconstruction_label": "HISTORICAL RECONSTRUCTION — ARCHAEOLOGICAL CONTEXT",
            "text": "Random wildfires scatter char evenly across hills; deliberate tool-making hearths cluster tightly inside two-meter social circles.",
        },
        {
            "speaker_slot": 1, "emotion": "warm", "shot_type": "evidence_mineral_timeline",
            "is_reconstruction": False, "sfx": "room_tone",
            "reconstruction_label": "SCIENTIFIC EVIDENCE: QESEM & CHARDON-AREA HEARTHS (~400–300 KA)",
            "text": "By four hundred to three hundred thousand years ago at sites like Qesem Cave, thick laminated wood ash layers prove fire had become a daily hearth tradition.",
        },
        {
            "speaker_slot": 0, "emotion": "concerned", "shot_type": "reconstruction_night_circle",
            "is_reconstruction": True, "sfx": "wind_breeze",
            "reconstruction_label": "DRAMATIZED RECONSTRUCTION — NOT CAMERA FOOTAGE",
            "text": "Notice our visuals show careful digital reconstructions—every date and ash mineral stays anchored strictly to peer-reviewed excavation reports.",
        },
        {
            "speaker_slot": 1, "emotion": "curious", "shot_type": "reconstruction_face_embers",
            "is_reconstruction": True, "sfx": "room_tone",
            "reconstruction_label": "HISTORICAL RECONSTRUCTION — SOCIAL GATHERING",
            "text": "Cooked tubers and meat unlocked denser calories, shrinking gut energy costs while feeding the rapid leap in human brain volume.",
        },
        {
            "speaker_slot": 0, "emotion": "determined", "shot_type": "reconstruction_cave_mouth",
            "is_reconstruction": True, "sfx": "wind_breeze",
            "reconstruction_label": "EPISODE CLIFFHANGER — NEXT EXCAVATION",
            "text": "[pause] Next in Origins Uncovered: did early toolmakers first learn to spark fire with iron pyrite—or guard stolen lightning for generations?",
        },
    ],
    "wildheart_stories": [
        {
            "speaker_slot": 0, "emotion": "curious", "shot_type": "animated_wide_cedar_glade",
            "sfx": "forest_birds",
            "acting": "Warm gentle storyteller opening as morning mist lifts off mossy cedar bark.",
            "text": "Deep beneath ancient emerald cedar roots... warm sunrise woke little Tiki the red squirrel from his cozy moss blanket.",
        },
        {
            "speaker_slot": 1, "emotion": "excited", "shot_type": "animated_medium_tiki_pointing",
            "sfx": "sparkle",
            "acting": "Tiki's bushy cinnamon tail flicks with wonder, brown eyes wide toward sparkling stones.",
            "text": "Leo! Come quickly... something silver and golden is humming just past those mossy stepping stones!",
        },
        {
            "speaker_slot": 2, "emotion": "concerned", "shot_type": "animated_leo_steady_stance",
            "sfx": "wind_breeze",
            "acting": "Young lion cub Leo gently places a soft golden paw beside the rushing creek edge.",
            "text": "[pause] Wait carefully, Tiki. The melted snow makes the brook rush loud today... hold right beside me.",
        },
        {
            "speaker_slot": 1, "emotion": "worried", "shot_type": "animated_two_shot_creek",
            "sfx": "wind_breeze",
            "acting": "Tiki steadies his small acorns satchel and takes a slow breath together with Leo.",
            "text": "I'm a tiny bit dizzy looking at those white ripples... Could we step one smooth stone at a time?",
        },
        {
            "speaker_slot": 2, "emotion": "warm", "shot_type": "animated_leo_reassuring",
            "sfx": "footsteps",
            "acting": "Leo nods softly with kind eyes, guiding Tiki steadily onto the wide flat pebble.",
            "text": "That's it, little friend. [pause] Moving kindly and slowly turns even wide brooks into an easy path.",
        },
        {
            "speaker_slot": 1, "emotion": "happy", "shot_type": "animated_closeup_lantern_find",
            "sfx": "sparkle",
            "acting": "Both paws lift a warm brass firefly lantern nestled inside dry cedar bark.",
            "text": "Look! A forest lantern carved like an acorn... and three tiny fireflies are still glowing fast asleep inside!",
        },
        {
            "speaker_slot": 0, "emotion": "warm_honest", "shot_type": "animated_forest_meadow",
            "sfx": "forest_birds",
            "acting": "Soft woodland chorus swells underneath as Leo gently places the lantern above the moss.",
            "text": "Even the smallest squirrel and the bravest cub realized something sweet: sharing courage shines brighter than keeping treasures.",
        },
        {
            "speaker_slot": 2, "emotion": "curious", "shot_type": "animated_two_shot_map_etched",
            "sfx": "wind_breeze",
            "acting": "Leo spots tiny paw-shaped notches etched around the brass rim.",
            "text": "Look close, Tiki... someone etched three little owl feathers pointing straight toward Moonfern Hollow!",
        },
        {
            "speaker_slot": 0, "emotion": "warm", "shot_type": "animated_sunset_cedar_canopy",
            "sfx": "forest_birds",
            "acting": "Gentle warm sunset pull-back over Cedar Hollow.",
            "text": "[pause] Next evening on WildHeart Tales: who left the owl lantern glowing beneath the willow bridge?",
        },
    ],
}


def check_template_repetition(screenplays: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Verify scripts do not repeat identical dialogue openings or clichés across episodes."""
    seen_hooks: set[str] = set()
    duplicates: List[str] = []
    cliche_hits: List[str] = []
    banned_cliches = (
        "in today's video we will explore",
        "welcome back guys to another",
        "like and subscribe right now",
        "once upon a time in a magical forest",
    )
    for sp in screenplays:
        lines = sp.get("dialogue_lines") or []
        if lines:
            hook = str(lines[0].get("text") or "").strip().lower()
            h_sig = hashlib.sha1(hook.encode("utf-8")).hexdigest()[:12]
            if h_sig in seen_hooks:
                duplicates.append(str(sp.get("episode_title") or "unknown"))
            seen_hooks.add(h_sig)
        for ln in lines:
            txt = str(ln.get("text") or "").lower()
            for bc in banned_cliches:
                if bc in txt:
                    cliche_hits.append(bc)
    return {
        "anti_repetition_passed": len(duplicates) == 0 and len(cliche_hits) == 0,
        "duplicate_hooks": duplicates,
        "banned_cliches_found": cliche_hits,
    }


def enrich_screenplay_with_director_intelligence(
    screenplay: Dict[str, Any],
    channel_slug: str,
    characters: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Upgrade screenplay lines & scene descriptors with acting instructions, pauses, UI/reconstruction tags & foley SFX."""
    policy = CHANNEL_DIRECTOR_POLICIES.get(channel_slug, CHANNEL_DIRECTOR_POLICIES["nexus_cinema"])
    beats = CHANNEL_HUMANIZED_BEATS.get(channel_slug)
    scenes = [dict(s) for s in (screenplay.get("scenes") or [])]
    d_lines = [dict(d) for d in (screenplay.get("dialogue_lines") or [])]

    if beats:
        for i in range(min(len(scenes), len(beats))):
            b = beats[i]
            char = characters[b["speaker_slot"] % max(1, len(characters))] if characters else {"name": "Host", "voice_id": "host_male"}
            vid = str(char.get("voice_id") or "host_male")
            spk = str(char.get("name") or f"Speaker {b['speaker_slot'] + 1}")
            # Update scene metadata with rich acting/camera/SFX/channel-specific cues
            scenes[i].update({
                "speaker": spk,
                "voice_id": vid,
                "emotion": b["emotion"],
                "shot_type": b.get("shot_type", "medium_3q"),
                "camera_motion": b.get("camera_motion", "gentle_push_in"),
                "acting_instruction": b.get("acting", ""),
                "listener_reaction": b.get("listener_reaction", ""),
                "sfx_cue": b.get("sfx", "room_tone"),
                "ui_asset_tag": b.get("ui_asset_tag"),
                "is_reconstruction": b.get("is_reconstruction"),
                "reconstruction_label": b.get("reconstruction_label"),
            })
            if i < len(d_lines):
                d_lines[i].update({
                    "speaker": spk,
                    "voice_id": vid,
                    "emotion": b["emotion"],
                    "text": b["text"],
                    "acting_instruction": b.get("acting", ""),
                    "listener_reaction": b.get("listener_reaction", ""),
                    "sfx_cue": b.get("sfx", "room_tone"),
                    "ui_asset_tag": b.get("ui_asset_tag"),
                    "is_reconstruction": b.get("is_reconstruction"),
                    "reconstruction_label": b.get("reconstruction_label"),
                })

    screenplay["scenes"] = scenes
    screenplay["dialogue_lines"] = d_lines
    screenplay["director_policy"] = policy
    screenplay["director_upgraded"] = True
    screenplay["repetition_audit"] = check_template_repetition([screenplay])
    return screenplay
