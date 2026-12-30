"""Natural Human Voice Engine: pronunciation shaping, emotional acting contours, breath/pauses, blends & A/B benchmarking."""

from __future__ import annotations

import math
import re
import subprocess
import time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


VOICE_ENGINE_EVALUATION_CATALOG: List[Dict[str, Any]] = [
    {
        "engine_id": "kokoro_82m_expressive",
        "model_id": "hexgrad/Kokoro-82M (kokoro-v1.0.int8.onnx)",
        "license": "Apache-2.0",
        "commercial_ok": True,
        "languages": ["en", "hi"],
        "runtime": "Local CPU (ONNX) or GPU",
        "status": "ACTIVE_PRIMARY_EN_HI",
        "notes": "Upgraded with multi-voice latent vector blending, clause breath/hesitation splitting, pronunciation lexicon, and -16 LUFS studio loudness.",
    },
    {
        "engine_id": "chatterbox_mit",
        "model_id": "ResembleAI/chatterbox",
        "license": "MIT",
        "commercial_ok": True,
        "languages": ["en"],
        "runtime": "Kaggle T4 GPU (zero local GPU required)",
        "status": "VERIFIED_GPU_CINEMA_UPGRADE",
        "notes": "MIT expressive emotion synthesis with exaggeration control; strictly paired with synthetic Kokoro character voice prompts (never clones real humans without permission).",
    },
    {
        "engine_id": "chatterbox_turbo_mit",
        "model_id": "ResembleAI/chatterbox-turbo",
        "license": "MIT",
        "commercial_ok": True,
        "languages": ["en"],
        "runtime": "Kaggle T4 GPU",
        "status": "VERIFIED_GPU_PARALINGUISTIC",
        "notes": "Supports native [sigh], [chuckle], and natural breathing cues for NEXUS Cinema dramatic acting.",
    },
    {
        "engine_id": "indic_parler_tts",
        "model_id": "ai4bharat/indic-parler-tts",
        "license": "Apache-2.0",
        "commercial_ok": True,
        "languages": ["en", "te", "hi"],
        "runtime": "Kaggle T4 GPU (~3.5 GB; HF gated:auto)",
        "status": "GATED_REQUIRES_HF_TOKEN",
        "notes": "Requires founder 1-click HuggingFace agreement + HF_TOKEN; falls back cleanly to ungated parler-tts-mini-v1 / Piper / Kokoro when HF_TOKEN is absent.",
    },
    {
        "engine_id": "parler_tts_mini_v1",
        "model_id": "parler-tts/parler-tts-mini-v1",
        "license": "Apache-2.0",
        "commercial_ok": True,
        "languages": ["en"],
        "runtime": "Kaggle T4 GPU (ungated)",
        "status": "BENCHMARKED_GPU_UNGATED",
        "notes": "Prompt-described speaker cadence and emotion baseline cleanly benchmarked on T4.",
    },
    {
        "engine_id": "piper_onnx_indic",
        "model_id": "rhasspy/piper-voices (te_IN-venkatesh-medium, en_US-joe-medium, en_US-ljspeech-medium)",
        "license": "MIT / Public Domain",
        "commercial_ok": True,
        "languages": ["en", "te"],
        "runtime": "Local CPU (ONNX)",
        "status": "ACTIVE_TELUGU_AND_BASELINE",
        "notes": "Primary offline Telugu narrator (`te_IN-venkatesh-medium`) and legacy baseline English comparator.",
    },
    {
        "engine_id": "f5_tts_excluded",
        "model_id": "SWivid/F5-TTS",
        "license": "CC-BY-NC-4.0 (Emilia dataset weights)",
        "commercial_ok": False,
        "languages": ["en"],
        "runtime": "EXCLUDED",
        "status": "EXCLUDED_NONCOMMERCIAL",
        "notes": "Strictly excluded from NEXUS production under commercial licensing policy.",
    },
]

