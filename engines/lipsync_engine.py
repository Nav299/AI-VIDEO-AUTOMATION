"""Dialogue synthesis (multiple fictional voices) and phoneme/viseme lip-sync extraction."""

from __future__ import annotations

import math
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from engines.audio_engines import DEFAULT_PIPER_EN_MODEL, _write_wav, read_wav_duration


# Maps Piper IPA phonemes into Preston Blair viseme codes:
# X=rest/closed, A=P/B/M closed, B=consonant narrow, C=E/I open, D=A wide, E=O round, F=U/W/F/V pucker
_PHONEME_TO_VISEME = {
    "p": "A", "b": "A", "m": "A",
    "a": "D", "ɑ": "D", "æ": "D", "ʌ": "D", "ɐ": "D",
    "e": "C", "ɛ": "C", "ɪ": "C", "i": "C", "j": "C",
    "o": "E", "ɔ": "E", "ə": "C", "ɜ": "C",
    "u": "F", "ʊ": "F", "w": "F", "f": "F", "v": "F",
}

_VISEME_MOUTH_SHAPE: Dict[str, Dict[str, float]] = {
    "X": {"open": 0.00, "width": 0.65},
    "A": {"open": 0.05, "width": 0.72},
    "B": {"open": 0.28, "width": 0.75},
    "C": {"open": 0.55, "width": 0.88},
    "D": {"open": 0.92, "width": 0.92},
    "E": {"open": 0.72, "width": 0.58},
    "F": {"open": 0.45, "width": 0.42},
}

# Commercial-safe fictional character voice profiles derived from Public Domain en_US-ljspeech-medium
FICTIONAL_VOICE_PROFILES: Dict[str, Dict[str, Any]] = {
    "narrator_warm": {"label": "Storyteller Narrator (Warm)", "length_scale": 1.08, "pitch_semitones": 0.0},
    "clover_rabbit": {"label": "Clover Rabbit (Bright & Cheerful)", "length_scale": 0.96, "pitch_semitones": 2.4},
    "bobo_elephant": {"label": "Bobo Baby Elephant (Soft & Gentle)", "length_scale": 1.12, "pitch_semitones": -1.8},
    "pebble_dragon": {"label": "Pebble Dragon (Playful)", "length_scale": 1.00, "pitch_semitones": -0.8},
}


@dataclass
class VisemeCue:
    start_s: float
    end_s: float
    viseme: str
    mouth_open: float
    mouth_width: float


class RhubarbLipSyncAdapter:
    """Adapter for DanielSWolf/rhubarb-lip-sync (MIT) CLI when installed locally."""

    def __init__(self) -> None:
        self.exe = shutil.which("rhubarb")

    def is_available(self) -> bool:
        return self.exe is not None


