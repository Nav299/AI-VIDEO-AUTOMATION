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
        "archetype": "anthropomorphic_animal_cinema",
        "ambient_bed": "rain_cafe_ambience",
        "color_grade": "warm_amber_teal_film",
        "default_sfx": ["rain_window", "cup_clink", "footsteps", "door_latch"],
        "requires_neural_lipsync": True,
        "requires_anthropomorphic_animals": True,
        "notes": "Anthropomorphic animal cast ONLY across action, romance, comedy, family, adventure & suspense; expressive fur/ear/eye motion and species-appropriate lip sync.",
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
            "acting": "Macaque ears tilt forward nervously; eyes drop from the steaming tea cup to Tara the red fox as soft muzzle speaks cleanly.",
            "listener_reaction": "Tara keeps her fox paws tucked softly along her wool coat cuff, bushy tail resting still, listening quietly with closed snout.",
            "text": "[sigh] Wait... why is your tea cup still warm on this lantern table, Tara?",
        },
        {
            "speaker_slot": 1, "emotion": "empathetic_soft", "shot_type": "reverse_close_up",
            "camera_motion": "steady_handheld_breath", "sfx": "cup_clink",
            "acting": "Fox ears lift gently; natural blink and steady amber eye contact catching tungsten rainlight on auburn fur.",
            "listener_reaction": "Chintu pauses upright in his blue cotton shirt, mouth closed, tufted brow lifting slightly in quiet disbelief.",
            "text": "Because... I turned back through Lantern Alley ten minutes after you ran out.",
        },
        {
            "speaker_slot": 0, "emotion": "reflective_regret", "shot_type": "two_shot_over_table",
            "camera_motion": "subtle_arc_left", "sfx": "rain_window",
            "acting": "Leans forward across the timber cafe booth, bipedal posture dropping gently in regret while fur ripples softly.",
            "listener_reaction": "Tara blinks softly without opening her muzzle, listening in tender stillness.",
            "text": "[sigh] I stood under the market awning... thinking you never wanted another partner.",
        },
        {
            "speaker_slot": 1, "emotion": "warm_honest", "shot_type": "two_shot_over_table",
            "camera_motion": "slow_push_in", "sfx": "room_tone",
            "acting": "Compassionate tail swish behind the tailored trench coat, steady warm gaze as whiskers quiver gently while speaking.",
            "listener_reaction": "Chintu exhales softly through his muzzle, shoulders relaxing.",
            "text": "I never doubted your heart, Chintu. [pause] I hated how silence split us apart.",
        },
        {
            "speaker_slot": 0, "emotion": "hesitation", "shot_type": "close_up_3q",
            "camera_motion": "locked_intimate", "sfx": "door_latch",
            "acting": "Turns his monkey head toward the frosted bamboo cafe door as distant railway steam rolls past, then locks eyes back.",
            "listener_reaction": "Tara watches intently with attentive fox ears, silent and poised.",
            "text": "Then explain why a torn indigo pass from Raja's carriage lies under that saucer...",
        },
        {
            "speaker_slot": 1, "emotion": "concerned", "shot_type": "reverse_close_up",
            "camera_motion": "gentle_dolly_in", "sfx": "paper_turn",
            "acting": "Looks down at the damp ticket in furred paws, voice trembling slightly with authentic snout articulation.",
            "listener_reaction": "Chintu stays completely still on the oak stool, awaiting Tara's truth.",
            "text": "Because the midnight bridge train pulled away while I was tracing... who framed our bazaar.",
        },
        {
            "speaker_slot": 0, "emotion": "determined", "shot_type": "two_shot_cafe_wide",
            "camera_motion": "slow_drift_right", "sfx": "cup_clink",
            "acting": "Extends a paw gently toward the wax-sealed envelope beside the teapot without snatching it.",
            "listener_reaction": "Tara eases her gloved paw back smoothly, calm breathing visible across chestnut shoulder fur.",
            "text": "Don't lock that letter away tonight. [pause] Tell me the truth before dawn breaks.",
        },
        {
            "speaker_slot": 1, "emotion": "vulnerable_tense", "shot_type": "close_up_3q",
            "camera_motion": "micro_push", "sfx": "rain_window",
            "acting": "Ears flatten subtly in grave candor as amber lantern glow catches silver streaks along her fox tail.",
            "listener_reaction": "Chintu listens quietly, snout closed, leaning steadily into stillness.",
            "text": "[whisper] If we open this seal together, Chintu... every guild in Timber Crossing comes looking.",
        },
        {
            "speaker_slot": 0, "emotion": "warm_honest", "shot_type": "two_shot_cafe_wide",
            "camera_motion": "slow_pull_back", "sfx": "footsteps",
            "acting": "Upright heroic resolve replaces hesitation as heavy lion pawsteps echo at the threshold.",
            "listener_reaction": "Tara's tufted ears swivel toward the doorway, jaw still in sudden suspense.",
            "text": "Wait—why is Commander Vikram holding two brass keys with Sheru beside him at this hour?",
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


import re

def _token_ngrams(text: str, n: int = 3) -> set[str]:
    words = re.findall(r"[a-z0-9']+", str(text or "").lower())
    if len(words) < n:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i : i + n]) for i in range(len(words) - n + 1)}


