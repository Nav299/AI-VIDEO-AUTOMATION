"""Blender 3D CLI/Python API provider and reproducible bpy scene script builder."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List


class Blender3DProvider:
    """Detects Blender availability, probes Cycles/Eevee, and emits reproducible bpy scene scripts."""

    def __init__(self) -> None:
        self.blender_exe = shutil.which("blender")

    def capability_status(self) -> Dict[str, Any]:
        bpy_installed = False
        try:
            __import__("bpy")
            bpy_installed = True
        except ImportError:
            pass

        available = bool(self.blender_exe or bpy_installed)
        return {
            "provider": "blender_3d",
            "available": available,
            "blender_cli_path": self.blender_exe,
            "bpy_module_installed": bpy_installed,
            "recommended_render_engine": "CYCLES_CPU" if available else "UNAVAILABLE",
            "eevee_headless_warning": (
                "AMD Radeon 5500U mobile Vega iGPU lacks official Cycles HIP support and headless Eevee "
                "on Windows can encounter OpenGL context failures; benchmark Cycles CPU first."
            ),
            "blocker_reason": (
                None
                if available
                else "Blender is not installed (~350 MB download / ~1.1 GB unpacked requires authorization on 21 GB free disk)."
            ),
        }

    @staticmethod
    def write_reproducible_scene_script(
        script_path: Path,
        scene_spec: Dict[str, Any],
        output_mp4: Path,
        width: int = 540,
        height: int = 960,
        fps: int = 24,
        render_engine: str = "CYCLES",
    ) -> Path:
        """Write a complete, standalone Blender Python (`bpy`) scene script ready for `blender --background --python`."""
        script_path.parent.mkdir(parents=True, exist_ok=True)
        spec_json = json.dumps(scene_spec, indent=2)
        script = f'''"""Reproducible NEXUS AI Studio Blender 3D Scene Script.

Run headlessly once Blender is installed:
    blender --background --python "{script_path.name}"
