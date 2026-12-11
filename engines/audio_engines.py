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


def _filtered_noise(rng: np.random.Generator, n: int, cutoff_alpha: float = 0.08) -> np.ndarray:
    """Generate smooth brown/pinkish organic noise via single-pole IIR without SciPy."""
    white = rng.standard_normal(n)
    out = np.empty(n, dtype=np.float64)
    acc = 0.0
    a = max(0.005, min(0.95, cutoff_alpha))
    one_m = 1.0 - a
    for i in range(n):
        acc = one_m * acc + a * white[i]
        out[i] = acc
    peak = float(np.max(np.abs(out))) if n else 1.0
    return out / max(peak, 1e-6)


class ProceduralMusicEngine(MusicEngine):
    """Generates emotion-aware original acoustic/cinematic background stems (MIT/Original)."""

    MOOD_PRESETS: dict = {
        "emotional_strings_piano": {
            "chords": [(293.66, 349.23, 440.00), (220.00, 261.63, 329.63), (233.08, 293.66, 349.23), (261.63, 329.63, 392.00)],
            "melody": [440.00, 392.00, 349.23, 329.63, 293.66, 349.23, 329.63, 261.63],
            "note_dur": 0.90,
            "pad_weight": 0.12,
            "lead_weight": 0.13,
            "warmth": 0.9,
        },
        "uplifting_minimal_tech": {
            "chords": [(130.81, 196.00, 246.94), (146.83, 220.00, 261.63), (164.81, 246.94, 293.66), (146.83, 220.00, 261.63)],
            "melody": [523.25, 392.00, 440.00, 392.00, 587.33, 440.00, 493.88, 392.00],
            "note_dur": 0.56,
            "pad_weight": 0.09,
            "lead_weight": 0.11,
            "warmth": 0.65,
        },
        "documentary_mystery": {
            "chords": [(110.00, 164.81, 220.00), (98.00, 146.83, 196.00), (103.83, 155.56, 207.65), (98.00, 146.83, 196.00)],
            "melody": [329.63, 293.66, 261.63, 246.94, 220.00, 261.63, 246.94, 220.00],
            "note_dur": 1.10,
            "pad_weight": 0.14,
            "lead_weight": 0.09,
            "warmth": 0.95,
        },
        "playful_woodland": {
            "chords": [(196.00, 246.94, 293.66), (130.81, 164.81, 196.00), (146.83, 220.00, 293.66), (196.00, 246.94, 293.66)],
            "melody": [392.00, 493.88, 587.33, 523.25, 440.00, 392.00, 329.63, 392.00],
            "note_dur": 0.62,
            "pad_weight": 0.09,
            "lead_weight": 0.13,
            "warmth": 0.85,
        },
    }

    def _select_preset(self, mood: str) -> dict:
        m = (mood or "warm_wonder").lower()
        if any(k in m for k in ("tech", "modern", "clean", "tutorial", "minimal")):
            return self.MOOD_PRESETS["uplifting_minimal_tech"]
        if any(k in m for k in ("mystery", "doc", "history", "deep", "cosmic", "curious", "reflective")):
            return self.MOOD_PRESETS["documentary_mystery"]
        if any(k in m for k in ("sad", "drama", "emotional", "piano", "strings", "empathetic", "tense", "vulnerable")):
            return self.MOOD_PRESETS["emotional_strings_piano"]
        return self.MOOD_PRESETS["playful_woodland"]

    def generate_background_music(
        self, mood: str, duration_seconds: float, output_path: Path
    ) -> EngineArtifact:
        sr = 24000
        dur = max(1.0, float(duration_seconds))
        n_samples = int(sr * dur)
        preset = self._select_preset(mood)
        chords = preset["chords"]
        melody = preset["melody"]
        note_dur = float(preset["note_dur"])
        step_samples = max(1, int(sr * note_dur))

        signal = np.zeros(n_samples, dtype=np.float64)
        # Warm felt-piano / marimba melody with soft harmonic roll-off
        for idx, start in enumerate(range(0, n_samples, step_samples)):
            end = min(n_samples, start + step_samples)
            seg_len = end - start
            freq = melody[idx % len(melody)]
            seg_t = np.linspace(0.0, seg_len / sr, seg_len, endpoint=False)
            attack = np.minimum(1.0, seg_t / 0.055)
            decay = np.exp(-2.1 * seg_t)
            tone = (
                0.76 * np.sin(2.0 * math.pi * freq * seg_t)
                + 0.18 * np.sin(2.0 * math.pi * (freq * 2.0) * seg_t)
                + 0.06 * np.sin(2.0 * math.pi * (freq * 0.5) * seg_t)
            )
            signal[start:end] += preset["lead_weight"] * attack * decay * tone

        # Evolving warm string triad pad (1 chord per 2 melody notes) with gentle detune shimmer
        chord_samples = max(1, step_samples * 2)
        for cidx, start in enumerate(range(0, n_samples, chord_samples)):
            end = min(n_samples, start + chord_samples)
            seg_len = end - start
            seg_t = np.linspace(0.0, seg_len / sr, seg_len, endpoint=False)
            env = np.minimum(1.0, seg_t / 0.25) * np.minimum(1.0, (seg_len / sr - seg_t) / 0.25)
            triad = chords[cidx % len(chords)]
            pad = np.zeros(seg_len, dtype=np.float64)
            for f in triad:
                pad += 0.34 * np.sin(2.0 * math.pi * f * seg_t) + 0.12 * np.sin(2.0 * math.pi * (f * 1.003) * seg_t)
            signal[start:end] += preset["pad_weight"] * np.maximum(0.0, env) * pad

        # Ultra-gentle analog room warmth (-44 dB)
        rng = np.random.default_rng(42)
        signal += 0.006 * _filtered_noise(rng, n_samples, cutoff_alpha=0.04)

        fade = min(int(sr * 1.0), n_samples // 5)
        if fade > 1:
            signal[:fade] *= np.linspace(0.0, 1.0, fade)
            signal[-fade:] *= np.linspace(1.0, 0.0, fade)
        peak = float(np.max(np.abs(signal))) if n_samples else 1.0
        if peak > 0.38:
            signal = signal * (0.38 / peak)
        _write_wav(output_path, signal, sr)

        return EngineArtifact(
            asset_type="music",
            file_path=output_path,
            provider_name="procedural_cinema_music",
            model_id="nexus_emotion_score_v3",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=False,
            fallback_disclosure=f"Original emotion-aware stem ('{mood}', zero third-party copyright risk).",
            duration_seconds=dur,
            metadata={"mood": mood, "sample_rate": sr},
        )


class ProceduralSFXEngine(SFXEngine):
    """Generates contextual environmental ambience and real acoustic foley SFX locally (MIT)."""

    def generate_sfx(
        self, cue: str, duration_seconds: float, output_path: Path
    ) -> EngineArtifact:
        sr = 24000
        q = (cue or "room_tone").lower()
        dur = min(max(0.35, float(duration_seconds)), 3.0)
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        rng = np.random.default_rng(abs(hash(q)) % (2**31))

        if any(k in q for k in ("fire", "crackle", "hearth", "ember", "kiln")):
            # Warm hearth crackle pops + subtle low ember bed
            audio = 0.045 * _filtered_noise(rng, n, cutoff_alpha=0.05)
            for _ in range(int(dur * 14)):
                pos = int(rng.integers(int(0.02 * sr), max(int(0.03 * sr), n - int(0.04 * sr))))
                plen = min(int(0.03 * sr), n - pos)
                pt = np.linspace(0.0, plen / sr, plen, endpoint=False)
                pf = float(rng.uniform(1100.0, 2900.0))
                audio[pos:pos + plen] += 0.14 * np.exp(-95.0 * pt) * (
                    0.5 * np.sin(2.0 * math.pi * pf * pt) + 0.5 * _filtered_noise(rng, plen, 0.35)
                )
        elif any(k in q for k in ("water_brook", "brook", "river", "stream")):
            babble = _filtered_noise(rng, n, cutoff_alpha=0.18) * 0.065
            swell = 0.65 + 0.35 * np.sin(2.0 * math.pi * 1.15 * t)
            audio = babble * swell
            for w_start in range(int(sr * 0.1), n - int(sr * 0.09), int(sr * 0.24)):
                wt = np.linspace(0.0, 0.06, int(sr * 0.06), endpoint=False)
                audio[w_start:w_start + len(wt)] += 0.028 * np.exp(-42.0 * wt) * np.sin(2.0 * math.pi * (680 + (w_start % 380)) * wt)
        elif any(k in q for k in ("rain", "drizzle", "storm")):
            patter = _filtered_noise(rng, n, cutoff_alpha=0.22) * 0.09
            swell = 0.7 + 0.3 * np.sin(2.0 * math.pi * 0.45 * t)
            audio = patter * swell
            # Subtle water droplet pings
            for d_start in range(int(sr * 0.15), n - int(sr * 0.1), int(sr * 0.28)):
                dt = np.linspace(0.0, 0.08, int(sr * 0.08), endpoint=False)
                audio[d_start:d_start + len(dt)] += 0.035 * np.exp(-38.0 * dt) * np.sin(2.0 * math.pi * (900 + (d_start % 300)) * dt)
        elif any(k in q for k in ("footstep", "step", "walk")):
            audio = np.zeros(n, dtype=np.float64)
            step_offsets = [0.05, min(0.45, dur * 0.45)]
            for off in step_offsets:
                s0 = int(off * sr)
                slen = min(int(0.16 * sr), n - s0)
                if slen > 8:
                    st = np.linspace(0.0, slen / sr, slen, endpoint=False)
                    thud = 0.22 * np.exp(-26.0 * st) * np.sin(2.0 * math.pi * 92.0 * st)
                    grit = 0.07 * np.exp(-32.0 * st) * _filtered_noise(rng, slen, 0.16)
                    audio[s0:s0 + slen] += thud + grit
        elif any(k in q for k in ("door", "latch", "knock")):
            audio = np.zeros(n, dtype=np.float64)
            thump_n = min(n, int(0.22 * sr))
            tt = np.linspace(0.0, thump_n / sr, thump_n, endpoint=False)
            audio[:thump_n] += 0.24 * np.exp(-22.0 * tt) * np.sin(2.0 * math.pi * 115.0 * tt)
            latch_s = min(n - 200, int(0.14 * sr))
            lt = np.linspace(0.0, 0.06, min(int(0.06 * sr), n - latch_s), endpoint=False)
            audio[latch_s:latch_s + len(lt)] += 0.12 * np.exp(-55.0 * lt) * np.sin(2.0 * math.pi * 1450.0 * lt)
        elif any(k in q for k in ("cup", "coffee", "ceramic", "clink")):
            env = np.exp(-16.0 * t)
            audio = 0.12 * env * (
                0.6 * np.sin(2.0 * math.pi * 1860.0 * t)
                + 0.3 * np.sin(2.0 * math.pi * 2790.0 * t)
                + 0.2 * np.sin(2.0 * math.pi * 320.0 * t)
            )
        elif any(k in q for k in ("wind", "breeze", "brook", "river")):
            mod = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(2.0 * math.pi * 0.6 * t))
            audio = 0.08 * mod * _filtered_noise(rng, n, cutoff_alpha=0.08)
        elif any(k in q for k in ("bird", "chirp", "forest", "woodland")):
            audio = 0.03 * _filtered_noise(rng, n, cutoff_alpha=0.06)
            for start_s in (0.08, 0.38):
                s0 = int(start_s * sr)
                clen = min(int(0.14 * sr), n - s0)
                if clen > 10:
                    ct = np.linspace(0.0, clen / sr, clen, endpoint=False)
                    f_sweep = 2100.0 + 750.0 * np.sin(2.0 * math.pi * 9.0 * ct)
                    audio[s0:s0 + clen] += 0.11 * np.exp(-14.0 * ct) * np.sin(2.0 * math.pi * f_sweep * ct)
        elif any(k in q for k in ("ui", "click", "keyboard", "whoosh", "swoosh")):
            if "whoosh" in q or "swoosh" in q:
                env = np.sin(math.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.6
                audio = 0.14 * env * _filtered_noise(rng, n, cutoff_alpha=0.25)
            else:
                dt = t[:min(n, int(0.04 * sr))]
                click = 0.18 * np.exp(-90.0 * dt) * (np.sin(2.0 * math.pi * 1250.0 * dt) + 0.4 * _filtered_noise(rng, len(dt), 0.35))
                audio = np.zeros(n, dtype=np.float64)
                audio[:len(click)] = click
        elif any(k in q for k in ("room_tone", "cafe_ambience", "ambience")):
            audio = 0.016 * _filtered_noise(rng, n, cutoff_alpha=0.05)
        elif "sparkle" in q:
            env = np.exp(-4.5 * t)
            audio = 0.11 * env * (0.65 * np.sin(2.0 * math.pi * 880.0 * t) + 0.35 * np.sin(2.0 * math.pi * 1318.5 * t))
        else:
            env = np.exp(-5.0 * t)
            audio = 0.11 * env * (0.7 * np.sin(2.0 * math.pi * 659.25 * t) + 0.3 * np.sin(2.0 * math.pi * 987.77 * t))

        fade = min(int(sr * 0.05), n // 6)
        if fade > 1:
            audio[:fade] *= np.linspace(0.0, 1.0, fade)
            audio[-fade:] *= np.linspace(1.0, 0.0, fade)
        _write_wav(output_path, audio, sr)

        return EngineArtifact(
            asset_type="sfx",
            file_path=output_path,
            provider_name="procedural_foley_sfx",
            model_id="nexus_foley_sfx_v3",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=False,
            duration_seconds=dur,
            metadata={"cue": cue, "sample_rate": sr},
        )
