"""Reproducible NEXUS AI Studio Blender 3D Scene Script.

Run headlessly once Blender is installed:
    blender --background --python "blender_scene.py"
"""

import json
import math
import bpy

SCENE_SPEC = json.loads(r"""{
  "scene_id": "3d_test_cff345bf",
  "total_frames": 138,
  "instruction": {
    "scene_id": "3d_test_cff345bf",
    "visual_style": "stylized_3d_software_rasterizer",
    "character_ids": [
      "clover_rabbit_3d",
      "bobo_elephant_3d"
    ],
    "character_emotions": {
      "clover_rabbit_3d": "curious",
      "bobo_elephant_3d": "sad"
    },
    "character_actions": {
      "clover_rabbit_3d": "walk",
      "bobo_elephant_3d": "trunk_greet"
    },
    "dialogue": [
      {
        "speaker_id": "clover_rabbit_3d",
        "voice_profile": "clover_rabbit",
        "text": "Hello Bobo! Do not feel sad, let us follow the sunlit forest trail home together!",
        "start_time_s": 0.0,
        "emotion": "happy"
      }
    ],
    "scene_environment": "sunlit_forest_glade_env",
    "character_positions": {
      "clover_rabbit_3d": [
        -1.0,
        0.0,
        0.25
      ],
      "bobo_elephant_3d": [
        0.8,
        0.0,
        0.45
      ]
    },
    "camera_angle": "medium_three_quarter",
    "camera_motion": "dolly_orbit_in",
    "lighting": {
      "sun_elevation_deg": 45.0,
      "sun_azimuth_deg": 35.0,
      "warmth": "golden_morning",
      "shadows_enabled": true
    },
    "animation_timing": {
      "duration_seconds": 7.0,
      "emotion_transition_at_s": 3.36,
      "fps": 24
    },
    "interaction_targets": [
      [
        "clover_rabbit_3d",
        "bobo_elephant_3d"
      ]
    ],
    "sound_effects": [
      "soft_chime",
      "gentle_sparkle"
    ],
    "validated_capabilities": {
      "emotions_resolved": {
        "clover_rabbit_3d": {
          "emotion": "curious",
          "brow_tilt_deg": 10.0,
          "mouth_curve": 0.15,
          "ear_droop_deg": 14.0
        },
        "bobo_elephant_3d": {
          "emotion": "sad",
          "brow_tilt_deg": -18.0,
          "mouth_curve": -0.85,
          "ear_droop_deg": -28.0
        }
      },
      "collision_checked": true,
      "species_retargeting_verified": true
    }
  }
}""")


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
    scene.render.engine = "CYCLES"
    if scene.render.engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
    scene.render.resolution_x = 540
    scene.render.resolution_y = 960
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\scenes_3d\3d_test_cff345bf\3d_test_cff345bf_blender.mp4"
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