# Recommended commercial voice routing by language + channel archetype
LANGUAGE_CHANNEL_ENGINE_SELECTION: Dict[str, Dict[str, Any]] = {
    "en:cinema_drama": {
        "primary_gpu": "chatterbox_turbo_mit",
        "local_fast": "kokoro_82m_expressive",
        "rationale": "Chatterbox-Turbo MIT delivers real breath/sigh inflection for emotional scenes; Kokoro vector blends anchor fast local turns.",
    },
    "en:tech_presenter": {
        "primary_gpu": "kokoro_82m_expressive",
        "local_fast": "kokoro_82m_expressive",
        "rationale": "Crisp articulation, exact technical lexicon pronunciation, zero metallic gate.",
    },
    "en:documentary": {
        "primary_gpu": "kokoro_82m_expressive",
        "local_fast": "kokoro_82m_expressive",
        "rationale": "Measured documentary weight using bm_george + am_fenrir weighted blend with studio early reflections.",
    },
    "en:animated_fable": {
        "primary_gpu": "chatterbox_mit",
        "local_fast": "kokoro_82m_expressive",
        "rationale": "Expressive warmth for animal dialogue with distinct character pitch/timbre separation.",
    },
    "en:cinema_narrator": {
        "primary_gpu": "kokoro_82m_expressive",
        "local_fast": "kokoro_82m_expressive",
        "rationale": "Timeless narrator voice with bm_george + am_fenrir blend for Origins Uncovered.",
    },
    "en:historical_expert": {
        "primary_gpu": "kokoro_82m_expressive",
        "local_fast": "kokoro_82m_expressive",
        "rationale": "Authoritative expert voices with clear articulation for historical content.",
    },
    "hi:all": {
        "primary_gpu": "kokoro_82m_expressive",
        "local_fast": "kokoro_82m_expressive",
        "rationale": "Native offline Kokoro v1.0 Hindi (`lang='hi'`, hf_alpha/hm_omega) with Apache-2.0 commercial clearance; upgradeable to Indic-Parler-TTS when HF_TOKEN is configured.",
    },
    "te:all": {
        "primary_gpu": "piper_onnx_indic",
        "local_fast": "piper_onnx_indic",
        "rationale": "Offline Piper te_IN-venkatesh-medium (MIT/Public Domain) with room-tone + studio warmth shaping; upgradeable to Indic-Parler-TTS when HF_TOKEN is configured.",
    },
}

PRONUNCIATION_LEXICON: Dict[str, str] = {
    "NEXUS": "Necks-us",
    "Nexus": "Necks-us",
    "Codexa": "Co-deksa",
    "Virtual Teacher": "Virtual Teacher",
    "SCERT": "S C E R T",
    "ONNX": "on-icks",
    "OAuth": "oh-auth",
    "Kokoro": "Ko-ko-ro",
    "Wonderwerk": "Von-der-verk",
    "Qesem": "Kes-sem",
    "Gesher Benot Yaakov": "Gesh-er Ben-oat Yah-kov",
    "Berna": "Ber-nah",
    "LatentSync": "Lay-tent Sync",
    "MuseTalk": "Muse Talk",
    "Chatterbox": "Chatter-box",
    "RealVisXL": "Real-Vis X L",
    "Wan2.2": "Wan two point two",
    "FFmpeg": "F F mpeg",
    "SHA-256": "shah two fifty six",
    "APIs": "A P I s",
    "UI": "U I",
    "GPU": "G P U",
    "VRAM": "V ram",
    "LUFS": "luffs",
    "PNAS": "P N A S",
    "FTIR": "F T I R",
    "Tiki": "Tee-kee",
    "Meera": "Mee-rah",
    "Kabir": "Ka-beer",
    "Rajan": "Rah-jan",
    "Mohenjo-Daro": "Mo-hen-jo Dah-ro",
    "Lascaux": "Lass-ko",
    "Lydian": "Lid-ee-an",
    "Antikythera": "An-tee-kih-theer-ah",
    "Arjun": "Ar-jun",
    "Priya": "Pree-ya",
    "Rohit": "Ro-hit",
    "Kavya": "Kav-ya",
    "Ananya": "A-nan-ya",
    "Vivek": "Vi-vek",
    "Rafiki": "Ra-fee-kee",
    "Kito": "Kee-to",
    "Zuri": "Zoo-ree",
    "Mara": "Mah-rah",
    "Jabari": "Ja-bar-ee",
    "Nala": "Nah-lah",
    "Alex Chen": "Alex Chen",
    "Maya Patel": "My-ya Pa-tel",
    "Sarah Chen": "Sair-ah Chen",
    "Jordan Rivera": "Jordan Riv-air-ah",
    "Arjun Krishnan": "Ar-jun Krish-nan",
    "Sarah Mitchell": "Sair-ah Mitch-ell",
    "James Okafor": "James Oh-ka-for",
    "Elena Vasquez": "E-lay-na Vas-kez",
}

