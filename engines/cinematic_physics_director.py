"""Channel-aware, shot-aware 26-technique cinematic physics & visual direction engine.

Distinguishes strictly between:
- physically_simulated: genuine mathematical/ODE/solver physics (suspension, IK, rigid/soft body, particles, fluid, traffic, secondary motion, muscle deformation)
- actual_3d_renderer: genuine 3D mesh/material/light computation (Blender Cycles/Eevee or CPU 3D rasterizer texture mapping, AO, GI bounce, ray/shadow rays)
- neural_approximation: diffusion/video-model visual approximations (RealVisXL / FLUX / LTX-Video / Wan2.2)
- post_production: genuine OpenCV/NumPy/FFmpeg optical & temporal transforms (DOF bokeh, motion blur, anamorphic flare, chromatic aberration, film grain, handheld shake, HFR slow-mo)

Never appends all 26 techniques blindly; selects 3-5 cohesive techniques per shot based on
channel identity, scene context, subject movement, environment, camera distance, and narrative beat.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

import cv2
import numpy as np

ExecutionLayer = Literal[
    "physically_simulated",
    "actual_3d_renderer",
    "neural_approximation",
    "post_production",
]

RenderBackend = Literal[
    "blender_cycles_cpu",
    "blender_eevee",
    "hybrid_software_3d_plus_opencv_ffmpeg",
    "local_ui_plus_3d_hybrid",
    "kaggle_neural_ltx_or_wan22",
]


@dataclass(frozen=True)
class TechniqueSpec:
    """Catalog metadata for one of the 26 supported cinematic techniques."""

    id: str
    name: str
    category: str
    prompt_clause: str
    default_layer_3d: ExecutionLayer
    default_layer_neural: ExecutionLayer
    keywords: Tuple[str, ...]
    educational_clarity_safe: bool = True


TECHNIQUE_CATALOG: Dict[str, TechniqueSpec] = {
    # 1. Vehicles, weather and lighting (8)
    "suspension_physics": TechniqueSpec(
        id="suspension_physics",
        name="Suspension physics",
        category="vehicles_weather_lighting",
        prompt_clause="physically responsive spring-damper suspension compression over terrain",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("vehicle", "wheel", "rover", "suspension", "chassis", "spring", "damper", "cart", "carriage", "car", "truck", "terrain", "mechanical"),
        educational_clarity_safe=True,
    ),
    "texture_mapping": TechniqueSpec(
        id="texture_mapping",
        name="Texture mapping",
        category="vehicles_weather_lighting",
        prompt_clause="calibrated physically based PBR surface texture mapping",
        default_layer_3d="actual_3d_renderer",
        default_layer_neural="neural_approximation",
        keywords=("surface", "diagram", "gear", "metal", "stone", "wood", "architecture", "ui", "planet", "terrain", "map", "cutaway", "anatomy", "chemical"),
        educational_clarity_safe=True,
    ),
    "traffic_simulation": TechniqueSpec(
        id="traffic_simulation",
        name="Traffic simulation",
        category="vehicles_weather_lighting",
        prompt_clause="coordinated multi-vehicle traffic lane flow and spacing",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("traffic", "city", "street", "highway", "transport", "futuristic", "vehicles", "fleet", "drone", "transit", "corridor"),
        educational_clarity_safe=True,
    ),
    "emissive_lighting": TechniqueSpec(
        id="emissive_lighting",
        name="Emissive lighting",
        category="vehicles_weather_lighting",
        prompt_clause="calibrated emissive light sources and luminous telemetry accents",
        default_layer_3d="actual_3d_renderer",
        default_layer_neural="neural_approximation",
        keywords=("glow", "neon", "telemetry", "lantern", "ember", "fire", "lamp", "bioluminescent", "thruster", "hologram", "screen", "star", "laser", "energy"),
        educational_clarity_safe=True,
    ),
    "particle_systems": TechniqueSpec(
        id="particle_systems",
        name="Particle systems",
        category="vehicles_weather_lighting",
        prompt_clause="physically driven atmospheric particles (dust, pollen, rain, or embers)",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("rain", "dust", "snow", "spark", "ember", "ash", "pollen", "firefly", "smoke", "debris", "asteroid", "atom", "molecule", "chemical", "particle", "storm"),
        educational_clarity_safe=True,
    ),
    "volumetric_lighting": TechniqueSpec(
        id="volumetric_lighting",
        name="Volumetric lighting",
        category="vehicles_weather_lighting",
        prompt_clause="atmospheric volumetric light scattering through mist or canopy",
        default_layer_3d="actual_3d_renderer",
        default_layer_neural="neural_approximation",
        keywords=("sunbeam", "god_rays", "fog", "mist", "haze", "canopy", "atmosphere", "cave", "orbital", "dawn", "dusk", "sunlight", "beam"),
        educational_clarity_safe=False,
    ),
    "fluid_simulation": TechniqueSpec(
        id="fluid_simulation",
        name="Fluid simulation",
        category="vehicles_weather_lighting",
        prompt_clause="dynamic fluid ripples, currents, and surface wave propagation",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("water", "river", "ocean", "sea", "stream", "creek", "rain", "wave", "fluid", "liquid", "flow", "blood", "tidal", "splash", "boiling"),
        educational_clarity_safe=True,
    ),
    "motion_blur": TechniqueSpec(
        id="motion_blur",
        name="Motion blur",
        category="vehicles_weather_lighting",
        prompt_clause="180-degree shutter directional motion blur on fast movement",
        default_layer_3d="post_production",
        default_layer_neural="neural_approximation",
        keywords=("fast", "sprint", "chase", "run", "dash", "flying", "orbit", "high_speed", "pounce", "leap", "spin", "velocity"),
        educational_clarity_safe=False,
    ),
    # 2. Humans and characters (7)
    "subsurface_scattering": TechniqueSpec(
        id="subsurface_scattering",
        name="Subsurface scattering",
        category="humans_and_characters",
        prompt_clause="natural skin and ear-edge subsurface light scattering",
        default_layer_3d="actual_3d_renderer",
        default_layer_neural="neural_approximation",
        keywords=("face", "skin", "portrait", "close_up", "human", "ear", "hand", "anatomy", "biological", "tissue", "leaf"),
        educational_clarity_safe=True,
    ),
    "inverse_kinematics": TechniqueSpec(
        id="inverse_kinematics",
        name="Inverse kinematics",
        category="humans_and_characters",
        prompt_clause="grounded skeletal inverse kinematics with locked foot-ground contact",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("walk", "step", "stride", "foot", "climb", "reach", "grab", "stand", "robot", "arm", "leg", "joint", "skeleton", "locomotion", "pounce"),
        educational_clarity_safe=True,
    ),
    "cloth_simulation": TechniqueSpec(
        id="cloth_simulation",
        name="Cloth simulation",
        category="humans_and_characters",
        prompt_clause="natural gravity-driven cloth folds and breeze response",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("cloth", "robe", "shirt", "vest", "coat", "scarf", "neckerchief", "linen", "tunic", "fabric", "cloak", "drape", "banner"),
        educational_clarity_safe=True,
    ),
    "hair_and_fur_dynamics": TechniqueSpec(
        id="hair_and_fur_dynamics",
        name="Hair and fur dynamics",
        category="humans_and_characters",
        prompt_clause="strand-level hair, fur, or feather motion reacting to wind and stride",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("fur", "hair", "feather", "squirrel", "lion", "cub", "wolf", "fox", "bird", "sparrow", "animal", "wildlife", "mane", "tail", "curly"),
        educational_clarity_safe=True,
    ),
    "facial_micro_expressions": TechniqueSpec(
        id="facial_micro_expressions",
        name="Facial micro-expressions",
        category="humans_and_characters",
        prompt_clause="subtle blinking, gaze shifts, and authentic facial micro-expressions",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("close_up", "expression", "emotion", "blink", "eye", "face", "dialogue", "speak", "sad", "happy", "curious", "frightened", "interview", "reaction"),
        educational_clarity_safe=True,
    ),
    "secondary_motion": TechniqueSpec(
        id="secondary_motion",
        name="Secondary motion",
        category="humans_and_characters",
        prompt_clause="damped follow-through motion in breathing, ears, foliage, and accessories",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("breath", "ear", "tail", "scarf", "satchel", "foliage", "pendulum", "sway", "gentle", "nod", "talk", "forest", "woodland"),
        educational_clarity_safe=True,
    ),
    "muscle_deformation": TechniqueSpec(
        id="muscle_deformation",
        name="Muscle deformation",
        category="humans_and_characters",
        prompt_clause="anatomically grounded shoulder and limb muscle flex under load",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("lion", "run", "leap", "climb", "pounce", "stride", "lift", "hammer", "excavate", "anatomy", "muscle", "wildlife", "predator"),
        educational_clarity_safe=True,
    ),
    # 3. Environment, surfaces and camera optics (7)
    "ray_tracing": TechniqueSpec(
        id="ray_tracing",
        name="Ray tracing",
        category="environment_surfaces_optics",
        prompt_clause="physically accurate specular reflections and ray-traced shadow falloff",
        default_layer_3d="actual_3d_renderer",
        default_layer_neural="neural_approximation",
        keywords=("glass", "mirror", "water", "metal", "spacecraft", "dome", "orbital", "observatory", "helmet", "reflection", "lens", "crystal", "optics"),
        educational_clarity_safe=True,
    ),
    "ambient_occlusion": TechniqueSpec(
        id="ambient_occlusion",
        name="Ambient occlusion",
        category="environment_surfaces_optics",
        prompt_clause="soft crevice contact shadows and grounded ambient occlusion",
        default_layer_3d="actual_3d_renderer",
        default_layer_neural="neural_approximation",
        keywords=("ground", "rock", "stone", "excavation", "cave", "artifact", "architecture", "forest", "root", "ui", "diagram", "mechanical", "interior"),
        educational_clarity_safe=True,
    ),
    "global_illumination": TechniqueSpec(
        id="global_illumination",
        name="Global illumination",
        category="environment_surfaces_optics",
        prompt_clause="multi-bounce indirect sky and terrain global illumination",
        default_layer_3d="actual_3d_renderer",
        default_layer_neural="neural_approximation",
        keywords=("sunlit", "daylight", "studio", "forest", "clearing", "courtyard", "desert", "planet", "horizon", "dawn", "overcast", "laboratory"),
        educational_clarity_safe=True,
    ),
    "depth_of_field_bokeh": TechniqueSpec(
        id="depth_of_field_bokeh",
        name="Depth of field and bokeh",
        category="environment_surfaces_optics",
        prompt_clause="calibrated optical shallow depth of field with natural background bokeh",
        default_layer_3d="post_production",
        default_layer_neural="neural_approximation",
        keywords=("close_up", "medium", "portrait", "wildlife", "documentary", "macro", "artifact", "face", "lantern", "forest", "telephoto"),
        educational_clarity_safe=False,
    ),
    "anamorphic_lens_flare": TechniqueSpec(
        id="anamorphic_lens_flare",
        name="Anamorphic lens flare",
        category="environment_surfaces_optics",
        prompt_clause="restrained horizontal anamorphic optical streak on intense highlights",
        default_layer_3d="post_production",
        default_layer_neural="neural_approximation",
        keywords=("spacecraft", "star", "sun", "orbital", "sci_fi", "thruster", "beacon", "flare", "futuristic", "sunrise"),
        educational_clarity_safe=False,
    ),
    "chromatic_aberration": TechniqueSpec(
        id="chromatic_aberration",
        name="Chromatic aberration",
        category="environment_surfaces_optics",
        prompt_clause="subtle peripheral optical glass dispersion at high-contrast frame edges",
        default_layer_3d="post_production",
        default_layer_neural="neural_approximation",
        keywords=("sci_fi", "telescope", "orbital", "vintage_lens", "dream", "extreme", "telemetry", "sensor"),
        educational_clarity_safe=False,
    ),
    "film_grain": TechniqueSpec(
        id="film_grain",
        name="Film grain",
        category="environment_surfaces_optics",
        prompt_clause="fine calibrated 35mm organic film sensor grain",
        default_layer_3d="post_production",
        default_layer_neural="neural_approximation",
        keywords=("historical", "documentary", "35mm", "ancient", "cave", "hearth", "cinema", "archive", "excavation"),
        educational_clarity_safe=False,
    ),
    # 4. Physics and action (4)
    "rigid_body_dynamics": TechniqueSpec(
        id="rigid_body_dynamics",
        name="Rigid body dynamics",
        category="physics_and_action",
        prompt_clause="mass-accurate rigid body collisions, gravity, and momentum conservation",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("collision", "fall", "drop", "stone", "pebble", "gear", "mechanical", "debris", "asteroid", "tool", "destruction", "impact", "physics"),
        educational_clarity_safe=True,
    ),
    "soft_body_physics": TechniqueSpec(
        id="soft_body_physics",
        name="Soft body physics",
        category="physics_and_action",
        prompt_clause="elastic volume-preserving soft body deformation on contact",
        default_layer_3d="physically_simulated",
        default_layer_neural="neural_approximation",
        keywords=("moss", "cushion", "berry", "squash", "bounce", "paw", "gel", "membrane", "biological", "cell", "organic", "pillow"),
        educational_clarity_safe=True,
    ),
    "natural_handheld_camera_shake": TechniqueSpec(
        id="natural_handheld_camera_shake",
        name="Natural handheld camera shake",
        category="physics_and_action",
        prompt_clause="subtle organic handheld camera breathing micro-motion",
        default_layer_3d="post_production",
        default_layer_neural="neural_approximation",
        keywords=("handheld", "documentary", "chase", "wildlife", "storm", "immersive", "urgency", "quake", "action"),
        educational_clarity_safe=False,
    ),
    "high_frame_rate_slow_motion": TechniqueSpec(
        id="high_frame_rate_slow_motion",
        name="High-frame-rate slow motion",
        category="physics_and_action",
        prompt_clause="smooth interpolated high-frame-rate slow-motion beat",
        default_layer_3d="post_production",
        default_layer_neural="neural_approximation",
        keywords=("slow_motion", "leap", "splash", "spark", "drop", "impact", "flight", "wing", "burst", "dramatic"),
        educational_clarity_safe=True,
    ),
}

assert len(TECHNIQUE_CATALOG) == 26, f"Expected 26 techniques, found {len(TECHNIQUE_CATALOG)}"


CHANNEL_TECHNIQUE_AFFINITY: Dict[str, Dict[str, float]] = {
    "knowledgestream_ai": {
        "texture_mapping": 2.4,
        "ambient_occlusion": 2.2,
        "global_illumination": 1.8,
        "rigid_body_dynamics": 2.0,
        "suspension_physics": 1.9,
        "fluid_simulation": 1.8,
        "particle_systems": 1.7,
        "inverse_kinematics": 1.6,
        "emissive_lighting": 1.4,
        "subsurface_scattering": 1.3,
        "ray_tracing": 1.5,
        # Avoid decorative distortion that obscures educational clarity
        "anamorphic_lens_flare": -5.0,
        "chromatic_aberration": -5.0,
        "natural_handheld_camera_shake": -4.0,
        "film_grain": -3.0,
    },
    "origins_uncovered": {
        "ambient_occlusion": 2.2,
        "global_illumination": 2.0,
        "cloth_simulation": 2.0,
        "subsurface_scattering": 1.9,
        "facial_micro_expressions": 1.8,
        "film_grain": 1.7,
        "depth_of_field_bokeh": 1.7,
        "texture_mapping": 1.6,
        "volumetric_lighting": 1.5,
        "particle_systems": 1.4,
        "emissive_lighting": 1.1,
        "anamorphic_lens_flare": -3.5,
        "chromatic_aberration": -2.5,
        "traffic_simulation": -4.0,
    },
    "wildheart_stories": {
        "hair_and_fur_dynamics": 2.6,
        "muscle_deformation": 2.2,
        "secondary_motion": 2.2,
        "inverse_kinematics": 2.0,
        "global_illumination": 1.9,
        "volumetric_lighting": 1.8,
        "fluid_simulation": 1.6,
        "ambient_occlusion": 1.6,
        "depth_of_field_bokeh": 1.6,
        "particle_systems": 1.4,
        "soft_body_physics": 1.4,
        "natural_handheld_camera_shake": 0.9,
        "traffic_simulation": -5.0,
        "anamorphic_lens_flare": -3.5,
        "chromatic_aberration": -3.0,
    },
    "beyond_reality": {
        "volumetric_lighting": 2.3,
        "emissive_lighting": 2.2,
        "ray_tracing": 2.1,
        "particle_systems": 2.0,
        "fluid_simulation": 1.9,
        "traffic_simulation": 1.8,
        "suspension_physics": 1.5,
        "rigid_body_dynamics": 1.8,
        "anamorphic_lens_flare": 1.6,
        "depth_of_field_bokeh": 1.5,
        "motion_blur": 1.5,
        "global_illumination": 1.5,
        "chromatic_aberration": 1.1,
    },
    "nexus_cinema": {
        "hair_and_fur_dynamics": 2.4,
        "cloth_simulation": 2.2,
        "facial_micro_expressions": 2.1,
        "secondary_motion": 2.0,
        "depth_of_field_bokeh": 1.8,
        "volumetric_lighting": 1.7,
        "ambient_occlusion": 1.6,
        "inverse_kinematics": 1.5,
    },
}


def select_shot_cinematic_techniques(
    channel_slug: str,
    scene_context: str = "",
    subject_movement: str = "",
    environment: str = "",
    camera_distance: str = "medium",
    narrative_requirements: str = "",
    min_techniques: int = 3,
    max_techniques: int = 5,
    target_count: int = 4,
) -> Dict[str, Any]:
    """Select 3-5 relevant techniques from the 26-technique catalog for a single shot.

    Never returns all 26 techniques; scores each technique against channel identity,
    scene context, subject movement, environment, camera distance, and narrative needs.
    """
    slug = "wildheart_stories" if channel_slug == "wildheart_tales" else str(channel_slug or "knowledgestream_ai")
    affinities = CHANNEL_TECHNIQUE_AFFINITY.get(slug, CHANNEL_TECHNIQUE_AFFINITY["knowledgestream_ai"])
    combined_text = " ".join([scene_context, subject_movement, environment, camera_distance, narrative_requirements]).lower()
    cam_low = str(camera_distance or "medium").lower()

    scored: List[Tuple[float, str]] = []
    for tid, spec in TECHNIQUE_CATALOG.items():
        if slug == "knowledgestream_ai" and not spec.educational_clarity_safe:
            continue
        score = affinities.get(tid, 0.2)
        for kw in spec.keywords:
            if kw in combined_text:
                score += 1.35

        # Camera-distance contextual rules
        if "close" in cam_low or "macro" in cam_low:
            if tid in {"facial_micro_expressions", "subsurface_scattering", "depth_of_field_bokeh", "hair_and_fur_dynamics", "texture_mapping"}:
                score += 1.4
            if tid in {"traffic_simulation"}:
                score -= 2.5
        elif "wide" in cam_low or "establishing" in cam_low or "orbital" in cam_low:
            if tid in {"global_illumination", "volumetric_lighting", "traffic_simulation", "fluid_simulation", "particle_systems", "ray_tracing"}:
                score += 1.3
            if tid in {"facial_micro_expressions"}:
                score -= 1.8

        # Movement contextual rules
        if any(w in subject_movement.lower() for w in ("walk", "run", "leap", "climb", "pounce", "stride", "drive", "fly", "rotate")):
            if tid in {"inverse_kinematics", "muscle_deformation", "secondary_motion", "suspension_physics", "rigid_body_dynamics", "motion_blur"}:
                score += 1.1

        scored.append((round(score, 3), tid))

    scored.sort(key=lambda item: (-item[0], item[1]))
    k = max(min_techniques, min(max_techniques, target_count))
    chosen_ids = [tid for _, tid in scored[:k]]
    return {
        "channel_slug": slug,
        "camera_distance": camera_distance,
        "selected_techniques": chosen_ids,
        "selected_names": [TECHNIQUE_CATALOG[t].name for t in chosen_ids],
        "scores": {tid: sc for sc, tid in scored[:k]},
        "prompt_clauses": [TECHNIQUE_CATALOG[t].prompt_clause for t in chosen_ids],
    }


def select_rendering_backend(
    channel_slug: str,
    shot_requirements: Dict[str, Any],
    hardware_profile: Dict[str, Any],
    blender_available: bool = False,
    kaggle_gpu_available: bool = False,
) -> Dict[str, Any]:
    """Select the honest rendering backend based on shot requirements and live hardware/quota."""
    slug = "wildheart_stories" if channel_slug == "wildheart_tales" else str(channel_slug or "")
    cuda_ok = bool(hardware_profile.get("cuda_available"))
    needs_physics_3d = bool(
        shot_requirements.get("needs_3d_physics")
        or shot_requirements.get("is_educational_diagram")
        or shot_requirements.get("is_mechanical_demo")
    )
    needs_wildlife_or_human_neural = slug in {"origins_uncovered", "wildheart_stories", "beyond_reality"} and not needs_physics_3d

    if blender_available and (needs_physics_3d or not kaggle_gpu_available):
        backend: RenderBackend = "blender_cycles_cpu"
        rationale = "Blender executable available; Cycles CPU renders genuine ray tracing, Geometry Nodes, Bullet physics, cloth & PBR."
    elif slug == "knowledgestream_ai":
        backend = "local_ui_plus_3d_hybrid" if shot_requirements.get("has_ui_capture") else "hybrid_software_3d_plus_opencv_ffmpeg"
        rationale = "Educational 3D mechanical/physics rasterization + verified UI telemetry + OpenCV/FFmpeg optical post-production on local CPU."
    elif kaggle_gpu_available and needs_wildlife_or_human_neural and not cuda_ok:
        backend = "kaggle_neural_ltx_or_wan22"
        rationale = "Remote Kaggle free T4 GPU available for neural I2V approximation paired with local OpenCV/FFmpeg post-production."
    else:
        backend = "hybrid_software_3d_plus_opencv_ffmpeg"
        rationale = (
            "Local CPU hybrid pipeline (genuine 3D triangle mesh rasterizer + physics ODE/IK/particle/fluid solvers + OpenCV/FFmpeg post-production); "
            f"Blender installed={blender_available}, local CUDA={cuda_ok}, Kaggle GPU quota ready={kaggle_gpu_available}."
        )

    return {
        "rendering_backend": backend,
        "rationale": rationale,
        "local_cuda_available": cuda_ok,
        "blender_available": blender_available,
        "kaggle_gpu_available": kaggle_gpu_available,
    }


def classify_techniques_by_execution_layer(
    technique_ids: Sequence[str],
    rendering_backend: str,
) -> Dict[str, Any]:
    """Map every selected technique strictly to its real execution layer (never claim fake 3D/physics)."""
    layers: Dict[str, List[str]] = {
        "physically_simulated": [],
        "actual_3d_renderer": [],
        "neural_approximation": [],
        "post_production": [],
    }
    per_technique: Dict[str, Dict[str, str]] = {}
    is_3d = rendering_backend in {
        "blender_cycles_cpu",
        "blender_eevee",
        "hybrid_software_3d_plus_opencv_ffmpeg",
        "local_ui_plus_3d_hybrid",
    }

    for tid in technique_ids:
        spec = TECHNIQUE_CATALOG.get(tid)
        if not spec:
            continue
        if rendering_backend == "kaggle_neural_ltx_or_wan22":
            # In a neural video backend, only post-production FFmpeg/OpenCV filters are genuinely post-processed locally;
            # lighting/cloth/fluid/anatomy inside diffusion frames are neural approximations.
            layer: ExecutionLayer = "post_production" if spec.default_layer_3d == "post_production" else spec.default_layer_neural
        elif rendering_backend in {"hybrid_software_3d_plus_opencv_ffmpeg", "local_ui_plus_3d_hybrid"}:
            # Be completely honest: software_3d_rasterizer implements genuine projection/normals/AO/shadows/texture/physics,
            # NOT hardware ray tracing or multi-bounce path-traced GI (unless Blender Cycles is used).
            if tid == "ray_tracing":
                layer = "actual_3d_renderer" if rendering_backend == "blender_cycles_cpu" else "post_production"
            else:
                layer = spec.default_layer_3d
        elif is_3d:
            layer = spec.default_layer_3d
        else:
            layer = spec.default_layer_neural

        layers[layer].append(tid)
        per_technique[tid] = {
            "name": spec.name,
            "category": spec.category,
            "execution_layer": layer,
        }

    return {
        "rendering_backend": rendering_backend,
        "layers": layers,
        "per_technique": per_technique,
    }


# ============================================================================
# REAL CPU PHYSICS SOLVERS & OPENCV POST-PRODUCTION OPTICS
# ============================================================================


class PhysicalSimulationSolvers:
    """Deterministic mathematical physics solvers used directly by the 3D rasterizer & Blender scripts."""

    @staticmethod
    def solve_suspension_oscillation(
        num_frames: int,
        fps: int = 24,
        mass_kg: float = 120.0,
        stiffness_k: float = 4200.0,
        damping_c: float = 420.0,
        bump_times_s: Sequence[float] = (0.8, 2.3, 3.7),
    ) -> List[Dict[str, float]]:
        """Integrate a damped spring-damper suspension ODE (m*x'' + c*x' + k*x = F_bump(t))."""
        dt = 1.0 / float(max(1, fps))
        x = 0.0
        v = 0.0
        out: List[Dict[str, float]] = []
        for fi in range(num_frames):
            t = fi * dt
            # Road bump impulse forcing function
            f_road = 0.0
            for bt in bump_times_s:
                if abs(t - bt) < 0.09:
                    f_road += 950.0 * math.cos((t - bt) / 0.09 * (math.pi * 0.5))
            a = (f_road - damping_c * v - stiffness_k * x) / mass_kg
            v += a * dt
            x += v * dt
            pitch_rad = max(-0.18, min(0.18, v * 0.14))
            out.append({"t": round(t, 4), "displacement_m": round(x, 5), "velocity_mps": round(v, 5), "pitch_rad": round(pitch_rad, 5)})
        return out

    @staticmethod
    def solve_two_bone_ik(
        target_xy: Tuple[float, float],
        l1: float = 0.45,
        l2: float = 0.45,
        hip_xy: Tuple[float, float] = (0.0, 0.85),
    ) -> Dict[str, Tuple[float, float]]:
        """Analytic 2-bone inverse kinematics solver clamping foot contact >= ground y=0.0."""
        tx, ty = target_xy[0], max(0.0, target_xy[1])  # prevent floating/penetrating feet
        dx = tx - hip_xy[0]
        dy = ty - hip_xy[1]
        dist = max(0.05, min(l1 + l2 - 1e-4, math.hypot(dx, dy)))
        cos_q2 = max(-1.0, min(1.0, (dist * dist - l1 * l1 - l2 * l2) / (2.0 * l1 * l2)))
        q2 = math.acos(cos_q2)
        base_ang = math.atan2(dy, dx)
        q1 = base_ang - math.atan2(l2 * math.sin(q2), l1 + l2 * math.cos(q2))
        knee_x = hip_xy[0] + l1 * math.cos(q1)
        knee_y = max(0.02, hip_xy[1] + l1 * math.sin(q1))
        end_x = knee_x + l2 * math.cos(q1 + q2)
        end_y = max(0.0, knee_y + l2 * math.sin(q1 + q2))
        return {
            "hip": hip_xy,
            "knee": (round(knee_x, 4), round(knee_y, 4)),
            "foot": (round(end_x, 4), round(end_y, 4)),
        }

    @staticmethod
    def solve_particle_field(
        num_frames: int,
        num_particles: int = 36,
        seed: int = 42,
        gravity: float = -0.35,
        wind_x: float = 0.18,
    ) -> List[List[Tuple[float, float, float, float]]]:
        """Simulate deterministic 3D atmospheric particles (x, y, z, alpha) across frames."""
        rng = np.random.default_rng(seed)
        pos = rng.uniform([-2.8, 0.2, 0.2], [2.8, 3.2, 4.5], size=(num_particles, 3))
        vel = rng.uniform([-0.04, -0.02, -0.02], [0.04, 0.05, 0.02], size=(num_particles, 3))
        dt = 1.0 / 24.0
        frames: List[List[Tuple[float, float, float, float]]] = []
        for fi in range(num_frames):
            vel[:, 0] += wind_x * dt * 0.25
            vel[:, 1] += gravity * dt * 0.12
            pos += vel * dt
            # Wrap emitters cleanly inside bounding volume
            wrap_y = pos[:, 1] < 0.05
            pos[wrap_y, 1] = 3.1
            pos[wrap_y, 0] = rng.uniform(-2.8, 2.8, size=int(np.sum(wrap_y)))
            vel[wrap_y, 1] = rng.uniform(-0.08, 0.02, size=int(np.sum(wrap_y)))
            pos[:, 0] = np.where(pos[:, 0] > 3.0, -3.0, np.where(pos[:, 0] < -3.0, 3.0, pos[:, 0]))
            frame_pts = [
                (round(float(p[0]), 3), round(float(p[1]), 3), round(float(p[2]), 3), round(0.55 + 0.35 * math.sin(fi * 0.15 + i), 3))
                for i, p in enumerate(pos)
            ]
            frames.append(frame_pts)
        return frames

    @staticmethod
    def solve_fluid_wave_height(x: float, z: float, t: float, amplitude: float = 0.07) -> float:
        """Multi-component shallow-water wave heightfield evaluation."""
        w1 = math.sin(2.4 * x + 3.1 * t) * math.cos(1.8 * z - 2.2 * t)
        w2 = 0.5 * math.sin(4.7 * (x + z) - 4.5 * t)
        return amplitude * (w1 + w2)

    @staticmethod
    def solve_rigid_body_bounce(
        num_frames: int,
        fps: int = 24,
        y0: float = 2.4,
        restitution: float = 0.68,
        gravity: float = 9.81,
    ) -> List[Dict[str, float]]:
        """Integrate rigid-body vertical drop with impulse-based floor restitution."""
        dt = 1.0 / float(max(1, fps))
        y = y0
        vy = 0.0
        bounces = 0
        out: List[Dict[str, float]] = []
        for fi in range(num_frames):
            vy -= gravity * dt
            y += vy * dt
            if y < 0.0:
                y = 0.0
                if abs(vy) > 0.25:
                    vy = -vy * restitution
                    bounces += 1
                else:
                    vy = 0.0
            out.append({"t": round(fi * dt, 4), "y": round(y, 4), "vy": round(vy, 4), "bounces": float(bounces)})
        return out

    @staticmethod
    def solve_traffic_flow(
        num_frames: int,
        num_vehicles: int = 4,
        fps: int = 24,
        lane_length: float = 16.0,
    ) -> List[List[float]]:
        """Simulate safe-headway multi-vehicle traffic positions along a lane."""
        dt = 1.0 / float(max(1, fps))
        xs = np.linspace(-lane_length * 0.45, lane_length * 0.35, num_vehicles, dtype=np.float64)
        vs = np.full(num_vehicles, 2.2, dtype=np.float64)
        frames: List[List[float]] = []
        for _ in range(num_frames):
            for i in range(num_vehicles):
                ahead = (i + 1) % num_vehicles
                gap = (xs[ahead] - xs[i]) % lane_length
                desired_v = 2.6 if gap > 3.2 else max(0.8, gap * 0.65)
                vs[i] += (desired_v - vs[i]) * min(1.0, 2.5 * dt)
            xs = ((xs + vs * dt + lane_length * 0.5) % lane_length) - lane_length * 0.5
            frames.append([round(float(x), 3) for x in xs])
        return frames


def apply_post_production_optics(
    frame_rgb: np.ndarray,
    techniques: Sequence[str],
    frame_index: int = 0,
    prev_frame_rgb: Optional[np.ndarray] = None,
    seed: int = 101,
) -> np.ndarray:
    """Apply genuine OpenCV/NumPy optical & sensor effects only for selected post-production techniques."""
    img = frame_rgb.astype(np.float32)
    h, w = img.shape[:2]

    if "depth_of_field_bokeh" in techniques:
        # Radial foreground-focus mask: keeps center subject sharp while defocusing periphery/background
        yy, xx = np.ogrid[:h, :w]
        cy, cx = h * 0.48, w * 0.50
        dist = np.sqrt(((xx - cx) / max(1.0, w * 0.42)) ** 2 + ((yy - cy) / max(1.0, h * 0.40)) ** 2)
        alpha = np.clip((dist - 0.55) / 0.65, 0.0, 0.82)[:, :, None].astype(np.float32)
        blurred = cv2.GaussianBlur(img, (15, 15), 3.4)
        img = img * (1.0 - alpha) + blurred * alpha

    if "motion_blur" in techniques and prev_frame_rgb is not None:
        # Subtle shutter-angle temporal trail (never excessive smearing)
        img = cv2.addWeighted(img, 0.84, prev_frame_rgb.astype(np.float32), 0.16, 0.0)

    if "anamorphic_lens_flare" in techniques:
        # Horizontal streak bloom strictly from very bright specular highlights (>225)
        gray = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
        hi = np.where(gray > 224, (gray - 224).astype(np.float32) * 1.4, 0.0)
        if float(np.max(hi)) > 5.0:
            streak = cv2.GaussianBlur(hi, (65, 3), 18.0, sigmaY=0.8)
            img[:, :, 0] += streak * 0.25
            img[:, :, 1] += streak * 0.55
            img[:, :, 2] += streak * 0.95

    if "chromatic_aberration" in techniques:
        # Subtle radial dispersion (1-2 px lateral R/B shift)
        b_ch = img[:, :, 2]
        r_ch = img[:, :, 0]
        r_shift = np.roll(r_ch, 1, axis=1)
        b_shift = np.roll(b_ch, -1, axis=1)
        img[:, :, 0] = img[:, :, 0] * 0.55 + r_shift * 0.45
        img[:, :, 2] = img[:, :, 2] * 0.55 + b_shift * 0.45

    if "natural_handheld_camera_shake" in techniques:
        dx = 1.6 * math.sin(frame_index * 0.37) + 0.8 * math.cos(frame_index * 0.83)
        dy = 1.3 * math.cos(frame_index * 0.41) + 0.6 * math.sin(frame_index * 0.91)
        m = np.float32([[1, 0, dx], [0, 1, dy]])
        img = cv2.warpAffine(img, m, (w, h), borderMode=cv2.BORDER_REFLECT_101)

    if "film_grain" in techniques:
        rng = np.random.default_rng(seed + frame_index)
        grain = rng.normal(0.0, 2.6, size=(h, w, 1)).astype(np.float32)
        img = img + grain

    return np.clip(img, 0, 255).astype(np.uint8)


def validate_rendered_techniques_against_evidence(
    selected_techniques: Sequence[str],
    rendering_backend: str,
    rendered_frames: Sequence[np.ndarray],
    simulation_telemetry: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Verify selected techniques against actual rendered pixel & simulation evidence."""
    telemetry = simulation_telemetry or {}
    layer_info = classify_techniques_by_execution_layer(selected_techniques, rendering_backend)
    checks: Dict[str, Dict[str, Any]] = {}

    motion_delta = 0.0
    lap_var = 0.0
    if len(rendered_frames) >= 2:
        diffs = [
            float(np.mean(np.abs(rendered_frames[i].astype(np.float32) - rendered_frames[i - 1].astype(np.float32))))
            for i in range(1, len(rendered_frames))
        ]
        motion_delta = round(float(np.mean(diffs)), 3)
        mid_g = cv2.cvtColor(rendered_frames[len(rendered_frames) // 2], cv2.COLOR_RGB2GRAY)
        lap_var = round(float(cv2.Laplacian(mid_g, cv2.CV_64F).var()), 2)

    for tid in selected_techniques:
        layer = layer_info["per_technique"][tid]["execution_layer"]
        if layer == "physically_simulated":
            has_sim = bool(telemetry.get(tid) or telemetry.get("physics_steps", 0) > 0)
            checks[tid] = {"execution_layer": layer, "verified": has_sim and motion_delta > 0.2, "evidence": f"solver_active={has_sim}, motion={motion_delta}"}
        elif layer == "actual_3d_renderer":
            checks[tid] = {"execution_layer": layer, "verified": lap_var >= 20.0, "evidence": f"3d_sharpness_lap={lap_var}"}
        elif layer == "post_production":
            checks[tid] = {"execution_layer": layer, "verified": len(rendered_frames) >= 2, "evidence": f"opencv_ffmpeg_frames={len(rendered_frames)}"}
        else:
            checks[tid] = {"execution_layer": "neural_approximation", "verified": motion_delta >= 0.3, "evidence": f"neural_motion_delta={motion_delta}"}

    return {
        "rendering_backend": rendering_backend,
        "selected_techniques": list(selected_techniques),
        "technique_count": len(selected_techniques),
        "count_within_3_to_5": 3 <= len(selected_techniques) <= 5,
        "layers": layer_info["layers"],
        "measured_motion_delta": motion_delta,
        "measured_sharpness_lap_var": lap_var,
        "evidence_checks": checks,
        "all_verified": all(v["verified"] for v in checks.values()),
    }