def _infer_sfx_cue(channel_slug: str, text: str, emotion: str, scene_idx: int) -> str:
    low = str(text or "").lower()
    if any(k in low for k in ("rain", "umbrella", "wet", "drizzle", "awning")):
        return "rain_window"
    if any(k in low for k in ("fire", "ember", "hearth", "ash", "kiln", "cook", "roast", "lamp", "torch")):
        return "fire_crackle"
    if any(k in low for k in ("cup", "tea", "coffee", "saucer", "kettle")):
        return "cup_clink"
    if any(k in low for k in ("door", "latch", "suitcase", "lock", "key")):
        return "door_latch"
    if any(k in low for k in ("walk", "step", "platform", "bridge", "trail", "stone", "foot")):
        return "footsteps"
    if any(k in low for k in ("creek", "brook", "water", "river", "stream", "ferry")):
        return "water_brook"
    if any(k in low for k in ("notebook", "paper", "letter", "citation", "evidence", "book", "archive", "record")):
        return "paper_turn"
    if any(k in low for k in ("owl", "bird", "cedar", "forest", "leaf", "meadow", "tree", "clover")):
        return "forest_birds"
    if any(k in low for k in ("ui", "dashboard", "codexa", "virtual teacher", "onnx", "benchmark", "code", "nexus")):
        return "keyboard_ui_click" if scene_idx % 2 == 0 else "ui_whoosh"
    policy = CHANNEL_DIRECTOR_POLICIES.get(channel_slug, CHANNEL_DIRECTOR_POLICIES["nexus_cinema"])
    defaults = policy.get("default_sfx") or ["room_tone"]
    return str(defaults[scene_idx % len(defaults)])


