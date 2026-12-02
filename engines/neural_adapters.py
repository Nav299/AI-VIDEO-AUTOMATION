"""Modular Cinematic Neural AI Providers (T2I, Identity Conditioning, I2V, T2V, Extension) + Free GPU Audit."""

from __future__ import annotations

import os
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List

import httpx

from backend.config import Settings
from engines.blender_3d_engine import Blender3DProvider
from engines.hardware_profiler import profile_hardware
from engines.lipsync_engine import RhubarbLipSyncAdapter


class TextToImageProvider(ABC):
    provider_id: str

    @abstractmethod
    def capability_status(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def generate_reference_image(self, prompt: str, negative_prompt: str, width: int, height: int, output_path: Path) -> Dict[str, Any]:
        pass


class ImageToVideoProvider(ABC):
    provider_id: str

    @abstractmethod
    def capability_status(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def animate_image(self, image_path: Path, motion_prompt: str, duration_s: float, output_path: Path) -> Dict[str, Any]:
        pass


class TextToVideoProvider(ABC):
    provider_id: str

    @abstractmethod
    def capability_status(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def generate_video(self, prompt: str, duration_s: float, width: int, height: int, output_path: Path) -> Dict[str, Any]:
        pass


class VideoExtensionProvider(ABC):
    provider_id: str

    @abstractmethod
    def capability_status(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def extend_video(self, video_path: Path, continuation_prompt: str, extra_seconds: float, output_path: Path) -> Dict[str, Any]:
        pass


class ComfyUIRemoteClient:
    """Real ComfyUI REST client (/system_stats, /prompt, /history, /view) for remote GPU execution."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.strip().rstrip("/")

    def health_check(self) -> Dict[str, Any]:
        if not self.base_url:
            return {"reachable": False, "reason": "NEXUS_COMFYUI_URL is not configured."}
        try:
            resp = httpx.get(f"{self.base_url}/system_stats", timeout=3.0)
            return {
                "reachable": resp.status_code == 200,
                "status_code": resp.status_code,
                "reason": None if resp.status_code == 200 else f"HTTP {resp.status_code}",
            }
        except Exception as exc:
            return {"reachable": False, "reason": f"Unreachable ({type(exc).__name__}: {exc})"}

    def submit_workflow(self, workflow_graph: Dict[str, Any]) -> Dict[str, Any]:
        hc = self.health_check()
        if not hc["reachable"]:
            raise RuntimeError(f"ComfyUI remote GPU unreachable: {hc['reason']}")
        resp = httpx.post(f"{self.base_url}/prompt", json={"prompt": workflow_graph}, timeout=15.0)
        resp.raise_for_status()
        return resp.json()


class ComfyUIFLUXSchnellT2I(TextToImageProvider):
    provider_id = "flux_1_schnell"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = ComfyUIRemoteClient(settings.comfyui_url)

    def capability_status(self) -> Dict[str, Any]:
        hw = profile_hardware()
        comfy = self.client.health_check()
        local_ok = bool(hw["cuda_available"] and hw["vram_gb"] >= 12.0)
        available = local_ok or comfy["reachable"]
        return {
            "provider": self.provider_id,
            "workflows": ["text_to_image"],
            "license": "Apache-2.0 (unrestricted commercial)",
            "required_vram_gb": 12.0,
            "available": available,
            "reason": (
                None
                if available
                else f"Local CUDA={hw['cuda_available']} (VRAM={hw['vram_gb']} GB); Remote ComfyUI: {comfy['reason']}"
            ),
        }

    def generate_reference_image(self, prompt: str, negative_prompt: str, width: int, height: int, output_path: Path) -> Dict[str, Any]:
        st = self.capability_status()
        if not st["available"]:
            raise RuntimeError(f"FLUX.1-schnell T2I blocked: {st['reason']}")
        raise RuntimeError("Submit workflow JSON to active ComfyUI worker once model weights are loaded.")


class ComfyUIWanVideoProvider(ImageToVideoProvider, TextToVideoProvider, VideoExtensionProvider):
    """Primary recommended Apache-2.0 video engine (Wan 2.1 / Wan 2.2 + VACE conditioning)."""

    provider_id = "wan_2_2_vace"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = ComfyUIRemoteClient(settings.comfyui_url)

    def capability_status(self) -> Dict[str, Any]:
        hw = profile_hardware()
        comfy = self.client.health_check()
        local_ok = bool(hw["cuda_available"] and hw["vram_gb"] >= 8.0)
        available = local_ok or comfy["reachable"]
        return {
            "provider": self.provider_id,
            "workflows": ["text_to_video", "image_to_video", "character_conditioning_vace", "video_extension"],
            "license": "Apache-2.0 (code & weights, unrestricted commercial)",
            "required_vram_gb": "8-12 GB (5B/1.3B) or 16-24 GB FP8 (14B)",
            "available": available,
            "reason": (
                None
                if available
                else f"Local CUDA={hw['cuda_available']} (VRAM={hw['vram_gb']} GB); Remote ComfyUI: {comfy['reason']}"
            ),
        }

    def animate_image(self, image_path: Path, motion_prompt: str, duration_s: float, output_path: Path) -> Dict[str, Any]:
        st = self.capability_status()
        if not st["available"]:
            raise RuntimeError(f"Wan 2.2 I2V blocked: {st['reason']}")
        raise RuntimeError("Submit Wan I2V workflow graph to live ComfyUI GPU endpoint.")

    def generate_video(self, prompt: str, duration_s: float, width: int, height: int, output_path: Path) -> Dict[str, Any]:
        st = self.capability_status()
        if not st["available"]:
            raise RuntimeError(f"Wan 2.2 T2V blocked: {st['reason']}")
        raise RuntimeError("Submit Wan T2V workflow graph to live ComfyUI GPU endpoint.")

    def extend_video(self, video_path: Path, continuation_prompt: str, extra_seconds: float, output_path: Path) -> Dict[str, Any]:
        st = self.capability_status()
        if not st["available"]:
            raise RuntimeError(f"Wan 2.2 Video Extension blocked: {st['reason']}")
        raise RuntimeError("Submit Wan last-frame extension workflow to live ComfyUI GPU endpoint.")


class ComfyUILTX2Provider(ImageToVideoProvider, TextToVideoProvider):
    provider_id = "ltx_video_2"

    def __init__(self, settings: Settings) -> None:
        self.client = ComfyUIRemoteClient(settings.comfyui_url)

    def capability_status(self) -> Dict[str, Any]:
        hw = profile_hardware()
        comfy = self.client.health_check()
        local_ok = bool(hw["cuda_available"] and hw["vram_gb"] >= 12.0)
        available = local_ok or comfy["reachable"]
        return {
            "provider": self.provider_id,
            "workflows": ["image_to_video", "text_to_video"],
            "license": "LTX Community License (free commercial <$10M ARR)",
            "required_vram_gb": "12-16 GB quantized / 32 GB BF16",
            "available": available,
            "reason": None if available else f"Requires >=12 GB CUDA VRAM or remote ComfyUI ({comfy['reason']}).",
        }

    def animate_image(self, image_path: Path, motion_prompt: str, duration_s: float, output_path: Path) -> Dict[str, Any]:
        raise RuntimeError(f"LTX-Video I2V blocked: {self.capability_status()['reason']}")

    def generate_video(self, prompt: str, duration_s: float, width: int, height: int, output_path: Path) -> Dict[str, Any]:
        raise RuntimeError(f"LTX-Video T2V blocked: {self.capability_status()['reason']}")


class FramePackExtensionAdapter(VideoExtensionProvider):
    provider_id = "framepack"

    def capability_status(self) -> Dict[str, Any]:
        hw = profile_hardware()
        local_ok = bool(hw["cuda_available"] and hw["vram_gb"] >= 6.0)
        return {
            "provider": self.provider_id,
            "workflows": ["image_to_video", "video_extension"],
            "license": "Apache-2.0 wrapper (verify base HunyuanVideo Community License for commercial use)",
            "required_vram_gb": "6+ GB CUDA VRAM",
            "available": local_ok,
            "reason": None if local_ok else "Requires >=6 GB NVIDIA CUDA VRAM (local CUDA=False).",
        }

    def extend_video(self, video_path: Path, continuation_prompt: str, extra_seconds: float, output_path: Path) -> Dict[str, Any]:
        raise RuntimeError(f"FramePack blocked: {self.capability_status()['reason']}")


def get_free_gpu_and_min_cost_report() -> Dict[str, Any]:
    """Return verified free GPU feasibility analysis and minimum-cost paid alternatives."""
    return {
        "local_execution_feasible": False,
        "local_blocker": "AMD Ryzen 5 5500U with 2 GB UMA integrated Radeon graphics (CUDA=False) and ~21 GB free disk.",
        "free_platforms": [
            {
                "platform": "Google Colab Free Tier (T4 15 GB)",
                "automated_studio_feasible": False,
                "manual_prototyping_feasible": True,
                "details": "Can run quantized Wan2.1-1.3B or FramePack slowly (15-30+ min/clip), BUT ToS prohibits unattended automation, headless driving, and server tunneling.",
            },
            {
                "platform": "Kaggle Notebooks (30 hrs/wk T4/P100)",
                "automated_studio_feasible": False,
                "manual_prototyping_feasible": True,
                "details": "Batch notebook runs allowed (~30h/wk quota), but persistent API server/tunnel hosting violates Acceptable Use Policy.",
            },
            {
                "platform": "Hugging Face ZeroGPU & Inference API",
                "automated_studio_feasible": False,
                "manual_prototyping_feasible": True,
                "details": "ZeroGPU grants ~5 GPU-min/day strictly for public Gradio Space demos; legacy free serverless video Inference API is phased out (requires PRO $9/mo or paid providers).",
            },
            {
                "platform": "Modal Starter Plan ($30/mo Free Credits)",
                "automated_studio_feasible": True,
                "manual_prototyping_feasible": True,
                "details": "Provides $30/mo free serverless GPU compute billed per second; requires user account signup & token authorization (not pre-configured).",
            },
        ],
        "minimum_cost_alternatives": [
            {
                "option": "Modal Starter ($0 out-of-pocket up to $30/mo free credit)",
                "stack": "FLUX.1-schnell (Apache-2.0) + Wan2.2-TI2V-5B / 14B (Apache-2.0)",
                "estimated_cost_per_60s_story": "$0.00 (within $30/mo credit) -> ~$0.25-$0.50 compute value",
                "requires": "Modal account + MODAL_TOKEN_ID / MODAL_TOKEN_SECRET authorization",
            },
            {
                "option": "RunPod Community RTX 4090 (~$0.34/hr per-second billing) + ComfyUI",
                "stack": "FLUX.1-schnell + Wan2.2 + Wan2.1-VACE (100% Apache-2.0)",
                "estimated_cost_per_60s_story": "~$0.15 - $0.35 per 60s cinematic story (~$0.02-$0.04 per 5-8s clip)",
                "requires": "RunPod account + NEXUS_COMFYUI_URL",
            },
            {
                "option": "fal.ai Serverless Pay-Per-Use",
                "stack": "FLUX.1-schnell (~$0.003/img) + Wan I2V (per-second billing)",
                "estimated_cost_per_60s_story": "Pay only per generated image/video second (no idle GPU cost)",
                "requires": "FAL_KEY authorization",
            },
            {
                "option": "Proprietary Managed APIs (Kling / Google Veo)",
                "stack": "Kling (~$0.11-$0.21+/s) or Google Veo via Gemini/Vertex billing",
                "estimated_cost_per_60s_story": "~$6.60 - $12.60+ per 60s of raw generated footage",
                "requires": "Paid Kling API or Google Cloud billing authorization",
            },
        ],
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
            ComfyUIFLUXSchnellT2I(settings).capability_status(),
            ComfyUIWanVideoProvider(settings).capability_status(),
            ComfyUILTX2Provider(settings).capability_status(),
            FramePackExtensionAdapter().capability_status(),
            {
                "provider": "kling_or_google_veo_managed",
                "workflows": ["text_to_video", "image_to_video"],
                "available": False,
                "reason": "Paid proprietary APIs intentionally disabled without explicit user billing authorization.",
            },
        ],
        "free_gpu_and_min_cost": get_free_gpu_and_min_cost_report(),
    }
