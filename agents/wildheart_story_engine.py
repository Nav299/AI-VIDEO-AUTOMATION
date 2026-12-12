"""WildHeart Tales — Animal Character Story Engine for engaging original narratives.

Canonical characters (founder-restored):
- Tiki: cinnamon-red squirrel with an emerald-green neckerchief (series lead).
- Leo: golden lion cub (co-lead; the lion-cub story is Leo's, Tiki is the squirrel).

Episodes are complete emotional stories (>=45s, target 50-60s) with a decision,
conflict, adventure, friendship, and an unexpected but believable resolution.
No generic moral lectures or repetitive rescue templates.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Literal
from dataclasses import dataclass, field

from backend.config import Settings


@dataclass
class WildHeartCharacter:
    """Canonical WildHeart Tales character definition."""
    id: str
    name: str
    species: str
    subspecies: str
    appearance: str
    personality: str
    voice_id: str
    arc_stage: str
    relationships: Dict[str, str] = field(default_factory=dict)
    current_goal: str = ""
    emotional_state: str = "neutral"
    distinguishing_marks: str = ""
    movement_style: str = ""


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
    dialogue_speaker: Optional[str] = None
    listener_reactions: Dict[str, str] = field(default_factory=dict)
    continuity_refs: Dict[str, str] = field(default_factory=dict)
    duration_seconds: float = 4.0
    visual_prompt: str = ""
    negative_prompt: str = ""
    seed: int = 0
    animal_behavior_notes: str = ""


@dataclass
class WildHeartEpisodePlan:
    """Complete episode plan for WildHeart Tales."""
    episode_number: int
    title: str
    series_arc: str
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
    educational_moment: str = ""


class WildHeartStoryEngine:
    """Engine for generating WildHeart Tales episodes with engaging animal stories."""

    CANONICAL_CHARACTERS = {
        "tiki": WildHeartCharacter(
            id="tiki",
            name="Tiki",
            species="Squirrel",
            subspecies="Sri Lankan giant squirrel (cinnamon-red morph) — storybook characterization",
            appearance=("small cinnamon-red squirrel, rich russet-red fur with darker tail tip, "
                        "cream belly, bright dark eyes, tufted ears, "
                        "wears a distinctive emerald-green neckerchief tied at the neck (series signature)"),
            personality=("quick, curious, big-hearted trickster; thinks three branches ahead; "
                         "brave about friends even when terrified of open ground and hawks"),
            voice_id="narrator_young_male",
            arc_stage="new_friendship",
            relationships={
                "leo": "new best friend, golden lion cub she guides through the forest",
                "muthu": "elder tortoise mentor, slow wisdom that grounds her speed",
                "chinnu": "sparrow friend and lookout who reports danger from above",
            },
            current_goal="help Leo find his way back to the pride before nightfall",
            emotional_state="determined_curious",
            distinguishing_marks="emerald-green neckerchief, cinnamon-red fur, cream belly, dark tail tip",
            movement_style="darting climbs, tail as balance rudder, quick chattering pauses",
        ),
        "leo": WildHeartCharacter(
            id="leo",
            name="Leo",
            species="Lion",
            subspecies="Panthera leo (Asiatic lion cub)",
            appearance=("small golden lion cub, soft tawny-gold coat, lighter muzzle, "
                        "oversized paws, small tail tuft, bright amber eyes, no mane yet"),
            personality=("gentle, brave but easily distracted, chases butterflies first and thinks later, "
                         "devoted once he trusts"),
            voice_id="cub_male",
            arc_stage="lost_and_found",
            relationships={
                "tiki": "squirrel guide and first true friend outside the pride",
                "mother": "lioness whose calls Leo must find again before dark",
                "zara": "older lioness cousin, confident and bossy, searching for Leo",
            },
            current_goal="get back to the pride across the open clearing before dark",
            emotional_state="lost_wistful",
            distinguishing_marks="golden coat, lighter muzzle, tail tuft, one notched ear (play scar)",
            movement_style="pouncing cub gait, tail high when excited, stops dead to watch insects",
        ),
        "muthu": WildHeartCharacter(
            id="muthu",
            name="Muthu",
            species="Indian Star Tortoise",
            subspecies="Geochelone elegans",
            appearance=("elderly tortoise, domed star-patterned shell, wise slow eyes, "
                        "moss-green tint on shell edges"),
            personality=("patient elder, dry humour, gives exactly one useful sentence at a time"),
            voice_id="mentor_elder",
            arc_stage="new_friendship",
            relationships={
                "tiki": "fast little neighbour he pretends not to worry about",
                "leo": "lost cub he quietly directs toward the safe tree line",
            },
            current_goal="point the runaways to the shaded path along the stream",
            emotional_state="calm_knowing",
            distinguishing_marks="star-pattern shell, moss-green shell edge",
            movement_style="deliberately slow, head extended to look up at climbers",
        ),
        "chinnu": WildHeartCharacter(
            id="chinnu",
            name="Chinnu",
            species="House Sparrow",
            subspecies="Passer domesticus",
            appearance=("tiny brown sparrow, grey crown, quick wing flicks, loud for her size"),
            personality=("gossipy lookout, loyal, announces every hawk like the sky is falling"),
            voice_id="companion_female",
            arc_stage="new_friendship",
            relationships={
                "tiki": "canopy lookout partner",
                "leo": "ground scout she talks down from above",
            },
            current_goal="warn Tiki and Leo about the hawk circling the clearing",
            emotional_state="alert_excited",
            distinguishing_marks="cheek spot, constant wing flicks",
            movement_style="short fluttering hops, vertical take-offs",
        ),
    }

    STORY_ARCS = {
        "tiki_leo_friendship": {
            "episodes": "1-10",
            "description": "Tiki the squirrel and Leo the golden lion cub become unlikely best friends",
            "key_beats": ["lost_cub", "hawk_shadow", "stream_path", "mango_surprise",
                          "pride_found", "friendship_pact", "canopy_lessons", "cub_swims",
                          "rain_rescue", "sunset_promise"],
        },
        "canopy_and_clearing": {
            "episodes": "11-20",
            "description": "Tiki teaches Leo the canopy world; Leo teaches Tiki the ground",
            "key_beats": ["tree_top_view", "ground_lessons", "missing_neckerchief",
                          "owl_night", "shared_homework_of_wild", "monsoon_branch"],
        },
    }

    def __init__(self, settings: Settings):
        self.settings = settings
        self.episode_counter = 0

    def get_current_arc(self, episode_number: int) -> str:
        return "tiki_leo_friendship" if episode_number <= 10 else "canopy_and_clearing"

    def get_active_characters(self, episode_number: int) -> Dict[str, WildHeartCharacter]:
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
            "tiki_leo_friendship": {"tiki": "new_friendship", "leo": "lost_and_found",
                                   "muthu": "quiet_guide", "chinnu": "lookout"},
            "canopy_and_clearing": {"tiki": "confident_guide", "leo": "brave_student",
                                    "muthu": "elder_friend", "chinnu": "sky_scout"},
        }
        return stages.get(arc, {}).get(char_id, "neutral")

    def _get_character_goal(self, char_id: str, arc: str) -> str:
        goals = {
            "tiki": {"tiki_leo_friendship": "guide Leo home across the clearing before dark, despite the hawk",
                     "canopy_and_clearing": "teach Leo the canopy without ever losing her neckerchief again"},
            "leo": {"tiki_leo_friendship": "follow Tiki, resist every butterfly, find the pride",
                    "canopy_and_clearing": "learn Tiki's world without breaking a single branch"},
            "muthu": {"tiki_leo_friendship": "send them down the stream shade-path"},
        }
        return goals.get(char_id, {}).get(arc, "survive and thrive")

    def _get_emotional_state(self, char_id: str, arc: str) -> str:
        states = {
            "tiki": {"tiki_leo_friendship": "scared_but_determined"},
            "leo": {"tiki_leo_friendship": "lost_then_trusting"},
            "muthu": {"tiki_leo_friendship": "patient_knowing"},
        }
        return states.get(char_id, {}).get(arc, "neutral")

    def generate_episode_plan(
        self,
        episode_number: int,
        series_bible: Dict[str, Any],
        previous_episode: Optional[Dict[str, Any]] = None,
    ) -> WildHeartEpisodePlan:
        """Generate a complete WildHeart episode plan (complete story, 50-60s target)."""
        arc = self.get_current_arc(episode_number)
        characters = self.get_active_characters(episode_number)
        if arc == "tiki_leo_friendship":
            plan = self._generate_friendship_episode(episode_number, characters, previous_episode)
        else:
            plan = self._generate_canopy_episode(episode_number, characters, previous_episode)
        plan.episode_number = episode_number
        plan.series_arc = arc
        plan.characters = characters
        return plan

    def _generate_friendship_episode(
        self, episode_number: int, characters: Dict[str, WildHeartCharacter],
        previous_episode: Optional[Dict]
    ) -> WildHeartEpisodePlan:
        beats_map = {
            1: ("The Lost Cub and the Squirrel Guide",
                "Leo chases a butterfly too far from the pride; Tiki must guide him across a hawk-circled clearing before dark"),
            2: ("The Hawk Shadow", "A hawk circles the clearing; Tiki hides Leo under broad leaves until Chinnu gives the all-clear"),
            3: ("Muthu's One Sentence", "Elder tortoise Muthu points them to the shaded stream path in a single dry sentence"),
            4: ("Butterfly Trouble", "Leo keeps stopping to pounce; Tiki learns to use three trees as decoy perches"),
            5: ("The Mango Surprise", "A ripe mango drops by luck exactly when both are starving — shared under the stream shade"),
            6: ("Hearing Mother", "Leo hears his mother's distant call and must choose: follow the sound or stay with Tiki"),
            7: ("Pride Found", "Reunion at the waterhole; Leo introduces his squirrel guide to the whole pride"),
            8: ("The Neckerchief Pact", "Tiki ties a matching leaf-patch on Leo's ear; friends promise the big banyan meetings"),
            9: ("Cub in the Canopy", "Leo climbs his first low branch to see Tiki's world"),
            10: ("Sunset Promise", "Under the banyan at dusk, the friendship is sealed as the pride settles"),
        }
        title, logline = beats_map.get(episode_number, ("Tiki & Leo", "A forest friendship grows"))
        shots = self._build_friendship_shots(episode_number, characters, title)
        return WildHeartEpisodePlan(
            episode_number=episode_number,
            title=title,
            series_arc="tiki_leo_friendship",
            arc_stage=self._get_char_arc_stage("tiki", "tiki_leo_friendship"),
            characters=characters,
            logline=logline,
            theme="friendship_across_worlds",
            emotional_beats=["lost", "fear", "trust", "joy", "belonging"],
            shots=shots,
            total_duration=sum(s.duration_seconds for s in shots),
            hook=self._build_hook(episode_number),
            cliffhanger=self._build_cliffhanger(episode_number),
            continuity_notes=[
                "Tiki: cinnamon-red squirrel, emerald-green neckerchief in EVERY shot",
                "Leo: golden lion cub, lighter muzzle, tail tuft, notched ear",
                "Muthu: star-pattern tortoise shell; Chinnu: sparrow lookout",
            ],
            educational_moment=self._get_educational_moment(episode_number),
        )

    def _build_friendship_shots(
        self, episode_number: int, characters: Dict[str, WildHeartCharacter], title: str
    ) -> List[WildHeartShot]:
        tiki = characters["tiki"]; leo = characters["leo"]
        muthu = characters.get("muthu"); chinnu = characters.get("chinnu")

        if episode_number == 1:
            return [
                WildHeartShot(
                    scene_number=1, shot_number=1,
                    shot_type="establishing_habitat", camera_angle="eye_level", camera_movement="drone_reveal",
                    character_positions={}, character_actions={}, start_pose={}, end_pose={},
                    environment="forest edge at golden hour — great banyan canopy, grass clearing, stream glinting beyond",
                    lighting="golden_hour_dusk", emotional_expressions={}, duration_seconds=4.5,
                    visual_prompt=("cinematic wildlife shot, Indian forest edge at golden hour, great banyan tree canopy "
                                   "backlit gold, grass clearing below, stream glinting in distance, "
                                   "cinnamon-red squirrel with emerald-green neckerchief visible high in branches, "
                                   "9:16 vertical, documentary grade, natural fur detail"),
                    negative_prompt="cartoon, anthropomorphic human clothing, blurry, oversaturated, text",
                    seed=11001, animal_behavior_notes="Establish Tiki's canopy home territory and the clearing Leo must cross.",
                ),
                WildHeartShot(
                    scene_number=1, shot_number=2,
                    shot_type="full_body_action", camera_angle="eye_level", camera_movement="tracking_follow",
                    character_positions={"leo": "pouncing through grass after a blue butterfly, far from the tree line"},
                    character_actions={"leo": "chasing the butterfly in bounding cub pounces, overshooting into the open clearing"},
                    start_pose={"leo": "crouching, wiggling hindquarters"}, end_pose={"leo": "stopped dead, looking around, pride nowhere in sight"},
                    environment="open grass clearing, harsh late light, no cover", lighting="harsh_noon",
                    emotional_expressions={"leo": "joy_to_lonely_realisation"},
                    duration_seconds=5.5,
                    visual_prompt=("full body tracking, small golden lion cub Leo bounding after a blue butterfly across an open "
                                   "grass clearing, oversized paws kicking up dust, suddenly stopping and looking around — "
                                   "alone, pride gone, long shadows, realistic cub gait and fur, 9:16 cinematic wildlife"),
                    negative_prompt="adult lion, mane, cartoon gait, floating, distorted legs, human-like face",
                    seed=11002, animal_behavior_notes="Lion cubs wander chasing movement; the stop-and-look is real orienting behaviour.",
                ),
                WildHeartShot(
                    scene_number=1, shot_number=3,
                    shot_type="close_up_face", camera_angle="eye_level", camera_movement="static",
                    character_positions={"leo": "close, face filling frame, ears rotating toward distant sounds"},
                    character_actions={"leo": "ears rotate independently listening, small whimper, tail dropping"},
                    start_pose={"leo": "alert, hopeful"}, end_pose={"leo": "drooping, lost"},
                    environment="clearing grass blurred", lighting="harsh_noon",
                    emotional_expressions={"leo": "lost_wistful"},
                    duration_seconds=4.0,
                    visual_prompt=("extreme close up, golden lion cub face, amber eyes, lighter muzzle, "
                                   "individual whiskers and fur strands, ears rotating to sound, "
                                   "tiny tail tuft drooping at frame edge, worry and loneliness, "
                                   "cinematic shallow depth of field, 9:16"),
                    negative_prompt="human expression, plastic fur, dead eyes, cartoon, adult lion features",
                    seed=11003, animal_behavior_notes="Independent ear rotation = auditory localisation; cubs call/contact-listen when separated.",
                ),
                WildHeartShot(
                    scene_number=2, shot_number=1,
                    shot_type="full_body_action", camera_angle="high_angle", camera_movement="tracking_follow",
                    character_positions={"tiki": "descending the banyan trunk head-first toward the clearing edge",
                                         "chinnu": "fluttering down to the lowest branch, wings flicking"},
                    character_actions={"tiki": "spiralling down the trunk, stopping upside-down on a root to stare at Leo",
                                       "chinnu": "landing, hopping, chirping the alarm down"},
                    start_pose={"tiki": "high in canopy"}, end_pose={"tiki": "upside-down on root, neckerchief swinging, locked onto Leo"},
                    environment="banyan trunk and roots to clearing edge", lighting="dappled_forest",
                    emotional_expressions={"tiki": "concern_deciding", "chinnu": "urgent_excited"},
                    dialogue_speaker="chinnu",
                    duration_seconds=5.5,
                    visual_prompt=("tracking shot down a great banyan trunk, cinnamon-red squirrel Tiki spiralling head-first "
                                   "downward, emerald-green neckerchief fluttering, tail curled for balance, "
                                   "tiny sparrow fluttering alongside chirping, sun-dappled bark, 9:16 cinematic wildlife"),
                    negative_prompt="cartoon squirrel, human hands, stiff descent, plastic fur, text",
                    seed=11004, animal_behavior_notes="Squirrels descend head-first using reversible ankle joints; tail acts as balance rudder.",
                ),
                WildHeartShot(
                    scene_number=2, shot_number=2,
                    shot_type="medium", camera_angle="eye_level", camera_movement="static",
                    character_positions={"tiki": "on root at clearing edge, facing Leo across open grass",
                                         "leo": "sitting small in middle distance, facing Tiki"},
                    character_actions={"tiki": "chattering rapidly, pointing with head toward the shaded stream line, stamping a foot — 'follow me'",
                                       "leo": "standing slowly, taking two hopeful steps toward her"},
                    start_pose={"tiki": "upright, tail up, deciding to cross"}, end_pose={"leo": "mid-approach, ears forward, trusting"},
                    environment="clearing edge, first shade strip", lighting="dappled_forest",
                    emotional_expressions={"tiki": "brave_decision", "leo": "hope_returning"},
                    dialogue_speaker="tiki",
                    duration_seconds=5.0,
                    visual_prompt=("medium eye-level shot across a grass clearing edge, cinnamon-red squirrel with emerald "
                                   "neckerchief upright on a root chattering urgently toward a small golden lion cub, "
                                   "cub taking hopeful steps, shade line visible behind her, tense crossing ahead, 9:16"),
                    negative_prompt="cartoon dialogue pose, human gestures, stiff animals, plastic fur",
                    seed=11005, animal_behavior_notes="Decision point: prey-sized Tiki chooses to cross open ground — the episode's brave act.",
                ),
                WildHeartShot(
                    scene_number=3, shot_number=1,
                    shot_type="pov_animal", camera_angle="eye_level", camera_movement="handheld",
                    character_positions={"tiki": "POV darting low branch to branch above the clearing (shadow visible on grass)"},
                    character_actions={"tiki": "POV movement branch to branch, neckerchief tip flashing at frame edge"},
                    start_pose={"tiki": "launching from root branch"}, end_pose={"tiki": "reaching far side canopy, looking back"},
                    environment="low branches over open grass", lighting="dappled_forest",
                    emotional_expressions={"tiki": "focused_swift"},
                    duration_seconds=4.5,
                    visual_prompt=("squirrel POV shot darting branch to branch over sunlit grass, emerald neckerchief tip "
                                   "flashing at frame edge, ground rushing below, landing on far canopy and looking back, "
                                   "immersive wildlife perspective, 9:16"),
                    negative_prompt="human-height POV, shaky blur, cartoon, drone look",
                    seed=11006, animal_behavior_notes="Ground-squirrel POV sells scale: clearing is huge and dangerous at Tiki's size.",
                ),
                WildHeartShot(
                    scene_number=3, shot_number=2,
                    shot_type="full_body_action", camera_angle="eye_level", camera_movement="tracking_parallel",
                    character_positions={"leo": "running low through grass toward the stream shade line",
                                         "tiki": "racing along the low branch above him"},
                    character_actions={"leo": "bounding run, keeping to the thin shade strip, glancing up at Tiki",
                                       "tiki": "galloping along branch directly above, tail streaming"},
                    start_pose={"leo": "launching into shade strip"}, end_pose={"leo": "bursting into stream shade, safe, panting happily"},
                    environment="shade line along the stream, green banks", lighting="dappled_forest",
                    emotional_expressions={"leo": "thrill_relief", "tiki": "proud_exhilarated"},
                    duration_seconds=6.5,
                    visual_prompt=("parallel tracking shot, golden lion cub Leo running through a thin strip of tree shade "
                                   "along a stream while cinnamon-red squirrel Tiki races along the branch directly above, "
                                   "emerald neckerchief streaming, both glancing at each other, arrival into cool green "
                                   "stream shade, joyful relief, 9:16 cinematic wildlife"),
                    negative_prompt="synchronised cartoon run, floating paws, distorted legs, adult lion",
                    seed=11007, animal_behavior_notes="Paired guide-and-follow movement; cubs bond through play-chase and following.",
                ),
                WildHeartShot(
                    scene_number=4, shot_number=1,
                    shot_type="medium", camera_angle="low_angle", camera_movement="static",
                    character_positions={"tiki": "on low branch above the stream, Leo below at water edge",
                                         "muthu": "on the bank, head extended up at them"},
                    character_actions={"muthu": "extending neck, one slow blink, pointing with head toward the pride waterhole path",
                                       "leo": "drinking, then looking along the path, ears up to a distant call"},
                    start_pose={"muthu": "resting on bank"}, end_pose={"muthu": "settled, satisfied blink; leo standing, listening"},
                    environment="stream bank shade, tortoise on warm stones", lighting="dappled_forest",
                    emotional_expressions={"muthu": "patient_knowing", "leo": "realising_hearing_mother"},
                    dialogue_speaker="muthu",
                    duration_seconds=5.5,
                    visual_prompt=("low-angle medium shot, elderly star tortoise Muthu on stream-bank stones looking up, "
                                   "cinnamon-red squirrel Tiki with emerald neckerchief on a low branch above, "
                                   "golden lion cub Leo at the water's edge turning toward a distant sound, "
                                   "dappled green shade, 9:16"),
                    negative_prompt="cartoon tortoise, human hands, stiff animals, plastic shells",
                    seed=11008, animal_behavior_notes="Tortoise as the forest's pace-setter; quiet guidance beat before the reunion run.",
                ),
                WildHeartShot(
                    scene_number=4, shot_number=2,
                    shot_type="wide_landscape", camera_angle="eye_level", camera_movement="crane_up",
                    character_positions={"leo": "running toward distant pride silhouettes at the waterhole",
                                         "tiki": "sitting upright on the branch watching him go, paw raised"},
                    character_actions={"leo": "galloping joyfully toward lioness silhouettes, tail high",
                                       "tiki": "staying put, waving a paw, neckerchief bright against the bark"},
                    start_pose={"leo": "turning from stream"}, end_pose={"leo": "reaching the pride's shade; tiki still waving"},
                    environment="waterhole clearing at golden dusk, pride resting in shade", lighting="golden_hour_dusk",
                    emotional_expressions={"leo": "pure_joy", "tiki": "bittersweet_pride"},
                    duration_seconds=6.0,
                    visual_prompt=("wide crane-up closing shot, golden lion cub Leo galloping toward lion pride silhouettes "
                                   "at a dusk waterhole while cinnamon-red squirrel Tiki sits on a branch waving a paw, "
                                   "emerald neckerchief glowing in last light, friendship sealed, epic 9:16 wildlife grade"),
                    negative_prompt="cartoon wave, human hand, adult mating display poses, oversaturated",
                    seed=11009, animal_behavior_notes="Bittersweet close: guide stays in her tree world; cub returns to pride. Friendship continues next episodes.",
                ),
                WildHeartShot(
                    scene_number=5, shot_number=1,
                    shot_type="silhouette", camera_angle="low_angle", camera_movement="static",
                    character_positions={"tiki": "silhouetted upright on the low branch, emerald neckerchief rim-lit",
                                         "leo": "small silhouette below on the bank, looking up at her"},
                    character_actions={"tiki": "sitting tall, tail curled around the branch, watching stars come out",
                                       "leo": "sitting among roots looking up, then giving a tiny cub wave with one paw"},
                    start_pose={"tiki": "settled on branch"}, end_pose={"leo": "paw raised, both silhouetted companions"},
                    environment="stream bank at blue dusk, first stars, fireflies beginning", lighting="golden_hour_dusk",
                    emotional_expressions={"tiki": "quiet_happy", "leo": "grateful_sleepy"},
                    duration_seconds=5.0,
                    visual_prompt=("silhouette closing shot, cinnamon-red squirrel Tiki with emerald neckerchief sitting "
                                   "upright on a low branch against deepening blue dusk sky, tiny golden lion cub Leo below "
                                   "among the roots looking up and raising one paw, first stars and fireflies, "
                                   "a friendship beginning, cinematic 9:16"),
                    negative_prompt="cartoon silhouette, human wave, oversaturated, plastic fur",
                    seed=11010, animal_behavior_notes="Calm dusk settling behaviour; cubs and squirrels both crepuscular at day's end.",
                ),
            ]
        # Episodes 2-10 reuse the Ep1 cinematography grammar with changing beats.
        return self._build_generic_friendship_shots(episode_number, characters, title)

    def _build_generic_friendship_shots(self, episode_number: int, characters: Dict, title: str) -> List[WildHeartShot]:
        """Complete-story fallback for Ep2+: same canon, episode-specific beats (50s+)."""
        names = {
            2: ("chinnu", "Hawk shadow drill", "hide under leaves"),
            3: ("muthu", "Muthu's stream path", "shade-path walk"),
            4: ("leo", "Butterfly trouble", "three decoy branches"),
            5: ("tiki", "The mango surprise", "shared mango under shade"),
            6: ("leo", "Hearing Mother", "choice between call and friend"),
            7: ("leo", "Pride found", "introduction at the waterhole"),
            8: ("tiki", "The neckerchief pact", "leaf patch for Leo's ear"),
            9: ("leo", "First branch climb", "low canopy view"),
            10: ("tiki", "Sunset promise", "banyan farewell wave"),
        }
        lead, beat, action = names.get(episode_number, ("tiki", "Forest day", "canopy travel"))
        shots: List[WildHeartShot] = []
        base_env = "banyan forest edge, stream shade, golden afternoon"
        specs = [
            ("establishing_habitat", "eye_level", "drone_reveal", {}, {}, 4.5),
            ("full_body_action", "eye_level", "tracking_follow", {"tiki": f"leading — {action}", "leo": "following, matching pace"}, {"tiki": "darting ahead, checking back", "leo": "bounding after, tail high"}, 6.0),
            ("medium", "eye_level", "static", {"tiki": "facing Leo", "leo": "facing Tiki"}, {"tiki": "explaining with rapid head tilts", "leo": "listening, ears forward"}, 5.5),
            ("close_up_face", "eye_level", "static", {"leo": "close listening"}, {"leo": "micro-expression shift to understanding"}, 4.0),
            ("pov_animal", "eye_level", "handheld", {"tiki": "POV travelling the route"}, {"tiki": "branch-to-branch travel"}, 4.5),
            ("full_body_action", "eye_level", "tracking_parallel", {"leo": "acting on the plan", "tiki": "above, guiding"}, {"leo": "running the chosen path", "tiki": "galloping overhead"}, 6.0),
            ("medium", "low_angle", "static", {"tiki": "with Leo at rest point", "muthu": "nearby on stones"}, {"tiki": "reporting back", "leo": "resting, happy"}, 5.5),
            ("wide_landscape", "eye_level", "crane_up", {"leo": "closing action", "tiki": "watching, waving"}, {"leo": "finishing moves", "tiki": "upright wave"}, 5.5),
            ("silhouette", "low_angle", "static", {"tiki": "silhouetted on branch at dusk"}, {"tiki": "settled, neckerchief catching last light"}, 4.5),
        ]
        for i, (st, ang, mv, pos, act, dur) in enumerate(specs, start=1):
            shots.append(WildHeartShot(
                scene_number=(i - 1) // 3 + 1, shot_number=i,
                shot_type=st, camera_angle=ang, camera_movement=mv,
                character_positions=pos, character_actions=act,
                start_pose={}, end_pose={}, environment=base_env,
                lighting="golden_hour_dusk" if i >= 8 else "dappled_forest",
                emotional_expressions={}, duration_seconds=dur,
                visual_prompt=(f"cinematic wildlife shot, {beat}: cinnamon-red squirrel Tiki with emerald-green neckerchief "
                               f"and golden lion cub Leo, natural fur detail, species-correct anatomy, 9:16 vertical, "
                               "documentary grade"),
                negative_prompt="cartoon, human clothing on animals (except Tiki neckerchief), plastic fur, text",
                seed=11100 + episode_number * 10 + i,
                animal_behavior_notes=f"{action}: species-natural movement, no anthropomorphic posing.",
            ))
        return shots

    def _generate_canopy_episode(self, episode_number: int, characters: Dict, previous_episode: Optional[Dict]) -> WildHeartEpisodePlan:
        shots = self._build_generic_friendship_shots(episode_number, characters, "Canopy & Clearing")
        return WildHeartEpisodePlan(
            episode_number=episode_number, title="Canopy & Clearing", series_arc="canopy_and_clearing",
            arc_stage="confident_guide", characters=characters,
            logline="Tiki and Leo trade worlds: canopy lessons for ground lessons.",
            theme="learning_each_others_world", emotional_beats=["curiosity", "trust", "growth"],
            shots=shots, total_duration=sum(s.duration_seconds for s in shots),
            hook=self._build_hook(episode_number), cliffhanger=self._build_cliffhanger(episode_number),
            continuity_notes=["Tiki emerald neckerchief always", "Leo golden cub always"],
            educational_moment=self._get_educational_moment(episode_number),
        )

    def _build_hook(self, episode_number: int) -> Dict:
        hooks = {
            1: {"visual_hook": "Tiny golden cub alone in huge clearing, squirrel watching from above",
                "audio_hook": "Forest goes quiet — cub's small whimper", "curiosity_gap": "Will the squirrel dare cross the grass?",
                "duration": 3.0},
            2: {"visual_hook": "Hawk shadow sweeps the clearing toward Leo",
                "audio_hook": "Chinnu's alarm chirps cut the silence", "curiosity_gap": "Can they hide in time?",
                "duration": 3.0},
        }
        return hooks.get(episode_number, {"visual_hook": "Friends in the forest", "audio_hook": "Natural forest sound",
                                          "curiosity_gap": "What happens next?", "duration": 3.0})

    def _build_cliffhanger(self, episode_number: int) -> str:
        cliffhangers = {
            1: "Leo runs to the pride; Tiki waves from her branch. Next: the hawk returns.",
            2: "Hidden under leaves, Chinnu spots the hawk circling again. Next: Muthu's one-sentence map.",
            3: "The stream path works — until Leo spots a butterfly. Next: decoy branches.",
        }
        return cliffhangers.get(episode_number, "The forest holds its breath. What comes next?")

    def _get_educational_moment(self, episode_number: int) -> str:
        facts = {
            1: "Squirrels descend trees head-first (reversible ankle joints) and use tails as balance rudders; lion cubs stay near the pride and orient by ear when separated.",
            2: "Sparrows mob hawks with alarm calls; small mammals freeze under cover when a raptor shadows passes.",
            3: "Tortoises are ectotherms that favour shaded stream banks to avoid overheating at midday.",
        }
        return facts.get(episode_number, "Every animal in this forest moves the way its species really moves.")


class WildHeartAnimalValidator:
    """Validates animal anatomy and behaviour accuracy (squirrel / lion cub / tortoise / sparrow)."""

    ANATOMY_CHECKS = {
        "squirrel": ["cinnamon-red fur", "emerald neckerchief", "bushy tail", "tufted ears",
                     "cream belly in medium shots", "head-first descent"],
        "lion": ["golden cub coat", "lighter muzzle", "tail tuft", "oversized cub paws",
                 "whisker spots", "amber eyes"],
        "tortoise": ["star-pattern shell", "domed shell", "slow head extension"],
        "sparrow": ["grey crown", "cheek spot", "small hooked bill"],
    }

    BEHAVIOR_CHECKS = {
        "squirrel": ["head-first descent", "tail balance", "darting pauses", "chattering alarm"],
        "lion": ["ear rotation listening", "cub pounce", "tail communication", "orientation listening"],
        "tortoise": ["shade seeking", "slow deliberate movement"],
        "sparrow": ["alarm chirping", "mobbing calls", "wing flicks"],
    }

    @classmethod
    def validate_animal_shot(cls, shot: WildHeartShot, species: str) -> Dict[str, Any]:
        defects = []
        prompt = shot.visual_prompt.lower()
        for marker in cls.ANATOMY_CHECKS.get(species, []):
            if marker.split()[0] not in prompt and "close" in shot.shot_type:
                defects.append({"type": "missing_anatomical_detail", "check": marker, "severity": "minor"})
        if shot.animal_behavior_notes:
            notes = shot.animal_behavior_notes.lower()
            if not any(b in notes for b in cls.BEHAVIOR_CHECKS.get(species, [])):
                defects.append({"type": "behavior_note_unaligned", "severity": "minor"})
        return {"passed": len(defects) == 0, "defects": defects}


class WildHeartShotValidator:
    """Validates wildlife cinematography shot variety."""

    REQUIRED_SHOT_TYPES = {
        "establishing_habitat": 1,
        "wide_landscape": 1,
        "full_body_action": 2,
        "close_up_face": 1,
        "pov_animal": 1,
    }

    @classmethod
    def validate_shot_plan(cls, shots: List[WildHeartShot]) -> Dict[str, Any]:
        defects = []
        shot_types = [s.shot_type for s in shots]
        for shot_type, min_count in cls.REQUIRED_SHOT_TYPES.items():
            if shot_types.count(shot_type) < min_count:
                defects.append({"type": "missing_shot_type", "shot_type": shot_type,
                                "required": min_count, "found": shot_types.count(shot_type),
                                "severity": "major" if shot_type in ["full_body_action", "pov_animal"] else "minor"})
        action_shots = [s for s in shots if s.character_actions and any(
            any(k in a.lower() for k in ["walk", "run", "pounce", "chase", "dart", "descend"])
            for a in s.character_actions.values())]
        if len(action_shots) < 2:
            defects.append({"type": "insufficient_animal_action", "found": len(action_shots),
                            "required": 2, "severity": "critical"})
        total = sum(s.duration_seconds for s in shots)
        if total < 45:
            defects.append({"type": "below_minimum_duration", "found": round(total, 1),
                            "required": 45, "severity": "critical"})
        return {"passed": len(defects) == 0, "defects": defects,
                "total_duration": round(total, 1),
                "shot_type_distribution": {t: shot_types.count(t) for t in set(shot_types)}}


def generate_wildheart_episode(
    settings: Settings,
    episode_number: int,
    series_bible: Dict[str, Any],
    previous_episode: Optional[Dict] = None,
) -> WildHeartEpisodePlan:
    """Generate a WildHeart Tales episode (Tiki the squirrel & Leo the golden cub)."""
    engine = WildHeartStoryEngine(settings)
    return engine.generate_episode_plan(episode_number, series_bible, previous_episode)
