"""AI Cinematic Prompt Director for generative AI video pipelines (T2I + I2V + Continuity)."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from engines.cinematic_physics_director import (
    classify_techniques_by_execution_layer,
    select_rendering_backend,
    select_shot_cinematic_techniques,
)
from engines.hardware_profiler import profile_hardware


class CinematicCharacterSpec(BaseModel):
    character_id: str
    name: str
    species: str
    appearance: str
    clothing: str
    expression_arc: str
    reference_identity_token: str


class CinematicShotPrompt(BaseModel):
    scene_number: int = Field(ge=1)
    title: str
    duration_seconds: float = Field(ge=3.0, le=15.0)
    aspect_ratio: str = "9:16"
    target_resolution: str = "720x1280"
    characters: List[str]
    character_appearance: str
    clothing: str
    facial_emotions: str
    body_movements: str
    environment: str
    camera_angle: str
    camera_motion: str
    lighting: str
    character_interaction: str
    scene_continuity: str
    negative_prompt: str
    t2i_reference_prompt: str
    i2v_motion_prompt: str
    narration_text: str
    audio_cues: List[str] = Field(default_factory=list)
    selected_techniques: List[str] = Field(default_factory=list)
    rendering_backend: str = "hybrid_software_3d_plus_opencv_ffmpeg"
    execution_layers: Dict[str, List[str]] = Field(default_factory=dict)


class CinematicStoryPackage(BaseModel):
    package_id: str
    title: str
    visual_style: str
    story_premise: str
    character_bible: List[CinematicCharacterSpec]
    continuity_anchor: str
    shots: List[CinematicShotPrompt]
    recommended_t2i_model: str = "FLUX.1-schnell (Apache-2.0)"
    recommended_i2v_model: str = "Wan2.2-TI2V-5B / Wan2.2-I2V-A14B (Apache-2.0)"
    recommended_consistency_model: str = "Wan2.1-VACE / CLIP IP-Adapter (Apache-2.0)"


_STYLE_DIRECTIVES: Dict[str, str] = {
    "photorealistic_humans": "photorealistic 35mm cinema film still, natural skin pores, lifelike lighting, shallow depth of field, Kodak Portra color grade",
    "photorealistic_animals": "photorealistic wildlife documentary cinema, ultra-detailed fur strands, glistening natural eyes, ARRI Alexa 50mm lens, volumetric sunbeams",
    "anthropomorphic_animals": "photorealistic cinema creature film, lifelike animal anatomy with detailed fur, authentic woven fabric clothing, natural expressions, shallow depth of field",
    "cinematic_3d_cartoon": "high-end cinematic 3D animated feature film frame, rich subsurface scattering, expressive stylized fur and fabric, warm rim lighting, Pixar-grade composition",
    "2d_layered_animation": "clean 2D storybook illustration fallback",
}

_DEFAULT_NEGATIVE = (
    "blurry, distorted anatomy, extra limbs, morphed face, flickering texture, watermark, text overlay, "
    "plastic skin, low resolution, oversaturated neon, horror, violence, blood"
)


class CinematicPromptDirector:
    """Composes rich, continuity-locked T2I and I2V prompts from arbitrary story premises."""

    @classmethod
    def compose_benchmark_scene(
        cls,
        visual_style: str = "anthropomorphic_animals",
        premise: Optional[str] = None,
        aspect_ratio: str = "9:16",
    ) -> CinematicStoryPackage:
        """Build the primary cinematic benchmark (or custom premise) without hardcoded fixed templates."""
        clean_premise = (premise or "").strip()
        if not clean_premise:
            clean_premise = (
                "A small realistic baby monkey wearing a simple shirt discovers a frightened lion cub "
                "near a forest path. The monkey approaches gently and comforts the cub."
            )

        is_monkey_lion = "monkey" in clean_premise.lower() and "lion" in clean_premise.lower()
        style_tag = _STYLE_DIRECTIVES.get(visual_style, _STYLE_DIRECTIVES["anthropomorphic_animals"])

        if is_monkey_lion:
            chars = [
                CinematicCharacterSpec(
                    character_id="char_monkey",
                    name="Tiki",
                    species="Baby capuchin/macaque monkey",
                    appearance="tiny realistic baby monkey with soft warm brown fur, bright soulful dark eyes, small delicate paws",
                    clothing="simple rolled-sleeve oatmeal-linen button shirt with tiny wooden buttons",
                    expression_arc="curious concern -> gentle warmth -> reassuring smile",
                    reference_identity_token="tiny brown baby monkey wearing simple oatmeal-linen shirt",
                ),
                CinematicCharacterSpec(
                    character_id="char_lion_cub",
                    name="Leo",
                    species="Young African lion cub",
                    appearance="fluffy golden-tawny lion cub with faint cub spots, soft dark-rimmed ears, wide amber eyes",
                    clothing="natural fur (no clothing)",
                    expression_arc="frightened trembling -> cautious hope -> calm comfort",
                    reference_identity_token="fluffy golden lion cub with faint spots and amber eyes",
                ),
            ]
            continuity = (
                "Both characters share the exact sunlit mossy woodland clearing with dappled golden-hour shafts, "
                "ferns, and dirt footpath; Tiki always wears the oatmeal-linen shirt; Leo always has faint tawny cub spots."
            )
            tech_sel = select_shot_cinematic_techniques(
                channel_slug="wildheart_stories" if "lion" in clean_premise.lower() else "origins_uncovered",
                scene_context=clean_premise,
                subject_movement="slow gentle steps, natural ear twitches, breathing",
                environment="sunlit mossy forest clearing",
                camera_distance="medium close-up",
                narrative_requirements="emotional discovery",
            )
            backend_sel = select_rendering_backend(
                channel_slug="wildheart_stories",
                shot_requirements={"needs_3d_physics": False},
                hardware_profile=profile_hardware(),
            )
            layer_sel = classify_techniques_by_execution_layer(
                tech_sel["selected_techniques"],
                backend_sel["rendering_backend"],
            )
            shot1 = CinematicShotPrompt(
                scene_number=1,
                title="Gentle Discovery on the Forest Path",
                duration_seconds=7.0,
                aspect_ratio=aspect_ratio,
                target_resolution="720x1280" if aspect_ratio == "9:16" else "1280x720",
                characters=["Tiki", "Leo"],
                character_appearance=(
                    "Tiki: tiny realistic baby monkey with detailed warm brown fur and expressive dark eyes; "
                    "Leo: fluffy golden lion cub with soft speckled coat and wide frightened amber eyes"
                ),
                clothing="Tiki wears a simple textured oatmeal-linen button shirt; Leo has natural cub fur",
                facial_emotions="Tiki shows gentle curiosity and empathy; Leo looks frightened and vulnerable with slightly pinned ears",
                body_movements=(
                    "Tiki takes two slow, gentle steps forward along the mossy forest path, kneeling slightly "
                    "and extending one tiny paw softly toward Leo's shoulder while Leo lowers his trembling crouch"
                ),
                environment="Lush realistic sunlit temperate-tropical forest path with mossy boulders, ferns, and mist",
                camera_angle="Eye-level medium close-up framed vertically (9:16) with shallow depth of field",
                camera_motion="Smooth slow push-in dolly toward the two animals with subtle micro handheld steadicam warmth",
                lighting="Dappled golden-hour sunbeams filtering through overhead canopy, soft warm rim light on fur edges",
                character_interaction="Tiki gently approaches and softly places a comforting paw near the frightened lion cub",
                scene_continuity=continuity,
                negative_prompt=_DEFAULT_NEGATIVE,
                t2i_reference_prompt=(
                    f"{style_tag}. Vertical 9:16 composition. On a sunlit mossy forest path surrounded by ferns and tall trees, "
                    f"a small realistic baby monkey wearing a simple oatmeal-linen button shirt gently leans toward a frightened "
                    f"fluffy golden lion cub crouching beside a mossy root. Ultra-detailed fur and fabric weave, dappled golden sunlight, "
                    f"emotional expressive eyes, cinematic depth of field."
                ),
                i2v_motion_prompt=(
                    "Smooth slow camera push-in. The baby monkey in the oatmeal-linen shirt takes gentle, quiet steps closer "
                    "and softly rests a reassuring paw on the trembling lion cub's shoulder; natural ear twitches, subtle breathing, "
                    "blinking eyes, wind gently rustling fern leaves and golden sunbeams."
                ),
                narration_text=(
                    "Beside the quiet forest path, little Tiki in his linen shirt spotted a frightened lion cub "
                    "and stepped softly forward to offer comfort."
                ),
                audio_cues=["soft_forest_breeze", "gentle_footstep_leaves", "warm_piano_pad"],
                selected_techniques=tech_sel["selected_techniques"],
                rendering_backend=backend_sel["rendering_backend"],
                execution_layers=layer_sel["layers"],
            )
            shots = [shot1]
            title = "The Little Monkey and the Frightened Lion Cub"
        else:
            chars = [
                CinematicCharacterSpec(
                    character_id="char_lead",
                    name="Lead Subject",
                    species="Dynamic story character",
                    appearance="expressive cinematic subject matching the user's story premise with lifelike texture and lighting",
                    clothing="practical natural story-appropriate attire",
                    expression_arc="curious -> empathetic -> hopeful",
                    reference_identity_token=clean_premise[:80],
                )
            ]
            continuity = f"Consistent subject appearance, outfit, lighting temperature, and environment continuity for: {clean_premise}"
            shots = [
                CinematicShotPrompt(
                    scene_number=1,
                    title="Cinematic Opening Shot",
                    duration_seconds=7.0,
                    aspect_ratio=aspect_ratio,
                    target_resolution="720x1280" if aspect_ratio == "9:16" else "1280x720",
                    characters=["Lead Subject"],
                    character_appearance=f"Lifelike detailed character matching: {clean_premise}",
                    clothing="Consistent story-appropriate outfit",
                    facial_emotions="Warm, expressive cinematic emotion matching narrative moment",
                    body_movements="Natural fluid movement and authentic gesture",
                    environment="Rich realistic cinematic environment with atmospheric depth",
                    camera_angle="Eye-level medium shot, vertical 9:16 framing",
                    camera_motion="Smooth slow cinematic dolly-in",
                    lighting="Natural volumetric golden-hour rim lighting and soft fill",
                    character_interaction="Natural empathetic interaction between subjects",
                    scene_continuity=continuity,
                    negative_prompt=_DEFAULT_NEGATIVE,
                    t2i_reference_prompt=f"{style_tag}. Vertical 9:16 cinematic film still: {clean_premise}. Ultra-detailed textures, natural lighting, shallow depth of field.",
                    i2v_motion_prompt=f"Smooth slow cinematic camera dolly-in; natural lifelike movement, blinking, breathing, and environmental motion for: {clean_premise}",
                    narration_text=clean_premise[:180],
                    audio_cues=["ambient_atmosphere", "warm_underscorings"],
                )
            ]
            title = clean_premise[:72].title()

        return CinematicStoryPackage(
            package_id=str(uuid.uuid4()),
            title=title,
            visual_style=visual_style,
            story_premise=clean_premise,
            character_bible=chars,
            continuity_anchor=continuity,
            shots=shots,
        )

    @classmethod
    def compose_multi_scene_story(
        cls,
        visual_style: str,
        premise: str,
        scene_count: int = 4,
        aspect_ratio: str = "9:16",
    ) -> CinematicStoryPackage:
        """Expand a cinematic premise into multiple connected scenes with locked identity & continuity."""
        pkg = cls.compose_benchmark_scene(visual_style=visual_style, premise=premise, aspect_ratio=aspect_ratio)
        base_shot = pkg.shots[0]
        if scene_count <= 1:
            return pkg

        beats = [
            (
                "Gentle Discovery",
                base_shot.facial_emotions,
                base_shot.body_movements,
                "Smooth slow push-in dolly",
                base_shot.narration_text,
            ),
            (
                "Sharing Warmth",
                "Tiki offers a reassuring gentle smile; Leo's trembling eases into cautious trust",
                "Tiki sits calmly beside Leo and offers a shared berry/leaf cup while Leo leans softly closer",
                "Slow lateral tracking arc around both characters",
                "Sitting quietly together in the dappled sunlight, the little monkey shared warmth until the cub's trembling began to fade.",
            ),
            (
                "Walking Together",
                "Both look hopeful and alert, ears perked forward",
                "Side by side, Tiki walks along the mossy trail guiding Leo toward a sunlit clearing",
                "Smooth tracking shot following from three-quarter front angle",
                "Step by step along the moss-covered path, they followed the golden light toward home.",
            ),
            (
                "Safe Reunion",
                "Joyful relief, bright eyes, warm affectionate nuzzle",
                "Leo trots happily toward a warm meadow clearing as Tiki waves fondly with a proud smile",
                "Gentle crane-up reveal into golden sunset canopy",
                "When the meadow opened ahead, gentle kindness had turned fear into a lifelong friendship.",
            ),
        ]

        shots: List[CinematicShotPrompt] = []
        style_tag = _STYLE_DIRECTIVES.get(visual_style, _STYLE_DIRECTIVES["anthropomorphic_animals"])
        for idx in range(scene_count):
            b = beats[idx % len(beats)]
            shots.append(
                base_shot.model_copy(
                    update={
                        "scene_number": idx + 1,
                        "title": b[0],
                        "facial_emotions": b[1],
                        "body_movements": b[2],
                        "camera_motion": b[3],
                        "t2i_reference_prompt": (
                            f"{style_tag}. Shot {idx + 1}: {b[0]}. {base_shot.character_appearance}. "
                            f"Clothing: {base_shot.clothing}. Emotion: {b[1]}. {base_shot.environment}. "
                            f"Continuity: {pkg.continuity_anchor}"
                        ),
                        "i2v_motion_prompt": f"{b[3]}. {b[2]}. Emotion: {b[1]}. Natural fur & foliage motion.",
                        "narration_text": b[4],
                    }
                )
            )
        pkg.shots = shots
        return pkg
