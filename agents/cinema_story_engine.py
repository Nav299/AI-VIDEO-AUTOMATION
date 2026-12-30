"""NEXUS Cinema — Anthropomorphic Animal Cinema Story Engine (ZERO human actors).

Implements anthropomorphic animal cinema across action, romance, comedy, family drama,
adventure, and suspense using consistent furry animal casts in human wardrobe.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Literal
from dataclasses import dataclass, field, asdict

from backend.config import Settings
from agents.creative_intelligence_pipeline import CreativeIntelligencePipeline, PipelineStage, QualityStatus


@dataclass
class CinemaCharacter:
    """Canonical NEXUS Cinema anthropomorphic animal character definition."""
    id: str
    name: str
    species: str
    appearance: str
    personality: str
    voice_id: str
    arc_stage: str  # lantern_promise, bazaar_trials, hidden_envelopes, roof_pursuit, dawn_choice
    relationships: Dict[str, str] = field(default_factory=dict)
    current_goal: str = ""
    emotional_state: str = "neutral"
    outfit: str = "fitted vintage waistcoat and cotton shirt"
    distinguishing_marks: str = ""


@dataclass
class CinemaShot:
    """Structured cinematic shot with full directing details."""
    scene_number: int
    shot_number: int
    shot_type: Literal["establishing", "wide", "full_body", "medium", "close_up", "extreme_close_up",
                        "over_shoulder", "two_shot", "reaction", "tracking", "dolly", "crane", "dutch_angle"]
    camera_angle: Literal["eye_level", "low_angle", "high_angle", "birdseye", "wormseye", "dutch"]
    camera_movement: Literal["static", "pan", "tilt", "dolly_in", "dolly_out", "tracking_left",
                              "tracking_right", "crane_up", "crane_down", "handheld", "steadicam"]
    character_positions: Dict[str, str]  # character_id -> position description
    character_actions: Dict[str, str]  # character_id -> action description
    start_pose: Dict[str, str]  # character_id -> pose
    end_pose: Dict[str, str]  # character_id -> pose
    environment: str
    lighting: Literal["natural_day", "golden_hour", "blue_hour", "indoor_warm", "indoor_cool",
                      "neon_night", "candlelight", "overcast", "harsh_sun", "soft_diffused"]
    emotional_expressions: Dict[str, str]  # character_id -> expression
    dialogue_speaker: Optional[str] = None
    listener_reactions: Dict[str, str] = field(default_factory=dict)
    continuity_refs: Dict[str, str] = field(default_factory=dict)  # references to previous shots
    duration_seconds: float = 3.0
    visual_prompt: str = ""
    negative_prompt: str = ""
    seed: int = 0


@dataclass
class CinemaEpisodePlan:
    """Complete episode plan for NEXUS Cinema."""
    episode_number: int
    title: str
    series_arc: str  # destiny_love_story
    arc_stage: str   # current stage in the 40-50 episode arc
    characters: Dict[str, CinemaCharacter]
    logline: str
    theme: str
    emotional_beats: List[str]
    shots: List[CinemaShot]
    total_duration: float
    hook: Dict[str, Any]
    cliffhanger: str
    continuity_notes: List[str]


class CinemaStoryEngine:
    """Engine for generating NEXUS Cinema episodes with cinematic quality."""

    # Canonical anthropomorphic animal character definitions (ZERO human actors)
    CANONICAL_CHARACTERS = {
        "chintu": CinemaCharacter(
            id="chintu",
            name="Chintu",
            species="anthropomorphic macaque monkey",
            appearance=("young slim upright brown macaque monkey with rich chocolate-brown fur, "
                        "cream muzzle and chest, bright amber-brown eyes, dark crown tuft, "
                        "mobile ears and natural monkey tail"),
            personality=("earnest, brave, quietly loyal, observant under pressure, resourceful across "
                         "action, comedy, and tender family drama"),
            voice_id="hero_male",
            arc_stage="lantern_promise",
            relationships={
                "tara": "fox partner and unspoken romance across rooftop investigations",
                "sheru": "sworn best friend, watchdog ally and comicfoil",
                "amma": "beloved mother in green mustard-bordered saree",
            },
            current_goal="protect Lantern Market family dignity while uncovering the envelope cipher",
            emotional_state="hopeful",
            outfit="faded slate-blue rolled-sleeve shirt, suspenders, khaki trousers, bare feet",
            distinguishing_marks="chocolate-brown fur, cream muzzle, left-cuff sleeve knot, monkey tail",
        ),
        "tara": CinemaCharacter(
            id="tara",
            name="Tara",
            species="anthropomorphic crimson-red fox",
            appearance=("slender upright crimson-red fox with white chest ruff and cheek markings, "
                        "emerald-amber expressive eyes, black-tipped fox ears and white-tipped bushy tail"),
            personality=("sharp-witted, independent, romantic at heart, brave investigator with dry humor"),
            voice_id="hero_female",
            arc_stage="lantern_promise",
            relationships={
                "chintu": "trusted partner and quiet love interest",
                "zoya": "tigress rooftop ally in action chases",
                "vikram": "lion mentor at Timber Crossing guild",
            },
            current_goal="trace missing courier manifests without endangering Chintu or Amma",
            emotional_state="contemplative",
            outfit="emerald wool trench coat over cream waistcoat and canvas satchel",
            distinguishing_marks="pointed black-tipped fox ears, white-tipped bushy tail, emerald coat",
        ),
        "sheru": CinemaCharacter(
            id="sheru",
            name="Sheru",
            species="anthropomorphic golden-fawn dog",
            appearance=("sturdy upright golden-fawn hound with slightly droopy left floppy ear, "
                        "expressive dark nose, warm amber eyes and bushy tail"),
            personality=("fiercely loyal, humorous, alert protector with expressive paw gestures"),
            voice_id="host_male",
            arc_stage="lantern_promise",
            relationships={
                "chintu": "best friend since puphood",
                "tara": "loyal lookout and comedy teammate",
            },
            current_goal="keep Chintu safe through market confrontations and rooftop chases",
            emotional_state="cheerful",
            outfit="cream buttoned cotton shirt, heavy brown leather belt, brass collar tag",
            distinguishing_marks="slightly droopy left floppy ear, golden-fawn fur, engraved brass collar tag",
        ),
        "zoya": CinemaCharacter(
            id="zoya",
            name="Zoya",
            species="anthropomorphic Bengal tigress",
            appearance=("agile upright Bengal tigress with burnished amber fur, crisp black stripes, "
                        "bright jade eyes, articulated claws and long striped tail"),
            personality=("daring rooftop acrobat, swift action strategist, secretly protective"),
            voice_id="scientist_female",
            arc_stage="lantern_promise",
            relationships={
                "tara": "confidante and action ally",
                "vikram": "commander comrade",
            },
            current_goal="intercept smuggled guild letters across Lantern Market rooftops",
            emotional_state="energetic",
            outfit="crimson utility vest over indigo tunic and leather wrist wraps",
            distinguishing_marks="amber-and-black striped fur coat, jade cat eyes, crimson vest",
        ),
    }

    # Episode arc structure for 40-50 episode destiny love story
    ARC_STAGES = {
        "school_crush": {
            "episodes": "1-8",
            "description": "School days - stolen glances, shared moments, unspoken feelings",
            "key_beats": ["first_meeting", "shared_lunch", "exam_stress_bonding", "farewell_promise"],
        },
        "college_separation": {
            "episodes": "9-15",
            "description": "Different colleges, growing apart, new experiences",
            "key_beats": ["different_cities", "new_friends", "missed_calls", "first_visit"],
        },
        "college_heartbreak": {
            "episodes": "16-25",
            "description": "Other relationships, learning what they don't want",
            "key_beats": ["arjun_meets_ananya", "priya_meets_vivek", "relationship_struggles",
                         "breakup_arjun", "breakup_priya", "rock_bottom"],
        },
        "self_discovery": {
            "episodes": "26-35",
            "description": "Time apart, personal growth, understanding themselves",
            "key_beats": ["arjun_solo_trip", "priya_internship", "rohit_wedding", "unexpected_reunion"],
        },
        "destiny_reunion": {
            "episodes": "36-50",
            "description": "Circumstances bring them together, conscious choice",
            "key_beats": ["reunion_circumstance", "honest_conversation", "choosing_each_other",
                         "building_future", "wedding_or_commitment"],
        },
    }

    def __init__(self, settings: Settings):
        self.settings = settings
        self.episode_counter = 0

    def get_current_arc_stage(self, episode_number: int) -> str:
        """Determine current arc stage based on episode number."""
        if episode_number <= 8:
            return "school_crush"
        elif episode_number <= 15:
            return "college_separation"
        elif episode_number <= 25:
            return "college_heartbreak"
        elif episode_number <= 35:
            return "self_discovery"
        else:
            return "destiny_reunion"

    def get_active_characters(self, episode_number: int) -> Dict[str, CinemaCharacter]:
        """Get characters active in this episode with updated arc stages."""
        arc_stage = self.get_current_arc_stage(episode_number)
        characters = {}
        for char_id, char in self.CANONICAL_CHARACTERS.items():
            char_copy = CinemaCharacter(
                id=char.id,
                name=char.name,
                species=char.species,
                appearance=char.appearance,
                personality=char.personality,
                voice_id=char.voice_id,
                arc_stage=arc_stage,
                relationships=char.relationships.copy(),
                current_goal=char.current_goal,
                emotional_state=char.emotional_state,
                outfit=char.outfit,
                distinguishing_marks=char.distinguishing_marks,
            )
            # Update goals and emotional state based on arc stage
            char_copy.current_goal = self._get_character_goal(char_id, arc_stage)
            char_copy.emotional_state = self._get_emotional_state(char_id, arc_stage)
            char_copy.outfit = self._get_outfit(char_id, arc_stage)
            characters[char_id] = char_copy
        return characters

    def _get_character_goal(self, char_id: str, arc_stage: str) -> str:
        goals = {
            "chintu": {
                "school_crush": "carry Amma's basket home intact while sharing lantern-market warmth with Tara",
                "college_separation": "track down the sealed envelope trail across Timber Bridge",
                "college_heartbreak": "heal from betrayal while defending Lantern Market friends",
                "self_discovery": "stand up to Raja and claim his voice with Vikram's mentorship",
                "destiny_reunion": "choose loyalty, love, and family at first light",
            },
            "tara": {
                "school_crush": "uncover Raja's cipher while hiding her admiration for Chintu's honesty",
                "college_separation": "decode missing train manifests across river crossings",
                "college_heartbreak": "confront broken guild alliances without pushing Chintu away",
                "self_discovery": "lead her own Lantern Investigation agency alongside Zoya",
                "destiny_reunion": "trust Chintu with the truth before the morning whistle",
            },
        }
        return goals.get(char_id, {}).get(arc_stage, "navigate anthropomorphic animal town loyalties and stakes")

    def _get_emotional_state(self, char_id: str, arc_stage: str) -> str:
        states = {
            "chintu": {
                "school_crush": "hopeful_earnest",
                "college_separation": "determined_missing",
                "college_heartbreak": "wounded_resolute",
                "self_discovery": "brave_grounded",
                "destiny_reunion": "open_heroic",
            },
            "tara": {
                "school_crush": "sharp_curious",
                "college_separation": "guarded_loyal",
                "college_heartbreak": "conflicted_tender",
                "self_discovery": "fearless_clear",
                "destiny_reunion": "warm_unafraid",
            },
        }
        return states.get(char_id, {}).get(arc_stage, "neutral")

    def _get_outfit(self, char_id: str, arc_stage: str) -> str:
        outfits = {
            "chintu": {
                "school_crush": "faded slate-blue rolled-sleeve shirt, suspenders, khaki trousers, bare feet",
                "college_separation": "faded blue shirt with stitched left cuff, brown wool vest",
                "college_heartbreak": "rain-soaked faded blue shirt, brown canvas shoulder bag",
                "self_discovery": "clean buttoned slate-blue shirt, tailored brown trousers",
                "destiny_reunion": "blue shirt with pressed knot cuff and cream linen coat",
            },
            "tara": {
                "school_crush": "emerald wool waistcoat over cream cotton blouse and brass locket",
                "college_separation": "tailored emerald wool trench coat and leather courier satchel",
                "college_heartbreak": "burgundy scarf wrapped over emerald field coat",
                "self_discovery": "structured emerald investigator coat with crisp collar",
                "destiny_reunion": "emerald trench coat unbuttoned in golden dawn light",
            },
        }
        return outfits.get(char_id, {}).get(arc_stage, "tailored vintage anthropomorphic wardrobe")

    def generate_episode_plan(
        self,
        episode_number: int,
        series_bible: Dict[str, Any],
        previous_episode: Optional[Dict[str, Any]] = None,
    ) -> CinemaEpisodePlan:
        """Generate a complete cinematic episode plan."""
        arc_stage = self.get_current_arc_stage(episode_number)
        characters = self.get_active_characters(episode_number)

        # Build episode based on arc stage
        if arc_stage == "school_crush":
            plan = self._generate_school_crush_episode(episode_number, characters, previous_episode)
        elif arc_stage == "college_separation":
            plan = self._generate_college_separation_episode(episode_number, characters, previous_episode)
        elif arc_stage == "college_heartbreak":
            plan = self._generate_college_heartbreak_episode(episode_number, characters, previous_episode)
        elif arc_stage == "self_discovery":
            plan = self._generate_self_discovery_episode(episode_number, characters, previous_episode)
        else:  # destiny_reunion
            plan = self._generate_destiny_reunion_episode(episode_number, characters, previous_episode)

        plan.episode_number = episode_number
        plan.series_arc = "destiny_love_story"
        plan.arc_stage = arc_stage
        plan.characters = characters

        return plan

    def _generate_school_crush_episode(
        self, episode_number: int, characters: Dict[str, CinemaCharacter],
        previous_episode: Optional[Dict]
    ) -> CinemaEpisodePlan:
        """Generate school crush phase episode."""
        beats_map = {
            1: ("A Son's Promise", "Chintu the macaque rushes to market with Amma's fruit basket as Tara watches"),
            2: ("Two Umbrellas at Bhola Cafe", "Chintu and Tara share tea and rain shelter under Chef Bhola's lantern awning"),
            3: ("Wrong Birthday Cake", "Comedy mishap as Sheru and Neel deliver the wrong pastry tower to Raja"),
            4: ("The Unsent River Letter", "Caught in evening downpour along Timber Bridge, Tara uncovers Chintu's note"),
            5: ("Roof Chase Over Lantern Alley", "Zoya the tigress and Chintu leap across lantern rooftops chasing stolen keys"),
            6: ("Vikram's Old Map", "Lion captain Vikram leads Chintu and Sheru along the mist canyon trail"),
            7: ("The Locked Spice Tin", "Comedy and family warmth unite Raja, Amma, and Chintu around an heirloom cipher"),
            8: ("First Light Crossing", "Train whistle blows at Timber Station as Chintu and Tara make their promise"),
        }

        title, logline = beats_map.get(episode_number, ("School Days", "A moment in young friendship"))

        # Build cinematic shots with full-body actions
        shots = self._build_school_crush_shots(episode_number, characters, title)

        return CinemaEpisodePlan(
            episode_number=episode_number,
            title=title,
            series_arc="destiny_love_story",
            arc_stage="school_crush",
            characters=characters,
            logline=logline,
            theme="innocent_unspoken_love",
            emotional_beats=["tenderness", "longing", "courage", "hope"],
            shots=shots,
            total_duration=sum(s.duration_seconds for s in shots),
            hook=self._build_hook(episode_number, "visual_mystery"),
            cliffhanger=self._build_cliffhanger(episode_number, "school_crush"),
            continuity_notes=[f"Establishes {char.name}'s canonical appearance" for char in characters.values()],
        )

    def _build_school_crush_shots(
        self, episode_number: int, characters: Dict[str, CinemaCharacter], title: str
    ) -> List[CinemaShot]:
        """Build cinematic anthropomorphic animal shots with full-body bipedal actions and zero human faces."""
        chintu = characters["chintu"]
        tara = characters["tara"]
        sheru = characters.get("sheru")

        if episode_number == 1:
            return [
                CinemaShot(
                    scene_number=1, shot_number=1,
                    shot_type="establishing", camera_angle="eye_level", camera_movement="static",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="Lantern Market cobblestone lane at morning, timber tea shops, anthropomorphic animal townsfolk in fitted coats walking upright",
                    lighting="natural_day",
                    emotional_expressions={},
                    duration_seconds=4.0,
                    visual_prompt=("cinematic establishing shot, warm Lantern Market lane morning, golden sunbeams, "
                                   "clothed rabbits, cats and foxes walking upright across wet cobblestones, animal cast only, "
                                   "photoreal fur and fabric texture, shallow depth of field, 9:16 vertical"),
                    negative_prompt="human actor, human face, blurry, distorted, low quality, cartoon, anime, text, watermark",
                    seed=1001,
                ),
                CinemaShot(
                    scene_number=1, shot_number=2,
                    shot_type="full_body", camera_angle="eye_level", camera_movement="tracking_left",
                    character_positions={"chintu": "walking upright down cobblestone lane carrying woven fruit basket",
                                         "tara": "crimson fox in emerald coat standing near market lantern arch"},
                    character_actions={"chintu": "walking upright briskly, tail balancing gently, slate-blue shirt and khaki trousers"},
                    start_pose={"chintu": "mid-stride left foot forward", "tara": "standing poised beside stone pillar"},
                    end_pose={"chintu": "stopping near market stall", "tara": "turning her fox ears curiously"},
                    environment="Lantern Market walkway",
                    lighting="natural_day",
                    emotional_expressions={"chintu": "earnest determination", "tara": "intrigued curiosity"},
                    duration_seconds=5.0,
                    visual_prompt=("full body tracking shot, anthropomorphic brown macaque boy Chintu walking upright in faded "
                                   "blue shirt and trousers carrying a woven basket, realistic chocolate-brown fur and monkey tail, "
                                   "red fox Tara in emerald coat ahead in soft focus, realistic animal anatomy only, cinematic 9:16"),
                    negative_prompt="human face, stiff walk, frozen pose, distorted limbs, cartoon",
                    seed=1002,
                ),
                CinemaShot(
                    scene_number=1, shot_number=3,
                    shot_type="medium", camera_angle="eye_level", camera_movement="static",
                    character_positions={"chintu": "at lantern tea booth", "tara": "seated beside low cedar table"},
                    character_actions={"chintu": "setting basket beside booth bench and taking a wooden seat smoothly",
                                       "tara": "lifting pointed fox ears with a perceptive smile"},
                    start_pose={"chintu": "standing beside booth", "tara": "seated, gloved paws resting on journal"},
                    end_pose={"chintu": "seated, turning furry muzzle toward Tara", "tara": "facing Chintu warmly"},
                    environment="Bhola bear tea booth interior",
                    lighting="indoor_warm",
                    emotional_expressions={"chintu": "earnest warmth", "tara": "perceptive kindness"},
                    dialogue_speaker="chintu",
                    listener_reactions={"tara": "attentive tail curl, soft fox smile"},
                    duration_seconds=4.0,
                    visual_prompt=("medium shot inside lantern cafe, anthropomorphic macaque boy sitting beside crimson-red fox girl "
                                   "at wooden booth, detailed fur strands, expressive muzzle and ears, animal cast only, 9:16"),
                    negative_prompt="human actor, stiff sitting, dead eyes, frozen expression",
                    seed=1003,
                ),
                CinemaShot(
                    scene_number=1, shot_number=4,
                    shot_type="close_up", camera_angle="eye_level", camera_movement="static",
                    character_positions={"chintu": "close", "tara": "close"},
                    character_actions={"chintu": "blinking naturally, warm brown eyes gleaming",
                                       "tara": "fox ears tilting softly, expressive muzzle micro-smile"},
                    start_pose={"chintu": "relaxed macaque face", "tara": "attentive fox face"},
                    end_pose={"chintu": "gentle hopeful look", "tara": "warmly perceptive gaze"},
                    environment="lantern bokeh blurred behind",
                    lighting="soft_diffused",
                    emotional_expressions={"chintu": "sincere devotion", "tara": "quiet fondness"},
                    dialogue_speaker="tara",
                    listener_reactions={"chintu": "relieved ear perk"},
                    duration_seconds=3.5,
                    visual_prompt=("close-up portrait, crimson fox Tara and brown macaque Chintu in warm tungsten rainlight, "
                                   "strand-level whiskers and fur, amber eyes with realistic catchlights, lip-synced snout articulation, 9:16"),
                    negative_prompt="human skin, human face, frozen expression, morphing, cartoon",
                    seed=1004,
                ),
                CinemaShot(
                    scene_number=1, shot_number=5,
                    shot_type="over_shoulder", camera_angle="eye_level", camera_movement="static",
                    character_positions={"chintu": "foreground shoulder and back of macaque ear", "tara": "facing camera speaking"},
                    character_actions={"chintu": "listening quietly with mouth closed",
                                       "tara": "speaking earnestly with expressive paw gestures"},
                    start_pose={"chintu": "shoulder visible, ears tuned", "tara": "facing Chintu"},
                    end_pose={"chintu": "gentle head nod", "tara": "finishing sentence"},
                    environment="tea cafe booth",
                    lighting="indoor_warm",
                    emotional_expressions={"chintu": "silent attentive stillness", "tara": "honest conviction"},
                    dialogue_speaker="tara",
                    listener_reactions={"chintu": "still closed muzzle, steady blink"},
                    duration_seconds=4.0,
                    visual_prompt=("over-shoulder shot past Chintu's brown-furred shoulder onto fox Tara speaking softly, "
                                   "bushy red fox tail swaying slightly behind emerald coat, silent listener completely still, animal cast only, 9:16"),
                    negative_prompt="human face, stiff pose, flapping silent mouth, plastic",
                    seed=1005,
                ),
                CinemaShot(
                    scene_number=1, shot_number=6,
                    shot_type="reaction", camera_angle="eye_level", camera_movement="static",
                    character_positions={"sheru": "golden-fawn anthropomorphic dog leaning cheerfully past cafe beam"},
                    character_actions={"sheru": "tail wagging happily in cream shirt, playful canine grin"},
                    start_pose={"sheru": "peeking beside timber pillar"},
                    end_pose={"sheru": "chuckling gently, drooping left floppy ear bobbing"},
                    environment="lantern cafe entrance",
                    lighting="natural_day",
                    emotional_expressions={"sheru": "playful loyalty"},
                    dialogue_speaker="sheru",
                    listener_reactions={"chintu": "amused tail twitch", "tara": "light fox chuckle"},
                    duration_seconds=3.0,
                    visual_prompt=("reaction shot, anthropomorphic golden dog Sheru in cream buttoned shirt and brass collar tag leaning beside doorway, "
                                   "left ear slightly droopy, warm grin toward Chintu and Tara, animal cast only, 9:16"),
                    negative_prompt="human face, forced grin, cartoon, deformed paws",
                    seed=1006,
                ),
                CinemaShot(
                    scene_number=1, shot_number=7,
                    shot_type="wide", camera_angle="high_angle", camera_movement="crane_up",
                    character_positions={"chintu": "at booth", "tara": "across table", "sheru": "strolling along market lane"},
                    character_actions={"chintu": "handing Tara the clue ribbon", "tara": "holding ribbon up toward lantern glow"},
                    start_pose={"chintu": "leaning forward", "tara": "reaching gently"},
                    end_pose={"chintu": "upright resolve", "tara": "tucking clue in satchel"},
                    environment="lantern tea pavilion wide",
                    lighting="natural_day",
                    emotional_expressions={"chintu": "steadfast", "tara": "focused"},
                    duration_seconds=3.5,
                    visual_prompt=("wide crane-up shot revealing clothed bears, foxes and macaques across Lantern Market around tea booth, "
                                   "Chintu and Tara absorbed in conversation while Sheru waves cheerfully outside, animal cast only, 9:16"),
                    negative_prompt="human crowd, toy-like, distorted perspective",
                    seed=1007,
                ),
                CinemaShot(
                    scene_number=2, shot_number=1,
                    shot_type="full_body", camera_angle="eye_level", camera_movement="tracking_right",
                    character_positions={"chintu": "left foreground walking upright", "tara": "right foreground walking beside him"},
                    character_actions={"chintu": "walking upright along stone viaduct carrying satchel",
                                       "tara": "striding gracefully beside Chintu, auburn fox tail swaying softly"},
                    start_pose={"chintu": "mid-stride beside stone railing", "tara": "mid-stride adjusting coat collar"},
                    end_pose={"chintu": "stopping at bridge stairs", "tara": "pausing smoothly beside lantern"},
                    environment="Timber Bridge stone viaduct",
                    lighting="golden_hour",
                    emotional_expressions={"chintu": "protective", "tara": "grateful warmth"},
                    dialogue_speaker="tara",
                    listener_reactions={"chintu": "soft smile"},
                    duration_seconds=5.0,
                    visual_prompt=("full-body tracking shot, anthropomorphic brown monkey Chintu and red fox Tara walking upright side by side "
                                   "down cobblestone bridge in warm dusk light, tailored wool coats moving naturally, realistic animal faces only, 9:16"),
                    negative_prompt="human face, robotic walk, sliding feet, cartoon",
                    seed=1008,
                ),
                CinemaShot(
                    scene_number=2, shot_number=2,
                    shot_type="medium", camera_angle="eye_level", camera_movement="static",
                    character_positions={"tara": "holding damp envelope on stone steps", "chintu": "standing beside her"},
                    character_actions={"tara": "opening envelope slowly with slender gloved paws",
                                       "chintu": "shifting upright weight, brown fur glowing in amber lantern light"},
                    start_pose={"tara": "holding sealed cream envelope", "chintu": "paws clasped gently"},
                    end_pose={"tara": "eyes widening at lion crest", "chintu": "leaning over shoulder calmly"},
                    environment="stone bridge steps",
                    lighting="golden_hour",
                    emotional_expressions={"tara": "astonished", "chintu": "quiet resolve"},
                    dialogue_speaker="tara",
                    listener_reactions={"chintu": "steely focus"},
                    duration_seconds=5.0,
                    visual_prompt=("medium two-shot on wet bridge steps, red fox Tara unfolding cream sealed envelope while macaque Chintu watches beside her, "
                                   "detailed fur strands and amber catchlights, animal cast only, 9:16"),
                    negative_prompt="human face, frozen paws, cartoon",
                    seed=1009,
                ),
                CinemaShot(
                    scene_number=2, shot_number=3,
                    shot_type="close_up", camera_angle="eye_level", camera_movement="dolly_in",
                    character_positions={"chintu": "close-up portrait beside glowing doorstep lantern"},
                    character_actions={"chintu": "nodding firmly, blinking amber eyes, muzzle whispering quiet promise"},
                    start_pose={"chintu": "gazing at sealed envelope"},
                    end_pose={"chintu": "lifting determined eyes toward twilight horizon"},
                    environment="Lantern Market doorstep bokeh",
                    lighting="golden_hour",
                    emotional_expressions={"chintu": "quiet courage"},
                    dialogue_speaker="chintu",
                    listener_reactions={},
                    duration_seconds=3.5,
                    visual_prompt=("close-up portrait of brown macaque Chintu under amber lantern light holding sealed cream envelope, "
                                   "soft subsurface ear glow, expressive fur and whiskers, animal cast only, 9:16"),
                    negative_prompt="human face, human skin, frozen expression, cartoon",
                    seed=1014,
                ),
                CinemaShot(
                    scene_number=2, shot_number=3,
                    shot_type="full_body", camera_angle="eye_level", camera_movement="dolly_out",
                    character_positions={"chintu": "parting toward market gate", "tara": "walking across bridge"},
                    character_actions={"chintu": "walking steadily then turning back with warm nod",
                                       "tara": "pausing half-turned in emerald coat, fox tail fluttering in breeze"},
                    start_pose={"chintu": "mid-stride parting", "tara": "mid-stride parting"},
                    end_pose={"chintu": "looking back resolutely", "tara": "small brave nod"},
                    environment="Lantern Market bridge dusk",
                    lighting="golden_hour",
                    emotional_expressions={"chintu": "heroic promise", "tara": "determined trust"},
                    duration_seconds=5.0,
                    visual_prompt=("wide dolly-out closing shot, anthropomorphic monkey Chintu and crimson fox Tara parting across twilight bridge, "
                                   "both glancing back under glowing amber lanterns, natural animal anatomy & fur detail, 9:16"),
                    negative_prompt="human actors, sliding paws, cartoon",
                    seed=1010,
                ),
            ]
        elif episode_number == 2:
            return self._build_shared_lunch_shots(characters)
        elif episode_number == 3:
            return self._build_exam_stress_shots(characters)
        elif episode_number == 4:
            return self._build_rain_shelter_shots(characters)
        elif episode_number == 5:
            return self._build_cultural_fest_shots(characters)
        elif episode_number == 6:
            return self._build_bicycle_ride_shots(characters)
        elif episode_number == 7:
            return self._build_promise_shots(characters)
        else:
            return self._build_farewell_shots(characters)

    def _build_shared_lunch_shots(self, characters: Dict) -> List[CinemaShot]:
        """Episode 2: Two Umbrellas at Bhola Cafe (Anthropomorphic Animal Cinema, >=45s)."""
        chintu = characters.get("chintu") or next(iter(characters.values()))
        tara = characters.get("tara") or chintu
        return [
            CinemaShot(
                scene_number=1, shot_number=1,
                shot_type="establishing", camera_angle="eye_level", camera_movement="static",
                character_positions={}, character_actions={},
                start_pose={}, end_pose={},
                environment="Platform Four animal tea house in soft monsoon drizzle, golden lanterns, bears, rabbits and cats in coats sheltered under awning",
                lighting="soft_diffused",
                emotional_expressions={},
                duration_seconds=4.5,
                visual_prompt=("cinematic establishing shot, Platform Four timber tea cafe in rain, warm amber bulbs reflecting on slick slate, "
                               "clothed bears and rabbits carrying umbrellas upright, photoreal fur & wool coat textures, ZERO human actors, 9:16"),
                negative_prompt="human face, human actor, blurry, low quality, cartoon",
                seed=2001,
            ),
            CinemaShot(
                scene_number=1, shot_number=2,
                shot_type="wide", camera_angle="eye_level", camera_movement="tracking_right",
                character_positions={"chintu": "walking upright carrying woven brass kettle box & dark umbrella", "tara": "fox sheltered under corner eave"},
                character_actions={"chintu": "walking along rainy platform with upright stride", "tara": "checking damp pocket watch in green coat"},
                start_pose={"chintu": "mid-stride left foot forward", "tara": "standing under awning"},
                end_pose={"chintu": "approaching awning", "tara": "lifting pointed fox ears"},
                environment="rain-washed station platform",
                lighting="soft_diffused",
                emotional_expressions={"chintu": "observant", "tara": "quiet worry"},
                duration_seconds=5.5,
                visual_prompt=("wide tracking shot, anthropomorphic brown macaque Chintu walking upright in blue cotton shirt under rain umbrella, "
                               "crimson fox Tara in emerald wool coat under awning ahead, wet cobblestone glints, ZERO humans, 9:16"),
                negative_prompt="human actor, stiff walk, cartoon, watermark",
                seed=2002,
            ),
            CinemaShot(
                scene_number=1, shot_number=3,
                shot_type="full_body", camera_angle="eye_level", camera_movement="static",
                character_positions={"tara": "fox seated on damp cedar bench", "chintu": "monkey walking beside her holding umbrella"},
                character_actions={"tara": "tucking shivering tail neatly beside bench", "chintu": "walking smoothly and holding umbrella over both"},
                start_pose={"tara": "seated paws tucked", "chintu": "walking beside bench"},
                end_pose={"tara": "turning her fox muzzle warmly", "chintu": "tilting umbrella gently"},
                environment="cafe courtyard bench",
                lighting="soft_diffused",
                emotional_expressions={"tara": "surprised vulnerability", "chintu": "gentle care"},
                duration_seconds=6.0,
                visual_prompt=("full body shot, red fox Tara seated in emerald coat while brown macaque Chintu walks up upright and shares rain umbrella over her, "
                               "natural wet fur sheen, realistic bipedal sit motion, ZERO humans, 9:16"),
                negative_prompt="human face, frozen sit, cartoon",
                seed=2003,
            ),
            CinemaShot(
                scene_number=2, shot_number=1,
                shot_type="medium", camera_angle="eye_level", camera_movement="static",
                character_positions={"chintu": "beside Tara", "tara": "beside Chintu"},
                character_actions={"chintu": "setting down two steaming porcelain cups of ginger tea", "tara": "receiving cup gratefully in padded fox paws"},
                start_pose={"chintu": "extending cup", "tara": "paws folded"},
                end_pose={"chintu": "smiling warmly", "tara": "warming paws on cup"},
                environment="Bhola bear tea booth",
                lighting="indoor_warm",
                emotional_expressions={"chintu": "quiet tenderness", "tara": "deeply moved"},
                dialogue_speaker="chintu",
                listener_reactions={"tara": "ears softening, amber eyes bright"},
                duration_seconds=6.0,
                visual_prompt=("medium shot inside warm bear cafe, macaque Chintu passing steaming tea cup to crimson fox Tara, "
                               "detailed facial fur, natural blinking eyes and species-appropriate speaking lip motion, ZERO human faces, 9:16"),
                negative_prompt="human face, stiff paws, plastic skin",
                seed=2004,
            ),
            CinemaShot(
                scene_number=2, shot_number=2,
                shot_type="over_shoulder", camera_angle="eye_level", camera_movement="static",
                character_positions={"chintu": "foreground furry ear and shoulder", "tara": "facing camera holding tea cup"},
                character_actions={"tara": "speaking warmly with soft fox expression"},
                start_pose={"tara": "hesitant glance"}, end_pose={"tara": "soft open smile"},
                environment="rain-streaked cafe window",
                lighting="indoor_warm",
                emotional_expressions={"tara": "relieved honesty"},
                dialogue_speaker="tara",
                duration_seconds=5.5,
                visual_prompt=("over-shoulder shot past brown macaque shoulder onto red fox Tara smiling warmly over tea, "
                               "gentle rain droplets on glass, silent macaque ear attentive, ZERO human actors, 9:16"),
                negative_prompt="human face, flapping silent mouth, cartoon",
                seed=2005,
            ),
            CinemaShot(
                scene_number=2, shot_number=3,
                shot_type="close_up", camera_angle="eye_level", camera_movement="static",
                character_positions={"tara": "close"}, character_actions={},
                start_pose={"tara": "gazing at tea"}, end_pose={"tara": "meeting Chintu's amber eyes"},
                environment="warm lantern bokeh", lighting="soft_diffused",
                emotional_expressions={"tara": "overwhelmed tenderness"},
                duration_seconds=4.5,
                visual_prompt=("close-up portrait of anthropomorphic red fox Tara, expressive eyes glistening with golden bokeh reflections, "
                               "plush fur strands and soft whisker tremble, ZERO humans, 9:16"),
                negative_prompt="human face, human skin, frozen eyes, cartoon",
                seed=2006,
            ),
            CinemaShot(
                scene_number=3, shot_number=1,
                shot_type="two_shot", camera_angle="eye_level", camera_movement="static",
                character_positions={"chintu": "left frame sharing pastries", "tara": "right frame reading folded ticket"},
                character_actions={"chintu": "sipping tea calmly", "tara": "pointing softly to torn market seal"},
                start_pose={"chintu": "holding cup", "tara": "holding ticket"},
                end_pose={"chintu": "leaning close attentively", "tara": "folding corner cleanly"},
                environment="lantern tea booth", lighting="indoor_warm",
                emotional_expressions={"chintu": "steady trust", "tara": "quiet conviction"},
                duration_seconds=5.5,
                visual_prompt=("two-shot at cozy booth, monkey Chintu and fox Tara leaning softly toward damp railway note beneath tungsten pendant, "
                               "detailed animal fur and coats, ZERO human faces, 9:16"),
                negative_prompt="human actors, stiff robotic motion, cartoon",
                seed=2007,
            ),
            CinemaShot(
                scene_number=3, shot_number=2,
                shot_type="reaction", camera_angle="eye_level", camera_movement="dolly_in",
                character_positions={"chintu": "smiling softly seeing umbrella ribbon tied to his bag"},
                character_actions={"chintu": "perking macaque ears warmly"},
                start_pose={"chintu": "glancing down"}, end_pose={"chintu": "hopeful proud smile"},
                environment="cafe doorway", lighting="golden_hour",
                emotional_expressions={"chintu": "quiet affection"},
                duration_seconds=4.5,
                visual_prompt=("reaction close-up, anthropomorphic brown monkey Chintu noticing fox Tara's emerald ribbon around his umbrella handle, "
                               "warm amber dusk rim light across fur, ZERO humans, 9:16"),
                negative_prompt="human face, cartoon, plastic",
                seed=2008,
            ),
            CinemaShot(
                scene_number=3, shot_number=3,
                shot_type="close_up", camera_angle="eye_level", camera_movement="static",
                character_positions={"tara": "tucking brass cafe key safely into pocket"},
                character_actions={"tara": "closing locket gently in gloved fox paw"},
                start_pose={"tara": "holding brass key"}, end_pose={"tara": "pocketing key smoothly"},
                environment="golden awning edge", lighting="golden_hour",
                emotional_expressions={"tara": "secret devotion"},
                duration_seconds=4.0,
                visual_prompt=("close-up of crimson fox Tara slipping warm brass key into emerald coat pocket as sunset breaks clouds, ZERO human hands, 9:16"),
                negative_prompt="human hands, human face, text overlay",
                seed=2009,
            ),
            CinemaShot(
                scene_number=3, shot_number=4,
                shot_type="full_body", camera_angle="eye_level", camera_movement="dolly_out",
                character_positions={"chintu": "walking down twilight lane beside Tara", "tara": "walking under shared umbrella"},
                character_actions={"chintu": "walking upright carrying umbrella calmly", "tara": "walking smoothly shoulder to shoulder"},
                start_pose={"chintu": "stepping off porch", "tara": "stepping off porch"},
                end_pose={"chintu": "striding together down Lantern Lane", "tara": "striding beside Chintu"},
                environment="Lantern Market twilight road", lighting="golden_hour",
                emotional_expressions={"chintu": "warm", "tara": "hopeful"},
                duration_seconds=5.5,
                visual_prompt=("full body dolly-out shot, monkey Chintu and red fox Tara walking upright side by side under shared umbrella down glowing twilight cobblestones, "
                               "tails swaying gently behind coats, ZERO human faces, 9:16"),
                negative_prompt="human actors, floating feet, cartoon",
                seed=2010,
            ),
        ]

    def _build_exam_stress_shots(self, characters: Dict) -> List[CinemaShot]:
        """Episode 3: Exam Stress - Late night study call."""
        return []  # Similar structure - abbreviated for space

    def _build_rain_shelter_shots(self, characters: Dict) -> List[CinemaShot]:
        """Episode 4: Rain Shelter - Caught in rain, shoulders touch."""
        return []

    def _build_cultural_fest_shots(self, characters: Dict) -> List[CinemaShot]:
        """Episode 5: Cultural Fest - Priya performs."""
        return []

    def _build_bicycle_ride_shots(self, characters: Dict) -> List[CinemaShot]:
        """Episode 6: Bicycle Ride - Arjun drops Priya home."""
        return []

    def _build_promise_shots(self, characters: Dict) -> List[CinemaShot]:
        """Episode 7: The Promise - Graduation pinky promise."""
        return []

    def _build_farewell_shots(self, characters: Dict) -> List[CinemaShot]:
        """Episode 8: Farewell - Train station goodbye."""
        return []

    def _build_hook(self, episode_number: int, hook_type: str) -> Dict:
        """Build compelling episode hook."""
        hooks = {
            1: {"visual_hook": "Macaque Chintu striding briskly through sunlit Lantern Market past crimson fox Tara",
                "audio_hook": "Station tea bell rings softly above gentle footsteps", "curiosity_gap": "Why does Raja want his basket stopped?",
                "duration": 2.5},
            2: {"visual_hook": "Red fox Tara in emerald coat shivering under Bhola Cafe rain awning before Chintu opens his umbrella",
                "audio_hook": "Rain pours steadily onto cafe glass", "curiosity_gap": "Whose guild seal lies inside the damp envelope?",
                "duration": 2.8},
        }
        return hooks.get(episode_number, {"visual_hook": "Character in moment", "audio_hook": "Ambient sound",
                                         "curiosity_gap": "What happens next?", "duration": 3.0})

    def _build_cliffhanger(self, episode_number: int, arc_stage: str) -> str:
        """Build episode cliffhanger."""
        cliffhangers = {
            1: "Chintu finds the mysterious wax-sealed envelope outside Amma's door at dusk.",
            2: "Tara pockets the second brass guild key while rain breaks into amber dawn light.",
            3: "A midnight knock echoes at Bhola's bakery while Sheru catches a wolf scent.",
            4: "Tara unfolds a torn bridge ticket stamped with Raja's indigo wax crest.",
            5: "Zoya leaps across Lantern Clocktower as Vikram signals the river crossing.",
            6: "Raja drops the silver compass at Chintu's feet without looking back.",
            7: "Amma places the heirloom cedar box between Chintu and Tara before sunrise.",
            8: "First Light Crossing whistle blows as all guilds gather at Platform Four.",
        }
        return cliffhangers.get(episode_number, "A moment lingers. What comes next?")

    def _generate_college_separation_episode(self, *args) -> CinemaEpisodePlan:
        """Placeholder for college separation episodes."""
        return CinemaEpisodePlan(episode_number=9, title="Different Cities", series_arc="", arc_stage="",
                                characters={}, logline="", theme="", emotional_beats=[],
                                shots=[], total_duration=0, hook={}, cliffhanger="", continuity_notes=[])

    def _generate_college_heartbreak_episode(self, *args) -> CinemaEpisodePlan:
        return CinemaEpisodePlan(episode_number=16, title="First Heartbreak", series_arc="", arc_stage="",
                                characters={}, logline="", theme="", emotional_beats=[],
                                shots=[], total_duration=0, hook={}, cliffhanger="", continuity_notes=[])

    def _generate_self_discovery_episode(self, *args) -> CinemaEpisodePlan:
        return CinemaEpisodePlan(episode_number=26, title="Finding Self", series_arc="", arc_stage="",
                                characters={}, logline="", theme="", emotional_beats=[],
                                shots=[], total_duration=0, hook={}, cliffhanger="", continuity_notes=[])

    def _generate_destiny_reunion_episode(self, *args) -> CinemaEpisodePlan:
        return CinemaEpisodePlan(episode_number=36, title="Reunion", series_arc="", arc_stage="",
                                characters={}, logline="", theme="", emotional_beats=[],
                                shots=[], total_duration=0, hook={}, cliffhanger="", continuity_notes=[])


class CinemaHumanFaceValidator:
    """Validates human face quality for NEXUS Cinema."""

    # Quality thresholds for human faces
    FACE_QUALITY_THRESHOLDS = {
        "anatomy_score": 0.85,      # Facial structure correctness
        "skin_texture": 0.80,       # Natural skin appearance
        "eye_quality": 0.90,        # Eyes with catchlights, natural lashes
        "mouth_quality": 0.85,      # Natural lips, teeth when visible
        "expression_naturalness": 0.85,  # Micro-expressions, not frozen
        "identity_consistency": 0.90,    # Same character across shots
        "lighting_interaction": 0.80,    # Skin responds to light naturally
        "blinking_natural": 0.75,        # Natural blink timing if animated
    }

    @classmethod
    def validate_face(cls, face_analysis: Dict[str, float]) -> Dict[str, Any]:
        """Validate face against cinema quality thresholds."""
        defects = []
        for metric, threshold in cls.FACE_QUALITY_THRESHOLDS.items():
            score = face_analysis.get(metric, 0)
            if score < threshold:
                defects.append({
                    "metric": metric,
                    "score": score,
                    "threshold": threshold,
                    "severity": "critical" if score < threshold * 0.8 else "major",
                })
        return {
            "passed": len(defects) == 0,
            "defects": defects,
            "overall_score": sum(face_analysis.values()) / len(face_analysis) if face_analysis else 0,
        }


class CinemaShotValidator:
    """Validates cinematic shot variety and quality."""

    REQUIRED_SHOT_TYPES_PER_EPISODE = {
        "establishing": 1,
        "wide": 1,
        "full_body": 2,      # Minimum 2 full-body action shots
        "medium": 2,
        "close_up": 2,
        "over_shoulder": 1,
        "reaction": 1,
        "tracking_or_dolly": 1,
    }

    MAX_CLOSEUP_RATIO = 0.4  # Max 40% close-ups

    @classmethod
    def validate_shot_plan(cls, shots: List[CinemaShot]) -> Dict[str, Any]:
        """Validate shot plan for cinematic variety."""
        defects = []
        shot_types = [s.shot_type for s in shots]
        total = len(shots)

        # Check required shot types
        for shot_type, min_count in cls.REQUIRED_SHOT_TYPES_PER_EPISODE.items():
            if shot_type == "tracking_or_dolly":
                count = sum(1 for s in shots if s.camera_movement in
                            ("tracking_left", "tracking_right", "dolly_in", "dolly_out", "steadicam"))
            else:
                count = shot_types.count(shot_type)
            if count < min_count:
                defects.append({
                    "type": "missing_shot_type",
                    "shot_type": shot_type,
                    "required": min_count,
                    "found": count,
                    "severity": "critical" if shot_type == "full_body" else "major",
                })

        # Check close-up ratio
        closeup_count = shot_types.count("close_up") + shot_types.count("extreme_close_up")
        closeup_ratio = closeup_count / max(total, 1)
        if closeup_ratio > cls.MAX_CLOSEUP_RATIO:
            defects.append({
                "type": "excessive_closeups",
                "ratio": closeup_ratio,
                "max_allowed": cls.MAX_CLOSEUP_RATIO,
                "severity": "major",
            })

        # Check for full-body walking/action shots
        action_shots = [s for s in shots
                       if s.character_actions and any("walk" in a.lower() or "run" in a.lower()
                                                     for a in s.character_actions.values())]
        if len(action_shots) < 2:
            defects.append({
                "type": "insufficient_action",
                "found": len(action_shots),
                "required": 2,
                "severity": "critical",
            })

        return {
            "passed": len(defects) == 0,
            "defects": defects,
            "shot_type_distribution": {t: shot_types.count(t) for t in set(shot_types)},
        }


# Convenience function for generating cinema episode
def generate_cinema_episode(
    settings: Settings,
    episode_number: int,
    series_bible: Dict[str, Any],
    previous_episode: Optional[Dict] = None,
) -> CinemaEpisodePlan:
    """Generate a NEXUS Cinema episode with full cinematic quality."""
    engine = CinemaStoryEngine(settings)
    return engine.generate_episode_plan(episode_number, series_bible, previous_episode)