def check_template_repetition(screenplays: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Verify scripts do not repeat identical dialogue openings, cliché lines, or high n-gram overlap across episodes."""
    seen_hooks: set[str] = set()
    duplicates: List[str] = []
    cliche_hits: List[str] = []
    cross_episode_overlaps: List[Dict[str, Any]] = []
    banned_cliches = (
        "in today's video we will explore",
        "welcome back guys to another",
        "like and subscribe right now",
        "once upon a time in a magical forest",
        "check what just shifted here",
        "look closely at",
        "beyond the far ridge of",
        "hold position beside",
    )
    ep_ngrams: List[tuple[str, set[str]]] = []
    for sp in screenplays:
        title = str(sp.get("episode_title") or "unknown")
        lines = sp.get("dialogue_lines") or []
        if lines:
            hook = str(lines[0].get("text") or "").strip().lower()
            h_sig = hashlib.sha1(hook.encode("utf-8")).hexdigest()[:12]
            if h_sig in seen_hooks:
                duplicates.append(title)
            seen_hooks.add(h_sig)
        joined = " ".join(str(ln.get("text") or "") for ln in lines)
        grams = _token_ngrams(joined, n=4)
        for prev_title, prev_grams in ep_ngrams:
            if grams and prev_grams:
                jacc = len(grams & prev_grams) / float(max(1, len(grams | prev_grams)))
                if jacc >= 0.42:
                    cross_episode_overlaps.append({"a": prev_title, "b": title, "jaccard": round(jacc, 3)})
        ep_ngrams.append((title, grams))
        for ln in lines:
            txt = str(ln.get("text") or "").lower()
            for bc in banned_cliches:
                if bc in txt:
                    cliche_hits.append(bc)
    return {
        "anti_repetition_passed": len(duplicates) == 0 and len(cliche_hits) == 0 and len(cross_episode_overlaps) == 0,
        "duplicate_hooks": duplicates,
        "banned_cliches_found": cliche_hits,
        "cross_episode_overlaps": cross_episode_overlaps,
    }


def evaluate_script_audience_readiness(
    screenplay: Dict[str, Any],
    prior_screenplays: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Pre-GPU story engagement gate: verifies opening <3s hook, emotional progression, originality & cliffhanger."""
    lines = screenplay.get("dialogue_lines") or []
    scenes = screenplay.get("scenes") or []
    blockers: List[str] = []
    warnings: List[str] = []

    hook_text = str(screenplay.get("hook") or (lines[0].get("text") if lines else "") or "").strip()
    hook_words = len(hook_text.split())
    has_question_or_stakes = any(tok in hook_text for tok in ("?", "!", "...", "—")) or any(
        w in hook_text.lower() for w in ("why", "what", "how", "nobody", "before", "never", "still", "wait", "missing", "secret", "discovered", "without")
    )
    hook_ok = hook_words >= 5 and has_question_or_stakes and not any(
        c in hook_text.lower() for c in ("welcome back", "in today's video", "subscribe")
    )
    if not hook_ok:
        blockers.append("Weak or generic opening 3-second hook; rewrite first beat with curiosity, stakes, or vivid tension.")

    emotions = {str(d.get("emotion") or "").lower() for d in lines if str(d.get("text") or "").strip()}
    emotional_arc_ok = len(emotions) >= 3
    if not emotional_arc_ok:
        blockers.append(f"Flat emotional delivery ({len(emotions)} emotion states); need varied escalation and payoff.")

    cliffhanger = str(screenplay.get("cliffhanger") or (lines[-1].get("text") if lines else "") or "").strip()
    cliff_ok = len(cliffhanger.split()) >= 5
    if not cliff_ok:
        blockers.append("Missing satisfying ending or next-episode curiosity cliffhanger.")

    combined = [screenplay] + list(prior_screenplays or [])
    rep = check_template_repetition(combined)
    if not rep["anti_repetition_passed"]:
        blockers.append(
            f"Script repetition gate failed: duplicates={rep['duplicate_hooks']}, overlaps={rep['cross_episode_overlaps']}, cliches={rep['banned_cliches_found']}."
        )

    def _has_split_screen(sc: Dict[str, Any]) -> bool:
        st = str(sc.get("shot_type") or "").lower()
        cd = str(sc.get("camera_direction") or "").lower()
        for neg in ("no split-screen", "no split screen", "avoid split-screen", "without split-screen"):
            st = st.replace(neg, "")
            cd = cd.replace(neg, "")
        return bool(re.search(r"\b(split[\s_-]*screen|split)\b", st) or re.search(r"\b(split[\s_-]*screen|split)\b", cd))

    split_screen_count = sum(1 for sc in scenes if _has_split_screen(sc))
    if scenes and split_screen_count > max(1, len(scenes) // 4):
        blockers.append(f"Repetitive split-screen composition ({split_screen_count}/{len(scenes)} scenes); plan proper close-ups, OTS, and establishing shots.")

    return {
        "ready_for_gpu": len(blockers) == 0,
        "hook_ok": hook_ok,
        "emotional_arc_ok": emotional_arc_ok,
        "cliffhanger_ok": cliff_ok,
        "unique_emotion_states": len(emotions),
        "anti_repetition": rep,
        "split_screen_scenes": split_screen_count,
        "blockers": blockers,
        "warnings": warnings,
    }


def enrich_screenplay_with_director_intelligence(
    screenplay: Dict[str, Any],
    channel_slug: str,
    characters: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Upgrade screenplay lines & scene descriptors with acting cues, shot choreography, transitions & foley SFX.

    Preserves populated Episode 1..50 dialogue intact — NEVER overwrites episode-specific lines with Episode 1 text.
    """
    policy = CHANNEL_DIRECTOR_POLICIES.get(channel_slug, CHANNEL_DIRECTOR_POLICIES["nexus_cinema"])
    beats = CHANNEL_HUMANIZED_BEATS.get(channel_slug)
    scenes = [dict(s) for s in (screenplay.get("scenes") or [])]
    d_lines = [dict(d) for d in (screenplay.get("dialogue_lines") or [])]
    ep_num = int(screenplay.get("episode_number") or 1)
    has_existing_dialogue = any(bool(str(d.get("text") or "").strip()) for d in d_lines)

    shot_cycle = [
        ("establishing_wide", "slow_push_in", "f/2.8 environmental establish"),
        ("medium_3q", "gentle_tracking", "f/2.0 crisp subject focus"),
        ("close_up_3q", "micro_push", "f/1.8 shallow eye focus"),
        ("over_the_shoulder", "subtle_arc_left", "f/2.0 spatial geography lock"),
        ("reverse_close_up", "steady_handheld_breath", "f/1.8 reaction intimacy"),
        ("detail_insert", "slow_dolly_in", "f/2.4 tactile prop focus"),
        ("medium_two_shot", "gentle_dolly_right", "f/2.2 character interaction"),
        ("close_up_reaction", "locked_intimate", "f/1.8 silent listener stillness"),
        ("pull_back_horizon", "slow_pull_back", "f/2.8 closing vista"),
    ]
    sources = list(screenplay.get("sources") or screenplay.get("citations") or [])

    if beats and ep_num <= 1 and not has_existing_dialogue:
        for i in range(min(len(scenes), len(beats))):
            b = beats[i]
            char = characters[b["speaker_slot"] % max(1, len(characters))] if characters else {"name": "Host", "voice_id": "host_male"}
            vid = str(char.get("voice_id") or "host_male")
            spk = str(char.get("name") or f"Speaker {b['speaker_slot'] + 1}")
            scenes[i].update({
                "speaker": spk,
                "voice_id": vid,
                "emotion": b["emotion"],
                "shot_type": b.get("shot_type", "medium_3q"),
                "camera_motion": b.get("camera_motion", "gentle_push_in"),
                "acting_instruction": b.get("acting", ""),
                "listener_reaction": b.get("listener_reaction", ""),
                "sfx_cue": b.get("sfx", "room_tone"),
                "transition_out": "soft_dissolve" if i in (0, 5) else ("reaction_cut" if i % 4 == 2 else "hard_cut"),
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
    else:
        n_scenes = len(scenes)
        for i in range(n_scenes):
            sc = scenes[i]
            dl = d_lines[i] if i < len(d_lines) else {}
            txt = str(dl.get("text") or sc.get("narration_text") or "")
            emo = str(dl.get("emotion") or sc.get("emotion") or "warm")
            spk = str(dl.get("speaker_name") or dl.get("speaker") or (characters[i % len(characters)]["name"] if characters else "Host"))
            vid = str(dl.get("voice_id") or (characters[i % len(characters)].get("voice_id") if characters else "host_male"))
            partner = str(characters[(i + 1) % len(characters)]["name"]) if len(characters) > 1 else "Companion"
            shot_t, cam_m, dof = shot_cycle[i % len(shot_cycle)]
            sfx = str(sc.get("sfx_cue") or _infer_sfx_cue(channel_slug, txt, emo, i))
            is_reaction = bool(dl.get("is_reaction_shot") or sc.get("is_reaction_shot") or i % 4 == 3)
            trans_out = (
                "fade_out"
                if i == n_scenes - 1
                else ("j_cut" if channel_slug == "nexus_cinema" and i % 2 == 0 else ("soft_dissolve" if i in (2, 5) else "hard_cut"))
            )
            # Dynamic Origins citation vs reconstruction labeling per episode
            is_recon = sc.get("is_reconstruction")
            recon_label = sc.get("reconstruction_label")
            if channel_slug == "origins_uncovered" and not recon_label:
                is_recon = (i % 2 == 0)
                cite = str(sources[0]) if sources else "Archaeological Stratigraphy & Comparative Records"
                recon_label = (
                    f"HISTORICAL RECONSTRUCTION (ARTISTIC — EP {ep_num})"
                    if is_recon
                    else f"EVIDENCE RECORD: {cite[:46]}"
                )
            ui_tag = sc.get("ui_asset_tag")
            maturity = sc.get("feature_maturity")
            if channel_slug == "knowledgestream_ai":
                ui_tag = ui_tag or f"ep{ep_num:02d}_scene{i+1:02d}"
                maturity = maturity or ("development_stage" if "planned" in txt.lower() else "verified_live")

            acting = sc.get("acting_instruction") or f"{spk} delivers with grounded {emo} pacing and authentic eye focus ({dof})."
            listener = sc.get("listener_reaction") or (
                f"{partner} stays completely still with closed mouth and natural blinking while listening."
                if len(characters) > 1
                else ""
            )
            sc.update({
                "speaker": spk,
                "voice_id": vid,
                "emotion": emo,
                "shot_type": sc.get("shot_type") or shot_t,
                "camera_motion": sc.get("camera_motion") or cam_m,
                "depth_of_field": dof,
                "acting_instruction": acting,
                "listener_reaction": listener,
                "sfx_cue": sfx,
                "transition_out": trans_out,
                "avoid_split_screen": True,
                "ui_asset_tag": ui_tag,
                "feature_maturity": maturity,
                "is_reconstruction": is_recon,
                "reconstruction_label": recon_label,
            })
            if i < len(d_lines):
                d_lines[i].update({
                    "speaker": spk,
                    "voice_id": vid,
                    "emotion": emo,
                    "acting_instruction": acting,
                    "listener_reaction": listener,
                    "sfx_cue": sfx,
                    "transition_out": trans_out,
                    "ui_asset_tag": ui_tag,
                    "feature_maturity": maturity,
                    "is_reconstruction": is_recon,
                    "reconstruction_label": recon_label,
                })

    screenplay["scenes"] = scenes
    screenplay["dialogue_lines"] = d_lines
    screenplay["director_policy"] = policy
    screenplay["director_upgraded"] = True
    screenplay["avoid_split_screen"] = True
    screenplay["repetition_audit"] = check_template_repetition([screenplay])
    screenplay["audience_readiness"] = evaluate_script_audience_readiness(screenplay)
    return screenplay
