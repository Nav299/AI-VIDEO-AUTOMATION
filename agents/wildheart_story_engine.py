"""WildHeart Tales — Animal Character Story Engine for engaging original narratives.

Implements original animal character stories with emotional depth, natural animal behavior,
cinematic wildlife cinematography, and character-driven arcs.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Literal
from dataclasses import dataclass, field, asdict

from backend.config import Settings


@dataclass
class WildHeartCharacter:
    """Canonical WildHeart Tales character definition."""
    id: str
    name: str
    species: str
    subspecies: str  # Specific type for visual accuracy
    appearance: str
    personality: str
    voice_id: str
    arc_stage: str  # rejected_outcast, finding_courage, proving_worth, accepted_leader
    relationships: Dict[str, str] = field(default_factory=dict)
    current_goal: str = ""
    emotional_state: str = "neutral"
    distinguishing_marks: str = ""  # For visual consistency
    movement_style: str = ""  # How this animal moves characteristically


@dataclass
class WildHeartShot:
    """Structured shot for wildlife cinematography."""
    scene_number: int
    shot_number: int
    shot_type: Literal["establishing_habitat", "wide_landscape", "full_body_action", "medium",
                        "close_up_face", "extreme_close_up_eye", "pov_animal", "tracking_animal",
                        "aerial_drone", "underwater", "macro_detail", "silhouette",
                        "slow_motion_action", "time_lapse"]
    camera_angle: Literal["eye_level", "low_angle", "high_angle", "birdseye", "wormseye"]
    camera_movement: Literal["static", "pan", "tilt", "tracking_parallel", "tracking_follow",
                              "crane_up", "crane_down", "handheld", "stabilized_gimbal",
                              "drone_orbit", "drone_reveal"]
    character_positions: Dict[str, str]
    character_actions: Dict[str, str]
    start_pose: Dict[str, str]
    end_pose: Dict[str, str]
    environment: str
    lighting: Literal["golden_hour_dawn", "golden_hour_dusk", "harsh_noon", "overcast_soft",
                      "storm_dramatic", "moonlit_night", "dappled_forest", "bioluminescent",
                      "backlit_rim", "god_rays"]
    emotional_expressions: Dict[str, str]
    dialogue_speaker: Optional[str] = None  # Internal monologue or narrator
    listener_reactions: Dict[str, str] = field(default_factory=dict)
    continuity_refs: Dict[str, str] = field(default_factory=dict)
    duration_seconds: float = 4.0
    visual_prompt: str = ""
    negative_prompt: str = ""
    seed: int = 0
    animal_behavior_notes: str = ""  # Specific natural behavior to capture


@dataclass
class WildHeartEpisodePlan:
    """Complete episode plan for WildHeart Tales."""
    episode_number: int
    title: str
    series_arc: str  # e.g., "rejected_cub_finds_courage"
    arc_stage: str
    characters: Dict[str, WildHeartCharacter]
    logline: str
    theme: str
    emotional_beats: List[str]
    shots: List[WildHeartShot]
    total_duration: float
    hook: Dict[str, Any]
    cliffhanger: str
    continuity_notes: List[str]
    educational_moment: str = ""  # Natural history fact woven in


class WildHeartStoryEngine:
    """Engine for generating WildHeart Tales episodes with engaging animal stories."""

    # Canonical character definitions - starting with the "Rejected Cub" arc
    CANONICAL_CHARACTERS = {
        "tiki": WildHeartCharacter(
            id="tiki",
            name="Tiki",
            species="Lion",
            subspecies="Panthera leo melanochaita (Southern African lion)",
            appearance=("young male lion, ~18 months, golden-tawny coat beginning to show "
                       "mane fringe around neck and chest, distinctive white whisker spots "
                       "in unique pattern (3 on left, 2 on right), bright amber eyes, "
                       "slightly larger ears than average, lean athletic build"),
            personality=("sensitive, observant, quietly determined, feels deeply but "
                        "expresses through action not roar, learns by watching, "
                        "carries wound of rejection but transforms it into empathy"),
            voice_id="narrator_young_male",  # Internal monologue voice
            arc_stage="rejected_outcast",
            relationships={
                "kito": "father, rejected him as 'weak', source of wound",
                "nala": "mother, loving but unable to protect, heartbroken",
                "zuri": "older sister, only ally, secretly brings food",
                "jabari": "rival half-brother, bullying, favored by father",
                "rafiki": "elderly mandrill, unexpected mentor, sees potential",
                "mara": "young lioness from neighboring pride, future friend",
            },
            current_goal="survive alone and prove worth without father's approval",
            emotional_state="wounded_hopeful",
            distinguishing_marks="unique whisker spot pattern, ear notch from hyena encounter",
            movement_style="cautious but fluid, ears often back when uncertain, tail low",
        ),
        "kito": WildHeartCharacter(
            id="kito",
            name="Kito",
            species="Lion",
            subspecies="Panthera leo melanochaita",
            appearance=("prime male lion, magnificent full dark mane extending to belly, "
                       "broad shoulders, scar across left shoulder from territory fight, "
                       "commanding presence, deep golden eyes"),
            personality=("traditional, values strength above all, harsh but not cruel "
                        "by his own code, blinded by expectation, capable of change"),
            voice_id="authority_male",
            arc_stage="rejected_outcast",
            relationships={
                "tiki": "youngest son, rejected as weak",
                "jabari": "eldest son, pride and joy",
                "nala": "mate, tensions over cub rejection",
            },
            current_goal="maintain pride strength and territory",
            emotional_state="stern_dutiful",
            distinguishing_marks="shoulder scar, exceptionally dark mane",
            movement_style="deliberate, powerful, head high, tail confident",
        ),
        "zuri": WildHeartCharacter(
            id="zuri",
            name="Zuri",
            species="Lion",
            subspecies="Panthera leo melanochaita",
            appearance=("young adult lioness, sleek muscular build, golden coat, "
                       "intelligent amber eyes, small nick in right ear"),
            personality=("fiercely protective, pragmatic, bridges tradition and change, "
                        "sees Tiki's worth before others do"),
            voice_id="hero_female",
            arc_stage="rejected_outcast",
            relationships={
                "tiki": "younger brother, protects secretly",
                "kito": "father, respects but challenges",
                "jabari": "brother, rivals for father's approval",
            },
            current_goal="keep Tiki alive until he proves himself",
            emotional_state="determined_loving",
            distinguishing_marks="ear nick, distinctive hunting stance",
            movement_style="silent stalker, efficient, purposeful",
        ),
        "rafiki": WildHeartCharacter(
            id="rafiki",
            name="Rafiki",
            species="Mandrill",
            subspecies="Mandrillus sphinx",
            appearance=("elderly mandrill, silver-white fur on shoulders, "
                       "vibrant blue and red facial ridges faded with age, "
                       "wise amber eyes, carries gnarled walking stick"),
            personality=("eccentric wisdom, speaks in riddles, sees connections "
                        "others miss, patient teacher, comic relief with depth"),
            voice_id="mentor_elder",
            arc_stage="rejected_outcast",
            relationships={
                "tiki": "chosen student, sees the 'different' strength",
                "kito": "old acquaintance, disagrees with his rigidity",
            },
            current_goal="guide Tiki to find his own path",
            emotional_state="playful_knowing",
            distinguishing_marks="walking stick with carved symbols, silver shoulder mantle",
            movement_style="bipedal shuffle, expressive hands, sudden bursts of energy",
        ),
    }

    # Story arcs for WildHeart Tales
    STORY_ARCS = {
        "rejected_cub_finds_courage": {
            "episodes": "1-10",
            "description": "Tiki rejected by father, survives alone, finds inner strength",
            "key_beats": ["rejection_ceremony", "first_night_alone", "hyena_encounter",
                         "rafiki_meeting", "learning_to_hunt", "first_kill",
                         "saving_zuri", "father_witness", "recognition", "new_dawn"],
        },
        "unlikely_friendship": {
            "episodes": "11-20",
            "description": "Tiki and Mara (neighboring pride) form bond across boundaries",
            "key_beats": ["border_meeting", "shared_danger", "cultural_clash",
                         "proving_loyalty", "pride_tensions", "bridge_building"],
        },
        "protector_emerges": {
            "episodes": "21-30",
            "description": "Tiki becomes protector of vulnerable, earns respect",
            "key_beats": ["orphan_cubs", "drought_crisis", "fire_rescue",
                         "leading_not_ruling", "father_final_test"],
        },
    }

    def __init__(self, settings: Settings):
        self.settings = settings
        self.episode_counter = 0

    def get_current_arc(self, episode_number: int) -> str:
        """Determine current story arc."""
        if episode_number <= 10:
            return "rejected_cub_finds_courage"
        elif episode_number <= 20:
            return "unlikely_friendship"
        else:
            return "protector_emerges"

    def get_active_characters(self, episode_number: int) -> Dict[str, WildHeartCharacter]:
        """Get characters active in this episode."""
        arc = self.get_current_arc(episode_number)
        characters = {}
        for char_id, char in self.CANONICAL_CHARACTERS.items():
            char_copy = WildHeartCharacter(
                id=char.id, name=char.name, species=char.species,
                subspecies=char.subspecies, appearance=char.appearance,
                personality=char.personality, voice_id=char.voice_id,
                arc_stage=self._get_char_arc_stage(char_id, arc),
                relationships=char.relationships.copy(),
                current_goal=self._get_character_goal(char_id, arc),
                emotional_state=self._get_emotional_state(char_id, arc),
                distinguishing_marks=char.distinguishing_marks,
                movement_style=char.movement_style,
            )
            characters[char_id] = char_copy
        return characters

    def _get_char_arc_stage(self, char_id: str, arc: str) -> str:
        stages = {
            "rejected_cub_finds_courage": {
                "tiki": "rejected_outcast",
                "kito": "stern_father",
                "zuri": "secret_protector",
                "rafiki": "waiting_mentor",
            },
            "unlikely_friendship": {
                "tiki": "finding_courage",
                "kito": "questioning",
                "zuri": "proud_sister",
                "rafiki": "guiding_mentor",
            },
        }
        return stages.get(arc, {}).get(char_id, "neutral")

    def _get_character_goal(self, char_id: str, arc: str) -> str:
        goals = {
            "tiki": {
                "rejected_cub_finds_courage": "survive and prove strength comes in many forms",
                "unlikely_friendship": "build trust across pride boundaries",
            },
            "kito": {
                "rejected_cub_finds_courage": "maintain pride strength through tradition",
                "unlikely_friendship": "face consequences of rigidity",
            },
            "rafiki": {
                "rejected_cub_finds_courage": "awaken Tiki's unique gifts",
            },
        }
        return goals.get(char_id, {}).get(arc, "survive and thrive")

    def _get_emotional_state(self, char_id: str, arc: str) -> str:
        states = {
            "tiki": {
                "rejected_cub_finds_courage": "wounded_determined",
                "unlikely_friendship": "cautiously_confident",
            },
            "kito": {
                "rejected_cub_finds_courage": "stern_unyielding",
                "unlikely_friendship": "conflicted",
            },
            "rafiki": {
                "rejected_cub_finds_courage": "patient_knowing",
            },
        }
        return states.get(char_id, {}).get(arc, "neutral")

    def generate_episode_plan(
        self,
        episode_number: int,
        series_bible: Dict[str, Any],
        previous_episode: Optional[Dict[str, Any]] = None,
    ) -> WildHeartEpisodePlan:
        """Generate a complete WildHeart episode plan."""
        arc = self.get_current_arc(episode_number)
        characters = self.get_active_characters(episode_number)

        if arc == "rejected_cub_finds_courage":
            plan = self._generate_rejected_cub_episode(episode_number, characters, previous_episode)
        elif arc == "unlikely_friendship":
            plan = self._generate_friendship_episode(episode_number, characters, previous_episode)
        else:
            plan = self._generate_protector_episode(episode_number, characters, previous_episode)

        plan.episode_number = episode_number
        plan.series_arc = arc
        plan.arc_stage = self._get_char_arc_stage("tiki", arc)
        plan.characters = characters

        return plan

    def _generate_rejected_cub_episode(
        self, episode_number: int, characters: Dict[str, WildHeartCharacter],
        previous_episode: Optional[Dict]
    ) -> WildHeartEpisodePlan:
        """Generate episodes for rejected cub arc."""
        beats_map = {
            1: ("The Rejection", "Tiki fails the pride's traditional strength test, father banishes him"),
            2: ("First Night Alone", "Tiki survives first night outside pride lands, meets Rafiki"),
            3: ("The Hyena Encounter", "Tiki faces hyenas, uses wit over strength, earns first scar"),
            4: ("Rafiki's Lesson", "Rafiki teaches Tiki that observation is a form of strength"),
            5: ("Learning to Hunt", "Tiki fails repeatedly, adapts technique for his build"),
            6: ("First Successful Hunt", "Tiki catches prey using patience and strategy"),
            7: ("Zuri in Danger", "Zuri hunted by rival males, Tiki intervenes cleverly"),
            8: ("Father Witnesses", "Kito sees Tiki's clever rescue, first crack in certainty"),
            9: ("The Recognition", "Pride acknowledges Tiki's unique contribution"),
            10: ("New Dawn", "Tiki stands at border - not returning, but leading his own path"),
        }

        title, logline = beats_map.get(episode_number, ("Wild Heart", "A moment of courage"))

        shots = self._build_rejected_cub_shots(episode_number, characters, title)

        return WildHeartEpisodePlan(
            episode_number=episode_number,
            title=title,
            series_arc="rejected_cub_finds_courage",
            arc_stage="rejected_outcast",
            characters=characters,
            logline=logline,
            theme="strength_in_difference",
            emotional_beats=["rejection", "fear", "discovery", "triumph", "acceptance"],
            shots=shots,
            total_duration=sum(s.duration_seconds for s in shots),
            hook=self._build_hook(episode_number),
            cliffhanger=self._build_cliffhanger(episode_number),
            continuity_notes=[f"{char.name} whisker pattern consistent" for char in characters.values() if char.species == "Lion"],
            educational_moment=self._get_educational_moment(episode_number),
        )

    def _build_rejected_cub_shots(
        self, episode_number: int, characters: Dict[str, WildHeartCharacter], title: str
    ) -> List[WildHeartShot]:
        """Build wildlife cinematography shots for rejected cub episodes."""
        tiki = characters["tiki"]
        kito = characters.get("kito")
        zuri = characters.get("zuri")
        rafiki = characters.get("rafiki")

        if episode_number == 1:  # The Rejection
            return [
                WildHeartShot(
                    scene_number=1, shot_number=1,
                    shot_type="establishing_habitat", camera_angle="birdseye", camera_movement="drone_reveal",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="African savanna dawn - vast grasslands, acacia trees, distant pride rock kopje",
                    lighting="golden_hour_dawn",
                    emotional_expressions={},
                    duration_seconds=5.0,
                    visual_prompt=("cinematic drone reveal, African savanna at dawn, golden light "
                                  "spreading across grasslands, acacia silhouettes, pride rock kopje "
                                  "dramatic silhouette, wildebeest herds distant, 9:16 vertical, "
                                  "professional wildlife documentary grade"),
                    negative_prompt="blurry, distorted, cartoon, anime, text, watermark, oversaturated",
                    seed=10001,
                    animal_behavior_notes="Establish territory scale and pride location",
                ),
                WildHeartShot(
                    scene_number=1, shot_number=2,
                    shot_type="wide_landscape", camera_angle="low_angle", camera_movement="static",
                    character_positions={"pride_lions": "arranged in semicircle on kopje rocks",
                                        "tiki": "center front, head lowered",
                                        "kito": "highest rock, imposing"},
                    character_actions={"pride_lions": "watching silently",
                                      "tiki": "attempting to lift heavy stone, failing",
                                      "kito": "turning away, dismissing"},
                    start_pose={"tiki": "straining, muscles tense", "kito": "regal, disappointed"},
                    end_pose={"tiki": "collapsed, ears flat", "kito": "walking away"},
                    environment="pride rock kopje, dawn light",
                    lighting="golden_hour_dawn",
                    emotional_expressions={"tiki": "humiliation_desperation", "kito": "cold_disappointment"},
                    dialogue_speaker="narrator",
                    listener_reactions={"pride": "uncomfortable silence"},
                    duration_seconds=6.0,
                    visual_prompt=("low angle wide shot, pride lions on kopje rocks at dawn, "
                                  "young male lion Tiki center frame straining to lift ceremonial stone, "
                                  "muscle definition visible, golden fur catching light, "
                                  "father Kito on highest rock turning away with magnificent dark mane, "
                                  "pride watching in uncomfortable silence, cinematic wildlife style"),
                    negative_prompt="stiff poses, frozen muscles, plastic fur, cartoon, anthropomorphic expressions",
                    seed=10002,
                    animal_behavior_notes="Natural lion body language - ears flat = submission/shame, tail tucked",
                ),
                WildHeartShot(
                    scene_number=1, shot_number=3,
                    shot_type="close_up_face", camera_angle="eye_level", camera_movement="static",
                    character_positions={"tiki": "close, face filling frame"},
                    character_actions={"tiki": "breathing hard, single tear track through fur"},
                    start_pose={"tiki": "defeated"}, end_pose={"tiki": "resolve hardening in eyes"},
                    environment="kopje rock blurred", lighting="golden_hour_dawn",
                    emotional_expressions={"tiki": "heartbreak_transforming_to_resolve"},
                    duration_seconds=4.0,
                    visual_prompt=("extreme close up, young lion face, amber eyes with catchlight, "
                                  "whisker spots distinct (3 left, 2 right), single tear through fur, "
                                  "micro-expression shift from devastation to quiet determination, "
                                  "individual fur strands visible, cinematic shallow DOF"),
                    negative_prompt="human expressions, plastic fur, dead eyes, morphing, cartoon",
                    seed=10003,
                    animal_behavior_notes="Realistic lion facial anatomy - nictitating membrane, whisker movement",
                ),
                WildHeartShot(
                    scene_number=2, shot_number=1,
                    shot_type="full_body_action", camera_angle="eye_level", camera_movement="tracking_follow",
                    character_positions={"tiki": "walking away from kopje, head low, tail down"},
                    character_actions={"tiki": "walking with defeated gait, pausing to look back once"},
                    start_pose={"tiki": "standing at kopje base"}, end_pose={"tiki": "disappearing into grass"},
                    environment="savanna grasslands, tall grass brushing sides",
                    lighting="golden_hour_dawn",
                    emotional_expressions={"tiki": "grief_determination"},
                    duration_seconds=5.0,
                    visual_prompt=("full body tracking, young lion walking away from pride rock, "
                                  "defeated posture - head low, tail tucked, ears back, "
                                  "tall grass parting around shoulders, mane fringe catching light, "
                                  "pauses, looks back once at distant kopje silhouette, "
                                  "continues into golden grass, cinematic 9:16"),
                    negative_prompt="stiff walk, floating, distorted legs, cartoon gait",
                    seed=10004,
                    animal_behavior_notes="Natural lion walk - head low when defeated, tail position communication",
                ),
                WildHeartShot(
                    scene_number=2, shot_number=2,
                    shot_type="pov_animal", camera_angle="eye_level", camera_movement="handheld",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="tall grass POV, grass stems brushing lens",
                    lighting="dappled_forest",
                    emotional_expressions={},
                    duration_seconds=3.0,
                    visual_prompt=("POV shot from Tiki's eye level, tall grass stems brushing past, "
                                  "ground level perspective, grass seeds catching light, "
                                  "distant acacia trees, immersive wildlife perspective"),
                    negative_prompt="human height POV, blurry, distorted",
                    seed=10005,
                    animal_behavior_notes="Ground-level animal perspective immerses viewer",
                ),
                WildHeartShot(
                    scene_number=3, shot_number=1,
                    shot_type="silhouette", camera_angle="low_angle", camera_movement="static",
                    character_positions={"tiki": "silhouetted on ridge against setting sun"},
                    character_actions={"tiki": "standing still, wind in mane fringe, looking forward"},
                    start_pose={"tiki": "arriving at ridge"}, end_pose={"tiki": "settled, facing horizon"},
                    environment="rocky ridge, savanna stretching below", lighting="golden_hour_dusk",
                    emotional_expressions={"tiki": "solitary_resolve"},
                    duration_seconds=4.0,
                    visual_prompt=("dramatic silhouette, young lion on rocky ridge against blazing sunset, "
                                  "mane fringe backlit glowing gold, body language upright but alone, "
                                  "vast savanna below, first stars appearing, cinematic wildlife epic"),
                    negative_prompt="human pose, plastic silhouette, oversaturated colors",
                    seed=10006,
                    animal_behavior_notes="Lions often seek high ground for orientation - natural behavior",
                ),
            ]
        elif episode_number == 2:  # First Night Alone
            return self._build_first_night_shots(characters)
        elif episode_number == 3:  # Hyena Encounter
            return self._build_hyena_shots(characters)
        elif episode_number == 4:  # Rafiki's Lesson
            return self._build_rafiki_lesson_shots(characters)
        elif episode_number == 5:  # Learning to Hunt
            return self._build_learning_hunt_shots(characters)
        elif episode_number == 6:  # First Successful Hunt
            return self._build_first_kill_shots(characters)
        elif episode_number == 7:  # Zuri in Danger
            return self._build_zuri_danger_shots(characters)
        elif episode_number == 8:  # Father Witnesses
            return self._build_father_witness_shots(characters)
        elif episode_number == 9:  # Recognition
            return self._build_recognition_shots(characters)
        else:  # New Dawn
            return self._build_new_dawn_shots(characters)

    def _build_first_night_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 2: First night alone, meets Rafiki."""
        tiki = characters["tiki"]
        rafiki = characters["rafiki"]
        return [
            WildHeartShot(
                scene_number=1, shot_number=1,
                shot_type="establishing_habitat", camera_angle="birdseye", camera_movement="drone_orbit",
                character_positions={}, character_actions={},
                start_pose={}, end_pose={},
                environment="savanna night - moonlight on grasslands, kopje dark silhouette",
                lighting="moonlit_night",
                emotional_expressions={},
                duration_seconds=4.0,
                visual_prompt=("cinematic night drone orbit, savanna under full moon, "
                              "silver light on grass, kopje dark silhouette, stars brilliant, "
                              "cool blue tones, professional astrophotography grade"),
                negative_prompt="noisy, grainy, cartoon, oversaturated",
                seed=20001,
                animal_behavior_notes="Lions are crepuscular - active dawn/dusk, this establishes night vulnerability",
            ),
            WildHeartShot(
                scene_number=1, shot_number=2,
                shot_type="full_body_action", camera_angle="low_angle", camera_movement="static",
                character_positions={"tiki": "curled in shallow depression, shivering"},
                character_actions={"tiki": "curled tight, nose under tail, ears rotating to sounds"},
                start_pose={"tiki": "restless"}, end_pose={"tiki": "alert, hearing something"},
                environment="open grassland, no cover", lighting="moonlit_night",
                emotional_expressions={"tiki": "fear_cold_vulnerability"},
                duration_seconds=5.0,
                visual_prompt=("low angle, young lion curled vulnerable in grass depression, "
                              "moonlight on fur, shivering visibly, ears rotating independently "
                              "tracking night sounds, tail wrapped tight, mane fringe minimal protection"),
                negative_prompt="human fetal position, cartoon shivering, plastic fur",
                seed=20002,
                animal_behavior_notes="Real thermoregulation behavior - curling conserves heat, ear rotation = auditory localization",
            ),
            WildHeartShot(
                scene_number=2, shot_number=1,
                shot_type="medium", camera_angle="eye_level", camera_movement="stabilized_gimbal",
                character_positions={"tiki": "alert, rising", "rafiki": "emerging from shadows on rock"},
                character_actions={"tiki": "defensive crouch, then curiosity",
                                  "rafiki": "slow deliberate approach, sitting calmly"},
                start_pose={"tiki": "crouched ready to flee", "rafiki": "perched on rock"},
                end_pose={"tiki": "sitting, head tilted", "rafiki": "settled, offering fruit"},
                environment="rocky outcrop", lighting="moonlit_night",
                emotional_expressions={"tiki": "wary_curious", "rafiki": "calm_knowing"},
                dialogue_speaker="rafiki",
                listener_reactions={"tiki": "confused but listening"},
                duration_seconds=6.0,
                visual_prompt=("medium shot, elderly mandrill Rafiki on moonlit rock offering baobab fruit "
                              "to young lion Tiki, silver shoulder mantle catching light, "
                              "faded colorful facial ridges, wise amber eyes, "
                              "Tiki wary but fascinated, natural cross-species interaction"),
                negative_prompt="anthropomorphic mandrill, cartoon, forced interaction, plastic",
                seed=20003,
                animal_behavior_notes="Mandrills and lions rarely interact - establishes Rafiki as magical realist mentor",
            ),
        ]

    def _build_hyena_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 3: Hyena encounter - Tiki uses wit."""
        return []

    def _build_rafiki_lesson_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 4: Rafiki teaches observation as strength."""
        return []

    def _build_learning_hunt_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 5: Tiki learns to hunt for his build."""
        return []

    def _build_first_kill_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 6: First successful hunt using strategy."""
        return []

    def _build_zuri_danger_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 7: Zuri hunted by rival males, Tiki intervenes."""
        return []

    def _build_father_witness_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 8: Kito witnesses Tiki's clever rescue."""
        return []

    def _build_recognition_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 9: Pride acknowledges Tiki."""
        return []

    def _build_new_dawn_shots(self, characters: Dict) -> List[WildHeartShot]:
        """Episode 10: Tiki chooses his own path."""
        return []

    def _build_hook(self, episode_number: int) -> Dict:
        """Build compelling episode hook."""
        hooks = {
            1: {"visual_hook": "Young lion straining to lift stone, father's shadow falls over him",
                "audio_hook": "Silence where roar should be", "curiosity_gap": "What happens when you're not enough?",
                "duration": 3.0},
            2: {"visual_hook": "Moonlit savanna, tiny lion shape curled alone in vast grass",
                "audio_hook": "Night sounds amplify - every snap a threat", "curiosity_gap": "Can he survive the night?",
                "duration": 3.2},
            3: {"visual_hook": "Hyena pack circling, Tiki doesn't run - he thinks",
                "audio_hook": "Hyena whoops cut by sudden silence", "curiosity_gap": "What does he see they don't?",
                "duration": 2.8},
        }
        return hooks.get(episode_number, {"visual_hook": "Animal in wild moment",
                                         "audio_hook": "Natural sound", "curiosity_gap": "What happens?",
                                         "duration": 3.0})

    def _build_cliffhanger(self, episode_number: int) -> str:
        """Build episode cliffhanger."""
        cliffhangers = {
            1: "Tiki disappears into grass. Next: First night alone - every sound a predator.",
            2: "Rafiki offers fruit and a riddle: 'Strength isn't what you lift.' Next: Hyenas find him.",
            3: "Tiki leads hyenas into mud trap. Escapes but earns ear notch. Next: Rafiki's lesson.",
            4: "Rafiki: 'Watch the impala. It doesn't outrun cheetah - it outthinks.' Next: Tiki tries hunting.",
            5: "Tiki fails three hunts. Starving. Sees Zuri hunting efficiently. Next: Adapts her technique.",
            6: "First kill - not by chase, by patience. Eats under stars. Next: Zuri surrounded by rivals.",
            7: "Tiki creates diversion using fire-burnt branch. Zuri escapes. Next: Father sees from ridge.",
            8: "Kito watches, something shifts in his eyes. Next: Pride council called.",
            9: "Council acknowledges Tiki's 'different strength.' Kito nods once. Next: Tiki at border.",
            10: "Tiki roars - not challenge, but declaration. Not returning. Leading. Series continues.",
        }
        return cliffhangers.get(episode_number, "The wild holds its breath. What comes next?")

    def _get_educational_moment(self, episode_number: int) -> str:
        """Natural history fact woven into episode."""
        facts = {
            1: "Lion prides are matrilineal - females stay, males disperse. Tiki's rejection mirrors natural dispersal.",
            2: "Lions sleep 20 hours/day. Night vulnerability is real - they're not nocturnal hunters.",
            3: "Spotted hyenas have stronger bite force than lions. Intelligence > strength in confrontation.",
            4: "Many predators use 'sit-and-wait' strategy. Energy conservation is evolutionary wisdom.",
            5: "Lion hunting success rate: ~15-30%. Failure is normal. Persistence and adaptation key.",
            6: "Young male lions often form coalitions. Tiki's solo path is rare but documented.",
            7: "Infanticide by rival males drives lioness behavior. Zuri's danger is biologically grounded.",
            8: "Male lions recognize offspring by scent and proximity. Kito's change is plausible.",
            9: "Pride dynamics shift with successful hunters. Contribution earns status.",
            10: "Dispersing males travel 100+km. Tiki's journey mirrors documented natural history.",
        }
        return facts.get(episode_number, "Every creature finds its path in nature's design.")

    def _generate_friendship_episode(self, *args) -> WildHeartEpisodePlan:
        return WildHeartEpisodePlan(episode_number=11, title="Border Meeting", series_arc="", arc_stage="",
                                   characters={}, logline="", theme="", emotional_beats=[],
                                   shots=[], total_duration=0, hook={}, cliffhanger="",
                                   continuity_notes=[], educational_moment="")

    def _generate_protector_episode(self, *args) -> WildHeartEpisodePlan:
        return WildHeartEpisodePlan(episode_number=21, title="Orphan Cubs", series_arc="", arc_stage="",
                                   characters={}, logline="", theme="", emotional_beats=[],
                                   shots=[], total_duration=0, hook={}, cliffhanger="",
                                   continuity_notes=[], educational_moment="")


class WildHeartAnimalValidator:
    """Validates animal anatomy and behavior accuracy."""

    ANATOMY_CHECKS = {
        "lion": {
            "mane_development": "Age-appropriate mane fringe at 18 months, not full mane",
            "whisker_pattern": "Unique spot pattern consistent across shots",
            "ear_mobility": "Independent ear rotation for sound localization",
            "tail_communication": "Tail position reflects emotional state",
            "nictitating_membrane": "Visible third eyelid in close-ups",
            "paw_anatomy": "Retractable claws, correct pad structure",
        },
        "mandrill": {
            "facial_ridges": "Blue/red ridges fade with age appropriately",
            "hand_anatomy": "Opposable thumbs, human-like dexterity",
            "silver_mantle": "Age-appropriate silver shoulder fur",
        },
    }

    BEHAVIOR_CHECKS = {
        "lion": [
            "Head low = submission/defeat, head high = confidence",
            "Tail tucked = fear, tail up = confidence/arousal",
            "Ears flat = aggression/fear, ears forward = interest",
            "Flehmen response for scent analysis",
            "Social grooming reinforces bonds",
            "Crepuscular activity pattern",
        ],
        "mandrill": [
            "Bipedal sitting/posture natural",
            "Expressive hand gestures",
            "Omnivorous foraging behavior",
        ],
    }

    @classmethod
    def validate_animal_shot(cls, shot: WildHeartShot, species: str) -> Dict[str, Any]:
        """Validate animal accuracy in shot."""
        defects = []
        checks = cls.ANATOMY_CHECKS.get(species, {})
        behaviors = cls.BEHAVIOR_CHECKS.get(species, [])

        # Check visual prompt for anatomy keywords
        prompt = shot.visual_prompt.lower()
        for check, description in checks.items():
            if check.replace("_", " ") not in prompt and "close" in shot.shot_type:
                defects.append({
                    "type": "missing_anatomical_detail",
                    "check": check,
                    "description": description,
                    "severity": "minor",
                })

        # Check behavior notes align with species
        if shot.animal_behavior_notes:
            behavior_lower = shot.animal_behavior_notes.lower()
            aligned = any(b.lower() in behavior_lower for b in behaviors)
            if not aligned and "note" in shot.animal_behavior_notes.lower():
                defects.append({
                    "type": "behavior_mismatch",
                    "note": shot.animal_behavior_notes,
                    "expected_behaviors": behaviors,
                    "severity": "minor",
                })

        return {
            "passed": len(defects) == 0,
            "defects": defects,
        }


class WildHeartShotValidator:
    """Validates wildlife cinematography shot variety."""

    REQUIRED_SHOT_TYPES = {
        "establishing_habitat": 1,
        "wide_landscape": 1,
        "full_body_action": 2,  # Animal locomotion essential
        "close_up_face": 1,
        "pov_animal": 1,  # Immersive animal perspective
        "tracking_follow": 1,  # Movement through environment
    }

    @classmethod
    def validate_shot_plan(cls, shots: List[WildHeartShot]) -> Dict[str, Any]:
        """Validate wildlife shot variety."""
        defects = []
        shot_types = [s.shot_type for s in shots]
        total = len(shots)

        for shot_type, min_count in cls.REQUIRED_SHOT_TYPES.items():
            count = shot_types.count(shot_type)
            if count < min_count:
                defects.append({
                    "type": "missing_shot_type",
                    "shot_type": shot_type,
                    "required": min_count,
                    "found": count,
                    "severity": "major" if shot_type in ["full_body_action", "pov_animal"] else "minor",
                })

        # Check for animal movement shots
        action_shots = [s for s in shots if s.character_actions and any(
            "walk" in a.lower() or "run" in a.lower() or "hunt" in a.lower()
            or "stalk" in a.lower() or "chase" in a.lower()
            for a in s.character_actions.values()
        )]
        if len(action_shots) < 2:
            defects.append({
                "type": "insufficient_animal_action",
                "found": len(action_shots),
                "required": 2,
                "severity": "critical",
            })

        return {
            "passed": len(defects) == 0,
            "defects": defects,
            "shot_type_distribution": {t: shot_types.count(t) for t in set(shot_types)},
        }


def generate_wildheart_episode(
    settings: Settings,
    episode_number: int,
    series_bible: Dict[str, Any],
    previous_episode: Optional[Dict] = None,
) -> WildHeartEpisodePlan:
    """Generate a WildHeart Tales episode with engaging animal storytelling."""
    engine = WildHeartStoryEngine(settings)
    return engine.generate_episode_plan(episode_number, series_bible, previous_episode)