EMOTION_PROSODY_PROFILES: Dict[str, Dict[str, Any]] = {
    "whisper": {"speed": 0.85, "gain": 0.72, "pause_scale": 1.35, "breath_gain": 0.045, "air_boost": True},
    "sad": {"speed": 0.89, "gain": 0.90, "pause_scale": 1.35, "breath_gain": 0.036, "air_boost": False},
    "vulnerable_tense": {"speed": 0.91, "gain": 0.92, "pause_scale": 1.30, "breath_gain": 0.038, "air_boost": False},
    "empathetic_soft": {"speed": 0.92, "gain": 0.93, "pause_scale": 1.25, "breath_gain": 0.032, "air_boost": True},
    "reflective_regret": {"speed": 0.90, "gain": 0.92, "pause_scale": 1.35, "breath_gain": 0.038, "air_boost": False},
    "warm_honest": {"speed": 0.94, "gain": 0.96, "pause_scale": 1.15, "breath_gain": 0.025, "air_boost": False},
    "hesitation": {"speed": 0.88, "gain": 0.89, "pause_scale": 1.45, "breath_gain": 0.040, "air_boost": True},
    "worried": {"speed": 0.93, "gain": 0.94, "pause_scale": 1.20, "breath_gain": 0.032, "air_boost": False},
    "concerned": {"speed": 0.94, "gain": 0.95, "pause_scale": 1.15, "breath_gain": 0.026, "air_boost": False},
    "angry": {"speed": 1.03, "gain": 1.04, "pause_scale": 0.85, "breath_gain": 0.030, "air_boost": False},
    "tense": {"speed": 0.98, "gain": 1.00, "pause_scale": 1.05, "breath_gain": 0.028, "air_boost": False},
    "excited": {"speed": 1.04, "gain": 1.02, "pause_scale": 0.85, "breath_gain": 0.024, "air_boost": False},
    "happy": {"speed": 1.01, "gain": 1.00, "pause_scale": 0.95, "breath_gain": 0.022, "air_boost": False},
    "curious": {"speed": 0.97, "gain": 0.98, "pause_scale": 1.05, "breath_gain": 0.022, "air_boost": False},
    "determined": {"speed": 0.99, "gain": 1.00, "pause_scale": 0.95, "breath_gain": 0.020, "air_boost": False},
    "warm": {"speed": 0.96, "gain": 0.98, "pause_scale": 1.05, "breath_gain": 0.022, "air_boost": False},

    "yearning": {"speed": 0.92, "gain": 0.94, "pause_scale": 1.30, "breath_gain": 0.035, "air_boost": True},
    "longing": {"speed": 0.90, "gain": 0.93, "pause_scale": 1.35, "breath_gain": 0.038, "air_boost": True},
    "hopeful_nervous": {"speed": 0.96, "gain": 0.96, "pause_scale": 1.20, "breath_gain": 0.028, "air_boost": True},
    "contemplative": {"speed": 0.93, "gain": 0.96, "pause_scale": 1.25, "breath_gain": 0.030, "air_boost": False},
    "playful_knowing": {"speed": 1.00, "gain": 1.00, "pause_scale": 0.95, "breath_gain": 0.022, "air_boost": False},
    "wounded_hopeful": {"speed": 0.88, "gain": 0.92, "pause_scale": 1.40, "breath_gain": 0.040, "air_boost": True},
    "stern_dutiful": {"speed": 0.96, "gain": 1.00, "pause_scale": 0.95, "breath_gain": 0.020, "air_boost": False},
    "determined_loving": {"speed": 0.95, "gain": 0.97, "pause_scale": 1.10, "breath_gain": 0.024, "air_boost": False},
    "patient_knowing": {"speed": 0.90, "gain": 0.95, "pause_scale": 1.30, "breath_gain": 0.032, "air_boost": True},
    "cautiously_confident": {"speed": 0.97, "gain": 0.98, "pause_scale": 1.05, "breath_gain": 0.022, "air_boost": False},
    "conflicted": {"speed": 0.94, "gain": 0.96, "pause_scale": 1.20, "breath_gain": 0.028, "air_boost": False},
    "peaceful_self_aware": {"speed": 0.93, "gain": 0.97, "pause_scale": 1.15, "breath_gain": 0.024, "air_boost": False},
    "certain_vulnerable": {"speed": 0.92, "gain": 0.94, "pause_scale": 1.25, "breath_gain": 0.030, "air_boost": True},
    "ready_open": {"speed": 0.96, "gain": 0.98, "pause_scale": 1.10, "breath_gain": 0.024, "air_boost": False},
    "focused_yearning": {"speed": 0.93, "gain": 0.96, "pause_scale": 1.20, "breath_gain": 0.028, "air_boost": True},
    "independent_missing": {"speed": 0.95, "gain": 0.97, "pause_scale": 1.15, "breath_gain": 0.026, "air_boost": False},
    "disillusioned_realizing": {"speed": 0.90, "gain": 0.93, "pause_scale": 1.30, "breath_gain": 0.034, "air_boost": False},
    "confident_clear": {"speed": 0.97, "gain": 0.99, "pause_scale": 1.00, "breath_gain": 0.020, "air_boost": False},
    "energetic": {"speed": 1.02, "gain": 1.00, "pause_scale": 0.90, "breath_gain": 0.020, "air_boost": False},
    "cheerful": {"speed": 1.01, "gain": 1.00, "pause_scale": 0.95, "breath_gain": 0.022, "air_boost": False},
    "grief_comfort": {"speed": 0.85, "gain": 0.90, "pause_scale": 1.50, "breath_gain": 0.045, "air_boost": True},
    "engaged_listening": {"speed": 0.95, "gain": 0.97, "pause_scale": 1.10, "breath_gain": 0.024, "air_boost": True},
    "genuine_interest": {"speed": 0.96, "gain": 0.98, "pause_scale": 1.05, "breath_gain": 0.022, "air_boost": True},
    "passionate_speaking": {"speed": 1.00, "gain": 1.00, "pause_scale": 0.95, "breath_gain": 0.020, "air_boost": False},
}

