"""Intelligent database-backed character & environment asset registry."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.db_models import CharacterAsset


_ALL_VERIFIED_EMOTIONS = [
    "happy",
    "sad",
    "fearful",
    "surprised",
    "excited",
    "curious",
    "angry",
    "calm",
    "crying",
    "laughing",
]

_SEED_CHARACTERS: List[Dict[str, Any]] = [
    {
        "character_key": "clover_rabbit_3d",
        "name": "Clover the Little Rabbit",
        "category": "animal",
        "species": "Oryctolagus cuniculus (Stylized Storybook Rabbit)",
        "visual_style": "stylized_3d_software_rasterizer",
        "appearance": "Cream-white low-poly 3D bunny with tall pink-lined articulated ears, sky-blue scarf, cotton tail, and expressive face.",
        "model_path": "procedural://software_3d/rabbit_rig_v1",
        "rig_type": "biped_stylized",
        "animation_capabilities": [
            "walk",
            "run",
            "jump",
            "sit",
            "sleep",
            "look_around",
            "wave",
            "talk",
            "interact",
        ],
        "facial_controls": ["eyelids_blink", "pupil_look", "eyebrows", "jaw_viseme_mouth", "ear_sway"],
        "available_emotions": _ALL_VERIFIED_EMOTIONS,
        "material_properties": {
            "primary_color": "#F8FAFC",
            "secondary_color": "#F9A8D4",
            "accent_color": "#38BDF8",
            "roughness": 0.72,
        },
        "commercial_use_license": "MIT (NEXUS Original Procedural 3D Rig)",
        "commercial_use_allowed": True,
        "asset_provenance": "NEXUS Original Procedural 3D Mesh + Rig (no scraped external assets)",
        "source_url": "local://engines/software_3d_renderer.py",
        "is_verified_ready": True,
    },
    {
        "character_key": "bobo_elephant_3d",
        "name": "Bobo the Baby Elephant",
        "category": "animal",
        "species": "Elephas maximus (Stylized Baby Elephant)",
        "visual_style": "stylized_3d_software_rasterizer",
        "appearance": "Sky-blue-grey low-poly 3D baby elephant with wide flapping ears, articulated trunk, sunny-yellow bandana, and 4 quadruped legs.",
        "model_path": "procedural://software_3d/elephant_rig_v1",
        "rig_type": "quadruped",
        "animation_capabilities": [
            "walk",
            "run",
            "jump",
            "sit",
            "sleep",
            "look_around",
            "trunk_greet",
            "talk",
            "interact",
        ],
        "facial_controls": ["eyelids_blink", "pupil_look", "eyebrows", "jaw_viseme_mouth", "ear_flap", "trunk_curl"],
        "available_emotions": _ALL_VERIFIED_EMOTIONS,
        "material_properties": {
            "primary_color": "#93C5FD",
            "secondary_color": "#60A5FA",
            "accent_color": "#FDE68A",
            "roughness": 0.78,
        },
        "commercial_use_license": "MIT (NEXUS Original Procedural 3D Rig)",
        "commercial_use_allowed": True,
        "asset_provenance": "NEXUS Original Procedural 3D Quadruped Mesh + Rig",
        "source_url": "local://engines/software_3d_renderer.py",
        "is_verified_ready": True,
    },
    {
        "character_key": "spark_dragon_fantasy_3d",
        "name": "Pebble the Little Moss Dragon",
        "category": "fantasy",
        "species": "Friendly Woodland Dragonet",
        "visual_style": "fantasy_characters",
        "appearance": "Emerald-mint stylized dragonet with rounded golden horns, flapping wings, and gentle smile.",
        "model_path": "procedural://software_3d/fantasy_dragon_v1",
        "rig_type": "quadruped",
        "animation_capabilities": ["walk", "jump", "sit", "sleep", "look_around", "talk", "interact"],
        "facial_controls": ["eyelids_blink", "pupil_look", "eyebrows", "jaw_viseme_mouth", "wing_flap"],
        "available_emotions": _ALL_VERIFIED_EMOTIONS,
        "material_properties": {
            "primary_color": "#34D399",
            "secondary_color": "#FBBF24",
            "accent_color": "#38BDF8",
            "roughness": 0.65,
        },
        "commercial_use_license": "MIT (NEXUS Original Procedural 3D Rig)",
        "commercial_use_allowed": True,
        "asset_provenance": "NEXUS Original Procedural 3D Fantasy Rig",
        "source_url": "local://engines/software_3d_renderer.py",
        "is_verified_ready": True,
    },
    {
        "character_key": "realistic_human_template",
        "name": "Fictional Child Explorer (MakeHuman CC0 Slot)",
        "category": "human",
        "species": "Homo sapiens (Fictional Stylized/Realistic Human)",
        "visual_style": "realistic_fictional_humans",
        "appearance": "Slot for MakeHuman CC0 exported FBX/GLB fictional child mesh (no real-person likenesses).",
        "model_path": None,
        "rig_type": "biped_human",
        "animation_capabilities": [],
        "facial_controls": [],
        "available_emotions": [],
        "material_properties": {"note": "Requires MakeHuman CC0 export + Blender"},
        "commercial_use_license": "CC0 1.0 (MakeHuman Assets; Blender GPL CLI)",
        "commercial_use_allowed": True,
        "asset_provenance": "MakeHuman CC0 slot — unverified until mesh exported and Blender installed",
        "source_url": "https://github.com/makehumancommunity/makehuman",
        "is_verified_ready": False,
    },
    {
        "character_key": "realistic_animal_template",
        "name": "Realistic Woodland Fox (Blender Fur Slot)",
        "category": "animal",
        "species": "Vulpes vulpes (Photorealistic 3D Quadruped)",
        "visual_style": "realistic_3d_animals",
        "appearance": "Slot for high-poly photorealistic quadruped rig with Cycles hair/fur particles.",
        "model_path": None,
        "rig_type": "quadruped",
        "animation_capabilities": [],
        "facial_controls": [],
        "available_emotions": [],
        "material_properties": {"note": "Requires Blender Cycles + verified CC0 realistic animal rig"},
        "commercial_use_license": "CC0 1.0 / Commercial Verified Required",
        "commercial_use_allowed": True,
        "asset_provenance": "Unverified template slot — blocked until Blender & asset pack installed",
        "source_url": "https://quaternius.com/",
        "is_verified_ready": False,
    },
    {
        "character_key": "sunlit_forest_glade_env",
        "name": "Sunlit Whispering Forest Glade",
        "category": "environment",
        "species": "3D Woodland Environment",
        "visual_style": "cinematic_environments",
        "appearance": "3D terrain with winding dirt trail, pine & oak trees, creek bank, warm directional sunlight, and cast shadows.",
        "model_path": "procedural://software_3d/forest_glade_v1",
        "rig_type": "environment",
        "animation_capabilities": ["sun_elevation_shift", "camera_orbit", "camera_dolly", "depth_fog"],
        "facial_controls": [],
        "available_emotions": ["calm", "happy", "sad"],
        "material_properties": {"ground": "#4ADE80", "trail": "#FDE68A", "sky_zenith": "#60A5FA"},
        "commercial_use_license": "MIT (NEXUS Original Procedural 3D Environment)",
        "commercial_use_allowed": True,
        "asset_provenance": "NEXUS Original Procedural 3D Environment (Poly Haven CC0 HDRI ready for Blender)",
        "source_url": "https://polyhaven.com/",
        "is_verified_ready": True,
    },
]


class CharacterLibraryService:
    """Seeds and queries the persistent character asset registry."""

    @staticmethod
    def ensure_seeded(db: Session) -> None:
        existing_keys = {row[0] for row in db.query(CharacterAsset.character_key).all()}
        for item in _SEED_CHARACTERS:
            if item["character_key"] in existing_keys:
                continue
            db.add(
                CharacterAsset(
                    character_key=item["character_key"],
                    name=item["name"],
                    category=item["category"],
                    species=item["species"],
                    visual_style=item["visual_style"],
                    appearance=item["appearance"],
                    model_path=item["model_path"],
                    rig_type=item["rig_type"],
                    animation_capabilities_json=json.dumps(item["animation_capabilities"]),
                    facial_controls_json=json.dumps(item["facial_controls"]),
                    available_emotions_json=json.dumps(item["available_emotions"]),
                    material_properties_json=json.dumps(item["material_properties"]),
                    commercial_use_license=item["commercial_use_license"],
                    commercial_use_allowed=item["commercial_use_allowed"],
                    asset_provenance=item["asset_provenance"],
                    source_url=item["source_url"],
                    is_verified_ready=item["is_verified_ready"],
                )
            )
        db.flush()

    @staticmethod
    def list_assets(db: Session) -> List[Dict[str, Any]]:
        CharacterLibraryService.ensure_seeded(db)
        rows = db.query(CharacterAsset).order_by(CharacterAsset.category, CharacterAsset.name).all()
        return [CharacterLibraryService.serialize(r) for r in rows]

    @staticmethod
    def get_by_key(db: Session, character_key: str) -> Dict[str, Any] | None:
        CharacterLibraryService.ensure_seeded(db)
        row = (
            db.query(CharacterAsset)
            .filter(CharacterAsset.character_key == character_key)
            .first()
        )
        return CharacterLibraryService.serialize(row) if row else None

    @staticmethod
    def serialize(row: CharacterAsset) -> Dict[str, Any]:
        return {
            "id": row.id,
            "character_key": row.character_key,
            "name": row.name,
            "category": row.category,
            "species": row.species,
            "visual_style": row.visual_style,
            "appearance": row.appearance,
            "model_path": row.model_path,
            "rig_type": row.rig_type,
            "animation_capabilities": json.loads(row.animation_capabilities_json or "[]"),
            "facial_controls": json.loads(row.facial_controls_json or "[]"),
            "available_emotions": json.loads(row.available_emotions_json or "[]"),
            "material_properties": json.loads(row.material_properties_json or "{}"),
            "commercial_use_license": row.commercial_use_license,
            "commercial_use_allowed": row.commercial_use_allowed,
            "asset_provenance": row.asset_provenance,
            "source_url": row.source_url,
            "is_verified_ready": row.is_verified_ready,
        }
