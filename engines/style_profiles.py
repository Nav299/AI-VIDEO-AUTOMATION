"""Multi-style visual production profiles with honest hardware & asset availability checks."""

from __future__ import annotations

import shutil
from typing import Any, Dict, List

from backend.config import Settings
from engines.hardware_profiler import profile_hardware


def get_visual_style_profiles(settings: Settings) -> List[Dict[str, Any]]:
    """Return all 7 visual production profiles and their exact runtime availability."""
    hw = profile_hardware()
    blender_exe = shutil.which("blender")
    cuda_ok = bool(hw.get("cuda_available"))
    comfy_ok = bool(settings.comfyui_url.strip())

    return [
        {
            "id": "2d_layered_animation",
            "label": "2D Layered Character Animation (Active Local)",
            "category": "procedural_2d",
            "available": True,
            "rendering_engine": "procedural_layered_2d_animator",
            "is_real_3d": False,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": 6.5,
            "status": "ready",
            "notes": "24 fps separated body/head/ears/eyes/limbs/expression layers + 3-plane parallax.",
        },
        {
            "id": "stylized_3d_software_rasterizer",
            "label": "Stylized 3D Animation (Local CPU 3D Engine)",
            "category": "real_3d_cpu",
            "available": True,
            "rendering_engine": "software_3d_rasterizer",
            "is_real_3d": True,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": 172.0,
            "status": "ready",
            "notes": "Genuine 3D perspective triangle meshes, depth buffering, skeletal joints, lighting, shadows, and lip-sync on CPU (~17s/sec rendered; 60s full video ~17 min on CPU).",
        },
        {
            "id": "stylized_3d_blender",
            "label": "Stylized 3D Animation (Blender Cycles / Eevee)",
            "category": "real_3d_blender",
            "available": blender_exe is not None,
            "rendering_engine": "blender_3d",
            "is_real_3d": True,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": 45.0 if blender_exe else None,
            "status": "ready" if blender_exe else "unavailable_requires_blender_authorization",
            "notes": (
                f"Blender found at {blender_exe}"
                if blender_exe
                else "Blender CLI/bpy not installed (~350 MB download / ~1.1 GB unpacked requires authorization; script generation ready)."
            ),
        },
        {
            "id": "realistic_3d_animals",
            "label": "Realistic 3D Animals",
            "category": "real_3d_high_poly",
            "available": False,
            "rendering_engine": "blender_3d",
            "is_real_3d": True,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": None,
            "status": "unavailable_missing_blender_and_verified_realistic_assets",
            "notes": "Requires Blender Cycles + verified commercial realistic quadruped/fur animal GLTF/FBX rigs.",
        },
        {
            "id": "realistic_fictional_humans",
            "label": "Realistic Fictional Humans (MakeHuman CC0)",
            "category": "real_3d_human",
            "available": False,
            "rendering_engine": "blender_3d",
            "is_real_3d": True,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": None,
            "status": "unavailable_missing_blender_and_makehuman_exports",
            "notes": "Requires Blender + MakeHuman CC0 human meshes + compatible biped/facial rig (no real-person likenesses).",
        },
        {
            "id": "fantasy_characters",
            "label": "Fantasy Characters (Stylized 3D / 2D)",
            "category": "stylized_fantasy",
            "available": True,
            "rendering_engine": "software_3d_rasterizer",
            "is_real_3d": True,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": 172.0,
            "status": "ready_low_poly_stylized",
            "notes": "Low-poly 3D fantasy/woodland rigs active locally; Blender high-poly disabled until installed.",
        },
        {
            "id": "cinematic_environments",
            "label": "Cinematic 3D Environments (Lighting, Shadows & DOF)",
            "category": "real_3d_environment",
            "available": True,
            "rendering_engine": "software_3d_rasterizer",
            "is_real_3d": True,
            "is_neural_video": False,
            "estimated_seconds_per_10s_clip": 172.0,
            "status": "ready_procedural_3d_or_blender_script",
            "notes": "3D terrain, trees, sun elevation, cast shadows, and atmospheric depth locally; Poly Haven CC0 HDRIs supported in Blender scripts.",
        },
        {
            "id": "neural_ai_video",
            "label": "Neural AI Video (ComfyUI / FLUX / Wan / LTX-Video)",
            "category": "neural_diffusion",
            "available": cuda_ok or comfy_ok,
            "rendering_engine": "remote_neural_video",
            "is_real_3d": False,
            "is_neural_video": True,
            "estimated_seconds_per_10s_clip": None,
            "status": "ready_remote" if comfy_ok else "unavailable_no_cuda_gpu_and_no_comfyui_url",
            "notes": "Requires >=12-24 GB CUDA VRAM or external ComfyUI endpoint (paid cloud GPUs disabled).",
        },
    ]