"""

import json
import math
import bpy

SCENE_SPEC = json.loads(r"""{spec_json}""")


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, rgba, roughness=0.7):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def import_asset_if_present(model_path: str):
    if model_path.lower().endswith((".glb", ".gltf")):
        bpy.ops.import_scene.gltf(filepath=model_path)
    elif model_path.lower().endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=model_path)


def build_stylized_rabbit(location=(0.0, 0.0, 0.0)):
    white = make_material("RabbitWhite", (0.97, 0.98, 0.99, 1.0), 0.72)
    pink = make_material("RabbitPink", (0.98, 0.66, 0.83, 1.0), 0.65)
    blue = make_material("RabbitScarf", (0.22, 0.74, 0.97, 1.0), 0.80)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45, location=(location[0], location[1], 0.55))
    body = bpy.context.active_object
    body.scale = (0.9, 0.85, 1.15)
    body.data.materials.append(white)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35, location=(location[0], location[1], 1.25))
    head = bpy.context.active_object
    head.data.materials.append(white)
    head.parent = body

    for sx in (-0.15, 0.15):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.10, location=(location[0] + sx, location[1], 1.75))
        ear = bpy.context.active_object
        ear.scale = (0.8, 0.45, 2.4)
        ear.data.materials.append(pink)
        ear.parent = head

    bpy.ops.mesh.primitive_torus_add(major_radius=0.28, minor_radius=0.07, location=(location[0], location[1], 0.95))
    scarf = bpy.context.active_object
    scarf.data.materials.append(blue)
    scarf.parent = body
    return body


def build_stylized_elephant(location=(1.4, 0.2, 0.0)):
    blue_grey = make_material("ElephantBlue", (0.58, 0.77, 0.99, 1.0), 0.78)
    pink = make_material("ElephantEar", (0.96, 0.65, 0.82, 1.0), 0.75)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.68, location=(location[0], location[1], 0.75))
    body = bpy.context.active_object
    body.scale = (1.15, 0.95, 1.0)
    body.data.materials.append(blue_grey)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.46, location=(location[0] - 0.35, location[1], 1.38))
    head = bpy.context.active_object
    head.data.materials.append(blue_grey)
    head.parent = body

    for sy in (-0.42, 0.42):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.32, location=(location[0] - 0.30, location[1] + sy, 1.40))
        ear = bpy.context.active_object
        ear.scale = (0.25, 1.1, 1.2)
        ear.data.materials.append(pink)
        ear.parent = head

    bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.65, location=(location[0] - 0.78, location[1], 1.15))
    trunk = bpy.context.active_object
    trunk.rotation_euler = (0.0, math.radians(28), 0.0)
    trunk.data.materials.append(blue_grey)
    trunk.parent = head
    return body


def build_forest_environment():
    grass = make_material("ForestGrass", (0.22, 0.72, 0.36, 1.0), 0.90)
    bark = make_material("TreeBark", (0.45, 0.22, 0.08, 1.0), 0.88)
    leaves = make_material("TreeLeaves", (0.12, 0.56, 0.24, 1.0), 0.82)

    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0.0, 0.0, 0.0))
    ground = bpy.context.active_object
    ground.data.materials.append(grass)

    for tx, ty in ((-3.5, 3.0), (3.8, 3.5), (-2.2, 5.2), (2.4, 5.8)):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=2.0, location=(tx, ty, 1.0))
        tr = bpy.context.active_object
        tr.data.materials.append(bark)
        bpy.ops.mesh.primitive_cone_add(radius1=1.1, depth=2.2, location=(tx, ty, 2.7))
        cn = bpy.context.active_object
        cn.data.materials.append(leaves)


def configure_lighting_and_camera(total_frames: int):
    bpy.ops.object.light_add(type="SUN", location=(5.0, -5.0, 8.0))
    sun = bpy.context.active_object
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(48), math.radians(15), math.radians(25))

    bpy.ops.object.camera_add(location=(0.3, -5.6, 1.85))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(82), 0.0, 0.0)
    cam.data.lens = 42.0
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 5.6
    cam.data.dof.aperture_fstop = 4.0
    bpy.context.scene.camera = cam

    cam.keyframe_insert(data_path="location", frame=1)
    cam.location = (0.7, -4.7, 1.95)
    cam.keyframe_insert(data_path="location", frame=total_frames)


def main():
    reset_scene()
    total_frames = int(SCENE_SPEC.get("total_frames", 168))
    build_forest_environment()
    rabbit = build_stylized_rabbit((-1.1, 0.0, 0.0))
    elephant = build_stylized_elephant((1.2, 0.2, 0.0))
    configure_lighting_and_camera(total_frames)

    rabbit.keyframe_insert(data_path="location", frame=1)
    rabbit.location = (-0.45, 0.0, 0.0)
    rabbit.keyframe_insert(data_path="location", frame=total_frames // 2)
    rabbit.location = (-0.45, 0.0, 0.22)
    rabbit.keyframe_insert(data_path="location", frame=int(total_frames * 0.75))
    rabbit.location = (-0.45, 0.0, 0.0)
    rabbit.keyframe_insert(data_path="location", frame=total_frames)

    scene = bpy.context.scene
    scene.render.engine = "{render_engine}"
    if scene.render.engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
    scene.render.resolution_x = {width}
    scene.render.resolution_y = {height}
    scene.render.fps = {fps}
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = r"{str(output_mp4)}"
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
'''
        script_path.write_text(script, encoding="utf-8")
        return script_path

    def render_with_blender(self, script_path: Path) -> None:
        if not self.blender_exe:
            raise RuntimeError(
                "Blender is not installed locally. Use `software_3d_rasterizer` for CPU 3D or authorize Blender download."
            )
        proc = subprocess.run(
            [self.blender_exe, "--background", "--python", str(script_path)],
            capture_output=True,
            text=True,
            timeout=600,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Blender CLI execution failed: {proc.stderr[-500:]}")
