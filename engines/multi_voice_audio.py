"""Multi-speaker commercial-safe Piper ONNX audio engine, Telugu/English synthesis, mixing & lip-sync audit."""

from __future__ import annotations

import math
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from backend.config import ROOT_DIR
from engines.audio_engines import _write_wav, read_wav_duration
from engines.lipsync_engine import PhonemeLipSyncEngine


PIPER_WEIGHTS_DIR = ROOT_DIR / "models" / "weights" / "piper"
KOKORO_WEIGHTS_DIR = ROOT_DIR / "models" / "weights" / "kokoro"
KOKORO_MODEL_PATH = KOKORO_WEIGHTS_DIR / "kokoro-v1.0.int8.onnx"
KOKORO_VOICES_PATH = KOKORO_WEIGHTS_DIR / "voices-v1.0.bin"
_PIPER_VOICE_CACHE: Dict[str, Any] = {}
_KOKORO_CACHE: Any = None


# Strict license-audited commercial-safe voice catalog mapped to installed local ONNX checkpoints
COMMERCIAL_VOICE_CATALOG: Dict[str, Dict[str, Any]] = {
    "narrator_warm": {
        "label": "Storyteller Narrator (Warm Female, EN)",
        "language": "en",
        "model_file": "en_US-ljspeech-medium.onnx",
        "speaker_id": None,
        "length_scale": 1.04,
        "pitch_semitones": 0.0,
        "license": "GPL-3.0 (piper) + Public Domain (LJSpeech)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "companion_bright": {
        "label": "Youth Companion (Bright Expressive, EN)",
        "language": "en",
        "model_file": "en_US-libritts_r-medium.onnx",
        "speaker_id": 12,
        "length_scale": 0.96,
        "pitch_semitones": 1.2,
        "license": "CC BY 4.0 (LibriTTS-R OpenSLR 141)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "host_male": {
        "label": "Host / Documentary Narrator (Clear Male, EN)",
        "language": "en",
        "model_file": "en_US-joe-medium.onnx",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "CC0 (OHF Voice Datasets)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "hero_male": {
        "label": "Drama Lead Male (Warm Conversational, EN)",
        "language": "en",
        "model_file": "en_US-joe-medium.onnx",
        "speaker_id": None,
        "length_scale": 0.98,
        "pitch_semitones": 0.6,
        "license": "CC0 (OHF Voice Datasets)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "hero_female": {
        "label": "Drama Lead Female (Natural Clear, EN)",
        "language": "en",
        "model_file": "en_US-libritts_r-medium.onnx",
        "speaker_id": 45,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "CC BY 4.0 (LibriTTS-R OpenSLR 141)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "scientist_female": {
        "label": "Scientist / Architect (Articulate Female, EN)",
        "language": "en",
        "model_file": "en_US-libritts_r-medium.onnx",
        "speaker_id": 108,
        "length_scale": 0.99,
        "pitch_semitones": 0.0,
        "license": "CC BY 4.0 (LibriTTS-R OpenSLR 141)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "elder_wise": {
        "label": "Elder Mentor (Warm Measured, EN)",
        "language": "en",
        "model_file": "en_US-libritts_r-medium.onnx",
        "speaker_id": 210,
        "length_scale": 1.08,
        "pitch_semitones": -1.5,
        "license": "CC BY 4.0 (LibriTTS-R OpenSLR 141)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "telugu_narrator": {
        "backend": "piper",
        "label": "Telugu Neural Narrator (Venkatesh, TE)",
        "language": "te",
        "model_file": "te_IN-venkatesh-medium.onnx",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "CC BY 4.0 (AI4Bharat IndicVoices-R)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "telugu_male": {
        "backend": "piper",
        "label": "Telugu Male Character (IndicVoices-R, TE)",
        "language": "te",
        "model_file": "te_IN-venkatesh-medium.onnx",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": -0.8,
        "license": "CC BY 4.0 (AI4Bharat IndicVoices-R)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "telugu_female": {
        "backend": "piper",
        "label": "Telugu Female Character (IndicVoices-R, TE)",
        "language": "te",
        "model_file": "te_IN-venkatesh-medium.onnx",
        "speaker_id": None,
        "length_scale": 0.98,
        "pitch_semitones": 1.6,
        "license": "CC BY 4.0 (AI4Bharat IndicVoices-R)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "telugu_elder": {
        "backend": "piper",
        "label": "Telugu Elder Mentor (IndicVoices-R, TE)",
        "language": "te",
        "model_file": "te_IN-venkatesh-medium.onnx",
        "speaker_id": None,
        "length_scale": 1.08,
        "pitch_semitones": -2.0,
        "license": "CC BY 4.0 (AI4Bharat IndicVoices-R)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "telugu_youth": {
        "backend": "piper",
        "label": "Telugu Youth Character (IndicVoices-R, TE)",
        "language": "te",
        "model_file": "te_IN-venkatesh-medium.onnx",
        "speaker_id": None,
        "length_scale": 0.95,
        "pitch_semitones": 2.2,
        "license": "CC BY 4.0 (AI4Bharat IndicVoices-R)",
        "commercial_ok": True,
        "attribution_required": True,
    },
    "hindi_female": {
        "backend": "kokoro",
        "label": "Hindi Conversational Female (Kokoro hf_alpha/hf_beta, HI)",
        "language": "hi",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "hf_alpha",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "hindi_male": {
        "backend": "kokoro",
        "label": "Hindi Conversational Male (Kokoro hm_omega/hm_psi, HI)",
        "language": "hi",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "hm_omega",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "spanish_female": {
        "backend": "kokoro",
        "label": "Spanish Conversational Female (Kokoro ef_dora, ES)",
        "language": "es",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "ef_dora",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "spanish_male": {
        "backend": "kokoro",
        "label": "Spanish Conversational Male (Kokoro em_alex, ES)",
        "language": "es",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "em_alex",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "french_female": {
        "backend": "kokoro",
        "label": "French Conversational Female (Kokoro ff_siwis, FR)",
        "language": "fr",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "ff_siwis",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "italian_female": {
        "backend": "kokoro",
        "label": "Italian Conversational Female (Kokoro if_sara, IT)",
        "language": "it",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "if_sara",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "portuguese_female": {
        "backend": "kokoro",
        "label": "Portuguese Conversational Female (Kokoro pf_dora, PT)",
        "language": "pt",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "pf_dora",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "japanese_female": {
        "backend": "kokoro",
        "label": "Japanese Conversational Female (Kokoro jf_alpha, JA)",
        "language": "ja",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "jf_alpha",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "mandarin_female": {
        "backend": "kokoro",
        "label": "Mandarin Conversational Female (Kokoro zf_xiaoxiao, ZH)",
        "language": "zh",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "zf_xiaoxiao",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "kokoro_drama_female": {
        "backend": "kokoro",
        "label": "Drama Female Natural (Kokoro af_heart, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_heart",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "kokoro_drama_male": {
        "backend": "kokoro",
        "label": "Drama Male Natural (Kokoro am_michael, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_michael",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "companion_male": {
        "backend": "kokoro",
        "label": "Loyal Companion Male (Kokoro am_puck, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_puck",
        "speaker_id": None,
        "length_scale": 0.99,
        "pitch_semitones": 0.6,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "chintu": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Chintu (Expressive Macaque Hero, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_puck",
        "speaker_id": None,
        "length_scale": 0.98,
        "pitch_semitones": 1.2,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "amma": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Amma (Warm Wise Macaque Mother, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_heart",
        "speaker_id": None,
        "length_scale": 1.04,
        "pitch_semitones": -0.5,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "raja": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Raja (Playful Loyal Golden Dog, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_puck",
        "speaker_id": None,
        "length_scale": 0.97,
        "pitch_semitones": 0.8,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "sheru": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Sheru (Deep Noble Bengal Tiger, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_onyx",
        "speaker_id": None,
        "length_scale": 1.03,
        "pitch_semitones": -1.5,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "tara": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Tara (Graceful Red Fox Lead, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_bella",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.2,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "vikram": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Vikram (Commanding Barbary Lion, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "bm_george",
        "speaker_id": None,
        "length_scale": 1.05,
        "pitch_semitones": -1.2,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "zoya": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Zoya (Agile Timber Wolf, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_sky",
        "speaker_id": None,
        "length_scale": 0.99,
        "pitch_semitones": 0.4,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "bhola": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Chef Bhola (Warm Grizzly Bear Elder, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "bm_george",
        "speaker_id": None,
        "length_scale": 1.06,
        "pitch_semitones": -1.6,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "rohan": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Rohan (Articulate Leopard, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_michael",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": -0.2,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "neel": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Neel (Clever White Rabbit, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_puck",
        "speaker_id": None,
        "length_scale": 0.96,
        "pitch_semitones": 1.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "pari": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Pari (Expressive Calico Cat, EN)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_sky",
        "speaker_id": None,
        "length_scale": 0.99,
        "pitch_semitones": 0.7,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },

    "arjun": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Arjun (Young Male, Hopeful)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_puck",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.5,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "priya": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Priya (Young Female, Contemplative)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_heart",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "rohit": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Rohit (Playful Male)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_puck",
        "speaker_id": None,
        "length_scale": 0.98,
        "pitch_semitones": 1.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "kavya": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Kavya (Energetic Female)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_sky",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.8,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "ananya": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Ananya (Warm Female)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_heart",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "vivek": {
        "backend": "kokoro",
        "label": "NEXUS Cinema Vivek (Intense Male)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_michael",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": -0.5,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "rafiki": {
        "backend": "kokoro",
        "label": "WildHeart Rafiki (Elder Mentor)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "bm_george",
        "speaker_id": None,
        "length_scale": 1.08,
        "pitch_semitones": -2.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "kito": {
        "backend": "kokoro",
        "label": "WildHeart Kito (Authoritative Male)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_onyx",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": -1.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "zuri": {
        "backend": "kokoro",
        "label": "WildHeart Zuri (Protective Female)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_bella",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "mara": {
        "backend": "kokoro",
        "label": "WildHeart Mara (Future Friend Female)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_heart",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "alex_chen": {
        "backend": "kokoro",
        "label": "KnowledgeStream Host Alex Chen",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_adam",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "maya_patel": {
        "backend": "kokoro",
        "label": "KnowledgeStream Engineer Maya Patel",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_bella",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "dr_sarah_chen": {
        "backend": "kokoro",
        "label": "KnowledgeStream Researcher Dr. Sarah Chen",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_bella",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "jordan_rivera": {
        "backend": "kokoro",
        "label": "KnowledgeStream Creative Director Jordan Rivera",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_puck",
        "speaker_id": None,
        "length_scale": 1.00,
        "pitch_semitones": 0.5,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "founder_arjun": {
        "backend": "kokoro",
        "label": "KnowledgeStream Founder Dr. Arjun Krishnan",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_michael",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": -0.5,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "narrator_timeless": {
        "backend": "kokoro",
        "label": "Origins Narrator (Timeless)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "bm_george",
        "speaker_id": None,
        "length_scale": 1.08,
        "pitch_semitones": -1.5,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "dr_sarah_mitchell": {
        "backend": "kokoro",
        "label": "Origins Expert Dr. Sarah Mitchell (Field Archaeologist)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_bella",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "dr_james_okafor": {
        "backend": "kokoro",
        "label": "Origins Expert Dr. James Okafor (Anthropologist)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "am_michael",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
    "dr_elena_vasquez": {
        "backend": "kokoro",
        "label": "Origins Expert Dr. Elena Vasquez (Historian)",
        "language": "en",
        "model_file": "kokoro-v1.0.int8.onnx",
        "kokoro_voice": "af_heart",
        "speaker_id": None,
        "length_scale": 1.02,
        "pitch_semitones": 0.0,
        "license": "Apache-2.0 (hexgrad/Kokoro-82M + kokoro-onnx)",
        "commercial_ok": True,
        "attribution_required": False,
    },
}


LIPSYNC_ENGINE_AUDIT: List[Dict[str, Any]] = [
    {
        "engine": "NEXUS PhonemeLipSyncEngine (Piper IPA + RMS)",
        "license": "MIT + Piper GPL-3.0",
        "commercial_ok": True,
        "status": "VERIFIED_LOCAL_PROCEDURAL",
        "notes": "Active for 2D/3D procedural viseme timelines; does not modify neural video pixel faces.",
    },
    {
        "engine": "DanielSWolf/rhubarb-lip-sync",
        "license": "MIT",
        "commercial_ok": True,
        "status": "CLI_ADAPTER_READY (binary not installed on host)",
        "notes": "Commercial-safe offline 2D mouth-shape extraction once rhubarb.exe is placed on PATH.",
    },
    {
        "engine": "TMElyralab/MuseTalk",
        "license": "MIT",
        "commercial_ok": True,
        "status": "GPU_WORKER_ONLY (requires CUDA GPU)",
        "notes": "Real-time 30fps+ latent lip-sync for generated neural faces; runnable inside Kaggle/Colab T4 worker.",
    },
    {
        "engine": "ByteDance/LatentSync",
        "license": "OpenRAIL++",
        "commercial_ok": True,
        "status": "GPU_RESEARCH_CANDIDATE",
        "notes": "High-accuracy audio-conditioned diffusion lip-sync; requires GPU VRAM >=12 GB.",
    },
    {
        "engine": "Wav2Lip / LRS2 checkpoints",
        "license": "Non-commercial LRS2 dataset restriction",
        "commercial_ok": False,
        "status": "EXCLUDED_NON_COMMERCIAL",
        "notes": "Blocked from NEXUS commercial production due to non-commercial academic dataset terms.",
    },
]


EXTENSIBLE_LANGUAGE_CATALOG: Dict[str, Dict[str, Any]] = {
    "en": {"name": "English", "mandatory": True, "engine": "kokoro-v1.0.int8.onnx / piper", "license": "Apache-2.0 / CC0 / CC BY 4.0"},
    "te": {"name": "Telugu", "mandatory": True, "engine": "te_IN-venkatesh-medium.onnx (Piper IndicVoices-R)", "license": "CC BY 4.0"},
    "hi": {"name": "Hindi", "mandatory": True, "engine": "kokoro-v1.0.int8.onnx (hf_alpha, hf_beta, hm_omega, hm_psi)", "license": "Apache-2.0"},
    "es": {"name": "Spanish", "mandatory": False, "engine": "kokoro-v1.0.int8.onnx (ef_dora, em_alex, em_santa)", "license": "Apache-2.0"},
    "fr": {"name": "French", "mandatory": False, "engine": "kokoro-v1.0.int8.onnx (ff_siwis)", "license": "Apache-2.0"},
    "it": {"name": "Italian", "mandatory": False, "engine": "kokoro-v1.0.int8.onnx (if_sara, im_nicola)", "license": "Apache-2.0"},
    "pt": {"name": "Portuguese", "mandatory": False, "engine": "kokoro-v1.0.int8.onnx (pf_dora, pm_alex)", "license": "Apache-2.0"},
    "ja": {"name": "Japanese", "mandatory": False, "engine": "kokoro-v1.0.int8.onnx (jf_alpha, jm_kumo)", "license": "Apache-2.0"},
    "zh": {"name": "Mandarin", "mandatory": False, "engine": "kokoro-v1.0.int8.onnx (zf_xiaoxiao, zm_yunxi)", "license": "Apache-2.0"},
    "ta": {"name": "Tamil", "mandatory": False, "engine": "extensible_adapter (ai4bharat/indic-parler-tts or Piper ta_IN ONNX)", "license": "Apache-2.0 (pending model install)"},
    "kn": {"name": "Kannada", "mandatory": False, "engine": "extensible_adapter (ai4bharat/indic-parler-tts or Piper kn_IN ONNX)", "license": "Apache-2.0 (pending model install)"},
    "ml": {"name": "Malayalam", "mandatory": False, "engine": "extensible_adapter (ai4bharat/indic-parler-tts or Piper ml_IN ONNX)", "license": "Apache-2.0 (pending model install)"},
    "ar": {"name": "Arabic", "mandatory": False, "engine": "extensible_adapter (Piper ar_JO ONNX)", "license": "MIT (pending model install)"},
}

_FEMALE_VOICE_IDS = {
    "narrator_warm", "companion_bright", "hero_female", "scientist_female", "hindi_female",
    "kokoro_drama_female", "priya", "kavya", "ananya", "zuri", "mara", "tiki",
    "amma", "tara", "zoya", "pari",
    "maya_patel", "dr_sarah_chen", "dr_sarah_mitchell", "dr_elena_vasquez",
    "expert_female_field", "expert_female_authoritative", "expert_female", "expert_female_warm",
    "companion_female", "virtual_teacher", "kaelith", "meera", "telugu_female", "spanish_female", "french_female",
}
_ELDER_VOICE_IDS = {"elder_wise", "rajan", "rafiki", "bhola", "vikram", "amma", "mentor_elder", "narrator_timeless", "telugu_elder"}
_YOUTH_VOICE_IDS = {"companion_bright", "tiki", "leo", "chintu", "neel", "codexa_student", "rohit", "telugu_youth"}


def resolve_character_voice_for_language(voice_id: str, language: str = "en") -> tuple[str, Dict[str, Any], float]:
    """Map a character voice_id into a language-native commercial voice while preserving gender/age identity."""
    vid = str(voice_id or "narrator_warm").strip()
    lang = (language or "en").strip().lower().split("-")[0]
    is_female = (vid in _FEMALE_VOICE_IDS) or ("female" in vid.lower())
    is_elder = vid in _ELDER_VOICE_IDS
    is_youth = vid in _YOUTH_VOICE_IDS

    if lang == "te":
        if is_elder:
            key = "telugu_elder"
        elif is_youth:
            key = "telugu_youth"
        elif is_female:
            key = "telugu_female"
        elif vid == "telugu_narrator":
            key = "telugu_narrator"
        else:
            key = "telugu_male"
        meta = COMMERCIAL_VOICE_CATALOG[key]
        return key, meta, float(meta.get("pitch_semitones", 0.0))

    if lang == "hi":
        key = "hindi_female" if is_female else "hindi_male"
        meta = COMMERCIAL_VOICE_CATALOG[key]
        pitch_offset = -1.2 if is_elder else (0.8 if is_youth else 0.0)
        return key, meta, pitch_offset

    if lang in {"es", "fr", "it", "pt", "ja", "zh"}:
        lang_defaults = {
            "es": ("spanish_female", "spanish_male"),
            "fr": ("french_female", "french_female"),
            "it": ("italian_female", "italian_female"),
            "pt": ("portuguese_female", "portuguese_female"),
            "ja": ("japanese_female", "japanese_female"),
            "zh": ("mandarin_female", "mandarin_female"),
        }
        f_key, m_key = lang_defaults[lang]
        key = f_key if is_female else m_key
        meta = COMMERCIAL_VOICE_CATALOG[key]
        pitch_offset = -1.2 if is_elder else (0.8 if is_youth else 0.0)
        return key, meta, pitch_offset

    meta = COMMERCIAL_VOICE_CATALOG.get(vid, COMMERCIAL_VOICE_CATALOG["narrator_warm"])
    return vid, meta, float(meta.get("pitch_semitones", 0.0))


def voice_inventory_status() -> Dict[str, Any]:
    """Inspect installed commercial-safe Piper + Kokoro ONNX voices and honest multi-language readiness."""
    installed = []
    missing = []
    kokoro_ready = (
        KOKORO_MODEL_PATH.exists()
        and KOKORO_MODEL_PATH.stat().st_size > 1_000_000
        and KOKORO_VOICES_PATH.exists()
        and KOKORO_VOICES_PATH.stat().st_size > 100_000
    )
    for vid, meta in COMMERCIAL_VOICE_CATALOG.items():
        backend = meta.get("backend", "piper")
        if backend == "kokoro":
            is_installed = kokoro_ready
        else:
            mpath = PIPER_WEIGHTS_DIR / meta["model_file"]
            is_installed = mpath.exists() and mpath.stat().st_size > 1000
        row = {
            "voice_id": vid,
            "backend": backend,
            "label": meta["label"],
            "language": meta["language"],
            "model_file": meta["model_file"],
            "speaker_id": meta["speaker_id"],
            "license": meta["license"],
            "commercial_ok": meta["commercial_ok"],
            "attribution_required": meta["attribution_required"],
            "installed": is_installed,
        }
        if row["installed"]:
            installed.append(row)
        else:
            missing.append(row)

    langs = sorted({r["language"] for r in installed})
    extensible_languages = {
        code: {
            **spec,
            "installed": code in langs,
        }
        for code, spec in EXTENSIBLE_LANGUAGE_CATALOG.items()
    }
    hindi_note = (
        "Commercial Apache-2.0 Kokoro-82M Hindi & English ONNX weights installed locally (hf_alpha, hf_beta, hm_omega, hm_psi; CC-BY-NC-SA Piper Hindi models excluded)."
        if kokoro_ready
        else "Commercial Hindi neural ONNX weights not installed yet (CC-BY-NC-SA Piper Hindi excluded; download Apache-2.0 kokoro-v1.0.int8.onnx + voices-v1.0.bin)."
    )
    return {
        "installed_commercial_voices": installed,
        "missing_voices": missing,
        "supported_languages": langs,
        "extensible_languages": extensible_languages,
        "hindi_note": hindi_note,
        "lipsync_audit": LIPSYNC_ENGINE_AUDIT,
        "upgraded_voice_benchmark_catalog": _get_voice_catalog_eval(),
    }


def _get_voice_catalog_eval() -> List[Dict[str, Any]]:
    from engines.human_voice_engine import VOICE_ENGINE_EVALUATION_CATALOG

    return VOICE_ENGINE_EVALUATION_CATALOG


def evaluate_lipsync_capability(render_mode: str = "neural_video", gpu_available: bool = False) -> Dict[str, Any]:
    """Honest classification separating CUDA neural MuseTalk lip-sync from procedural 2D/3D visemes."""
    if render_mode in {"procedural_2d", "procedural_3d"}:
        return {
            "render_mode": render_mode,
            "lipsync_mode": "procedural_viseme_curve",
            "is_neural_lipsync": False,
            "engine": "NEXUS PhonemeLipSyncEngine (Piper IPA + RMS)",
            "commercial_ok": True,
            "notes": "Drives 2D/3D mouth rig visemes cleanly on CPU. Never labeled as pixel-level neural lip-sync.",
        }
    if gpu_available:
        return {
            "render_mode": render_mode,
            "lipsync_mode": "neural_lipsync_ready",
            "is_neural_lipsync": True,
            "engine": "TMElyralab/MuseTalk (MIT)",
            "commercial_ok": True,
            "notes": "Real neural pixel lip-sync for human/character faces using MuseTalk inside CUDA GPU worker.",
        }
    return {
        "render_mode": render_mode,
        "lipsync_mode": "audio_timed_dialogue_no_neural_face_warp",
        "is_neural_lipsync": False,
        "engine": "MultiSpeakerAudioEngine + Timed Dialogue Cuts (MuseTalk GPU pending)",
        "commercial_ok": True,
        "notes": "Host lacks CUDA GPU for real-time MuseTalk. Uses genuine speaker-distinct audio, natural pauses, and cut-away/profile framing until CUDA MuseTalk worker runs.",
    }


class MultiSpeakerAudioEngine:
    """Synthesizes distinct commercial-safe speaker voices and mixes dialogue + pauses cleanly."""

    def __init__(self) -> None:
        self._voices: Dict[str, Any] = _PIPER_VOICE_CACHE
        self._kokoro: Any = _KOKORO_CACHE

    def _load_piper(self, model_file: str):
        if model_file not in _PIPER_VOICE_CACHE:
            from piper import PiperVoice

            mpath = PIPER_WEIGHTS_DIR / model_file
            if not mpath.exists():
                raise RuntimeError(f"Commercial Piper voice checkpoint missing: {mpath}")
            _PIPER_VOICE_CACHE[model_file] = PiperVoice.load(str(mpath))
        self._voices[model_file] = _PIPER_VOICE_CACHE[model_file]
        return _PIPER_VOICE_CACHE[model_file]

    def _get_kokoro(self):
        try:
            return self._load_kokoro()
        except Exception:
            return None

    def _load_kokoro(self):
        global _KOKORO_CACHE
        if _KOKORO_CACHE is None:
            if not KOKORO_MODEL_PATH.exists() or not KOKORO_VOICES_PATH.exists():
                raise RuntimeError(
                    f"Commercial Apache-2.0 Kokoro weights missing under {KOKORO_WEIGHTS_DIR}."
                )
            from kokoro_onnx import Kokoro

            _KOKORO_CACHE = Kokoro(str(KOKORO_MODEL_PATH), str(KOKORO_VOICES_PATH))
        self._kokoro = _KOKORO_CACHE
        return _KOKORO_CACHE

    def synthesize_line(
        self,
        text: str,
        voice_id: str,
        emotion: str,
        target_window_s: float,
        output_wav: Path,
        language: str = "en",
    ) -> Dict[str, Any]:
        """Synthesize one dialogue turn with speaker-distinct voice + emotion cadence & tempo fit."""
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        resolved_voice_key, meta, semitones = resolve_character_voice_for_language(voice_id, language=language)

        backend = meta.get("backend", "piper")
        model_file = meta["model_file"]
        raw_wav = output_wav.with_suffix(".raw.wav")

        if backend == "kokoro":
            from engines.human_voice_engine import synthesize_expressive_kokoro_turn

            kokoro = self._load_kokoro()
            synth_meta = synthesize_expressive_kokoro_turn(
                kokoro_obj=kokoro,
                text=text,
                voice_key=resolved_voice_key,
                emotion=emotion,
                output_wav=raw_wav,
                language=str(meta.get("language") or language),
            )
        else:
            if not (PIPER_WEIGHTS_DIR / model_file).exists():
                meta = COMMERCIAL_VOICE_CATALOG["narrator_warm"]
                model_file = meta["model_file"]

            from piper.config import SynthesisConfig
            from engines.human_voice_engine import normalize_pronunciation

            voice = self._load_piper(model_file)
            emo_rate = {
                "excited": 0.94,
                "intense": 0.95,
                "tense": 0.96,
                "sad": 1.12,
                "empathetic": 1.08,
                "empathetic_soft": 1.08,
                "reflective": 1.10,
                "reflective_regret": 1.10,
                "whisper": 1.15,
            }.get(emotion.lower(), 1.0)
            length_scale = round(float(meta["length_scale"]) * emo_rate, 3)

            syn_kwargs: Dict[str, Any] = {
                "length_scale": length_scale,
                "noise_scale": 0.55,
                "noise_w_scale": 0.78,
            }
            if meta["speaker_id"] is not None:
                syn_kwargs["speaker_id"] = int(meta["speaker_id"])

            spoken_piper = normalize_pronunciation(text) if meta.get("language") == "en" else text
            with wave.open(str(raw_wav), "wb") as wf:
                voice.synthesize_wav(spoken_piper, wf, syn_config=SynthesisConfig(**syn_kwargs))

        # Apply subtle character pitch shift when configured cleanly via FFmpeg
        if abs(semitones) > 0.05:
            with wave.open(str(raw_wav), "rb") as wf:
                sr = wf.getframerate()
            ratio = 2.0 ** (semitones / 12.0)
            shifted_sr = int(round(sr * ratio))
            cmd = [
                "ffmpeg", "-y", "-i", str(raw_wav),
                "-af", f"asetrate={shifted_sr},aresample={sr},atempo={1.0 / ratio:.4f}",
                str(output_wav),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if proc.returncode != 0 or not output_wav.exists():
                raw_wav.replace(output_wav)
            else:
                raw_wav.unlink(missing_ok=True)
        else:
            raw_wav.replace(output_wav)

        # Fit strictly inside target_window_s without clipping/cutoff
        cur_dur = read_wav_duration(output_wav)
        avail = max(1.0, float(target_window_s) - 0.35)
        if cur_dur > avail:
            tempo = min(1.32, cur_dur / avail)
            fitted = output_wav.with_suffix(".fit.wav")
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(output_wav), "-filter:a", f"atempo={tempo:.4f}", str(fitted)],
                capture_output=True, check=True, timeout=30,
            )
            fitted.replace(output_wav)

        with wave.open(str(output_wav), "rb") as wf:
            sr = wf.getframerate()
            pcm = wf.readframes(wf.getnframes())
        speech = np.frombuffer(pcm, dtype=np.int16).astype(np.float64) / 32767.0
        from engines.human_voice_engine import _studio_room_tone, apply_human_acoustics_and_loudness

        speech, _ = apply_human_acoustics_and_loudness(speech, sr, emotion=emotion)
        speech_dur = round(len(speech) / float(sr), 3)

        # Pad cleanly to target_window_s with natural studio room-tone air (never digital zero mute!)
        total_samples = int(round(sr * target_window_s))
        pad_start = int(round(sr * 0.16))
        out_arr = _studio_room_tone(sr, total_samples, level=0.0040)
        usable = min(len(speech), max(0, total_samples - pad_start))
        if usable > 0:
            out_arr[pad_start : pad_start + usable] = speech[:usable]
        _write_wav(output_wav, out_arr, sr)

        return {
            "voice_id": voice_id,
            "backend": backend,
            "model_file": model_file,
            "speaker_id": meta["speaker_id"],
            "license": meta["license"],
            "commercial_ok": meta["commercial_ok"],
            "attribution_required": meta["attribution_required"],
            "speech_duration_seconds": speech_dur,
            "padded_duration_seconds": read_wav_duration(output_wav),
            "path": str(output_wav),
        }

    def synthesize_dialogue_sequence(
        self,
        turns: List[Dict[str, Any]],
        output_dir: Path,
        output_wav_name: str = "dialogue_sequence_master.wav",
        language: str = "en",
        target_sr: int = 24000,
    ) -> Dict[str, Any]:
        """Synthesize multi-speaker conversation with natural pauses, turn gaps, and honest lip-sync mode."""
        output_dir.mkdir(parents=True, exist_ok=True)
        seg_paths: List[Path] = []
        turn_reports: List[Dict[str, Any]] = []
        cursor_s = 0.0
        for idx, turn in enumerate(turns, start=1):
            text = str(turn.get("text") or "").strip()
            if not text:
                continue
            voice_id = str(turn.get("voice_id") or "kokoro_drama_male")
            emotion = str(turn.get("emotion") or "neutral")
            pause_after = float(turn.get("pause_after_s", 0.35))
            est_dur = max(1.6, min(9.5, round(len(text.split()) / 2.35 + pause_after + 0.45, 2)))
            seg_raw = output_dir / f"turn_{idx:02d}_raw.wav"
            seg_norm = output_dir / f"turn_{idx:02d}_24k.wav"
            res = self.synthesize_line(
                text=text,
                voice_id=voice_id,
                emotion=emotion,
                target_window_s=est_dur,
                output_wav=seg_raw,
                language=str(turn.get("language") or language),
            )
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(seg_raw), "-ar", str(target_sr), "-ac", "1", str(seg_norm)],
                capture_output=True, check=True, timeout=30,
            )
            seg_paths.append(seg_norm)
            actual_d = read_wav_duration(seg_norm)
            turn_reports.append({
                "turn_index": idx,
                "speaker": str(turn.get("speaker") or f"Speaker {idx}"),
                "voice_id": voice_id,
                "backend": res["backend"],
                "license": res["license"],
                "emotion": emotion,
                "start_s": round(cursor_s, 3),
                "end_s": round(cursor_s + actual_d, 3),
                "pause_after_s": pause_after,
                "text": text,
            })
            cursor_s += actual_d

        master_wav = (output_dir / output_wav_name).resolve()
        concat_txt = (output_dir / "dialogue_concat.txt").resolve()
        concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_paths), encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "pcm_s16le", str(master_wav)],
            capture_output=True, check=True, timeout=30,
        )
        with wave.open(str(master_wav), "rb") as wf:
            m_sr = wf.getframerate()
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32767.0
        step = max(1, m_sr // 24)
        viseme_frames = [
            round(float(np.sqrt(np.mean(pcm[i : i + step] ** 2))), 4)
            for i in range(0, len(pcm), step)
        ]
        return {
            "master_wav": str(master_wav),
            "total_duration_seconds": read_wav_duration(master_wav),
            "speaker_count": len({t["speaker"] for t in turn_reports}),
            "voices_used": sorted({t["voice_id"] for t in turn_reports}),
            "turns": turn_reports,
            "procedural_viseme_frame_count": len(viseme_frames),
            "lipsync_capability": evaluate_lipsync_capability("neural_video", gpu_available=False),
        }

    def build_realistic_human_dialogue_sample(self, output_dir: Path) -> Dict[str, Any]:
        """Generate a realistic 2-speaker fictional human scene audio test (Kabir & Meera) for QA."""
        turns = [
            {
                "speaker": "Kabir",
                "voice_id": "kokoro_drama_male",
                "emotion": "tense",
                "pause_after_s": 0.42,
                "text": "Wait—don't close the studio door yet. Did you check the late train schedule?",
            },
            {
                "speaker": "Meera",
                "voice_id": "kokoro_drama_female",
                "emotion": "empathetic",
                "pause_after_s": 0.48,
                "text": "I checked ten minutes ago, Kabir. Honestly... maybe missing this train isn't the worst thing.",
            },
            {
                "speaker": "Kabir",
                "voice_id": "kokoro_drama_male",
                "emotion": "reflective",
                "pause_after_s": 0.38,
                "text": "Hah... after three hours of waiting in the rain, you actually sound relieved.",
            },
            {
                "speaker": "Meera",
                "voice_id": "kokoro_drama_female",
                "emotion": "excited",
                "pause_after_s": 0.30,
                "text": "Look outside—the coffee stall just reopened! Come on, let's warm up first.",
            },
        ]
        return self.synthesize_dialogue_sequence(
            turns=turns,
            output_dir=output_dir,
            output_wav_name="realistic_human_2speaker_dialogue.wav",
            language="en",
        )

    @staticmethod
    def build_ambient_bed(ambient_cue: str, duration_s: float, output_wav: Path) -> Path:
        """Synthesize gentle non-intrusive environmental sound bed (wind/stream/room tone, CC0 original)."""
        sr = 22050
        n = int(sr * max(1.0, duration_s))
        rng = np.random.default_rng(42)
        noise = rng.normal(0.0, 0.018, size=n)
        # Smooth low-pass moving average for warm gentle breeze/water texture
        kernel = np.ones(18, dtype=np.float64) / 18.0
        bed = np.convolve(noise, kernel, mode="same")
        if "stream" in ambient_cue.lower() or "brook" in ambient_cue.lower():
            t = np.linspace(0.0, duration_s, n, endpoint=False)
            bed *= 0.7 + 0.3 * np.sin(2.0 * math.pi * 0.35 * t)
        fade = min(int(sr * 0.4), n // 6)
        bed[:fade] *= np.linspace(0.0, 1.0, fade)
        bed[-fade:] *= np.linspace(1.0, 0.0, fade)
        _write_wav(output_wav, bed, sr)
        return output_wav
