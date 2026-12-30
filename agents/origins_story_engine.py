"""Origins Uncovered — Cinematic Historical Story Engine.

Implements cinematic historical storytelling with narrator and expert characters,
period-accurate visuals, dramatic reenactments, and educational depth.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Literal
from dataclasses import dataclass, field, asdict

from backend.config import Settings


@dataclass
class OriginsCharacter:
    """Canonical Origins Uncovered character definition."""
    id: str
    name: str
    role: str  # narrator, expert_archaeologist, expert_anthropologist, expert_historian, reenactor
    appearance: str
    personality: str
    voice_id: str
    expertise: List[str]
    era_specialty: str = ""  # For experts
    visual_consistency: Dict[str, str] = field(default_factory=dict)


@dataclass
class OriginsShot:
    """Structured shot for cinematic historical content."""
    scene_number: int
    shot_number: int
    shot_type: Literal["establishing_era", "landscape_historical", "recreation_wide", "recreation_medium",
                        "recreation_close_up", "artifact_detail", "map_animation", "timeline_visual",
                        "expert_interview", "expert_on_location", "archive_blend", "pov_historical",
                        "slow_motion_detail", "time_lapse_erosion", "drone_archaeological",
                        "split_screen_then_now", "cinematic_reenactment"]
    camera_angle: Literal["eye_level", "low_angle_heroic", "high_angle_overview", "dutch_angle_tension"]
    camera_movement: Literal["static", "slow_cinematic_push", "slow_cinematic_pull", "gentle_pan_cinematic",
                              "tracking_period", "crane_reveal_site", "drone_archaeological_orbit",
                              "handheld_immersive", "locked_off_tripod"]
    character_positions: Dict[str, str]
    character_actions: Dict[str, str]
    start_pose: Dict[str, str]
    end_pose: Dict[str, str]
    environment: str
    era: str  # e.g., "Paleolithic 1.8 MYA", "Ancient Egypt 2500 BCE"
    location: str  # Specific place
    lighting: Literal["firelight", "harsh_sun_ancient", "golden_hour_ruins", "cave_interior",
                      "torchlight", "oil_lamp", "moonlit_ruins", "overcast_dig", "museum_lighting",
                      "golden_hour_landscape", "storm_dramatic"]
    emotional_expressions: Dict[str, str]
    dialogue_speaker: Optional[str] = None  # narrator, expert, reenactor
    listener_reactions: Dict[str, str] = field(default_factory=dict)
    screen_content: str = ""  # Maps, timelines, artifact close-ups
    graphics_overlay: str = ""  # Era labels, location, dates
    continuity_refs: Dict[str, str] = field(default_factory=dict)
    duration_seconds: float = 5.0
    visual_prompt: str = ""
    negative_prompt: str = ""
    seed: int = 0
    historical_accuracy_notes: str = ""  # Specific period details for generation


@dataclass
class OriginsEpisodePlan:
    """Complete episode plan for Origins Uncovered."""
    episode_number: int
    title: str
    series_arc: str  # cinematic_history
    arc_stage: str   # first_taste, fire_mastery, tools_language, civilizations, etc.
    characters: Dict[str, OriginsCharacter]
    logline: str
    theme: str
    historical_period: str
    key_question: str  # The driving historical question
    shots: List[OriginsShot]
    total_duration: float
    hook: Dict[str, Any]
    cliffhanger: str
    continuity_notes: List[str]
    educational_takeaways: List[str]
    primary_sources: List[str] = field(default_factory=list)  # Archaeological evidence cited


class OriginsStoryEngine:
    """Engine for generating Origins Uncovered episodes with cinematic historical storytelling."""

    # Canonical characters
    CANONICAL_CHARACTERS = {
        "narrator": OriginsCharacter(
            id="narrator",
            name="The Chronicler",
            role="narrator",
            appearance=("timeless presence, voice-only or silhouette figure, "
                       "when visible: ageless, simple linen robe, hands clasped, "
                       "eyes reflecting millennia, optional visual manifestation"),
            personality=("wise, measured, poetic but precise, connects past to present, "
                        "never sensationalizes, honors the humanity of ancestors"),
            voice_id="narrator_timeless",
            expertise=["world history", "archaeological synthesis", "narrative weaving"],
            visual_consistency={
                "silhouette": "consistent profile when shown",
                "robe": "natural undyed linen",
                "presence": "calm, centered, timeless",
            },
        ),
        "dr_sarah": OriginsCharacter(
            id="dr_sarah",
            name="Dr. Sarah Mitchell",
            role="expert_archaeologist",
            appearance=("early 40s, practical field attire, wide-brim hat, "
                       "dust on boots, trowel holster, notebook always handy, "
                       "sharp observant eyes, sun-weathered hands"),
            personality=("rigorous, passionate about tangible evidence, "
                        "respects indigenous knowledge, connects artifacts to lives"),
            voice_id="expert_female_field",
            expertise=["Paleolithic archaeology", "lithic analysis", "site formation",
                      "experimental archaeology", "dating methods"],
            era_specialty="Paleolithic to Neolithic transition",
            visual_consistency={
                "hat": "wide-brim field hat",
                "attire": "khaki field shirt, cargo pants, boots",
                "tools": "trowel, brush, GPS unit, notebook",
            },
        ),
        "dr_james": OriginsCharacter(
            id="dr_james",
            name="Dr. James Okafor",
            role="expert_anthropologist",
            appearance=("Nigerian-British, late 30s, academic but approachable, "
                       "colorful African print shirt under blazer, "
                       "warm expressive hands, glasses"),
            personality=("holistic, centers human experience, challenges Eurocentric narratives, "
                        "storyteller scholar, bridges oral tradition and archaeology"),
            voice_id="expert_male_warm",
            expertise=["human evolution", "cultural anthropology", "oral history",
                      "food origins", "ritual and symbolism"],
            era_specialty="Human origins and cultural development",
            visual_consistency={
                "attire": "African print shirts, academic blazer",
                "glasses": "thin wire frames",
                "environment": "university office with artifacts, maps",
            },
        ),
        "dr_elena": OriginsCharacter(
            id="dr_elena",
            name="Dr. Elena Vasquez",
            role="expert_historian",
            appearance=("Mexican-American, early 50s, elegant professional, "
                       "silver hair in neat style, penetrating gaze, "
                       "always with a fountain pen"),
            personality=("authoritative yet accessible, primary source devotee, "
                        "reveals history through documents and material culture"),
            voice_id="expert_female_authoritative",
            expertise=["early civilizations", "written records", "epigraphy",
                      "trade networks", "urban development"],
            era_specialty="Bronze Age to Classical Antiquity",
            visual_consistency={
                "attire": "tailored blazers, silk scarves",
                "pen": "vintage fountain pen",
                "environment": "archive room, manuscripts visible",
            },
        ),
        "reenactor": OriginsCharacter(
            id="reenactor",
            name="Historical Reenactor",
            role="reenactor",
            appearance=("varies by period - period-accurate clothing, tools, "
                       "body language, no modern affectations"),
            personality=("embodies the ancestor, silent performance, "
                        "movements informed by experimental archaeology"),
            voice_id="silent_performance",
            expertise=["experimental archaeology", "period movement", "tool use"],
            visual_consistency={
                "accuracy": "every detail period-verified",
                "movement": "economy of motion, purposeful",
            },
        ),
    }

    # Historical story arcs - chronological journey
    HISTORICAL_ARCS = {
        "first_taste": {
            "episodes": "1-3",
            "period": "1.8 MYA - 500 KYA",
            "theme": "First Cooked Food & Fire Mastery",
            "key_question": "How did fire and cooking rewire the human brain?",
            "key_beats": ["raw_diet_limitations", "fire_control_evidence", "cooking_transformation",
                         "brain_expansion", "social_fire"],
        },
        "tools_language": {
            "episodes": "4-7",
            "period": "500 KYA - 50 KYA",
            "theme": "Tools, Language & Symbolic Thought",
            "key_question": "When did we become 'us' - symbolic, linguistic, cultural?",
            "key_beats": ["acheulean_handaxe", "levallois_technique", "ochre_symbolism",
                         "language_emergence", "neanderthal_culture", "sapiens_innovation"],
        },
        "hunter_gatherer_world": {
            "episodes": "8-12",
            "period": "50 KYA - 12 KYA",
            "theme": "Global Expansion & Hunter-Gatherer Sophistication",
            "key_question": "How did hunter-gatherers thrive in every environment?",
            "key_beats": ["out_of_africa", "ice_age_adaptation", "australian_arrival",
                         "americas_peopling", "gobekli_tepe", "art_explosion"],
        },
        "agricultural_revolution": {
            "episodes": "13-18",
            "period": "12 KYA - 5 KYA",
            "theme": "Farming, Settlements & Inequality",
            "key_question": "Was agriculture progress or trap? What did we gain and lose?",
            "key_beats": ["natufian_experiment", "first_domestication", "catalhoyuk",
                         "health_decline", "property_emergence", "first_cities"],
        },
        "civilizations_rise": {
            "episodes": "19-30",
            "period": "5 KYA - 500 CE",
            "theme": "Cities, Writing, Empires & Ideas",
            "key_question": "What patterns do all early civilizations share?",
            "key_beats": ["sumer_writing", "egypt_unification", "indus_planning",
                         "shang_bronze", "olmec_foundations", "axial_age_ideas"],
        },
    }

    def __init__(self, settings: Settings):
        self.settings = settings

    def get_current_arc(self, episode_number: int) -> str:
        if episode_number <= 3:
            return "first_taste"
        elif episode_number <= 7:
            return "tools_language"
        elif episode_number <= 12:
            return "hunter_gatherer_world"
        elif episode_number <= 18:
            return "agricultural_revolution"
        else:
            return "civilizations_rise"

    def get_active_characters(self, episode_number: int) -> Dict[str, OriginsCharacter]:
        arc = self.get_current_arc(episode_number)
        characters = {}
        for char_id, char in self.CANONICAL_CHARACTERS.items():
            char_copy = OriginsCharacter(
                id=char.id, name=char.name, role=char.role,
                appearance=char.appearance, personality=char.personality,
                voice_id=char.voice_id, expertise=char.expertise.copy(),
                era_specialty=char.era_specialty,
                visual_consistency=char.visual_consistency.copy(),
            )
            characters[char_id] = char_copy
        return characters

    def generate_episode_plan(
        self,
        episode_number: int,
        series_bible: Dict[str, Any],
        previous_episode: Optional[Dict[str, Any]] = None,
    ) -> OriginsEpisodePlan:
        arc = self.get_current_arc(episode_number)
        characters = self.get_active_characters(episode_number)

        if arc == "first_taste":
            plan = self._generate_first_taste_episode(episode_number, characters, previous_episode)
        elif arc == "tools_language":
            plan = self._generate_tools_language_episode(episode_number, characters, previous_episode)
        elif arc == "hunter_gatherer_world":
            plan = self._generate_hunter_gatherer_episode(episode_number, characters, previous_episode)
        elif arc == "agricultural_revolution":
            plan = self._generate_agriculture_episode(episode_number, characters, previous_episode)
        else:
            plan = self._generate_civilizations_episode(episode_number, characters, previous_episode)

        plan.episode_number = episode_number
        plan.series_arc = "cinematic_history"
        plan.arc_stage = arc
        plan.characters = characters

        return plan

    def _generate_first_taste_episode(
        self, episode_number: int, characters: Dict[str, OriginsCharacter],
        previous_episode: Optional[Dict]
    ) -> OriginsEpisodePlan:
        """Generate episodes about first cooked food and fire."""
        arc_info = self.HISTORICAL_ARCS["first_taste"]
        beats_map = {
            1: ("First Taste: The Moment Everything Changed", 
                "1.8 million years ago: Homo erectus tastes cooked food for the first time"),
            2: ("Fire Keepers: The Long Apprenticeship",
                "Learning to make, maintain, and carry fire - the first technology"),
            3: ("The Cooking Hypothesis: Brains, Bodies, Society",
                "How cooking drove brain expansion, smaller guts, and social bonding"),
        }

        title, logline = beats_map.get(episode_number, ("Origins Uncovered", "A moment in deep history"))

        shots = self._build_first_taste_shots(episode_number, characters, title)

        return OriginsEpisodePlan(
            episode_number=episode_number,
            title=title,
            series_arc="cinematic_history",
            arc_stage="first_taste",
            characters=characters,
            logline=logline,
            theme="fire_cooking_transformation",
            historical_period=arc_info["period"],
            key_question=arc_info["key_question"],
            shots=shots,
            total_duration=sum(s.duration_seconds for s in shots),
            hook=self._build_hook(episode_number),
            cliffhanger=self._build_cliffhanger(episode_number),
            continuity_notes=[f"Period-accurate: {arc_info['period']}" for _ in characters],
            educational_takeaways=self._get_takeaways(episode_number),
            primary_sources=self._get_sources(episode_number),
        )

    def _build_first_taste_shots(
        self, episode_number: int, characters: Dict[str, OriginsCharacter], title: str
    ) -> List[OriginsShot]:
        """Build cinematic historical shots for fire/cooking episodes."""
        narrator = characters["narrator"]
        dr_sarah = characters["dr_sarah"]
        dr_james = characters["dr_james"]
        reenactor = characters["reenactor"]

        if episode_number == 1:  # First Taste
            return [
                OriginsShot(
                    scene_number=1, shot_number=1,
                    shot_type="establishing_era", camera_angle="high_angle_overview", camera_movement="drone_archaeological_orbit",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="East African Rift Valley 1.8 MYA - savanna, volcanic landscape, Lake Turkana shoreline",
                    era="Paleolithic 1.8 MYA", location="Koobi Fora, Kenya",
                    lighting="harsh_sun_ancient",
                    emotional_expressions={},
                    screen_content="Map: Africa highlighted, Koobi Fora pin, timeline 1.8 MYA",
                    graphics_overlay="1.8 MILLION YEARS AGO • KOOBI FORA, KENYA • HOMO ERECTUS",
                    duration_seconds=6.0,
                    visual_prompt=("cinematic drone orbit, East African Rift Valley 1.8 million years ago, "
                                  "vast savanna stretching to volcanic horizons, Lake Turkana jade waters, "
                                  "acacia woodlands, volcanic tuffs exposed, early Pleistocene landscape, "
                                  "golden harsh sunlight, 9:16 vertical, documentary cinematic grade"),
                    negative_prompt="modern structures, vehicles, power lines, agriculture, cartoon, oversaturated",
                    seed=40001,
                    historical_accuracy_notes="Koobi Fora fossil site geography, Pleistocene flora reconstruction",
                ),
                OriginsShot(
                    scene_number=1, shot_number=2,
                    shot_type="recreation_wide", camera_angle="low_angle_heroic", camera_movement="slow_cinematic_push",
                    character_positions={"homo_erectus_group": "around fire pit, processing food"},
                    character_actions={"homo_erectus_group": "knapping stone, tending fire, preparing meat"},
                    start_pose={"homo_erectus_group": "active around fire"}, end_pose={"homo_erectus_group": "focused on cooking"},
                    environment="lakeside camp, volcanic rock shelter", era="1.8 MYA",
                    location="Koobi Fora", lighting="firelight",
                    emotional_expressions={"homo_erectus_group": "focused_cooperative"},
                    graphics_overlay="HOMO ERECTUS • FIRST CONTROLLED FIRE • KOOBI FORA EVIDENCE",
                    duration_seconds=7.0,
                    visual_prompt=("cinematic wide recreation, Homo erectus group at lakeside campfire, "
                                  "firelight dancing on faces with prominent brow ridges, "
                                  "stone tools (Acheulean handaxes) in use, meat roasting on sticks, "
                                  "volcanic rock shelter behind, period-accurate body proportions, "
                                  "firelight only illumination, immersive 9:16"),
                    negative_prompt="modern humans, Neanderthal features, clean skin, perfect teeth, cartoon",
                    seed=40002,
                    historical_accuracy_notes="Homo erectus morphology: brow ridge, low forehead, projecting face, robust postcrania. Fire evidence from Koobi Fora FxJj20 site.",
                ),
                OriginsShot(
                    scene_number=2, shot_number=1,
                    shot_type="expert_on_location", camera_angle="eye_level", camera_movement="handheld_immersive",
                    character_positions={"dr_sarah": "at excavation site, brushing sediment"},
                    character_actions={"dr_sarah": "careful excavation, explaining to camera"},
                    start_pose={"dr_sarah": "kneeling, trowel in hand"}, end_pose={"dr_sarah": "holding artifact to light"},
                    environment="Koobi Fora excavation, exposed sediments", era="Present day",
                    location="Koobi Fora", lighting="harsh_sun_ancient",
                    emotional_expressions={"dr_sarah": "professional_excitement"},
                    dialogue_speaker="dr_sarah",
                    graphics_overlay="DR. SARAH MITCHELL • PALEOLITHIC ARCHAEOLOGIST • KOOBI FORA",
                    duration_seconds=8.0,
                    visual_prompt=("handheld immersive, Dr. Sarah Mitchell at active Koobi Fora dig, "
                                  "brushing sediment from burned sediment layer, wide-brim hat, "
                                  "field attire, holding charred bone fragment to sunlight, "
                                  "exposed stratigraphy visible behind, professional fieldwork"),
                    negative_prompt="clean site, staged, actors not archaeologists, cartoon",
                    seed=40003,
                    historical_accuracy_notes="Actual Koobi Fora excavation methodology, FxJj20 burned sediments dated 1.5 MYA",
                ),
                OriginsShot(
                    scene_number=2, shot_number=2,
                    shot_type="artifact_detail", camera_angle="eye_level", camera_movement="locked_off_tripod",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="macro photography studio lighting", era="1.5 MYA artifact",
                    location="Koobi Fora collection", lighting="museum_lighting",
                    emotional_expressions={},
                    screen_content="3D rotation of charred bone, micromorphology showing heating",
                    graphics_overlay="CHARRED BONE FRAGMENT • 1.5 MYA • EVIDENCE OF FIRE USE",
                    duration_seconds=5.0,
                    visual_prompt=("macro detail shot, charred bone fragment under microscope lighting, "
                                  "color gradients from charring, histological structure visible, "
                                  "scale bar, professional archaeological photography"),
                    negative_prompt="blurry, no scale, dramatic lighting artifacts",
                    seed=40004,
                    historical_accuracy_notes="Actual microscopic evidence of heating >300°C on bone fragments",
                ),
                OriginsShot(
                    scene_number=3, shot_number=1,
                    shot_type="cinematic_reenactment", camera_angle="eye_level", camera_movement="slow_cinematic_push",
                    character_positions={"reenactor": "close, tasting cooked meat"},
                    character_actions={"reenactor": "first bite of fire-cooked meat, reaction"},
                    start_pose={"reenactor": "holding roasted meat"}, end_pose={"reenactor": "chewing, realization"},
                    environment="firelit camp, night", era="1.8 MYA",
                    location="Recreation", lighting="firelight",
                    emotional_expressions={"reenactor": "primal_revelation"},
                    dialogue_speaker="narrator",
                    graphics_overlay="THE FIRST TASTE • ENERGY UNLOCKED • BRAIN EXPANSION BEGINS",
                    duration_seconds=6.0,
                    visual_prompt=("cinematic close-up reenactment, Homo erectus individual "
                                  "taking first bite of fire-cooked meat, firelight on face, "
                                  "expression of profound discovery - texture, flavor, energy, "
                                  "primal moment of transformation, shallow DOF, 9:16"),
                    negative_prompt="modern human expression, cartoon, overacting, clean teeth",
                    seed=40005,
                    historical_accuracy_notes="Cooking increases caloric availability 30-50%, reduces chewing time dramatically",
                ),
                OriginsShot(
                    scene_number=3, shot_number=2,
                    shot_type="split_screen_then_now", camera_angle="eye_level", camera_movement="static",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="split: left - Homo erectus at fire, right - modern human at stove",
                    era="1.8 MYA / Present", location="Then / Now",
                    lighting="firelight / warm_accent",
                    emotional_expressions={},
                    screen_content="Timeline connecting fire to modern cooking",
                    graphics_overlay="1.8 MYA → TODAY • SAME FIRE • SAME TRANSFORMATION",
                    duration_seconds=5.0,
                    visual_prompt=("cinematic split screen, left: firelit Homo erectus cooking, "
                                  "right: modern kitchen gas flame, seamless visual rhyme, "
                                  "connecting deep past to present through fire"),
                    negative_prompt="jarring transition, cartoon, forced comparison",
                    seed=40006,
                    historical_accuracy_notes="Continuity of fire use - longest continuous technology in human history",
                ),
                OriginsShot(
                    scene_number=4, shot_number=1,
                    shot_type="expert_interview", camera_angle="eye_level", camera_movement="locked_off_tripod",
                    character_positions={"dr_james": "seated in university studio, artifacts shelved behind"},
                    character_actions={"dr_james": "gesturing naturally while explaining energy economics, leaning forward on key point"},
                    start_pose={"dr_james": "seated, hands steepled"}, end_pose={"dr_james": "open palms gesture, engaged"},
                    environment="university interview studio, warm bookshelves", era="Present day",
                    location="University studio", lighting="museum_lighting",
                    emotional_expressions={"dr_james": "passionate_explaining"},
                    dialogue_speaker="dr_james",
                    graphics_overlay="DR. JAMES OKAFOR • ANTHROPOLOGIST • [INTERPRETATION]",
                    duration_seconds=6.0,
                    visual_prompt=("professional expert interview, Dr. James Okafor speaking to off-camera interviewer, "
                                   "natural hand gestures and head movement, warm studio lighting, artifact shelves softly "
                                   "blurred behind, broadcast documentary quality, 9:16 vertical"),
                    negative_prompt="stiff interview, teleprompter stare, plastic skin, cartoon",
                    seed=40007,
                    historical_accuracy_notes="INTERPRETATION segment: cooking hypothesis (Wrangham) presented as hypothesis, not settled fact. Gut-brain trade-off per Aiello & Wheeler 1995 expensive tissue hypothesis.",
                ),
                OriginsShot(
                    scene_number=4, shot_number=2,
                    shot_type="timeline_visual", camera_angle="eye_level", camera_movement="slow_cinematic_push",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="animated timeline graphic, deep time scale", era="1.8 MYA → 400 KYA → Present",
                    location="Graphic sequence", lighting="museum_lighting",
                    emotional_expressions={},
                    screen_content="Timeline: 1.0 MYA earliest disputed fire traces (Wonderwerk) → 400 KYA habitual controlled fire widespread → present",
                    graphics_overlay="DEEP-TIME TIMELINE • [FACT ≈400 KYA habitual fire] • [HYPOTHESIS: 1.8 MYA first cooking]",
                    duration_seconds=5.0,
                    visual_prompt=("clean documentary timeline animation, deep-time scale bar from 1.8 million years ago to present, "
                                   "markers distinguishing confirmed habitual fire (~400 KYA archaeological consensus) from "
                                   "hypothesised early cooking (1.8 MYA, debated), minimal professional motion graphics, 9:16"),
                    negative_prompt="cluttered infographic, wrong dates presented as fact, amateur animation",
                    seed=40008,
                    historical_accuracy_notes="FACT vs HYPOTHESIS separation: habitual controlled fire widely accepted by ~400-350 KYA; earliest traces ~1 MYA (Wonderwerk, Berna et al. 2012) debated; routine cooking at 1.8 MYA is the Wrangham hypothesis, not consensus.",
                ),
                OriginsShot(
                    scene_number=5, shot_number=1,
                    shot_type="recreation_medium", camera_angle="eye_level", camera_movement="tracking_period",
                    character_positions={"reenactor_group": "moving around the evening fire, passing food hand to hand"},
                    character_actions={"reenactor_group": "handing roasted pieces person to person, tending flames, sharing the meal as night falls"},
                    start_pose={"reenactor_group": "seated circle, food being divided"}, end_pose={"reenactor_group": "relaxed around fire, night sky deepening"},
                    environment="lakeside camp at dusk, fire now central social hearth", era="1.8 MYA — RECONSTRUCTION",
                    location="Koobi Fora (reconstruction)", lighting="firelight",
                    emotional_expressions={"reenactor_group": "warm_cooperative"},
                    graphics_overlay="[RECONSTRUCTION — artistic visualization, not footage]",
                    duration_seconds=6.0,
                    visual_prompt=("cinematic reenactment medium shot, early human group sharing fire-cooked food hand to hand "
                                   "around an evening hearth, firelight on faces, period-accurate morphology and stone tools, "
                                   "social bonding around the first kitchen, immersive 9:16"),
                    negative_prompt="modern humans, clean clothes, cartoon, overacting, anachronisms",
                    seed=40009,
                    historical_accuracy_notes="RECONSTRUCTION label mandatory: social hearth behaviour is inferred from ethnographic analogy and fire-site spatial patterns, not directly evidenced.",
                ),
                OriginsShot(
                    scene_number=5, shot_number=2,
                    shot_type="landscape_historical", camera_angle="high_angle_overview", camera_movement="slow_cinematic_pull",
                    character_positions={"homo_erectus_group": "small around fire, vast valley around them"},
                    character_actions={"homo_erectus_group": "settling for the night around maintained fire"},
                    start_pose={"homo_erectus_group": "active at fire"}, end_pose={"homo_erectus_group": "resting, fire tended"},
                    environment="valley at blue hour, fire glow in growing darkness", era="1.8 MYA — RECONSTRUCTION",
                    location="Koobi Fora valley", lighting="blue_hour" if False else "firelight",
                    emotional_expressions={"homo_erectus_group": "safe_warm"},
                    dialogue_speaker="narrator",
                    graphics_overlay="THE FIRST KITCHEN CHANGED EVERYTHING AFTER • NEXT: FIRE KEEPERS",
                    duration_seconds=5.0,
                    visual_prompt=("cinematic pull-back, small firelit human group in vast Pleistocene valley at dusk, "
                                   "fire glow against deepening blue darkness, first hearth as first home, "
                                   "epic documentary closing shot, 9:16"),
                    negative_prompt="modern structures, cartoon, oversaturated, dollhouse effect",
                    seed=40010,
                    historical_accuracy_notes="Closing reconstruction; narrator script distinguishes evidence (burned sediments, charred bone) from inference (social hearth).",
                ),
            ]
        elif episode_number == 2:  # Fire Keepers
            return self._build_fire_keepers_shots(characters)
        else:  # Cooking Hypothesis
            return self._build_cooking_hypothesis_shots(characters)

    def _build_fire_keepers_shots(self, characters: Dict) -> List[OriginsShot]:
        return []

    def _build_cooking_hypothesis_shots(self, characters: Dict) -> List[OriginsShot]:
        """Episode 3: The Cooking Hypothesis — >=45s, passing all OriginsShotValidator rules."""
        return [
            OriginsShot(
                scene_number=1, shot_number=1,
                shot_type="establishing_era", camera_angle="high_angle_overview", camera_movement="drone_archaeological_orbit",
                character_positions={}, character_actions={},
                start_pose={}, end_pose={},
                environment="Pleistocene East African hearth camp overlooking river valley at dusk",
                era="Paleolithic 1.5 MYA", location="East African Rift Valley",
                lighting="golden_hour_landscape",
                emotional_expressions={},
                graphics_overlay="1.5 MILLION YEARS AGO • THE COOKING HYPOTHESIS",
                duration_seconds=6.5,
                visual_prompt=("drone orbital establishing shot, Pleistocene East African river valley at dusk, "
                               "warm hearth smoke rising from lakeside rocks, acacia plains, documentary 9:16"),
                negative_prompt="modern buildings, agriculture, metal, cartoon",
                seed=40301,
                historical_accuracy_notes="Lower Pleistocene East African valley ecology and early fire-associated camp settings.",
            ),
            OriginsShot(
                scene_number=1, shot_number=2,
                shot_type="recreation_wide", camera_angle="eye_level", camera_movement="slow_cinematic_push",
                character_positions={"homo_erectus_group": "preparing tubers and lean meat around coals"},
                character_actions={"homo_erectus_group": "roasting tubers and meat over wood embers"},
                start_pose={"homo_erectus_group": "tending embers"}, end_pose={"homo_erectus_group": "sharing cooked food"},
                environment="open hearth camp", era="1.5 MYA", location="Rift Valley", lighting="firelight",
                emotional_expressions={"homo_erectus_group": "cooperative_focus"},
                duration_seconds=7.0,
                visual_prompt=("wide historical recreation, Homo erectus individuals with prominent brow ridges and low sloping foreheads "
                               "roasting wild tubers and meat over glowing embers, period stone flakes nearby, firelight illumination, 9:16"),
                negative_prompt="pottery, metal vessels, modern humans, cartoon",
                seed=40302,
                historical_accuracy_notes="Homo erectus cranial morphology (brow ridge, low forehead, prognathic face) and direct-ember roasting prior to pottery.",
            ),
            OriginsShot(
                scene_number=2, shot_number=1,
                shot_type="expert_on_location", camera_angle="eye_level", camera_movement="handheld_immersive",
                character_positions={"dr_james": "in anthropology lab beside Homo erectus and Australopith cranial casts"},
                character_actions={"dr_james": "comparing braincase volume and jaw size"},
                start_pose={"dr_james": "holding skull cast"}, end_pose={"dr_james": "pointing to molar reduction"},
                environment="anthropology comparative osteology room", era="Present day", location="Research lab", lighting="museum_lighting",
                emotional_expressions={"dr_james": "engaged_scholar"},
                dialogue_speaker="dr_james",
                graphics_overlay="DR. JAMES OKAFOR • BIOLOGICAL ANTHROPOLOGIST",
                duration_seconds=7.5,
                visual_prompt=("medium documentary shot, Dr. James Okafor in African print shirt under blazer comparing two hominin skull casts "
                               "in osteology lab, thin wire glasses, warm museum lighting, 9:16"),
                negative_prompt="cartoon, fake plastic props, overexposed",
                seed=40303,
                historical_accuracy_notes="Cranial capacity expansion (600cc to ~1100cc) and smaller molar/jaw proportions in Homo erectus (Wrangham 2009; Zink & Lieberman 2016).",
            ),
            OriginsShot(
                scene_number=2, shot_number=2,
                shot_type="artifact_detail", camera_angle="eye_level", camera_movement="locked_off_tripod",
                character_positions={}, character_actions={},
                start_pose={}, end_pose={},
                environment="macro osteology table", era="1.6 MYA fossil cast", location="Museum archive", lighting="museum_lighting",
                emotional_expressions={},
                graphics_overlay="REDUCED MOLARS • SOFTER COOKED DIET SIGNATURE",
                duration_seconds=6.5,
                visual_prompt=("macro museum lighting shot, fossilized Homo erectus mandible and smaller molar teeth beside stone hammerstone, "
                               "clean scale bar, sharp enamel texture, documentary photography, 9:16"),
                negative_prompt="blurry, modern dental crowns, cartoon",
                seed=40304,
                historical_accuracy_notes="Reduced post-canine tooth size and chewing force consistent with thermally softened food.",
            ),
            OriginsShot(
                scene_number=2, shot_number=3,
                shot_type="cinematic_reenactment", camera_angle="low_angle_heroic", camera_movement="slow_cinematic_push",
                character_positions={"reenactor": "cracking roasted bone marrow and tearing tenderized fiber"},
                character_actions={"reenactor": "extracting cooked marrow effortlessly"},
                start_pose={"reenactor": "holding stone tool"}, end_pose={"reenactor": "eating cooked portion"},
                environment="firelit rock shelter", era="1.5 MYA", location="Koobi Fora", lighting="firelight",
                emotional_expressions={"reenactor": "focused_calm"},
                dialogue_speaker="narrator",
                duration_seconds=7.0,
                visual_prompt=("cinematic reenactment, Homo erectus with prominent brow ridge and prognathic face by firelight "
                               "eating thermally softened tuber and cooked meat, dramatic ember glow, 9:16"),
                negative_prompt="modern clothing, pottery, cartoon",
                seed=40305,
                historical_accuracy_notes="Carmody & Wrangham 2009: gelatinization of starches and collagen denaturation raise net caloric yield.",
            ),
            OriginsShot(
                scene_number=3, shot_number=1,
                shot_type="split_screen_then_now", camera_angle="eye_level", camera_movement="gentle_pan_cinematic",
                character_positions={"reenactor": "sharing hearth meal", "modern_family": "sharing warm dinner"},
                character_actions={"reenactor": "passing cooked food at dusk hearth"},
                start_pose={"reenactor": "seated by fire"}, end_pose={"modern_family": "gathered around table"},
                environment="ancient hearth transitioning to modern kitchen table", era="1.5 MYA vs Present", location="Global", lighting="indoor_warm",
                emotional_expressions={"reenactor": "communal_warmth"},
                dialogue_speaker="narrator",
                graphics_overlay="EXPENSIVE TISSUE TRADEOFF • SMALLER GUT • LARGER BRAIN",
                duration_seconds=7.0,
                visual_prompt=("clean split-frame documentary visual comparing ancient Pleistocene fire hearth on left and warm modern kitchen table on right, "
                               "shared food and conversation across 1.5 million years, 9:16"),
                negative_prompt="cluttered text, cartoon, neon",
                seed=40306,
                historical_accuracy_notes="Aiello & Wheeler 1995 Expensive Tissue Hypothesis: smaller digestive tract offset brain metabolic cost.",
            ),
            OriginsShot(
                scene_number=3, shot_number=2,
                shot_type="recreation_medium", camera_angle="eye_level", camera_movement="slow_cinematic_pull",
                character_positions={"homo_erectus_group": "safe inside light ring as night falls"},
                character_actions={"homo_erectus_group": "tending night embers together"},
                start_pose={"homo_erectus_group": "eating"}, end_pose={"homo_erectus_group": "resting by glowing hearth"},
                environment="savanna night camp", era="1.5 MYA", location="East Africa", lighting="firelight",
                emotional_expressions={"homo_erectus_group": "social_bonding"},
                dialogue_speaker="narrator",
                duration_seconds=6.5,
                visual_prompt=("slow pull-back, Homo erectus family group with prominent brow ridges bathed in warm firelight under starry African sky, "
                               "night predators kept back by flame glow, documentary closing shot, 9:16"),
                negative_prompt="modern tent, lantern, cartoon",
                seed=40307,
                historical_accuracy_notes="Controlled fire extended waking hours, predator deterrence, and social bonding around shared meals.",
            ),
        ]

    def _build_hook(self, episode_number: int) -> Dict:
        hooks = {
            1: {"visual_hook": "Extreme close-up: raw meat vs fire-transformed meat, steam rising",
                "audio_hook": "Fire crackle, then silence - the moment of first taste",
                "curiosity_gap": "One bite changed our species forever. What happened?",
                "duration": 3.0},
            2: {"visual_hook": "Fire drill spinning, smoke, then FLAME - the first technology mastered",
                "audio_hook": "Rhythmic drilling, heavy breath, sudden whoosh of ignition",
                "curiosity_gap": "Fire doesn't start itself. How did we learn to make it?",
                "duration": 3.2},
            3: {"visual_hook": "Brain endocast animation: 600cc → 1100cc over 1M years",
                "audio_hook": "Heartbeat slowing as brain grows - energy trade-off",
                "curiosity_gap": "Cooking paid for our big brains. What did we sacrifice?",
                "duration": 3.5},
        }
        return hooks.get(episode_number, {"visual_hook": "Historical moment", "audio_hook": "Ambient",
                                         "curiosity_gap": "What happened?", "duration": 3.0})

    def _build_cliffhanger(self, episode_number: int) -> str:
        cliffhangers = {
            1: "Fire mastered. But maintaining it? That's a full-time job. Next: The fire keepers.",
            2: "Fire making learned. Cooking becomes routine. Brains grow. Guts shrink. Society forms. Next: The cooking hypothesis.",
            3: "We are the cooking ape. But tools came next. And language. And art. Next: The handaxe - first designed object.",
        }
        return cliffhangers.get(episode_number, "The story of us continues. Subscribe to uncover more.")

    def _get_takeaways(self, episode_number: int) -> List[str]:
        takeaways = {
            1: ["Homo erectus at Koobi Fora 1.5 MYA shows earliest solid fire evidence", "Cooking increases net energy gain 30-50%", "First taste was transformative moment"],
            2: ["Fire making (pyrotechnology) distinct from fire use", "Fire maintenance required cooperation", "First 'profession' - fire keeper"],
            3: ["Cooking hypothesis (Wrangham): cooking drove H. erectus adaptations", "Smaller teeth/guts, larger brains, shorter feeding time", "Fire enabled night activity, predator defense, social bonding"],
        }
        return takeaways.get(episode_number, ["Fire and cooking fundamentally shaped human evolution"])

    def _get_sources(self, episode_number: int) -> List[str]:
        sources = {
            1: ["Berna et al. 2012 PNAS - Microstratigraphic evidence of fire at Wonderwerk Cave",
                "Hlubik et al. 2019 - Koobi Fora FxJj20 burned sediments",
                "Wrangham 2009 - Catching Fire: How Cooking Made Us Human"],
            2: ["Gowlett 2016 - The discovery of fire by humans",
                "Wrangham & Carmody 2010 - Human adaptation to cooked food"],
            3: ["Aiello & Wheeler 1995 - Expensive Tissue Hypothesis",
                "Carmody & Wrangham 2009 - Energetic consequences of cooking",
                "Zink & Lieberman 2016 - Impact of meat and cooking on chewing"],
        }
        return sources.get(episode_number, ["Peer-reviewed archaeological and anthropological sources"])

    def _generate_tools_language_episode(self, *args) -> OriginsEpisodePlan:
        return OriginsEpisodePlan(episode_number=4, title="Handaxe", series_arc="", arc_stage="",
                                 characters={}, logline="", theme="", historical_period="", key_question="",
                                 shots=[], total_duration=0, hook={}, cliffhanger="",
                                 continuity_notes=[], educational_takeaways=[],
                                 primary_sources=[])

    def _generate_hunter_gatherer_episode(self, *args) -> OriginsEpisodePlan:
        return OriginsEpisodePlan(episode_number=8, title="Out of Africa", series_arc="", arc_stage="",
                                 characters={}, logline="", theme="", historical_period="", key_question="",
                                 shots=[], total_duration=0, hook={}, cliffhanger="",
                                 continuity_notes=[], educational_takeaways=[],
                                 primary_sources=[])

    def _generate_agriculture_episode(self, *args) -> OriginsEpisodePlan:
        return OriginsEpisodePlan(episode_number=13, title="First Farmers", series_arc="", arc_stage="",
                                 characters={}, logline="", theme="", historical_period="", key_question="",
                                 shots=[], total_duration=0, hook={}, cliffhanger="",
                                 continuity_notes=[], educational_takeaways=[],
                                 primary_sources=[])

    def _generate_civilizations_episode(self, *args) -> OriginsEpisodePlan:
        return OriginsEpisodePlan(episode_number=19, title="First Cities", series_arc="", arc_stage="",
                                 characters={}, logline="", theme="", historical_period="", key_question="",
                                 shots=[], total_duration=0, hook={}, cliffhanger="",
                                 continuity_notes=[], educational_takeaways=[],
                                 primary_sources=[])


class OriginsHistoricalValidator:
    """Validates historical accuracy for Origins Uncovered."""

    ACCURACY_CHECKS = {
        "homo_erectus": {
            "morphology": ["prominent brow ridge (supraorbital torus)", "low sloping forehead",
                          "prognathic face", "large molars", "robust postcrania",
                          "cranial capacity 600-1100cc"],
            "behavior": ["Acheulean handaxe technology", "controlled fire use (debated)",
                        "hunting/scavenging", "possible watercraft"],
            "environment": ["East African savanna", "Pleistocene fauna (hippo, antelope, crocodile)",
                           "volcanic landscapes", "lake/river margins"],
        },
        "period_details": {
            "1.8 MYA": ["Koobi Fora formation", "Homo erectus/ergaster", "Oldowan/early Acheulean",
                       "savanna woodland mosaic", "Lake Turkana larger"],
        },
    }

    @classmethod
    def validate_shot(cls, shot: OriginsShot) -> Dict[str, Any]:
        defects = []
        notes = shot.historical_accuracy_notes.lower()
        prompt = shot.visual_prompt.lower()

        # Check for anachronisms
        anachronisms = ["modern", "plastic", "metal tools", "pottery", "agriculture",
                       "domestic animals", "writing", "wheel", "permanent structure"]
        for anach in anachronisms:
            if anach in prompt and "1.8 mya" in shot.historical_period.lower():
                defects.append({
                    "type": "anachronism",
                    "found": anach,
                    "period": shot.historical_period,
                    "severity": "critical",
                })

        # Check for required period details
        if "homo erectus" in prompt or "homo_erectus" in prompt:
            required = ["brow ridge", "brow_ridge", "prognathic", "low forehead"]
            if not any(r in prompt for r in required):
                defects.append({
                    "type": "missing_morphology",
                    "required": "Homo erectus cranial features",
                    "severity": "major",
                })

        return {"passed": len(defects) == 0, "defects": defects}


class OriginsShotValidator:
    """Validates cinematic historical shot variety."""

    REQUIRED_SHOT_TYPES = {
        "establishing_era": 1,
        "recreation_wide": 1,
        "expert_on_location": 1,
        "artifact_detail": 1,
        "cinematic_reenactment": 1,
        "split_screen_then_now": 1,
    }

    @classmethod
    def validate_shot_plan(cls, shots: List[OriginsShot]) -> Dict[str, Any]:
        defects = []
        shot_types = [s.shot_type for s in shots]

        for shot_type, min_count in cls.REQUIRED_SHOT_TYPES.items():
            count = shot_types.count(shot_type)
            if count < min_count:
                defects.append({
                    "type": "missing_shot_type",
                    "shot_type": shot_type,
                    "required": min_count,
                    "found": count,
                    "severity": "major",
                })

        # Check for historical accuracy notes
        shots_without_notes = [s for s in shots if not s.historical_accuracy_notes]
        if len(shots_without_notes) > len(shots) * 0.3:
            defects.append({
                "type": "insufficient_historical_notes",
                "shots_without": len(shots_without_notes),
                "total": len(shots),
                "severity": "minor",
            })

        return {
            "passed": len(defects) == 0,
            "defects": defects,
            "shot_type_distribution": {t: shot_types.count(t) for t in set(shot_types)},
        }


def generate_origins_episode(
    settings: Settings,
    episode_number: int,
    series_bible: Dict[str, Any],
    previous_episode: Optional[Dict] = None,
) -> OriginsEpisodePlan:
    """Generate an Origins Uncovered episode."""
    engine = OriginsStoryEngine(settings)
    return engine.generate_episode_plan(episode_number, series_bible, previous_episode)