"""Multi-style visual production profiles prioritizing genuine cinematic AI + honest 2D fallback."""

from __future__ import annotations

import os
import shutil
from typing import Any, Dict, List

from backend.config import Settings
from engines.hardware_profiler import profile_hardware


def get_visual_style_profiles(settings: Settings) -> List[Dict[str, Any]]:
    """Return cinematic generative AI styles and local fallback with strict live availability."""
    hw = profile_hardware()
    cuda_ok = bool(hw.get("cuda_available"))
    comfy_url = settings.comfyui_url.strip()
    has_fal = bool(os.getenv("FAL_KEY"))
    has_rep = bool(os.getenv("REPLICATE_API_TOKEN"))
    neural_ready = bool(cuda_ok or comfy_url or has_fal or has_rep)
    blender_exe = shutil.which("blender")

    neural_reason = (
        "Authorized remote neural endpoint active."
        if neural_ready
        else "BLOCKED: No local CUDA GPU (2 GB AMD iGPU, CUDA=False), NEXUS_COMFYUI_URL unset, and paid APIs (fal/Replicate/Kling/Veo) not authorized."
    )

    return [
        {
            "id": "anthropomorphic_animals",
            "label": "Anthropomorphic Animals (Clothed, Human Activities)",
            "category": "cinematic_generative_ai",
            "available": neural_ready,
            "rendering_engine": "wan2_2_plus_flux_schnell_vace",
            "recommended_models": "FLUX.1-schnell (T2I) + Wan2.2-I2V + Wan2.1-VACE (Apache-2.0)",
            "gpu_requirements": ">=12-24 GB CUDA VRAM (or RunPod RTX 4090 / fal.ai)",
            "estimated_cost_per_clip_usd": 0.03 if not neural_ready else 0.0,
            "is_real_3d": False,
            "is_neural_video": True,
            "status": "ready" if neural_ready else "unavailable_blocked",
            "notes": neural_reason,
        },
        {
            "id": "photorealistic_animals",
            "label": "Photorealistic Animals & Rescue Stories",
            "category": "cinematic_generative_ai",
            "available": neural_ready,
            "rendering_engine": "wan2_2_plus_flux_schnell",
            "recommended_models": "FLUX.1-schnell (T2I) + Wan2.2-TI2V-5B / 14B (Apache-2.0)",
            "gpu_requirements": ">=12-24 GB CUDA VRAM",
            "estimated_cost_per_clip_usd": 0.03 if not neural_ready else 0.0,
            "is_real_3d": False,
            "is_neural_video": True,
            "status": "ready" if neural_ready else "unavailable_blocked",
            "notes": neural_reason,
        },
        {
            "id": "photorealistic_humans",
            "label": "Photorealistic Fictional Humans",
            "category": "cinematic_generative_ai",
            "available": neural_ready,
            "rendering_engine": "wan2_2_plus_flux_schnell_vace",
            "recommended_models": "FLUX.1-schnell + Wan2.2 + VACE (Apache-2.0; avoid InsightFace/PuLID)",
            "gpu_requirements": ">=16-24 GB CUDA VRAM",
            "estimated_cost_per_clip_usd": 0.04 if not neural_ready else 0.0,
            "is_real_3d": False,
            "is_neural_video": True,
            "status": "ready" if neural_ready else "unavailable_blocked",
            "notes": neural_reason,
        },
        {
            "id": "cinematic_3d_cartoon",
            "label": "Cinematic 3D Cartoon Characters",
            "category": "cinematic_generative_ai",
            "available": neural_ready,
            "rendering_engine": "wan2_2_plus_flux_schnell",
            "recommended_models": "FLUX.1-schnell (T2I) + Wan2.2 / LTX-2 (I2V)",
            "gpu_requirements": ">=12-16 GB CUDA VRAM",
            "estimated_cost_per_clip_usd": 0.03 if not neural_ready else 0.0,
            "is_real_3d": False,
            "is_neural_video": True,
            "status": "ready" if neural_ready else "unavailable_blocked",
            "notes": neural_reason,
        },
        {
            "id": "2d_layered_animation",
            "label": "Existing 2D Layered Fallback (Local CPU Active)",
            "category": "procedural_2d_fallback",
            "available": True,
            "rendering_engine": "procedural_layered_2d_animator",
            "recommended_models": "Pillow Layered Rigs + Piper Public-Domain TTS + FFmpeg",
            "gpu_requirements": "CPU only (runs locally on Ryzen 5 5500U)",
            "estimated_cost_per_clip_usd": 0.0,
            "is_real_3d": False,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": 6.5,
            "status": "ready_fallback",
            "notes": "Explicit 2D storybook fallback; NOT photorealistic or neural AI video.",
        },
        {
            "id": "stylized_3d_software_rasterizer",
            "label": "Experimental CPU 3D Rasterizer (Deprioritized Fallback)",
            "category": "procedural_3d_experimental",
            "available": True,
            "rendering_engine": "software_3d_rasterizer",
            "recommended_models": "NumPy/Pillow Low-Poly CPU Rasterizer",
            "gpu_requirements": "CPU only (~17s per rendered second)",
            "estimated_cost_per_clip_usd": 0.0,
            "is_real_3d": True,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": 172.0,
            "status": "deprioritized_experimental",
            "notes": "Low-poly geometric CPU test renderer; NOT cinematic generative AI video.",
        },
        {
            "id": "stylized_3d_blender",
            "label": "Blender 3D Cycles/Eevee (Not Installed)",
            "category": "real_3d_blender",
            "available": blender_exe is not None,
            "rendering_engine": "blender_3d",
            "recommended_models": "Blender CLI + CC0 Assets",
            "gpu_requirements": "CPU Cycles (~1.1 GB install requires authorization)",
            "estimated_cost_per_clip_usd": 0.0,
            "is_real_3d": True,
            "is_neural_video": False,
            "status": "ready" if blender_exe else "unavailable_blocked",
            "notes": "Blender not installed; script export only.",
        },
        {
            "id": "realistic_3d_animals",
            "label": "Realistic 3D Animals (Blender Slot)",
            "category": "real_3d_high_poly",
            "available": False,
            "rendering_engine": "blender_3d",
            "is_real_3d": True,
            "is_neural_video": False,
            "status": "unavailable_missing_blender_and_verified_realistic_assets",
            "notes": "Requires Blender + verified commercial realistic 3D animal rigs.",
        },
        {
            "id": "realistic_fictional_humans",
            "label": "Realistic Fictional Humans (MakeHuman CC0 Slot)",
            "category": "real_3d_human",
            "available": False,
            "rendering_engine": "blender_3d",
            "is_real_3d": True,
            "is_neural_video": False,
            "status": "unavailable_missing_blender_and_makehuman_exports",
            "notes": "Requires Blender + MakeHuman CC0 human meshes.",
        },
        {
            "id": "neural_ai_video",
            "label": "Neural AI Video (ComfyUI / FLUX / Wan / LTX-Video)",
            "category": "neural_diffusion",
            "available": neural_ready,
            "rendering_engine": "remote_neural_video",
            "is_real_3d": False,
            "is_neural_video": True,
            "status": "ready_remote" if neural_ready else "unavailable_no_cuda_gpu_and_no_comfyui_url",
            "notes": neural_reason,
        },
    ]
