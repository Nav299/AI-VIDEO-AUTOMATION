"""Cinematic Generative AI Video Pipeline (T2I -> Identity Conditioning -> I2V -> FFmpeg Assembly)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from agents.cinematic_prompt_director import CinematicPromptDirector, CinematicStoryPackage
from backend.config import Settings
from engines.neural_adapters import (
    ComfyUIFLUXSchnellT2I,
    ComfyUILTX2Provider,
    ComfyUIWanVideoProvider,
    get_free_gpu_and_min_cost_report,
)


def build_comfyui_flux_t2i_graph(prompt: str, negative_prompt: str, width: int = 720, height: int = 1280) -> Dict[str, Any]:
    """Build a standard ComfyUI API graph template for FLUX.1-schnell T2I reference generation."""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "flux1-schnell.safetensors", "weight_dtype": "fp8_e4m3fn"}},
        "2": {"class_type": "DualCLIPLoader", "inputs": {"clip_name1": "t5xxl_fp8_e4m3fn.safetensors", "clip_name2": "clip_l.safetensors", "type": "flux"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": negative_prompt, "clip": ["2", 0]}},
        "6": {"class_type": "EmptySD3LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "7": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["6", 0], "seed": 42, "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
        "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "nexus_ref_frame"}},
    }


def build_comfyui_wan_i2v_graph(motion_prompt: str, negative_prompt: str, length_frames: int = 121) -> Dict[str, Any]:
    """Build a standard ComfyUI API graph template for Wan2.2 I2V animation from reference image."""
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": "nexus_ref_frame.png"}},
        "2": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_ti2v_5B_fp8.safetensors", "weight_dtype": "fp8_e4m3fn"}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": "wan2.2_vae.safetensors"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": motion_prompt, "clip": ["3", 0]}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": negative_prompt, "clip": ["3", 0]}},
        "7": {"class_type": "WanImageToVideo", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "vae": ["4", 0], "start_image": ["1", 0], "width": 720, "height": 1280, "length": length_frames, "batch_size": 1}},
        "8": {"class_type": "SaveVideo", "inputs": {"video": ["7", 0], "filename_prefix": "nexus_wan_clip"}},
    }


class CinematicNeuralPipeline:
    """Orchestrates cinematic prompt planning, ComfyUI graph preparation, and strict availability enforcement."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.t2i = ComfyUIFLUXSchnellT2I(settings)
        self.wan_i2v = ComfyUIWanVideoProvider(settings)
        self.ltx_i2v = ComfyUILTX2Provider(settings)

    def prepare_plan(
        self,
        visual_style: str = "anthropomorphic_animals",
        premise: Optional[str] = None,
        scene_count: int = 1,
        aspect_ratio: str = "9:16",
    ) -> Dict[str, Any]:
        pkg: CinematicStoryPackage = (
            CinematicPromptDirector.compose_multi_scene_story(
                visual_style=visual_style,
                premise=premise or "",
                scene_count=scene_count,
                aspect_ratio=aspect_ratio,
            )
            if scene_count > 1 and premise
            else CinematicPromptDirector.compose_benchmark_scene(
                visual_style=visual_style,
                premise=premise,
                aspect_ratio=aspect_ratio,
            )
        )

        t2i_status = self.t2i.capability_status()
        i2v_status = self.wan_i2v.capability_status()
        first_shot = pkg.shots[0]

        execution_available = bool(t2i_status["available"] and i2v_status["available"])
        blocker_reason = None
        if not execution_available:
            blocker_reason = (
                f"Neural video generation BLOCKED: T2I ({t2i_status['reason']}) | "
                f"I2V ({i2v_status['reason']}). Procedural 2D/3D fallback is NOT substituted."
            )

        return {
            "execution_status": "READY" if execution_available else "BLOCKED",
            "execution_available": execution_available,
            "blocker_reason": blocker_reason,
            "story_package": pkg.model_dump(),
            "provider_checks": {
                "t2i": t2i_status,
                "i2v_primary": i2v_status,
                "i2v_secondary": self.ltx_i2v.capability_status(),
            },
            "comfyui_workflows": {
                "t2i_flux_schnell": build_comfyui_flux_t2i_graph(
                    first_shot.t2i_reference_prompt, first_shot.negative_prompt
                ),
                "i2v_wan2_2": build_comfyui_wan_i2v_graph(
                    first_shot.i2v_motion_prompt, first_shot.negative_prompt
                ),
            },
            "free_gpu_and_min_cost": get_free_gpu_and_min_cost_report(),
        }