KOKORO_CHARACTER_BLENDS: Dict[str, List[Tuple[str, float]]] = {
    "kabir": [("am_michael", 0.65), ("am_onyx", 0.35)],
    "kokoro_drama_male": [("am_michael", 0.65), ("am_onyx", 0.35)],
    "meera": [("bf_emma", 0.60), ("af_heart", 0.40)],
    "kokoro_drama_female": [("bf_emma", 0.60), ("af_heart", 0.40)],
    "host_male": [("am_adam", 0.72), ("bm_george", 0.28)],
    "kokoro_host_male": [("am_adam", 0.72), ("bm_george", 0.28)],
    "scientist_female": [("af_bella", 0.65), ("bf_alice", 0.35)],
    "kokoro_scientist_female": [("af_bella", 0.65), ("bf_alice", 0.35)],
    "elder_wise": [("bm_george", 0.75), ("am_fenrir", 0.25)],
    "kokoro_elder_wise": [("bm_george", 0.75), ("am_fenrir", 0.25)],
    "narrator_warm": [("af_bella", 0.60), ("af_sarah", 0.40)],
    "companion_bright": [("af_sky", 0.65), ("af_nova", 0.35)],
    "hero_male": [("am_puck", 0.65), ("am_liam", 0.35)],
    "hero_female": [("bf_emma", 0.55), ("af_heart", 0.45)],
    "tiki": [("af_sky", 0.65), ("af_nova", 0.35)],
    "leo": [("am_puck", 0.65), ("am_liam", 0.35)],
    "rajan": [("am_michael", 0.60), ("bm_george", 0.40)],
    "hindi_male": [("hm_omega", 0.75), ("hm_psi", 0.25)],
    "hindi_female": [("hf_alpha", 0.65), ("hf_beta", 0.35)],

    "arjun": [("am_puck", 0.55), ("am_liam", 0.30), ("am_michael", 0.15)],
    "priya": [("bf_emma", 0.55), ("af_heart", 0.30), ("af_bella", 0.15)],
    "rohit": [("am_puck", 0.70), ("am_adam", 0.30)],
    "kavya": [("af_sky", 0.60), ("af_nova", 0.25), ("af_sarah", 0.15)],
    "ananya": [("af_heart", 0.65), ("bf_emma", 0.35)],
    "vivek": [("am_michael", 0.60), ("am_onyx", 0.40)],
    "rafiki": [("bm_george", 0.70), ("am_fenrir", 0.30)],
    "kito": [("am_onyx", 0.65), ("bm_george", 0.35)],
    "zuri": [("af_bella", 0.60), ("bf_alice", 0.40)],
    "mara": [("af_heart", 0.55), ("af_sarah", 0.45)],

    "alex_chen": [("am_adam", 0.70), ("am_puck", 0.30)],
    "maya_patel": [("af_bella", 0.65), ("bf_alice", 0.35)],
    "dr_sarah_chen": [("af_bella", 0.55), ("af_sarah", 0.45)],
    "jordan_rivera": [("am_puck", 0.60), ("am_adam", 0.40)],
    "founder_arjun": [("am_michael", 0.60), ("bm_george", 0.40)],

    "narrator_timeless": [("bm_george", 0.65), ("am_fenrir", 0.35)],
    "dr_sarah_mitchell": [("af_bella", 0.60), ("af_sarah", 0.40)],
    "dr_james_okafor": [("am_michael", 0.55), ("am_adam", 0.45)],
    "dr_elena_vasquez": [("af_heart", 0.60), ("bf_emma", 0.40)],
    "expert_female_field": [("af_bella", 0.65), ("af_sarah", 0.35)],
    "expert_male_warm": [("am_michael", 0.55), ("am_adam", 0.45)],
    "expert_female_authoritative": [("af_heart", 0.60), ("bf_emma", 0.40)],
    "host_professional": [("am_adam", 0.72), ("bm_george", 0.28)],
    "expert_female": [("af_bella", 0.65), ("bf_alice", 0.35)],
    "expert_female_warm": [("af_bella", 0.55), ("af_sarah", 0.45)],
    "companion_male": [("am_puck", 0.70), ("am_adam", 0.30)],
    "companion_female": [("af_sky", 0.65), ("af_nova", 0.35)],
    "authority_male": [("am_onyx", 0.70), ("bm_george", 0.30)],
    "mentor_elder": [("bm_george", 0.75), ("am_fenrir", 0.25)],
    "leader_male": [("am_michael", 0.60), ("bm_george", 0.40)],
    "creative_male": [("am_puck", 0.60), ("am_adam", 0.40)],

    # KnowledgeStream AI — AI presenter (explicitly synthetic, never an invented employee)
    "ks_presenter": [("am_adam", 0.65), ("bm_george", 0.35)],
    "virtual_teacher": [("af_bella", 0.60), ("af_sarah", 0.40)],
    "codexa_student": [("am_liam", 0.60), ("am_puck", 0.40)],

    # ASTRA - The Awakening (original superhero fantasy pilot, NEXUS Cinema)
    "aarav": [("am_liam", 0.60), ("am_adam", 0.40)],
    "kaelith": [("bf_isabella", 0.60), ("ef_dora", 0.40)],
    # Benchmark drama leads (realistic human drama, samples A-E)
    "adi": [("am_puck", 0.60), ("am_liam", 0.40)],
    "meera": [("af_sarah", 0.55), ("af_bella", 0.45)],
}


