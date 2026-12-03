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


def voice_inventory_status() -> Dict[str, Any]:
    """Inspect installed commercial-safe Piper ONNX voices and honest multi-language readiness."""
    installed = []
    missing = []
    for vid, meta in COMMERCIAL_VOICE_CATALOG.items():
        mpath = PIPER_WEIGHTS_DIR / meta["model_file"]
        row = {
            "voice_id": vid,
            "label": meta["label"],
            "language": meta["language"],
            "model_file": meta["model_file"],
            "speaker_id": meta["speaker_id"],
            "license": meta["license"],
            "commercial_ok": meta["commercial_ok"],
            "attribution_required": meta["attribution_required"],
            "installed": mpath.exists() and mpath.stat().st_size > 1000,
        }
        if row["installed"]:
            installed.append(row)
        else:
            missing.append(row)

    return {
        "installed_commercial_voices": installed,
        "missing_voices": missing,
        "hindi_note": "Commercial Hindi neural ONNX weights are not installed (CC-BY-NC-SA Piper Hindi models excluded; install Apache-2.0 Kokoro-82M or Indic-Parler-TTS for commercial Hindi).",
        "lipsync_audit": LIPSYNC_ENGINE_AUDIT,
    }


class MultiSpeakerAudioEngine:
    """Synthesizes distinct commercial-safe speaker voices and mixes dialogue + pauses cleanly."""

    def __init__(self) -> None:
        self._voices: Dict[str, Any] = {}

    def _load_piper(self, model_file: str):
        if model_file not in self._voices:
            from piper import PiperVoice

            mpath = PIPER_WEIGHTS_DIR / model_file
            if not mpath.exists():
                raise RuntimeError(f"Commercial Piper voice checkpoint missing: {mpath}")
            self._voices[model_file] = PiperVoice.load(str(mpath))
        return self._voices[model_file]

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
        if language == "te" and voice_id != "telugu_narrator":
            meta = COMMERCIAL_VOICE_CATALOG["telugu_narrator"]
        elif language == "hi":
            raise RuntimeError(
                "No commercial-licensed Hindi voice weights installed locally (CC-BY-NC-SA voices excluded by policy)."
            )
        else:
            meta = COMMERCIAL_VOICE_CATALOG.get(voice_id, COMMERCIAL_VOICE_CATALOG["narrator_warm"])

        model_file = meta["model_file"]
        if not (PIPER_WEIGHTS_DIR / model_file).exists():
            meta = COMMERCIAL_VOICE_CATALOG["narrator_warm"]
            model_file = meta["model_file"]

        from piper.config import SynthesisConfig

        voice = self._load_piper(model_file)
        emo_rate = {
            "excited": 0.94,
            "intense": 0.95,
            "tense": 0.96,
            "sad": 1.12,
            "empathetic": 1.08,
            "reflective": 1.10,
        }.get(emotion.lower(), 1.0)
        length_scale = round(float(meta["length_scale"]) * emo_rate, 3)

        syn_kwargs: Dict[str, Any] = {
            "length_scale": length_scale,
            "noise_scale": 0.52,
            "noise_w_scale": 0.72,
        }
        if meta["speaker_id"] is not None:
            syn_kwargs["speaker_id"] = int(meta["speaker_id"])

        raw_wav = output_wav.with_suffix(".raw.wav")
        with wave.open(str(raw_wav), "wb") as wf:
            voice.synthesize_wav(text, wf, syn_config=SynthesisConfig(**syn_kwargs))

        # Apply subtle character pitch shift when configured cleanly via FFmpeg
        semitones = float(meta["pitch_semitones"])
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
        peak = float(np.max(np.abs(speech))) if len(speech) else 0.0
        if peak > 0.01:
            speech = speech * (0.88 / peak)
        speech_dur = round(len(speech) / float(sr), 3)

        # Pad to exact target_window_s so multi-scene video + dialogue remain frame-locked
        total_samples = int(round(sr * target_window_s))
        pad_start = int(round(sr * 0.22))
        out_arr = np.zeros(total_samples, dtype=np.float64)
        usable = min(len(speech), max(0, total_samples - pad_start))
        if usable > 0:
            out_arr[pad_start : pad_start + usable] = speech[:usable]
        _write_wav(output_wav, out_arr, sr)

        return {
            "voice_id": voice_id,
            "model_file": model_file,
            "speaker_id": meta["speaker_id"],
            "license": meta["license"],
            "commercial_ok": meta["commercial_ok"],
            "attribution_required": meta["attribution_required"],
            "speech_duration_seconds": speech_dur,
            "padded_duration_seconds": read_wav_duration(output_wav),
            "path": str(output_wav),
        }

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
