"""Audio generation engines: TTS (Piper/Kokoro/Indic-Parler + safe fallback), Music, SFX."""

from __future__ import annotations

import math
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Optional

import numpy as np

from agents.schemas import LanguageCode
from engines.interfaces import EngineArtifact, MusicEngine, SFXEngine, TTSEngine


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())


class PiperOrFallbackTTSEngine(TTSEngine):
    """Uses local Piper ONNX CLI if installed with a verified voice; otherwise produces
    an explicit synthetic narration timing track so downstream mixing & captions run cleanly.
    """

    def __init__(self, voice_model_path: Optional[Path] = None) -> None:
        self.piper_exe = shutil.which("piper")
        self.voice_model_path = voice_model_path

    def synthesize_narration(
        self,
        text: str,
        language: LanguageCode,
        target_duration: float,
        output_path: Path,
        voice_style: str = "warm_storyteller",
    ) -> EngineArtifact:
        if self.piper_exe and self.voice_model_path and self.voice_model_path.exists():
            output_path.parent.mkdir(parents=True, exist_ok=True)
            proc = subprocess.run(
                [
                    self.piper_exe,
                    "--model",
                    str(self.voice_model_path),
                    "--output_file",
                    str(output_path),
                ],
                input=text,
                text=True,
                capture_output=True,
                timeout=60,
            )
            if proc.returncode == 0 and output_path.exists():
                return EngineArtifact(
                    asset_type="tts",
                    file_path=output_path,
                    provider_name="piper_tts_onnx",
                    model_id=self.voice_model_path.stem,
                    license_name="GPL-3.0 (Piper) + Voice License",
                    commercial_use_allowed=True,
                    is_fallback=False,
                    duration_seconds=target_duration,
                    metadata={"language": language, "voice_style": voice_style},
                )

        # Honest zero-weight local fallback: rhythmic gentle cadence audio bed matched to duration
        sr = 22050
        n_samples = int(sr * max(1.0, target_duration))
        t = np.linspace(0.0, target_duration, n_samples, endpoint=False)
        # Soft syllabic envelope to mimic speech phrasing cleanly at low volume
        syllable_env = 0.5 * (1.0 + np.sin(2.0 * math.pi * 2.2 * t))
        base_freq = {"en": 240.0, "te": 255.0, "hi": 230.0}.get(language, 240.0)
        tone = 0.08 * syllable_env * (
            0.7 * np.sin(2.0 * math.pi * base_freq * t)
            + 0.3 * np.sin(2.0 * math.pi * (base_freq * 1.5) * t)
        )
        # Fade edges cleanly
        fade = min(int(sr * 0.1), n_samples // 4)
        tone[:fade] *= np.linspace(0.0, 1.0, fade)
        tone[-fade:] *= np.linspace(1.0, 0.0, fade)
        _write_wav(output_path, tone, sr)

        return EngineArtifact(
            asset_type="tts",
            file_path=output_path,
            provider_name="synthetic_cadence_tts_fallback",
            model_id="nexus_cadence_placeholder_v1",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=True,
            fallback_disclosure=(
                f"TTS fallback active for '{language}': Piper/Kokoro/Indic-Parler voice weights not downloaded yet."
            ),
            duration_seconds=target_duration,
            metadata={"language": language, "text_length": len(text)},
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
            "Kokoro-82M package/weights are not installed locally. Install hexgrad/kokoro to enable local neural TTS."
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
    """Generates gentle pentatonic children's story background music locally (MIT/Original)."""

    def generate_background_music(
        self, mood: str, duration_seconds: float, output_path: Path
    ) -> EngineArtifact:
        sr = 22050
        n_samples = int(sr * max(1.0, duration_seconds))
        t = np.linspace(0.0, duration_seconds, n_samples, endpoint=False)

        # C major pentatonic notes (Hz)
        notes = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25]
        signal = np.zeros(n_samples, dtype=np.float64)
        note_dur = 0.75
        step_samples = int(sr * note_dur)

        for idx, start in enumerate(range(0, n_samples, step_samples)):
            end = min(n_samples, start + step_samples)
            seg_len = end - start
            freq = notes[(idx * 2 + (1 if mood == "gentle_lullaby" else 0)) % len(notes)]
            seg_t = np.linspace(0.0, seg_len / sr, seg_len, endpoint=False)
            env = np.exp(-3.2 * seg_t)
            signal[start:end] += 0.14 * env * (
                0.8 * np.sin(2.0 * math.pi * freq * seg_t)
                + 0.2 * np.sin(2.0 * math.pi * (freq * 2.0) * seg_t)
            )

        # Warm low pad
        signal += 0.04 * np.sin(2.0 * math.pi * 130.81 * t)
        _write_wav(output_path, signal, sr)

        return EngineArtifact(
            asset_type="music",
            file_path=output_path,
            provider_name="procedural_chime_music",
            model_id="pentatonic_synthesizer_v1",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=True,
            fallback_disclosure="Procedural pentatonic synth music (commercial-safe replacement for CC-BY-NC MusicGen).",
            duration_seconds=duration_seconds,
            metadata={"mood": mood},
        )


class ProceduralSFXEngine(SFXEngine):
    """Generates clean chime and sparkle sound effects locally."""

    def generate_sfx(
        self, cue: str, duration_seconds: float, output_path: Path
    ) -> EngineArtifact:
        sr = 22050
        dur = min(max(0.4, duration_seconds), 1.5)
        n_samples = int(sr * dur)
        t = np.linspace(0.0, dur, n_samples, endpoint=False)
        freq = 880.0 if "chime" in cue else 1174.66
        env = np.exp(-5.0 * t)
        audio = 0.18 * env * np.sin(2.0 * math.pi * freq * t)
        _write_wav(output_path, audio, sr)

        return EngineArtifact(
            asset_type="sfx",
            file_path=output_path,
            provider_name="procedural_sfx",
            model_id="harmonic_sfx_v1",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=True,
            duration_seconds=dur,
            metadata={"cue": cue},
        )
