"""Audio generation engines: Verified Public-Domain Piper ONNX TTS, Music, and SFX."""

from __future__ import annotations

import math
import time
import wave
from pathlib import Path
from typing import Optional

import numpy as np

from agents.schemas import LanguageCode
from backend.config import ROOT_DIR
from engines.interfaces import EngineArtifact, MusicEngine, SFXEngine, TTSEngine


DEFAULT_PIPER_EN_MODEL = ROOT_DIR / "models" / "weights" / "piper" / "en_US-ljspeech-medium.onnx"


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())


def read_wav_duration(path: Path) -> float:
    """Measure exact duration in seconds of a WAV file."""
    with wave.open(str(path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return round(frames / float(rate), 3) if rate > 0 else 0.0


def _pad_wav_silence(path: Path, pad_start_s: float = 0.35, pad_end_s: float = 0.55) -> float:
    """Add gentle silence padding around synthesized speech and return final duration."""
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())

    speech = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32767.0
    # Normalize speech peak cleanly to ~0.88 so storyteller voice is warm and clear
    peak = float(np.max(np.abs(speech))) if len(speech) else 0.0
    if peak > 0.01:
        speech = speech * (0.88 / peak)

    start_pad = np.zeros(int(sr * pad_start_s), dtype=np.float64)
    end_pad = np.zeros(int(sr * pad_end_s), dtype=np.float64)
    combined = np.concatenate([start_pad, speech, end_pad])
    if channels == 1 and sampwidth == 2:
        _write_wav(path, combined, sr)
    return round(len(combined) / float(sr), 3)


class PiperOrFallbackTTSEngine(TTSEngine):
    """Synthesizes real neural English speech via Piper ONNX (Public Domain en_US-ljspeech-medium).

    For Telugu/Hindi (or explicit test-only fallback mode when weights aren't present),
    never silently mislabels placeholder audio as real speech.
    """

    def __init__(
        self,
        voice_model_path: Optional[Path] = None,
        allow_placeholder_for_non_english: bool = True,
        require_real_english_tts: bool = True,
    ) -> None:
        self.voice_model_path = voice_model_path or DEFAULT_PIPER_EN_MODEL
        self.allow_placeholder_for_non_english = allow_placeholder_for_non_english
        self.require_real_english_tts = require_real_english_tts
        self._loaded_voice = None

    def _get_piper_voice(self):
        if self._loaded_voice is None:
            from piper import PiperVoice

            self._loaded_voice = PiperVoice.load(str(self.voice_model_path))
        return self._loaded_voice

    def synthesize_narration(
        self,
        text: str,
        language: LanguageCode,
        target_duration: float,
        output_path: Path,
        voice_style: str = "warm_storyteller",
    ) -> EngineArtifact:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.perf_counter()

        if language == "en":
            if not self.voice_model_path.exists():
                raise RuntimeError(
                    f"Real English Piper voice checkpoint missing at {self.voice_model_path}. "
                    "Will not silently substitute placeholder audio."
                )
            try:
                from piper.config import SynthesisConfig

                voice = self._get_piper_voice()
                syn_cfg = SynthesisConfig(length_scale=1.08, noise_scale=0.55, noise_w_scale=0.75)
                with wave.open(str(output_path), "wb") as wf:
                    voice.synthesize_wav(text, wf, syn_config=syn_cfg)
                raw_speech_dur = read_wav_duration(output_path)
                final_dur = _pad_wav_silence(output_path, pad_start_s=0.35, pad_end_s=0.55)
                gen_time = round(time.perf_counter() - t0, 3)

                return EngineArtifact(
                    asset_type="tts",
                    file_path=output_path,
                    provider_name="piper_tts_onnx",
                    model_id=self.voice_model_path.stem,
                    license_name="GPL-3.0 (piper-tts) + Public Domain (LJ Speech Dataset)",
                    commercial_use_allowed=True,
                    is_fallback=False,
                    duration_seconds=final_dur,
                    metadata={
                        "language": language,
                        "voice_style": voice_style,
                        "speech_only_duration_seconds": raw_speech_dur,
                        "padded_duration_seconds": final_dur,
                        "generation_time_seconds": gen_time,
                        "real_time_factor": round(gen_time / max(0.1, raw_speech_dur), 3),
                        "is_real_speech": True,
                    },
                )
            except Exception as exc:
                if self.require_real_english_tts:
                    raise RuntimeError(f"Piper English TTS synthesis failed: {exc}") from exc

        if not self.allow_placeholder_for_non_english:
            raise RuntimeError(
                f"No real neural voice weights installed locally for language '{language}'."
            )

        # Explicit non-English placeholder bed (for te/hi pipeline tests when Indic weights aren't downloaded)
        sr = 22050
        n_samples = int(sr * max(1.0, target_duration))
        t = np.linspace(0.0, target_duration, n_samples, endpoint=False)
        syllable_env = 0.5 * (1.0 + np.sin(2.0 * math.pi * 2.2 * t))
        base_freq = {"en": 240.0, "te": 255.0, "hi": 230.0}.get(language, 240.0)
        tone = 0.08 * syllable_env * (
            0.7 * np.sin(2.0 * math.pi * base_freq * t)
            + 0.3 * np.sin(2.0 * math.pi * (base_freq * 1.5) * t)
        )
        fade = min(int(sr * 0.1), n_samples // 4)
        tone[:fade] *= np.linspace(0.0, 1.0, fade)
        tone[-fade:] *= np.linspace(1.0, 0.0, fade)
        _write_wav(output_path, tone, sr)

        return EngineArtifact(
            asset_type="tts",
            file_path=output_path,
            provider_name="synthetic_cadence_tts_placeholder",
            model_id="nexus_cadence_placeholder_v1",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=True,
            fallback_disclosure=(
                f"Placeholder cadence audio for '{language}': Indic/Telugu Piper or Indic-Parler weights not downloaded."
            ),
            duration_seconds=target_duration,
            metadata={"language": language, "is_real_speech": False},
        )


class KokoroTTSAdapter(TTSEngine):
    """Interface adapter for hexgrad/kokoro (Apache 2.0, supports en and hi; NOT te)."""

    SUPPORTED_LANGUAGES = {"en", "hi"}

    def synthesize_narration(
        self,
        text: str,
        language: LanguageCode,
        target_duration: float,
        output_path: Path,
        voice_style: str = "warm_storyteller",
    ) -> EngineArtifact:
        if language not in self.SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Kokoro-82M does not natively support '{language}'. Route Telugu ('te') to Indic Parler-TTS or Piper."
            )
        raise RuntimeError(
            "Kokoro-82M package/weights are not installed locally. Piper en_US-ljspeech-medium is active for English."
        )


class IndicParlerTTSAdapter(TTSEngine):
    """Interface adapter for ai4bharat/Indic-Parler-TTS (Apache 2.0, supports en, te, hi)."""

    SUPPORTED_LANGUAGES = {"en", "te", "hi"}

    def synthesize_narration(
        self,
        text: str,
        language: LanguageCode,
        target_duration: float,
        output_path: Path,
        voice_style: str = "warm_storyteller",
    ) -> EngineArtifact:
        raise RuntimeError(
            "Indic Parler-TTS weights (~3.5 GB) are not downloaded locally. Run on GPU worker or download weights explicitly."
        )


class ProceduralMusicEngine(MusicEngine):
    """Generates warm original pentatonic storybook background music (MIT/Original)."""

    def generate_background_music(
        self, mood: str, duration_seconds: float, output_path: Path
    ) -> EngineArtifact:
        sr = 22050
        n_samples = int(sr * max(1.0, duration_seconds))
        t = np.linspace(0.0, duration_seconds, n_samples, endpoint=False)

        # Warm F-major / C-major storybook music-box & soft flute motif
        melody = [261.63, 329.63, 392.00, 440.00, 392.00, 329.63, 293.66, 392.00]
        signal = np.zeros(n_samples, dtype=np.float64)
        note_dur = 0.65
        step_samples = int(sr * note_dur)

        for idx, start in enumerate(range(0, n_samples, step_samples)):
            end = min(n_samples, start + step_samples)
            seg_len = end - start
            freq = melody[(idx + (2 if mood == "gentle_lullaby" else 0)) % len(melody)]
            seg_t = np.linspace(0.0, seg_len / sr, seg_len, endpoint=False)
            attack = np.minimum(1.0, seg_t / 0.04)
            decay = np.exp(-2.6 * seg_t)
            signal[start:end] += 0.14 * attack * decay * (
                0.75 * np.sin(2.0 * math.pi * freq * seg_t)
                + 0.25 * np.sin(2.0 * math.pi * (freq * 2.0) * seg_t)
            )

        # Gentle warm bass pad
        chord_freq = 130.81
        signal += 0.05 * np.sin(2.0 * math.pi * chord_freq * t)
        signal += 0.03 * np.sin(2.0 * math.pi * 196.00 * t)
        fade = min(int(sr * 0.8), n_samples // 6)
        signal[:fade] *= np.linspace(0.0, 1.0, fade)
        signal[-fade:] *= np.linspace(1.0, 0.0, fade)
        _write_wav(output_path, signal, sr)

        return EngineArtifact(
            asset_type="music",
            file_path=output_path,
            provider_name="procedural_chime_music",
            model_id="pentatonic_storybook_v2",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=False,
            fallback_disclosure="Original procedural pentatonic storybook music (100% commercial-safe).",
            duration_seconds=duration_seconds,
            metadata={"mood": mood},
        )


class ProceduralSFXEngine(SFXEngine):
    """Generates clean chime, sparkle, and footstep/rustle sound effects locally."""

    def generate_sfx(
        self, cue: str, duration_seconds: float, output_path: Path
    ) -> EngineArtifact:
        sr = 22050
        dur = min(max(0.45, duration_seconds), 1.4)
        n_samples = int(sr * dur)
        t = np.linspace(0.0, dur, n_samples, endpoint=False)
        if "sparkle" in cue:
            env = np.exp(-4.2 * t)
            audio = 0.16 * env * (
                0.6 * np.sin(2.0 * math.pi * 1046.5 * t)
                + 0.4 * np.sin(2.0 * math.pi * 1567.98 * t)
            )
        else:
            env = np.exp(-4.8 * t)
            audio = 0.16 * env * (
                0.7 * np.sin(2.0 * math.pi * 783.99 * t)
                + 0.3 * np.sin(2.0 * math.pi * 1174.66 * t)
            )
        _write_wav(output_path, audio, sr)

        return EngineArtifact(
            asset_type="sfx",
            file_path=output_path,
            provider_name="procedural_sfx",
            model_id="harmonic_sfx_v2",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=False,
            duration_seconds=dur,
            metadata={"cue": cue},
        )
