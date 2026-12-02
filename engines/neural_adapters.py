"""Modular Neural AI generation adapters (ComfyUI, FLUX, Wan, LTX-Video) and capability reporting."""

from __future__ import annotations

import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List

import httpx

from backend.config import Settings
from engines.blender_3d_engine import Blender3DProvider
from engines.hardware_profiler import profile_hardware
from engines.lipsync_engine import RhubarbLipSyncAdapter


class NeuralWorkflowAdapter(ABC):
    provider_id: str
    supported_workflows: List[str]
    required_vram_gb: float
    license_name: str

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @abstractmethod
    def capability_status(self) -> Dict[str, Any]:
        """Return live availability status without faking generation."""

    def execute_text_to_image(self, prompt: str, output_path: Path) -> Dict[str, Any]:
        status = self.capability_status()
        if not status["available"]:
            raise RuntimeError(f"{self.provider_id} unavailable: {status['reason']}")
        raise RuntimeError(f"{self.provider_id} requires an active ComfyUI workflow template.")

    def execute_image_to_video(self, image_path: Path, prompt: str, output_path: Path) -> Dict[str, Any]:
        status = self.capability_status()
        if not status["available"]:
            raise RuntimeError(f"{self.provider_id} unavailable: {status['reason']}")
        raise RuntimeError(f"{self.provider_id} requires an active ComfyUI I2V workflow template.")

    def execute_text_to_video(self, prompt: str, output_path: Path) -> Dict[str, Any]:
        status = self.capability_status()
        if not status["available"]:
            raise RuntimeError(f"{self.provider_id} unavailable: {status['reason']}")
        raise RuntimeError(f"{self.provider_id} requires an active ComfyUI T2V workflow template.")


class ComfyUIWorkflowAdapter(NeuralWorkflowAdapter):
    provider_id = "comfyui"
    supported_workflows = ["text_to_image", "image_to_video", "text_to_video"]
    required_vram_gb = 12.0
    license_name = "GPL-3.0 (execution engine)"

    def capability_status(self) -> Dict[str, Any]:
        url = self.settings.comfyui_url.strip().rstrip("/")
        if not url:
            return {
                "provider": self.provider_id,
                "available": False,
                "workflows": self.supported_workflows,
                "reason": "NEXUS_COMFYUI_URL is not configured and no local CUDA GPU is available.",
            }
        try:
            r = httpx.get(f"{url}/system_stats", timeout=2.5)
            ok = r.status_code == 200
            return {
                "provider": self.provider_id,
                "available": ok,
                "workflows": self.supported_workflows,
                "reason": None if ok else f"ComfyUI returned HTTP {r.status_code}",
            }
        except Exception as exc:
            return {
                "provider": self.provider_id,
                "available": False,
                "workflows": self.supported_workflows,
                "reason": f"ComfyUI endpoint unreachable: {exc}",
            }


class FLUXSchnellAdapter(NeuralWorkflowAdapter):
    provider_id = "flux_1_schnell"
    supported_workflows = ["text_to_image"]
    required_vram_gb = 12.0
    license_name = "Apache-2.0 (commercial unrestricted)"

    def capability_status(self) -> Dict[str, Any]:
        hw = profile_hardware()
        comfy_ok = ComfyUIWorkflowAdapter(self.settings).capability_status()["available"]
        local_ok = bool(hw["cuda_available"] and hw["vram_gb"] >= self.required_vram_gb)
        return {
            "provider": self.provider_id,
            "available": local_ok or comfy_ok,
            "workflows": self.supported_workflows,
            "license": self.license_name,
            "reason": (
                None
                if (local_ok or comfy_ok)
                else f"Requires >={self.required_vram_gb} GB CUDA VRAM (local CUDA={hw['cuda_available']}, VRAM={hw['vram_gb']} GB) or remote ComfyUI."
            ),
        }


class WanVideoAdapter(NeuralWorkflowAdapter):
    provider_id = "wan_2_1_and_2_2"
    supported_workflows = ["text_to_video", "image_to_video"]
    required_vram_gb = 12.0
    license_name = "Apache-2.0 (commercial unrestricted)"

    def capability_status(self) -> Dict[str, Any]:
        hw = profile_hardware()
        comfy_ok = ComfyUIWorkflowAdapter(self.settings).capability_status()["available"]
        local_ok = bool(hw["cuda_available"] and hw["vram_gb"] >= 8.0)
        return {
            "provider": self.provider_id,
            "available": local_ok or comfy_ok,
            "workflows": self.supported_workflows,
            "license": self.license_name,
            "reason": (
                None
                if (local_ok or comfy_ok)
                else "Requires >=8-12 GB CUDA VRAM (1.3B/5B) or >=16-24 GB (14B) via local CUDA or remote ComfyUI."
            ),
        }


class LTXVideoAdapter(NeuralWorkflowAdapter):
    provider_id = "ltx_video"
    supported_workflows = ["image_to_video", "text_to_video"]
    required_vram_gb = 12.0
    license_name = "LTX Community License (free commercial <$10M ARR)"

    def capability_status(self) -> Dict[str, Any]:
        hw = profile_hardware()
        comfy_ok = ComfyUIWorkflowAdapter(self.settings).capability_status()["available"]
        local_ok = bool(hw["cuda_available"] and hw["vram_gb"] >= self.required_vram_gb)
        return {
            "provider": self.provider_id,
            "available": local_ok or comfy_ok,
            "workflows": self.supported_workflows,
            "license": self.license_name,
            "reason": (
                None
                if (local_ok or comfy_ok)
                else "Requires >=12-16 GB CUDA VRAM or remote ComfyUI server."
            ),
        }


def get_all_provider_capabilities(settings: Settings) -> Dict[str, Any]:
    """Return unified real capability matrix across 2D, 3D, TTS, Lip-Sync, and Neural Video."""
    blender = Blender3DProvider().capability_status()
    rhubarb = RhubarbLipSyncAdapter()
    piper_ready = (
        Path(__file__).resolve().parent.parent
        / "models"
        / "weights"
        / "piper"
        / "en_US-ljspeech-medium.onnx"
    ).exists()

    return {
        "local_engines": {
            "2d_layered_animation": {
                "available": True,
                "provider": "procedural_layered_2d_animator",
                "reason": None,
            },
            "software_3d_rasterizer": {
                "available": True,
                "provider": "software_3d_rasterizer",
                "reason": None,
            },
            "blender_3d": blender,
            "piper_english_tts": {
                "available": piper_ready,
                "provider": "piper_tts_onnx",
                "model": "en_US-ljspeech-medium (Public Domain)",
                "reason": None if piper_ready else "Piper voice checkpoint missing.",
            },
            "phoneme_lip_sync": {
                "available": piper_ready,
                "provider": "piper_ipa_phonemes_plus_rms_envelope",
                "rhubarb_cli_installed": rhubarb.is_available(),
                "reason": None if piper_ready else "Requires Piper phonemes or Rhubarb CLI.",
            },
            "ffmpeg": {
                "available": shutil.which("ffmpeg") is not None,
                "provider": "ffmpeg_cli",
                "reason": None,
            },
        },
        "neural_adapters": [
            ComfyUIWorkflowAdapter(settings).capability_status(),
            FLUXSchnellAdapter(settings).capability_status(),
            WanVideoAdapter(settings).capability_status(),
            LTXVideoAdapter(settings).capability_status(),
        ],
    }