class PhonemeLipSyncEngine:
    """Generates dialogue WAVs and extracts frame-accurate viseme mouth curves."""

    def __init__(self, voice_model_path: Optional[Path] = None) -> None:
        self.voice_model_path = voice_model_path or DEFAULT_PIPER_EN_MODEL
        self._voice = None
        self.rhubarb = RhubarbLipSyncAdapter()

    def _get_voice(self):
        if self._voice is None:
            from piper import PiperVoice

            self._voice = PiperVoice.load(str(self.voice_model_path))
        return self._voice

    def synthesize_dialogue_with_visemes(
        self,
        text: str,
        voice_profile: str,
        output_wav: Path,
        fps: int = 24,
        pad_start_s: float = 0.25,
        pad_end_s: float = 0.35,
    ) -> Dict[str, Any]:
        """Synthesize character dialogue with Piper ONNX and build 24fps phoneme-energy viseme timeline."""
        if not self.voice_model_path.exists():
            raise RuntimeError(f"Piper model missing at {self.voice_model_path}")

        from piper.config import SynthesisConfig

        profile = FICTIONAL_VOICE_PROFILES.get(voice_profile, FICTIONAL_VOICE_PROFILES["narrator_warm"])
        voice = self._get_voice()
        syn_cfg = SynthesisConfig(
            length_scale=float(profile["length_scale"]),
            noise_scale=0.55,
            noise_w_scale=0.75,
        )
        chunks = list(voice.synthesize(text, syn_config=syn_cfg))
        if not chunks:
            raise RuntimeError("Piper produced zero audio chunks.")

        sr = chunks[0].sample_rate
        raw_audio = np.concatenate([c.audio_float_array for c in chunks]).astype(np.float64)
        phonemes: List[str] = []
        for c in chunks:
            phonemes.extend([p for p in c.phonemes if p.strip()])

        raw_wav = output_wav.with_suffix(".raw.wav")
        _write_wav(raw_wav, raw_audio, sr)

        # Apply optional subtle pitch shift for distinct fictional character voices via FFmpeg
        semitones = float(profile["pitch_semitones"])
        if abs(semitones) > 0.05:
            ratio = 2.0 ** (semitones / 12.0)
            shifted_sr = int(round(sr * ratio))
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_wav),
                "-af",
                f"asetrate={shifted_sr},aresample={sr},atempo={1.0 / ratio:.4f}",
                str(output_wav),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if proc.returncode == 0 and output_wav.exists():
                raw_wav.unlink(missing_ok=True)
            else:
                raw_wav.replace(output_wav)
        else:
            raw_wav.replace(output_wav)

        # Read synthesized audio, normalize, add clean silence padding
        with wave.open(str(output_wav), "rb") as wf:
            sr = wf.getframerate()
            pcm = wf.readframes(wf.getnframes())
        speech = np.frombuffer(pcm, dtype=np.int16).astype(np.float64) / 32767.0
        peak = float(np.max(np.abs(speech))) if len(speech) else 0.0
        if peak > 0.01:
            speech = speech * (0.88 / peak)

        speech_dur = len(speech) / float(sr)
        padded = np.concatenate(
            [
                np.zeros(int(sr * pad_start_s), dtype=np.float64),
                speech,
                np.zeros(int(sr * pad_end_s), dtype=np.float64),
            ]
        )
        _write_wav(output_wav, padded, sr)
        total_dur = read_wav_duration(output_wav)

        # Build 24 fps viseme curve combining real Piper IPA phonemes + local WAV RMS energy
        total_frames = max(1, int(round(total_dur * fps)))
        samples_per_frame = max(1, int(sr / fps))
        viseme_frames: List[Dict[str, Any]] = []

        mapped_phonemes = [_PHONEME_TO_VISEME.get(p.lower(), "B") for p in phonemes] or ["C"]
        speech_start_frame = int(round(pad_start_s * fps))
        speech_end_frame = max(speech_start_frame + 1, int(round((pad_start_s + speech_dur) * fps)))
        speech_span = max(1, speech_end_frame - speech_start_frame)

        for f_idx in range(total_frames):
            s0 = min(len(padded) - 1, f_idx * samples_per_frame)
            s1 = min(len(padded), s0 + samples_per_frame)
            rms = float(np.sqrt(np.mean(padded[s0:s1] ** 2))) if s1 > s0 else 0.0

            if f_idx < speech_start_frame or f_idx >= speech_end_frame or rms < 0.025:
                vis = "X"
                open_amt = 0.0
                width_amt = 0.65
            else:
                p_idx = min(
                    len(mapped_phonemes) - 1,
                    int(((f_idx - speech_start_frame) / float(speech_span)) * len(mapped_phonemes)),
                )
                vis = mapped_phonemes[p_idx]
                shape = _VISEME_MOUTH_SHAPE[vis]
                energy_gain = min(1.0, max(0.35, rms * 4.5))
                open_amt = round(shape["open"] * energy_gain, 3)
                width_amt = shape["width"]

            viseme_frames.append(
                {
                    "frame": f_idx,
                    "time_s": round(f_idx / float(fps), 3),
                    "viseme": vis,
                    "mouth_open": open_amt,
                    "mouth_width": width_amt,
                }
            )

        return {
            "wav_path": str(output_wav),
            "voice_profile": voice_profile,
            "voice_license": "GPL-3.0 (piper-tts) + Public Domain (LJ Speech Dataset)",
            "speech_duration_s": round(speech_dur, 3),
            "total_duration_s": total_dur,
            "phoneme_count": len(phonemes),
            "viseme_frames": viseme_frames,
            "lip_sync_method": "piper_ipa_phonemes_plus_rms_envelope",
        }