def normalize_pronunciation(text: str, language: str = "en") -> str:
    """Apply natural pronunciation substitutions cleanly for English; preserve native Hindi/Telugu script tokens."""
    cleaned = str(text or "").strip()
    if (language or "en").lower().startswith("en"):
        for term, spoken in PRONUNCIATION_LEXICON.items():
            cleaned = re.sub(rf"\b{re.escape(term)}\b", spoken, cleaned)
    # Normalize unicode ellipsis and em-dash spacing for natural breath phrasing
    cleaned = cleaned.replace("—", ", ").replace("–", ", ").replace("...", ", ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def split_acting_clauses(text: str, language: str = "en") -> List[Dict[str, Any]]:
    """Split text with stage markers ([sigh], [pause], [breath], [whisper], ...) into acting segments."""
    raw = str(text or "").strip()
    if not raw:
        return [{"text": "", "pre_breath": False, "pause_after_s": 0.12, "cue": "neutral"}]

    # Tokenize stage markers while keeping punctuation pauses intact
    pattern = re.compile(r"(\[(?:sigh|breath|pause|whisper|hesitate|laugh)\])", re.IGNORECASE)
    parts = pattern.split(raw)
    segments: List[Dict[str, Any]] = []
    pending_breath = False
    pending_cue = "neutral"
    pending_pause = 0.0

    for part in parts:
        tok = part.strip()
        if not tok:
            continue
        low = tok.lower()
        if low in {"[sigh]", "[breath]"}:
            pending_breath = True
            pending_pause = max(pending_pause, 0.16)
            continue
        if low in {"[pause]", "[hesitate]"}:
            pending_pause = max(pending_pause, 0.28)
            continue
        if low == "[whisper]":
            pending_cue = "whisper"
            continue
        if low == "[laugh]":
            pending_breath = True
            continue

        # Further split long dramatic sentences on '...' or '--' so timing breathes
        sub_clauses = [s.strip() for s in re.split(r"(?<=\.\.\.)\s+|\s+—\s+", tok) if s.strip()]
        for idx, cl in enumerate(sub_clauses):
            spoken = normalize_pronunciation(cl, language=language)
            if not spoken:
                continue
            has_ellipsis = "..." in cl or cl.endswith("?")
            pause_after = 0.22 if idx < len(sub_clauses) - 1 else (0.18 if has_ellipsis else 0.12)
            segments.append({
                "text": spoken,
                "pre_breath": pending_breath or (idx > 0 and "..." in sub_clauses[idx - 1]),
                "pause_after_s": pause_after + pending_pause,
                "cue": pending_cue,
            })
            pending_breath = False
            pending_pause = 0.0

    return segments or [{"text": normalize_pronunciation(raw, language=language), "pre_breath": False, "pause_after_s": 0.14, "cue": "neutral"}]


def _organic_breath_sample(sr: int, dur_s: float, amplitude: float, seed: int = 7) -> np.ndarray:
    """Subtle low-pass studio breath air gap without harsh white-noise static hiss."""
    n = max(16, int(sr * dur_s))
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(n)
    acc1 = 0.0
    acc2 = 0.0
    out = np.empty(n, dtype=np.float64)
    for i in range(n):
        acc1 = 0.96 * acc1 + 0.04 * white[i]
        acc2 = 0.95 * acc2 + 0.05 * acc1
        out[i] = acc2
    out /= max(float(np.max(np.abs(out))), 1e-6)
    t = np.linspace(0.0, 1.0, n, endpoint=False)
    env = (np.sin(math.pi * t) ** 1.6)
    safe_amp = min(0.0055, float(amplitude) * 0.14)
    return safe_amp * env * out


def _studio_room_tone(sr: int, n_samples: int, level: float = 0.0045, seed: int = 19) -> np.ndarray:
    """Gentle warm room air replacing dead digital 0.000 zeroes between utterances."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(n_samples)
    out = np.empty(n_samples, dtype=np.float64)
    acc = 0.0
    for i in range(n_samples):
        acc = 0.94 * acc + 0.06 * white[i]
        out[i] = acc
    out /= max(float(np.max(np.abs(out))), 1e-6)
    return level * out


def apply_human_acoustics_and_loudness(
    samples: np.ndarray,
    sr: int,
    emotion: str = "warm",
    target_lufs: float = -16.0,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Shape warmth/air, eliminate digital zero silence via soft room tone, add subtle studio reflections & soft limit."""
    arr = np.asarray(samples, dtype=np.float64).flatten()
    if len(arr) < 16:
        return arr, {"peak_dbfs": -99.0, "rms_dbfs": -99.0, "room_tone_applied": False}

    # DC offset removal
    arr = arr - float(np.mean(arr))

    # Gentle early room reflections (makes dry ONNX speech sit inside a physical cafe/studio space)
    tap1 = int(0.007 * sr)
    tap2 = int(0.015 * sr)
    wet = arr.copy()
    if len(arr) > tap2 + 8:
        wet[tap1:] += 0.055 * arr[:-tap1]
        wet[tap2:] += 0.028 * arr[:-tap2]

    # Subtle air shelf boost via smoothed difference blend for whisper/intimate emotions
    prof = EMOTION_PROSODY_PROFILES.get((emotion or "warm").lower(), EMOTION_PROSODY_PROFILES["warm"])
    if prof.get("air_boost"):
        sm = np.convolve(wet, np.array([0.25, 0.5, 0.25]), mode="same")
        hf = wet - sm
        wet = wet + 0.14 * hf

    # Normalize speech level cleanly & fold organic room-tone under silences
    rms = float(np.sqrt(np.mean(wet**2) + 1e-12))
    # Map target -16 LUFS roughly to -18.5 dBFS dialogue RMS before true-peak soft clip
    target_rms = 10.0 ** ((target_lufs - 2.5) / 20.0)
    scale = min(6.0, target_rms / max(rms, 1e-5)) * float(prof.get("gain", 1.0))
    wet = wet * scale

    # Soft tanh saturation guard + true-peak ceiling at -1.4 dBFS
    wet = np.tanh(wet / 0.92) * 0.85

    # Inject subtle room air floor (-46 dB) so zero samples are unnatural digital zero!
    wet = wet + _studio_room_tone(sr, len(wet), level=0.0042)
    wet = np.clip(wet, -0.94, 0.94)

    rms_final = float(np.sqrt(np.mean(wet**2) + 1e-12))
    peak_final = float(np.max(np.abs(wet)) + 1e-12)
    return wet, {
        "rms_dbfs": round(20.0 * math.log10(rms_final), 2),
        "peak_dbfs": round(20.0 * math.log10(peak_final), 2),
        "crest_factor_db": round(20.0 * math.log10(peak_final / rms_final), 2),
        "room_tone_applied": True,
    }


def write_pcm16_wav(path: Path, samples: np.ndarray, sr: int) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.clip(np.asarray(samples, dtype=np.float64).flatten(), -1.0, 1.0)
    pcm = (arr * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm.tobytes())
    return round(len(pcm) / float(sr), 3)


def normalize_wav_ffmpeg_loudnorm(wav_path: Path, target_lufs: float = -16.0, target_sr: int = 24000) -> bool:
    """Apply EBU R128 loudnorm in-place via FFmpeg so dialogue matches broadcast streaming loudness."""
    if not wav_path.exists():
        return False
    tmp = wav_path.with_suffix(".norm.wav")
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-i", str(wav_path),
        "-af", f"highpass=f=70,loudnorm=I={target_lufs}:TP=-1.5:LRA=7",
        "-ar", str(target_sr), "-ac", "1", "-c:a", "pcm_s16le", str(tmp),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if res.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
        tmp.replace(wav_path)
        return True
    if tmp.exists():
        tmp.unlink(missing_ok=True)
    return False


def resolve_kokoro_blended_voice(kokoro_obj: Any, voice_key_or_name: str) -> Any:
    """Resolve weighted multi-voice vector blend in Kokoro v1.0 for distinct character timbres."""
    raw = str(voice_key_or_name or "narrator_warm").strip()
    blend_spec = KOKORO_CHARACTER_BLENDS.get(raw)
    if not blend_spec:
        # Try direct Kokoro voice name (e.g. 'am_michael', 'bf_emma', 'hf_alpha')
        try:
            return kokoro_obj.get_voice_style(raw)
        except Exception:
            fallback_v = "am_michael" if "male" in raw.lower() and "female" not in raw.lower() else "af_heart"
            try:
                return kokoro_obj.get_voice_style(fallback_v)
            except Exception:
                return fallback_v
    acc = None
    total_w = 0.0
    for vname, weight in blend_spec:
        try:
            vec = np.asarray(kokoro_obj.get_voice_style(vname), dtype=np.float32)
            acc = vec * weight if acc is None else (acc + vec * weight)
            total_w += weight
        except Exception:
            continue
    if acc is not None and total_w > 0:
        return acc / total_w
    try:
        return kokoro_obj.get_voice_style("af_heart")
    except Exception:
        return "af_heart"


def synthesize_expressive_kokoro_turn(
    kokoro_obj: Any,
    text: str,
    voice_key: str,
    emotion: str,
    output_wav: Path,
    language: str = "en",
) -> Dict[str, Any]:
    """Synthesize a human-paced turn via Kokoro-82M vector blend + breathing/pauses + studio acoustics."""
    t0 = time.perf_counter()
    prof = EMOTION_PROSODY_PROFILES.get((emotion or "warm").lower(), EMOTION_PROSODY_PROFILES["warm"])
    lang_low = (language or "en").strip().lower()
    kokoro_lang_map = {
        "hi": "hi",
        "es": "es",
        "fr": "fr-fr",
        "fr-fr": "fr-fr",
        "it": "it",
        "pt": "pt-br",
        "pt-br": "pt-br",
        "ja": "ja",
        "zh": "cmn",
        "cmn": "cmn",
    }
    if lang_low in kokoro_lang_map:
        kokoro_lang = kokoro_lang_map[lang_low]
    elif voice_key == "elder_wise":
        kokoro_lang = "en-gb"
    else:
        kokoro_lang = "en-us"
    voice_style = resolve_kokoro_blended_voice(kokoro_obj, voice_key)

    segments = split_acting_clauses(text, language=language)
    chunks: List[np.ndarray] = []
    sr_out = 24000
    base_speed = float(prof["speed"])
    pause_scale = float(prof["pause_scale"])
    breath_amp = float(prof["breath_gain"])

    # Gentle natural 60ms room-tone pre-roll instead of artificial forced noise burst
    chunks.append(np.zeros(int(sr_out * 0.06), dtype=np.float64))

    for idx, seg in enumerate(segments):
        seg_txt = str(seg.get("text") or "").strip()
        if not re.search(r"[A-Za-z0-9\u0900-\u097F\u0C00-\u0C7F\u0400-\u04FF\u0600-\u06FF\u3040-\u30FF\u4E00-\u9FFF]", seg_txt):
            chunks.append(np.zeros(int(sr_out * 0.35), dtype=np.float64))
            continue
        if seg.get("pre_breath"):
            chunks.append(_organic_breath_sample(sr_out, 0.20, breath_amp * 1.15, seed=23 + idx))
        seg_speed = base_speed * (0.90 if seg.get("cue") == "whisper" else 1.0)
        try:
            audio_np, sr_out = kokoro_obj.create(seg_txt, voice=voice_style, speed=seg_speed, lang=kokoro_lang)
            chunks.append(np.asarray(audio_np, dtype=np.float64).flatten())
        except ValueError:
            chunks.append(np.zeros(int(sr_out * 0.35), dtype=np.float64))
        gap_s = max(0.06, float(seg.get("pause_after_s", 0.12)) * pause_scale)
        chunks.append(np.zeros(int(sr_out * gap_s), dtype=np.float64))

    combined = np.concatenate(chunks)
    eff_emo = "whisper" if any(s.get("cue") == "whisper" for s in segments) else emotion
    polished, dsp_stats = apply_human_acoustics_and_loudness(combined, sr_out, emotion=eff_emo)
    dur_s = write_pcm16_wav(output_wav, polished, sr_out)
    normalize_wav_ffmpeg_loudnorm(output_wav, target_lufs=-16.0, target_sr=sr_out)
    gen_s = round(time.perf_counter() - t0, 3)

    return {
        "output_wav": str(output_wav),
        "provider_name": "kokoro_onnx_expressive",
        "model_id": "hexgrad/Kokoro-82M",
        "license": "Apache-2.0",
        "commercial_ok": True,
        "language": language,
        "voice_key": voice_key,
        "emotion": emotion,
        "duration_seconds": dur_s,
        "generation_time_seconds": gen_s,
        "clauses_synthesized": len(segments),
        "dsp_stats": dsp_stats,
    }


def analyze_audio_realism_metrics(wav_path: Path) -> Dict[str, Any]:
    """Measure zero-gate silence ratio, RMS dBFS, crest factor, breath hiss & listening clarity grade of a WAV."""
    if not wav_path.exists():
        return {"exists": False, "path": str(wav_path)}
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32767.0
    n = len(x)
    if n < 10:
        return {"exists": True, "path": str(wav_path), "duration_s": 0.0}
    dc_offset = round(float(np.mean(x)), 5)
    rms = float(np.sqrt(np.mean(x**2) + 1e-12))
    peak = float(np.max(np.abs(x)) + 1e-12)
    zero_silence_ratio = round(float(np.mean(np.abs(x) < 1e-4)), 4)
    clip_r = round(float(np.mean(np.abs(x) >= 0.99)), 5)

    # Check natural acoustic dynamics & high-freq hiss in quiet pauses
    dx = np.diff(x)
    zcr = float(np.mean(np.diff(np.signbit(x)))) if n > 2 else 0.0
    quiet_mask = np.abs(x[:-1]) < 0.015
    quiet_hf = float(np.mean(np.abs(dx[quiet_mask]))) if np.any(quiet_mask) else 0.0
    breath_hiss_ratio = round(min(1.0, quiet_hf / 0.015), 4)
    rms_db = round(20.0 * math.log10(rms), 2)
    listening_clarity_grade = (
        "clear_human_grade"
        if clip_r <= 0.001 and zero_silence_ratio <= 0.12 and -26.0 <= rms_db <= -10.0 and breath_hiss_ratio <= 0.45
        else "needs_listening_review"
    )
    return {
        "exists": True,
        "path": str(wav_path),
        "sample_rate": sr,
        "duration_s": round(n / float(sr), 3),
        "rms_dbfs": rms_db,
        "peak_dbfs": round(20.0 * math.log10(peak), 2),
        "crest_factor_db": round(20.0 * math.log10(peak / rms), 2),
        "dc_offset": dc_offset,
        "zero_crossing_rate": round(zcr, 4),
        "dead_digital_silence_ratio": zero_silence_ratio,
        "breath_hiss_ratio": breath_hiss_ratio,
        "clipping_ratio": clip_r,
        "listening_clarity_grade": listening_clarity_grade,
    }


def analyze_multi_turn_dialogue_consistency(turn_wav_paths: List[Path]) -> Dict[str, Any]:
    """Verify multi-speaker dialogue turns maintain consistent conversational volume without wild loudness swings."""
    rms_values: List[float] = []
    details: List[Dict[str, Any]] = []
    for p in turn_wav_paths:
        m = analyze_audio_realism_metrics(p)
        if m.get("exists") and m.get("rms_dbfs") is not None:
            r = float(m["rms_dbfs"])
            rms_values.append(r)
            details.append({"file": p.name, "rms_dbfs": r, "grade": m.get("listening_clarity_grade")})
    if len(rms_values) < 2:
        return {"checked": len(rms_values) == 1, "consistent": True, "spread_db": 0.0, "turns": details}
    spread = round(float(max(rms_values) - min(rms_values)), 2)
    return {
        "checked": True,
        "consistent": spread <= 5.5,
        "spread_db": spread,
        "mean_rms_dbfs": round(float(np.mean(rms_values)), 2),
        "turns": details,
    }


def build_before_after_voice_comparison(
    output_dir: Path,
    piper_model_path: Path,
    kokoro_model_path: Path,
    kokoro_voices_path: Path,
    turns: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Generate identical dialogue samples with Legacy Piper Baseline vs Upgraded Human Kokoro Engine for direct listening."""
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    from kokoro_onnx import Kokoro

    output_dir.mkdir(parents=True, exist_ok=True)
    dialogue = turns or [
        {"speaker": "kabir", "voice_key": "kabir", "emotion": "vulnerable_tense", "text": "[sigh] Wait... why is your coffee still warm on this table, Meera?"},
        {"speaker": "meera", "voice_key": "meera", "emotion": "empathetic_soft", "text": "Because... I came back ten minutes after you walked out."},
    ]

    piper_v = PiperVoice.load(str(piper_model_path))
    kokoro = Kokoro(str(kokoro_model_path), str(kokoro_voices_path))

    # 1. BEFORE (Baseline robotic raw Piper synthesis + hard digital zero gap)
    t0 = time.perf_counter()
    before_chunks: List[np.ndarray] = []
    sr_b = 22050
    for idx, tr in enumerate(dialogue, start=1):
        p_wav = output_dir / f"before_line_{idx:02d}.wav"
        plain = re.sub(r"\[[^\]]+\]", "", tr["text"]).strip()
        with wave.open(str(p_wav), "wb") as wf:
            piper_v.synthesize_wav(plain, wf, syn_config=SynthesisConfig(length_scale=1.0, noise_scale=0.5, noise_w_scale=0.7))
        with wave.open(str(p_wav), "rb") as wf:
            sr_b = wf.getframerate()
            arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32767.0
        before_chunks.append(arr)
        before_chunks.append(np.zeros(int(sr_b * 0.25), dtype=np.float64))
    before_master = output_dir / "before_baseline_piper.wav"
    write_pcm16_wav(before_master, np.concatenate(before_chunks), sr_b)
    before_gen_s = round(time.perf_counter() - t0, 3)

    # 2. AFTER (Upgraded expressive blended Kokoro + breath/pauses + studio reflections + -16 LUFS)
    t1 = time.perf_counter()
    after_chunks: List[np.ndarray] = []
    sr_a = 24000
    for idx, tr in enumerate(dialogue, start=1):
        a_wav = output_dir / f"after_line_{idx:02d}.wav"
        synthesize_expressive_kokoro_turn(
            kokoro, tr["text"], tr["voice_key"], tr["emotion"], a_wav, language="en"
        )
        with wave.open(str(a_wav), "rb") as wf:
            sr_a = wf.getframerate()
            arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32767.0
        after_chunks.append(arr)
        # Tight, natural 140ms conversational breath transition with organic room air
        after_chunks.append(_studio_room_tone(sr_a, int(sr_a * 0.14), level=0.0042))
    after_master = output_dir / "after_upgraded_kokoro_expressive.wav"
    write_pcm16_wav(after_master, np.concatenate(after_chunks), sr_a)
    normalize_wav_ffmpeg_loudnorm(after_master, target_lufs=-16.0, target_sr=sr_a)
    after_gen_s = round(time.perf_counter() - t1, 3)

    return {
        "comparison_id": "voice_before_vs_after_nexus_cinema",
        "before_baseline": {
            "engine": "piper_tts_onnx (raw legacy baseline)",
            "model_id": piper_model_path.stem,
            "license": "GPL-3.0 + Public Domain",
            "generation_s": before_gen_s,
            "metrics": analyze_audio_realism_metrics(before_master),
        },
        "after_upgraded": {
            "engine": "kokoro_82m_expressive (vector blends + breath + room tone + -16 LUFS)",
            "model_id": "hexgrad/Kokoro-82M (kokoro-v1.0.int8.onnx)",
            "license": "Apache-2.0",
            "generation_s": after_gen_s,
            "metrics": analyze_audio_realism_metrics(after_master),
        },
        "turns": dialogue,
    }
