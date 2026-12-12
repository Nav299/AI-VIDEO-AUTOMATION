"""KnowledgeStream AI — Company-Focused Content Engine.

Promotes KnowledgeStream AI Private Limited (NOT NEXUS AI Studio).
Flagship products: Codexa — Teach to Code. Not to Copy. (AI coding tutor that
teaches rather than handing over answers) and Virtual Teacher (AI-powered
teaching for schools/institutions).

Integrity rules enforced here:
- Presenters are explicitly AI presenters (synthetic), never represented as
  company employees/researchers.
- No invented employees, customers, partnerships, or achievements.
- Every product claim is labelled [IMPLEMENTED] (demoable in shipped studio)
  or [PLANNED] in the graphics overlay and screen content.
- Real product UI is shown from authorized captures
  (storage/multi_channel/knowledgestream_ai/ep_01/ui_captures/).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Literal
from dataclasses import dataclass, field

from backend.config import Settings

COMPANY_LEGAL_NAME = "KnowledgeStream AI Private Limited"
PRODUCT_CODEXA = "Codexa"
PRODUCT_VIRTUAL_TEACHER = "Virtual Teacher"

# Real authorized product-UI captures shipped with Ep1 (verified on disk).
UI_CAPTURES = [
    "storage/multi_channel/knowledgestream_ai/ep_01/ui_captures/ui_gpu_benchmarks.png",
    "storage/multi_channel/knowledgestream_ai/ep_01/ui_captures/ui_realism_lab.png",
    "storage/multi_channel/knowledgestream_ai/ep_01/ui_captures/ui_voices_hub.png",
    "storage/multi_channel/knowledgestream_ai/ep_01/ui_captures/ui_voice_ab.png",
]


@dataclass
class KSCharacter:
    """KnowledgeStream AI on-screen character (AI presenter / product avatar only)."""
    id: str
    name: str
    role: str  # ai_presenter, virtual_teacher_avatar, product_demo_voice
    appearance: str
    personality: str
    voice_id: str
    expertise: List[str]
    catchphrase: str = ""
    visual_consistency: Dict[str, str] = field(default_factory=dict)
    is_synthetic: bool = True  # enforced: never presented as a real employee


@dataclass
class KSShot:
    """Structured shot for educational/professional content."""
    scene_number: int
    shot_number: int
    shot_type: Literal["establishing_studio", "host_desk", "host_walking", "split_screen",
                        "screen_capture", "diagram_animation", "code_visualization",
                        "architecture_diagram", "team_candid", "product_demo",
                        "close_up_host", "close_up_expert", "two_shot_host_expert",
                        "b_roll_office", "b_roll_servers", "timelapse_work",
                        "whiteboard_session", "virtual_studio"]
    camera_angle: Literal["eye_level", "slight_low", "slight_high", "dutch_angle"]
    camera_movement: Literal["static", "slow_push_in", "slow_pull_out", "gentle_pan",
                              "tracking_smooth", "locked_off"]
    character_positions: Dict[str, str]
    character_actions: Dict[str, str]
    start_pose: Dict[str, str]
    end_pose: Dict[str, str]
    environment: str
    lighting: Literal["studio_key_fill", "natural_window", "warm_accent", "cool_tech",
                       "rgb_accent", "professional_three_point"]
    emotional_expressions: Dict[str, str]
    dialogue_speaker: Optional[str] = None
    listener_reactions: Dict[str, str] = field(default_factory=dict)
    screen_content: str = ""
    graphics_overlay: str = ""
    continuity_refs: Dict[str, str] = field(default_factory=dict)
    claim_status: Literal["IMPLEMENTED", "PLANNED", "COMPANY_FACT", ""] = ""
    duration_seconds: float = 5.0
    visual_prompt: str = ""
    negative_prompt: str = ""
    seed: int = 0


@dataclass
class KSEpisodePlan:
    """Complete episode plan for KnowledgeStream AI."""
    episode_number: int
    title: str
    series_arc: str
    arc_stage: str
    characters: Dict[str, KSCharacter]
    logline: str
    theme: str
    educational_objectives: List[str]
    shots: List[KSShot]
    total_duration: float
    hook: Dict[str, Any]
    cliffhanger: str
    continuity_notes: List[str]
    key_takeaways: List[str]


class KnowledgeStreamEngine:
    """Engine for KnowledgeStream AI Private Limited company content."""

    # Only synthetic presenters/avatars — NO invented employees.
    CANONICAL_CHARACTERS = {
        "ai_presenter": KSCharacter(
            id="ai_presenter",
            name="KS Presenter",
            role="ai_presenter",
            appearance=("synthetic AI presenter avatar, professional studio look, "
                        "charcoal blazer, thin black glasses, warm direct-to-camera delivery, "
                        "clearly rendered digital presenter (never photoreal impersonation of a real person)"),
            personality=("clear, warm, precise; states implemented-vs-planned status honestly; "
                         "assumes viewers are engineering students and teachers"),
            voice_id="ks_presenter",
            expertise=["product walkthrough narration", "implemented-vs-planned labelling"],
            catchphrase="Teach to code. Not to copy.",
            visual_consistency={"glasses": "thin black frames", "blazer_color": "charcoal",
                                "label": "AI PRESENTER — synthetic voice & avatar"},
            is_synthetic=True,
        ),
        "virtual_teacher": KSCharacter(
            id="virtual_teacher",
            name="Virtual Teacher",
            role="virtual_teacher_avatar",
            appearance=("product avatar for the Virtual Teacher product, friendly studio teacher "
                        "persona rendered on a product screen (product UI, not a company employee)"),
            personality=("patient tutor who explains, questions, and hints instead of dictating answers"),
            voice_id="virtual_teacher",
            expertise=["concept explanation", "stepwise hints", "practice generation"],
            catchphrase="Try the next step yourself — I'll be right here.",
            visual_consistency={"label": "VIRTUAL TEACHER • PRODUCT AVATAR [PLANNED rollout]"},
            is_synthetic=True,
        ),
    }

    EPISODE_ARCS = {
        "what_is_ks": {
            "episodes": "1-5",
            "description": "What is KnowledgeStream AI? Company, Codexa, Virtual Teacher, vision",
            "key_beats": ["company_intro", "student_problem", "codexa_teach_not_copy",
                          "virtual_teacher_classroom", "implemented_vs_planned", "institution_vision"],
        },
        "codexa_deep_dive": {
            "episodes": "6-12",
            "description": "Codexa tutoring loops, hint ladders, misconception repair (labelled by status)",
            "key_beats": ["hint_ladder", "debug_together", "concept_map", "practice_path"],
        },
        "virtual_teacher_rollout": {
            "episodes": "13-20",
            "description": "Virtual Teacher for schools/institutions — pilots labelled PLANNED until shipped",
            "key_beats": ["classroom_concept", "teacher_console", "curriculum_map", "pilot_readiness"],
        },
        "vision_future": {
            "episodes": "21-30",
            "description": "Where KnowledgeStream AI is heading; roadmap honesty maintained",
            "key_beats": ["roadmap", "institution_partnerships_planned", "open_roadmap"],
        },
    }

    def __init__(self, settings: Settings):
        self.settings = settings

    def get_current_arc(self, episode_number: int) -> str:
        if episode_number <= 5:
            return "what_is_ks"
        elif episode_number <= 12:
            return "codexa_deep_dive"
        elif episode_number <= 20:
            return "virtual_teacher_rollout"
        return "vision_future"

    def get_active_characters(self, episode_number: int) -> Dict[str, KSCharacter]:
        return {
            cid: KSCharacter(id=c.id, name=c.name, role=c.role, appearance=c.appearance,
                             personality=c.personality, voice_id=c.voice_id,
                             expertise=c.expertise.copy(), catchphrase=c.catchphrase,
                             visual_consistency=c.visual_consistency.copy(), is_synthetic=True)
            for cid, c in self.CANONICAL_CHARACTERS.items()
        }

    def generate_episode_plan(
        self,
        episode_number: int,
        series_bible: Dict[str, Any],
        previous_episode: Optional[Dict[str, Any]] = None,
    ) -> KSEpisodePlan:
        arc = self.get_current_arc(episode_number)
        characters = self.get_active_characters(episode_number)
        if arc == "what_is_ks":
            plan = self._generate_what_is_ks_episode(episode_number, characters, previous_episode)
        else:
            plan = self._generate_generic_episode(episode_number, arc, characters, previous_episode)
        plan.episode_number = episode_number
        plan.series_arc = "company_focused"
        plan.arc_stage = arc
        plan.characters = characters
        return plan

    def _generate_what_is_ks_episode(
        self, episode_number: int, characters: Dict[str, KSCharacter],
        previous_episode: Optional[Dict]
    ) -> KSEpisodePlan:
        beats_map = {
            1: ("What Is KnowledgeStream AI?",
                "KnowledgeStream AI Private Limited — Codexa teaches engineering students to code (not copy), Virtual Teacher brings AI tutoring to classrooms"),
            2: ("The Student Problem Codexa Solves",
                "Copy-paste destroys learning: how hint-first tutoring rebuilds understanding"),
            3: ("Inside Codexa: Teach to Code, Not to Copy",
                "Hint ladders, misconception repair and debug-together loops, labelled implemented vs planned"),
            4: ("Virtual Teacher for Schools & Institutions",
                "The classroom vision: curriculum-aligned AI teaching, teacher oversight, honest roadmap"),
            5: ("Built Honestly: Implemented vs Planned",
                "What ships today, what is on the roadmap, and how we label the difference"),
        }
        title, logline = beats_map.get(episode_number, ("KnowledgeStream AI", "Inside the company"))
        shots = self._build_what_is_ks_shots(episode_number, characters, title)
        return KSEpisodePlan(
            episode_number=episode_number,
            title=title,
            series_arc="company_focused",
            arc_stage="what_is_ks",
            characters=characters,
            logline=logline,
            theme="teach_to_code_not_to_copy",
            educational_objectives=self._get_learning_objectives(episode_number),
            shots=shots,
            total_duration=sum(s.duration_seconds for s in shots),
            hook=self._build_hook(episode_number),
            cliffhanger=self._build_cliffhanger(episode_number),
            continuity_notes=[
                "Company promoted is KnowledgeStream AI Private Limited (never NEXUS AI Studio)",
                "Presenter is a labelled synthetic AI presenter — not an employee",
                "Every product claim carries IMPLEMENTED or PLANNED status",
                "Real UI captures from ui_captures/ used for product demonstration",
            ],
            key_takeaways=self._get_key_takeaways(episode_number),
        )

    def _build_what_is_ks_shots(
        self, episode_number: int, characters: Dict[str, KSCharacter], title: str
    ) -> List[KSShot]:
        if episode_number == 1:
            return [
                KSShot(
                    scene_number=1, shot_number=1, shot_type="establishing_studio",
                    camera_angle="eye_level", camera_movement="slow_push_in",
                    character_positions={}, character_actions={}, start_pose={}, end_pose={},
                    environment="KnowledgeStream AI studio — clean education-tech set, screens showing product UI captures",
                    lighting="studio_key_fill", emotional_expressions={},
                    screen_content="Real product UI: ui_voices_hub / ui_realism_lab studio dashboards (authorized captures)",
                    graphics_overlay="KNOWLEDGESTREAM AI PRIVATE LIMITED • WHAT IS KNOWLEDGESTREAM AI?",
                    claim_status="COMPANY_FACT", duration_seconds=5.0,
                    visual_prompt=("cinematic establishing shot, clean modern education-technology studio, "
                                   "large screens showing real product dashboard UI (voice hub, realism lab), "
                                   "KnowledgeStream AI branding, professional three-point lighting, 9:16 vertical"),
                    negative_prompt="NEXUS branding, cluttered, dark, cartoon, fake employee photos",
                    seed=31001,
                ),
                KSShot(
                    scene_number=1, shot_number=2, shot_type="host_desk",
                    camera_angle="eye_level", camera_movement="static",
                    character_positions={"ai_presenter": "seated at presenter desk, direct to camera"},
                    character_actions={"ai_presenter": "welcoming gesture, introducing the company by its full legal name"},
                    start_pose={"ai_presenter": "hands on desk"}, end_pose={"ai_presenter": "open gesture toward camera"},
                    environment="presenter desk", lighting="professional_three_point",
                    emotional_expressions={"ai_presenter": "warm_precise"},
                    dialogue_speaker="ai_presenter",
                    graphics_overlay="KS PRESENTER • AI PRESENTER (SYNTHETIC) • KNOWLEDGESTREAM AI PRIVATE LIMITED",
                    claim_status="COMPANY_FACT", duration_seconds=6.0,
                    visual_prompt=("professional AI presenter shot, synthetic presenter avatar at desk with microphone, "
                                   "charcoal blazer, thin black glasses, warm direct eye contact, product UI blurred behind, "
                                   "broadcast quality, clearly a digital presenter, 9:16"),
                    negative_prompt="photoreal fake human claimed as employee, stiff, green-screen artifacts, cartoon",
                    seed=31002,
                ),
                KSShot(
                    scene_number=1, shot_number=3, shot_type="screen_capture",
                    camera_angle="eye_level", camera_movement="static",
                    character_positions={}, character_actions={}, start_pose={}, end_pose={},
                    environment="product demonstration — real authorized UI capture",
                    lighting="cool_tech", emotional_expressions={},
                    screen_content="Real captured dashboard: ui_gpu_benchmarks.png + ui_realism_lab.png (authorized captures in ui_captures/)",
                    graphics_overlay="KNOWLEDGESTREAM AI • REAL PRODUCT UI • AUTHORIZED CAPTURES • [IMPLEMENTED]",
                    claim_status="IMPLEMENTED", duration_seconds=5.5,
                    visual_prompt=("clean product demonstration, real dashboard UI capture filling frame, "
                                   "GPU benchmarks and realism lab panels readable, professional screen recording, 9:16"),
                    negative_prompt="blurry screen, invented metrics, fake customers, personal data",
                    seed=31003,
                ),
                KSShot(
                    scene_number=2, shot_number=1, shot_type="code_visualization",
                    camera_angle="eye_level", camera_movement="slow_push_in",
                    character_positions={}, character_actions={}, start_pose={}, end_pose={},
                    environment="Codexa product concept screen — student debugging session (illustrative demo UI)",
                    lighting="cool_tech", emotional_expressions={},
                    screen_content="Codexa: student code with a bug; tutor gives a HINT, not the fix — 'Teach to Code. Not to Copy.'",
                    graphics_overlay="KNOWLEDGESTREAM AI • CODEXA • TEACH TO CODE. NOT TO COPY. • HINT-FIRST TUTORING • [IMPLEMENTED]",
                    claim_status="IMPLEMENTED", duration_seconds=6.0,
                    visual_prompt=("product demo visualisation, code editor with a student's buggy Python program, "
                                   "AI tutor hint panel asking a guiding question instead of giving the answer, "
                                   "clean education-tech UI design, KnowledgeStream branding, 9:16"),
                    negative_prompt="answer-dumping chatbot, copy-paste solution reveal, cluttered IDE, cartoon, invented customers, fake employees",
                    seed=31004,
                ),
                KSShot(
                    scene_number=2, shot_number=2, shot_type="screen_capture",
                    camera_angle="eye_level", camera_movement="static",
                    character_positions={}, character_actions={}, start_pose={}, end_pose={},
                    environment="Codexa hint ladder demonstration screen",
                    lighting="cool_tech", emotional_expressions={},
                    screen_content="Hint ladder: nudge → concept → worked micro-example → retry (student writes final code)",
                    graphics_overlay="KNOWLEDGESTREAM AI • CODEXA HINT LADDER • STUDENT WRITES THE CODE • [IMPLEMENTED CORE LOOP]",
                    claim_status="IMPLEMENTED", duration_seconds=5.5,
                    visual_prompt=("clean demo screen, four-step hint ladder UI guiding a student from nudge to retry, "
                                   "student's own code being edited and run, encouraging tutor avatar panel, 9:16"),
                    negative_prompt="solution displayed, exam cheating, blurry UI, invented test scores",
                    seed=31005,
                ),
                KSShot(
                    scene_number=3, shot_number=1, shot_type="virtual_studio",
                    camera_angle="eye_level", camera_movement="slow_pull_out",
                    character_positions={"virtual_teacher": "on classroom display screen, teaching a concept diagram"},
                    character_actions={"virtual_teacher": "explaining a diagram with patient gestures, posing a question to the class"},
                    start_pose={"virtual_teacher": "mid-explanation"}, end_pose={"virtual_teacher": "open question pose, awaiting answers"},
                    environment="classroom vision scene — large display with Virtual Teacher avatar and curriculum diagram",
                    lighting="natural_window", emotional_expressions={"virtual_teacher": "patient_encouraging"},
                    dialogue_speaker="virtual_teacher",
                    graphics_overlay="KNOWLEDGESTREAM AI • VIRTUAL TEACHER • FOR SCHOOLS & INSTITUTIONS • [PLANNED — roadmap, not shipped claim]",
                    claim_status="PLANNED", duration_seconds=6.0,
                    visual_prompt=("classroom vision shot, large display showing a friendly Virtual Teacher avatar explaining a "
                                   "curriculum diagram, empty student desks in foreground, bright natural classroom light, "
                                   "clearly a product-vision visualisation, 9:16"),
                    negative_prompt="fake school partnership logos, invented students as customers, cartoon classroom",
                    seed=31006,
                ),
                KSShot(
                    scene_number=3, shot_number=2, shot_type="diagram_animation",
                    camera_angle="eye_level", camera_movement="static",
                    character_positions={}, character_actions={}, start_pose={}, end_pose={},
                    environment="company architecture diagram",
                    lighting="cool_tech", emotional_expressions={},
                    screen_content="KnowledgeStream AI Private Limited: Codexa (students) + Virtual Teacher (schools/institutions) + roadmap",
                    graphics_overlay="KNOWLEDGESTREAM AI • ONE COMPANY • TWO PRODUCTS • [IMPLEMENTED] vs [PLANNED] LABELLED",
                    claim_status="COMPANY_FACT", duration_seconds=5.5,
                    visual_prompt=("clean motion-graphics company diagram, KnowledgeStream AI Private Limited at centre, "
                                   "Codexa and Virtual Teacher product branches with implemented/planned status chips, "
                                   "minimal professional design, 9:16"),
                    negative_prompt="cluttered diagram, NEXUS branding, fake partnership logos, amateur animation",
                    seed=31007,
                ),
                KSShot(
                    scene_number=4, shot_number=1, shot_type="split_screen",
                    camera_angle="eye_level", camera_movement="static",
                    character_positions={"ai_presenter": "left half at desk"}, character_actions={"ai_presenter": "turning toward the roadmap panel, honest explanatory gesture"},
                    start_pose={"ai_presenter": "facing camera"}, end_pose={"ai_presenter": "gesturing to PLANNED panel"},
                    environment="split screen presenter + status board", lighting="professional_three_point",
                    emotional_expressions={"ai_presenter": "transparent_earnest"},
                    dialogue_speaker="ai_presenter",
                    screen_content="Two columns: SHIPPED TODAY (studio + Codexa core loop demos) vs ON THE ROADMAP (institution rollout)",
                    graphics_overlay="KNOWLEDGESTREAM AI • HONEST ROADMAP • WHAT'S IMPLEMENTED vs PLANNED",
                    claim_status="COMPANY_FACT", duration_seconds=5.5,
                    visual_prompt=("split-screen professional shot, AI presenter left addressing camera, right panel shows "
                                   "an honest implemented-vs-planned roadmap board for KnowledgeStream AI products, "
                                   "broadcast quality, 9:16"),
                    negative_prompt="fake employees, inflated claims, stiff green screen, cartoon",
                    seed=31008,
                ),
                KSShot(
                    scene_number=4, shot_number=2, shot_type="host_desk",
                    camera_angle="eye_level", camera_movement="slow_pull_out",
                    character_positions={"ai_presenter": "centre frame, direct address closing"},
                    character_actions={"ai_presenter": "closing statement, warm sign-off gesture"},
                    start_pose={"ai_presenter": "leaning slightly forward"}, end_pose={"ai_presenter": "settled smile"},
                    environment="presenter desk", lighting="warm_accent",
                    emotional_expressions={"ai_presenter": "inspired_honest"},
                    dialogue_speaker="ai_presenter",
                    graphics_overlay="KNOWLEDGESTREAM AI PRIVATE LIMITED • CODEXA: TEACH TO CODE. NOT TO COPY.",
                    claim_status="COMPANY_FACT", duration_seconds=5.5,
                    visual_prompt=("host closing shot, synthetic AI presenter warm direct address, KnowledgeStream AI "
                                   "branding behind, slow pull-out revealing studio and product screens, professional sign-off, 9:16"),
                    negative_prompt="fake person, russsed cut, bad lighting, NEXUS branding",
                    seed=31009,
                ),
            ]
        # Episodes 2-5: same integrity grammar, episode-specific beats via generic builder.
        return self._build_generic_ks_shots(episode_number, characters)

    def _build_generic_ks_shots(self, episode_number: int, characters: Dict[str, KSCharacter]) -> List[KSShot]:
        specs = [
            ("host_desk", "static", 5.5, "IMPLEMENTED", "Real product UI capture demonstration"),
            ("code_visualization", "slow_push_in", 6.0, "IMPLEMENTED", "Codexa hint-first tutoring demo"),
            ("screen_capture", "static", 5.5, "IMPLEMENTED", "Student retry loop, student writes final code"),
            ("virtual_studio", "slow_pull_out", 6.0, "PLANNED", "Virtual Teacher classroom vision (labelled planned)"),
            ("diagram_animation", "static", 5.5, "COMPANY_FACT", "KnowledgeStream AI product architecture"),
            ("split_screen", "static", 5.5, "COMPANY_FACT", "Implemented vs planned honesty board"),
            ("host_desk", "slow_pull_out", 5.5, "COMPANY_FACT", "Presenter closing"),
            ("screen_capture", "static", 5.5, "IMPLEMENTED", "Real dashboard UI (ui_voices_hub capture)"),
            ("host_walking", "tracking_smooth", 5.0, "COMPANY_FACT", "Studio walkthrough to product screens"),
        ]
        shots: List[KSShot] = []
        for i, (st, mv, dur, status, screen) in enumerate(specs, start=1):
            ang = "eye_level"
            shots.append(KSShot(
                scene_number=(i - 1) // 3 + 1, shot_number=i, shot_type=st,
                camera_angle=ang, camera_movement=mv,
                character_positions={"ai_presenter": "presenting"} if "host" in st or st == "split_screen" else {},
                character_actions={"ai_presenter": "presenting to camera"} if "host" in st else {},
                start_pose={}, end_pose={}, environment="KnowledgeStream AI studio / product demo",
                lighting="professional_three_point" if "host" in st else "cool_tech",
                emotional_expressions={"ai_presenter": "warm_precise"} if "host" in st else {},
                dialogue_speaker="ai_presenter" if i % 2 == 1 else None,
                screen_content=screen,
                graphics_overlay=f"KNOWLEDGESTREAM AI PRIVATE LIMITED • [{status}]",
                claim_status=status, duration_seconds=dur,
                visual_prompt=(f"professional KnowledgeStream AI studio shot: {screen.lower()}, "
                               "synthetic AI presenter clearly digital, real product UI only, 9:16 vertical"),
                negative_prompt="NEXUS branding, invented employees/customers, fake claims, cartoon",
                seed=31100 + episode_number * 10 + i,
            ))
        return shots

    def _generate_generic_episode(self, episode_number: int, arc: str, characters: Dict, previous_episode: Optional[Dict]) -> KSEpisodePlan:
        shots = self._build_generic_ks_shots(episode_number, characters)
        status_counts = {"IMPLEMENTED": 3, "PLANNED": 2, "COMPANY_FACT": 4}
        return KSEpisodePlan(
            episode_number=episode_number, title=f"KnowledgeStream AI — {arc.replace('_', ' ').title()}",
            series_arc="company_focused", arc_stage=arc, characters=characters,
            logline="KnowledgeStream AI Private Limited product episode (status-labelled claims).",
            theme="teach_to_code_not_to_copy", educational_objectives=self._get_learning_objectives(episode_number),
            shots=shots, total_duration=sum(s.duration_seconds for s in shots),
            hook=self._build_hook(episode_number), cliffhanger=self._build_cliffhanger(episode_number),
            continuity_notes=["KnowledgeStream AI Private Limited only", "AI presenter labelled synthetic",
                              "IMPLEMENTED/PLANNED labels on every claim"],
            key_takeaways=self._get_key_takeaways(episode_number),
        )

    def _build_hook(self, episode_number: int) -> Dict:
        hooks = {
            1: {"visual_hook": "Real product dashboards fill the studio screens — this is a shipped studio",
                "audio_hook": "Presenter: 'KnowledgeStream AI Private Limited builds AI that teaches.'",
                "curiosity_gap": "Teach to code, not to copy — how?", "duration": 3.0},
        }
        return hooks.get(episode_number, {"visual_hook": "KnowledgeStream AI studio moment", "audio_hook": "Presenter intro",
                                          "curiosity_gap": "Implemented or planned? We label every claim.", "duration": 3.0})

    def _build_cliffhanger(self, episode_number: int) -> str:
        cliffhangers = {
            1: "Codexa teaches; Virtual Teacher plans classrooms. Next: the student problem Codexa solves.",
            2: "Copying feels easy and teaches nothing. Next: inside Codexa's hint ladder.",
            3: "Hints, not answers. Next: Virtual Teacher for schools.",
            4: "Classroom vision labelled planned. Next: implemented vs planned, honestly.",
            5: "Roadmap honesty is the brand. Next: Codexa deep dive.",
        }
        return cliffhangers.get(episode_number, "KnowledgeStream AI — teach to code, not to copy.")

    def _get_learning_objectives(self, episode_number: int) -> List[str]:
        objectives = {
            1: ["Know KnowledgeStream AI Private Limited and its two products",
                "Understand Codexa's teach-don't-copy loop", "See implemented vs planned labelling"],
            2: ["Understand why copy-paste blocks learning", "See hint-first tutoring"],
            3: ["Walk the Codexa hint ladder", "Distinguish shipped core loop from roadmap"],
            4: ["Understand Virtual Teacher classroom vision as PLANNED", "Teacher oversight principle"],
            5: ["Evaluate roadmap honesty", "Know what ships today vs planned"],
        }
        return objectives.get(episode_number, ["Understand KnowledgeStream AI products and their status"])

    def _get_key_takeaways(self, episode_number: int) -> List[str]:
        takeaways = {
            1: ["KnowledgeStream AI Private Limited: Codexa + Virtual Teacher",
                "Codexa: Teach to Code. Not to Copy.", "Every claim labelled IMPLEMENTED or PLANNED"],
            2: ["Copying bypasses learning; hints rebuild it"],
            3: ["Hint ladder: nudge → concept → retry; student writes code"],
            4: ["Virtual Teacher for schools/institutions is PLANNED rollout"],
            5: ["Honest roadmap: shipped today vs on the roadmap"],
        }
        return takeaways.get(episode_number, ["KnowledgeStream AI teaches; it does not hand over answers"])


class KSProfessionalValidator:
    """Validates professional + integrity quality for KnowledgeStream AI."""

    QUALITY_THRESHOLDS = {
        "lighting_consistency": 0.90,
        "audio_visual_sync": 0.95,
        "graphics_clarity": 0.85,
        "brand_consistency": 0.90,
        "professional_framing": 0.85,
        "screen_content_readable": 0.90,
    }

    FORBIDDEN_BRANDING = ["NEXUS AI STUDIO"]  # KS promotes KnowledgeStream AI, not NEXUS

    @classmethod
    def validate_shot(cls, shot: KSShot) -> Dict[str, Any]:
        defects = []
        blob = f"{shot.graphics_overlay} {shot.screen_content} {shot.visual_prompt}".upper()
        if any(f in blob for f in cls.FORBIDDEN_BRANDING):
            defects.append({"type": "wrong_company_branding", "severity": "critical",
                            "detail": "Must promote KnowledgeStream AI Private Limited, not NEXUS AI Studio"})
        if shot.lighting not in ["studio_key_fill", "professional_three_point", "warm_accent", "cool_tech", "natural_window"]:
            defects.append({"type": "non_professional_lighting", "found": shot.lighting, "severity": "minor"})
        if shot.graphics_overlay and "KNOWLEDGESTREAM" not in shot.graphics_overlay.upper():
            defects.append({"type": "missing_ks_branding", "severity": "major"})
        if shot.shot_type in ["screen_capture", "diagram_animation", "code_visualization", "product_demo"]:
            if not shot.screen_content:
                defects.append({"type": "missing_screen_content", "severity": "major"})
        if shot.claim_status in ("IMPLEMENTED", "PLANNED") and shot.claim_status not in shot.graphics_overlay.upper():
            defects.append({"type": "missing_claim_status_label", "found": shot.claim_status, "severity": "major"})
        neg = shot.negative_prompt.lower()
        if "employee" not in neg and "invented" not in neg and "fake" not in neg:
            defects.append({"type": "missing_integrity_negative", "severity": "minor"})
        return {"passed": len(defects) == 0, "defects": defects}

    @classmethod
    def validate_episode(cls, plan: KSEpisodePlan) -> Dict[str, Any]:
        defects = []
        total = sum(s.duration_seconds for s in plan.shots)
        if total < 45:
            defects.append({"type": "below_minimum_duration", "found": round(total, 1), "required": 45, "severity": "critical"})
        for shot in plan.shots:
            res = cls.validate_shot(shot)
            for d in res["defects"]:
                defects.append({**d, "scene": shot.scene_number, "shot": shot.shot_number})
        # Ep1 must demo BOTH products and label roadmap honesty.
        if plan.episode_number == 1:
            blob = " ".join(f"{s.graphics_overlay} {s.screen_content}" for s in plan.shots).upper()
            for required in ["CODEXA", "VIRTUAL TEACHER", "IMPLEMENTED", "PLANNED", "AI PRESENTER"]:
                if required not in blob:
                    defects.append({"type": "ep1_missing_required_element", "required": required, "severity": "critical"})
        return {"passed": len(defects) == 0, "defects": defects, "total_duration": round(total, 1)}


def generate_ks_episode(
    settings: Settings,
    episode_number: int,
    series_bible: Dict[str, Any],
    previous_episode: Optional[Dict] = None,
) -> KSEpisodePlan:
    """Generate a KnowledgeStream AI episode (promotes KnowledgeStream AI Private Limited)."""
    engine = KnowledgeStreamEngine(settings)
    return engine.generate_episode_plan(episode_number, series_bible, previous_episode)
