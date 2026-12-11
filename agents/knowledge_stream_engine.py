"""KnowledgeStream AI — Company-Focused Content Engine for NEXUS AI Studio.

Implements educational content about NEXUS AI Studio as a company - its mission, technology,
team, innovations, and vision. Professional presentation style with host and expert characters.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Literal
from dataclasses import dataclass, field, asdict

from backend.config import Settings


@dataclass
class KSCharacter:
    """Canonical KnowledgeStream AI character definition."""
    id: str
    name: str
    role: str  # host, engineer, researcher, founder, designer
    appearance: str
    personality: str
    voice_id: str
    expertise: List[str]
    catchphrase: str = ""
    visual_consistency: Dict[str, str] = field(default_factory=dict)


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
    screen_content: str = ""  # What's on screens/displays
    graphics_overlay: str = ""  # Lower thirds, diagrams, code snippets
    continuity_refs: Dict[str, str] = field(default_factory=dict)
    duration_seconds: float = 5.0
    visual_prompt: str = ""
    negative_prompt: str = ""
    seed: int = 0


@dataclass
class KSEpisodePlan:
    """Complete episode plan for KnowledgeStream AI."""
    episode_number: int
    title: str
    series_arc: str  # company_focused
    arc_stage: str   # what_is_ks, technology_deep_dive, team_spotlight, vision_future
    characters: Dict[str, KSCharacter]
    logline: str
    theme: str
    educational_objectives: List[str]
    shots: List[KSShot]
    total_duration: float
    hook: Dict[str, Any]
    cliffhanger: str  # Call to action / next episode tease
    continuity_notes: List[str]
    key_takeaways: List[str]


class KnowledgeStreamEngine:
    """Engine for generating KnowledgeStream AI company-focused episodes."""

    # Canonical characters for KS
    CANONICAL_CHARACTERS = {
        "alex": KSCharacter(
            id="alex",
            name="Alex Chen",
            role="host",
            appearance=("professional Asian-American, early 30s, modern glasses, "
                       "sharp casual blazer over quality t-shirt, confident posture, "
                       "warm approachable energy, microphone headset"),
            personality=("curious, articulate, bridges technical and accessible, "
                        "genuine enthusiasm for AI, asks the questions viewers have"),
            voice_id="host_professional",
            expertise=["AI communication", "product storytelling", "audience connection"],
            catchphrase="Let's dive into the code behind the magic.",
            visual_consistency={
                "glasses": "thin black frames",
                "blazer_color": "charcoal or navy",
                "headset": "professional wireless",
                "desk_setup": "dual monitors, mechanical keyboard, plants",
            },
        ),
        "maya": KSCharacter(
            id="maya",
            name="Maya Patel",
            role="lead_engineer",
            appearance=("Indian-American, late 20s, practical ponytail, "
                       "comfortable hoodie or startup swag, multiple monitors "
                       "reflected in glasses, mechanical keyboard enthusiast"),
            personality=("deep technical expertise, explains complex simply, "
                        "passionate about clean code, pragmatic not dogmatic"),
            voice_id="expert_female",
            expertise=["distributed systems", "ML pipelines", "GPU optimization",
                      "Wan2.2/RealVisXL integration", "Kaggle workflows"],
            catchphrase="It's not magic. It's just math we haven't explained yet.",
            visual_consistency={
                "hair": "high ponytail",
                "glasses": "slightly thicker frames",
                "attire": "startup hoodie or comfortable tee",
                "desk": "triple monitor, RGB keyboard, rubber duck",
            },
        ),
        "dr_chen": KSCharacter(
            id="dr_chen",
            name="Dr. Sarah Chen",
            role="ai_researcher",
            appearance=("Chinese-American, early 40s, elegant professional, "
                       "subtle jewelry, thoughtful expression, lab coat or cardigan"),
            personality=("rigorous, visionary, ethical AI advocate, "
                        "connects research to real-world impact"),
            voice_id="expert_female_warm",
            expertise=["generative video models", "diffusion transformers",
                      "consistency models", "temporal coherence", "evaluation metrics"],
            catchphrase="The model is only as good as its evaluation.",
            visual_consistency={
                "attire": "lab coat over blouse or cardigan",
                "environment": "research bench with papers, GPU cluster visible",
            },
        ),
        "jordan": KSCharacter(
            id="jordan",
            name="Jordan Rivera",
            role="creative_director",
            appearance=("Latino, early 30s, creative professional style, "
                       "designer glasses, artistic tattoos visible at wrist, "
                       "expressive hands when talking"),
            personality=("visual storyteller, champions creative AI as tool not replacement, "
                        "bridges art and technology, advocates for artists"),
            voice_id="creative_male",
            expertise=["cinematic language", "visual storytelling", "character design",
                      "shot composition", "creative workflows"],
            catchphrase="AI doesn't replace creativity. It amplifies it.",
            visual_consistency={
                "glasses": "designer frames",
                "attire": "creative professional - layers, textures",
                "tools": "tablet, color swatches, storyboard sketches",
            },
        ),
        "founder": KSCharacter(
            id="founder",
            name="Dr. Arjun Krishnan",
            role="founder_ceo",
            appearance=("Indian, early 40s, visionary leader presence, "
                       "well-groomed beard, thoughtful eyes, professional modern"),
            personality=("mission-driven, transparent about challenges, "
                        "technical depth with business clarity, values team above all"),
            voice_id="leader_male",
            expertise=["AI company building", "zero-cost infrastructure",
                      "creative AI ethics", "open source strategy"],
            catchphrase="We build in public. We learn in public. We grow together.",
            visual_consistency={
                "attire": "smart casual - quality polo or button-down",
                "environment": "office with whiteboard, team photos, mission statement",
            },
        ),
    }

    # Episode arcs for company-focused content
    EPISODE_ARCS = {
        "what_is_ks": {
            "episodes": "1-5",
            "description": "What is NEXUS AI Studio? Mission, origin, philosophy",
            "key_beats": ["origin_story", "mission_vision", "zero_cost_philosophy",
                         "four_channels_strategy", "community_approach"],
        },
        "technology_deep_dive": {
            "episodes": "6-12",
            "description": "Technical architecture, models, pipelines, innovations",
            "key_beats": ["creative_pipeline_overview", "wan22_realvisxl", "character_consistency",
                         "voice_synthesis", "realism_inspection", "kaggle_gpu_workflow",
                         "scheduler_automation", "multi_channel_architecture"],
        },
        "team_spotlight": {
            "episodes": "13-20",
            "description": "Meet the team, their roles, passion projects",
            "key_beats": ["meet_alex", "meet_maya", "meet_dr_chen", "meet_jordan",
                         "meet_founder", "day_in_life_engineer", "day_in_life_creative",
                         "hackathon_culture", "open_source_contributions"],
        },
        "vision_future": {
            "episodes": "21-30",
            "description": "Where NEXUS is going, upcoming features, community roadmap",
            "key_beats": ["multi_language", "interactive_content", "creator_tools",
                         "educational_partnerships", "open_source_roadmap",
                         "sustainability_model", "community_governance", "10_year_vision"],
        },
    }

    def __init__(self, settings: Settings):
        self.settings = settings

    def get_current_arc(self, episode_number: int) -> str:
        if episode_number <= 5:
            return "what_is_ks"
        elif episode_number <= 12:
            return "technology_deep_dive"
        elif episode_number <= 20:
            return "team_spotlight"
        else:
            return "vision_future"

    def get_active_characters(self, episode_number: int) -> Dict[str, KSCharacter]:
        """Get characters for this episode."""
        arc = self.get_current_arc(episode_number)
        characters = {}
        for char_id, char in self.CANONICAL_CHARACTERS.items():
            char_copy = KSCharacter(
                id=char.id, name=char.name, role=char.role,
                appearance=char.appearance, personality=char.personality,
                voice_id=char.voice_id, expertise=char.expertise.copy(),
                catchphrase=char.catchphrase, visual_consistency=char.visual_consistency.copy(),
            )
            characters[char_id] = char_copy
        return characters

    def generate_episode_plan(
        self,
        episode_number: int,
        series_bible: Dict[str, Any],
        previous_episode: Optional[Dict[str, Any]] = None,
    ) -> KSEpisodePlan:
        """Generate a KnowledgeStream AI episode plan."""
        arc = self.get_current_arc(episode_number)
        characters = self.get_active_characters(episode_number)

        if arc == "what_is_ks":
            plan = self._generate_what_is_ks_episode(episode_number, characters, previous_episode)
        elif arc == "technology_deep_dive":
            plan = self._generate_tech_episode(episode_number, characters, previous_episode)
        elif arc == "team_spotlight":
            plan = self._generate_team_episode(episode_number, characters, previous_episode)
        else:
            plan = self._generate_vision_episode(episode_number, characters, previous_episode)

        plan.episode_number = episode_number
        plan.series_arc = "company_focused"
        plan.arc_stage = arc
        plan.characters = characters

        return plan

    def _generate_what_is_ks_episode(
        self, episode_number: int, characters: Dict[str, KSCharacter],
        previous_episode: Optional[Dict]
    ) -> KSEpisodePlan:
        """Generate 'What Is NEXUS AI Studio?' episodes."""
        beats_map = {
            1: ("What Is NEXUS AI Studio?", "Origin story: from Kaggle notebooks to 4-channel creative studio"),
            2: ("Our Mission: Creative Intelligence for All", "Why we build: democratizing cinematic AI storytelling"),
            3: ("Zero Cost, Zero Compromise", "How we produce cinema-quality on free Kaggle GPUs"),
            4: ("Four Channels, One Vision", "NEXUS Cinema, WildHeart Tales, KnowledgeStream AI, Origins Uncovered"),
            5: ("Building in Public", "Our community-first approach, open source, transparency"),
        }

        title, logline = beats_map.get(episode_number, ("NEXUS AI Studio", "Inside the studio"))

        shots = self._build_what_is_ks_shots(episode_number, characters, title)

        return KSEpisodePlan(
            episode_number=episode_number,
            title=title,
            series_arc="company_focused",
            arc_stage="what_is_ks",
            characters=characters,
            logline=logline,
            theme="democratizing_creative_ai",
            educational_objectives=self._get_learning_objectives(episode_number),
            shots=shots,
            total_duration=sum(s.duration_seconds for s in shots),
            hook=self._build_hook(episode_number),
            cliffhanger=self._build_cliffhanger(episode_number),
            continuity_notes=[f"{char.name} visual consistency maintained" for char in characters.values()],
            key_takeaways=self._get_key_takeaways(episode_number),
        )

    def _build_what_is_ks_shots(
        self, episode_number: int, characters: Dict[str, KSCharacter], title: str
    ) -> List[KSShot]:
        """Build professional studio shots for KS episodes."""
        alex = characters["alex"]
        maya = characters["maya"]
        jordan = characters["jordan"]
        founder = characters["founder"]

        if episode_number == 1:  # Origin Story
            return [
                KSShot(
                    scene_number=1, shot_number=1,
                    shot_type="establishing_studio", camera_angle="eye_level", camera_movement="slow_push_in",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="NEXUS AI Studio - modern creative tech space, dual monitors showing Wan2.2 interface, "
                               "whiteboard with architecture diagrams, plants, warm accent lighting",
                    lighting="studio_key_fill",
                    emotional_expressions={},
                    screen_content="Wan2.2 generation interface, progress bars, terminal with Kaggle logs",
                    graphics_overlay="NEXUS AI STUDIO • KNOWLEDGESTREAM AI • EP 01",
                    duration_seconds=4.0,
                    visual_prompt=("cinematic establishing shot, modern AI creative studio, "
                                  "professional lighting setup, dual ultrawide monitors showing "
                                  "generative video interface and code, whiteboard with system architecture, "
                                  "warm RGB accent strips, plants, clean cable management, "
                                  "9:16 vertical, professional production quality"),
                    negative_prompt="cluttered, messy cables, dark, unprofessional, cartoon, low quality",
                    seed=30001,
                ),
                KSShot(
                    scene_number=1, shot_number=2,
                    shot_type="host_desk", camera_angle="eye_level", camera_movement="static",
                    character_positions={"alex": "seated at host desk, microphone, monitors behind"},
                    character_actions={"alex": "welcoming gesture, leaning forward engaging camera"},
                    start_pose={"alex": "hands on desk"}, end_pose={"alex": "open gesture toward camera"},
                    environment="host desk area", lighting="professional_three_point",
                    emotional_expressions={"alex": "warm_enthusiastic_welcoming"},
                    dialogue_speaker="alex",
                    graphics_overlay="ALEX CHEN • HOST, KNOWLEDGESTREAM AI",
                    duration_seconds=6.0,
                    visual_prompt=("professional host shot, Alex Chen at desk with quality microphone, "
                                  "charcoal blazer, thin black glasses, warm direct eye contact, "
                                  "dual monitors blurred behind showing NEXUS branding, "
                                  "three-point lighting with warm key, cool fill, subtle rim, "
                                  "9:16 vertical, broadcast quality"),
                    negative_prompt="stiff, awkward, bad lighting, green screen artifacts, cartoon",
                    seed=30002,
                ),
                KSShot(
                    scene_number=1, shot_number=3,
                    shot_type="b_roll_office", camera_angle="eye_level", camera_movement="tracking_smooth",
                    character_positions={"maya": "at engineering station", "jordan": "at creative station"},
                    character_actions={"maya": "coding, terminal visible", "jordan": "storyboarding on tablet"},
                    start_pose={"maya": "typing", "jordan": "sketching"},
                    end_pose={"maya": "reviewing output", "jordan": "showing tablet to camera"},
                    environment="open studio floor", lighting="natural_window",
                    emotional_expressions={"maya": "focused_flow", "jordan": "creative_energy"},
                    screen_content="VS Code with CreativeIntelligencePipeline code, Procreate storyboard",
                    duration_seconds=5.0,
                    visual_prompt=("smooth tracking B-roll, Maya at triple-monitor engineering station "
                                  "coding in VS Code, Jordan at creative station storyboarding on tablet, "
                                  "natural window light, collaborative energy, professional creative workspace"),
                    negative_prompt="staged, fake coding, cartoon, messy",
                    seed=30003,
                ),
                KSShot(
                    scene_number=2, shot_number=1,
                    shot_type="screen_capture", camera_angle="eye_level", camera_movement="static",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="screen recording", lighting="cool_tech",
                    emotional_expressions={},
                    screen_content="GitHub repo: NEXUS-AI-STUDIO, commit history, Kaggle notebooks",
                    graphics_overlay="github.com/nexus-ai-studio • Open Source • MIT License",
                    duration_seconds=4.0,
                    visual_prompt=("clean screen capture, GitHub repository page, commit graph showing "
                                  "consistent activity, README with architecture diagram, "
                                  "Kaggle notebook links, professional screen recording"),
                    negative_prompt="blurry screen, personal info, cluttered",
                    seed=30004,
                ),
                KSShot(
                    scene_number=2, shot_number=2,
                    shot_type="diagram_animation", camera_angle="eye_level", camera_movement="slow_push_in",
                    character_positions={}, character_actions={},
                    start_pose={}, end_pose={},
                    environment="animated diagram", lighting="cool_tech",
                    emotional_expressions={},
                    screen_content="Animated architecture: Kaggle GPU -> Wan2.2/RealVisXL -> Pipeline -> 4 Channels",
                    graphics_overlay="CREATIVE INTELLIGENCE PIPELINE • 18 Stages • Zero Cost",
                    duration_seconds=6.0,
                    visual_prompt=("professional motion graphics, animated system architecture diagram, "
                                  "Kaggle GPU node connecting to model nodes (Wan2.2, RealVisXL, Whisper), "
                                  "flowing through 18-stage pipeline boxes, branching to 4 channel outputs, "
                                  "clean minimal design, NEXUS brand colors, smooth transitions"),
                    negative_prompt="cluttered, amateur animation, low resolution, watermarks",
                    seed=30005,
                ),
                KSShot(
                    scene_number=3, shot_number=1,
                    shot_type="two_shot_host_expert", camera_angle="eye_level", camera_movement="static",
                    character_positions={"alex": "left, host desk", "founder": "right, guest chair"},
                    character_actions={"alex": "listening intently, nodding", "founder": "speaking passionately"},
                    start_pose={"alex": "attentive", "founder": "engaged speaking"},
                    end_pose={"alex": "summarizing", "founder": "thoughtful pause"},
                    environment="host area with guest seating", lighting="professional_three_point",
                    emotional_expressions={"alex": "engaged_curious", "founder": "visionary_authentic"},
                    dialogue_speaker="founder",
                    listener_reactions={"alex": "affirming nods, follow-up question forming"},
                    graphics_overlay="DR. ARJUN KRISHNAN • FOUNDER & CEO, NEXUS AI STUDIO",
                    duration_seconds=7.0,
                    visual_prompt=("professional two-shot interview, Alex Chen host left, Dr. Arjun Krishnan "
                                  "founder right, natural conversation rhythm, three-point lighting, "
                                  "depth of field separating from background, broadcast quality 9:16"),
                    negative_prompt="stiff interview, bad framing, uneven lighting, teleprompter visible",
                    seed=30006,
                ),
                KSShot(
                    scene_number=3, shot_number=2,
                    shot_type="host_desk", camera_angle="eye_level", camera_movement="slow_pull_out",
                    character_positions={"alex": "center frame, direct to camera"},
                    character_actions={"alex": "closing thoughts, warm sign-off"},
                    start_pose={"alex": "leaning forward"}, end_pose={"alex": "settled back, smiling"},
                    environment="host desk", lighting="warm_accent",
                    emotional_expressions={"alex": "inspired_grateful"},
                    dialogue_speaker="alex",
                    graphics_overlay="NEXT: OUR MISSION • SUBSCRIBE FOR THE JOURNEY",
                    duration_seconds=5.0,
                    visual_prompt=("host close-up, Alex Chen warm direct address, charcoal blazer, "
                                  "thin glasses, genuine gratitude, subtle RGB accent glow behind, "
                                  "slow pull out to show studio context, professional sign-off"),
                    negative_prompt="rushed, insincere, bad lighting, abrupt cut",
                    seed=30007,
                ),
            ]
        elif episode_number == 2:  # Mission
            return self._build_mission_shots(characters)
        elif episode_number == 3:  # Zero Cost
            return self._build_zero_cost_shots(characters)
        elif episode_number == 4:  # Four Channels
            return self._build_four_channels_shots(characters)
        else:  # Building in Public
            return self._build_building_public_shots(characters)

    def _build_mission_shots(self, characters: Dict) -> List[KSShot]:
        return []

    def _build_zero_cost_shots(self, characters: Dict) -> List[KSShot]:
        return []

    def _build_four_channels_shots(self, characters: Dict) -> List[KSShot]:
        return []

    def _build_building_public_shots(self, characters: Dict) -> List[KSShot]:
        return []

    def _build_hook(self, episode_number: int) -> Dict:
        hooks = {
            1: {"visual_hook": "Terminal: 'Training Wan2.2 on free Kaggle GPU... ETA 4 hours'",
                "audio_hook": "Mechanical keyboard clicks, GPU fan whir", "curiosity_gap": "How does a free GPU make cinema?",
                "duration": 2.5},
            2: {"visual_hook": "Whiteboard: 'MISSION: Creative intelligence for everyone. Zero barriers.'",
                "audio_hook": "Marker squeak, thoughtful pause", "curiosity_gap": "Why give it all away free?",
                "duration": 2.8},
            3: {"visual_hook": "Kaggle dashboard: 30 hrs/week, 2 concurrent, $0 spent",
                "audio_hook": "Notification chime - job complete", "curiosity_gap": "What's the catch?",
                "duration": 2.5},
        }
        return hooks.get(episode_number, {"visual_hook": "Studio moment", "audio_hook": "Ambient",
                                         "curiosity_gap": "What's next?", "duration": 3.0})

    def _build_cliffhanger(self, episode_number: int) -> str:
        cliffhangers = {
            1: "From a single Kaggle notebook to four YouTube channels. Next: Why we do it.",
            2: "Mission defined. But how? Zero budget. Next: The zero-cost architecture.",
            3: "Free GPUs, open models, automation. But quality? Next: Meet the four channels.",
            4: "Four channels, one pipeline. Community builds with us. Next: Building in public.",
            5: "Open source, transparent, community-driven. Next: Deep dive into the tech.",
        }
        return cliffhangers.get(episode_number, "The journey continues. Subscribe to follow.")

    def _get_learning_objectives(self, episode_number: int) -> List[str]:
        objectives = {
            1: ["Understand NEXUS AI Studio origin", "See Kaggle GPU workflow", "Grasp zero-cost philosophy"],
            2: ["Learn mission and values", "Understand 'creative intelligence' concept", "See community focus"],
            3: ["Learn Kaggle GPU constraints", "See model choices (Wan2.2, RealVisXL)", "Understand automation value"],
            4: ["Distinguish four channel purposes", "See pipeline branching", "Understand content strategy"],
            5: ["Learn open source benefits", "See community contribution model", "Understand transparency"],
        }
        return objectives.get(episode_number, ["Learn about NEXUS AI Studio"])

    def _get_key_takeaways(self, episode_number: int) -> List[str]:
        takeaways = {
            1: ["NEXUS started on free Kaggle GPUs", "Zero expenditure philosophy from day one", "Four channels serve different audiences"],
            2: ["Mission: Democratize cinematic AI storytelling", "Community-first, not profit-first", "Quality without compromise"],
            3: ["30 hrs/week free Kaggle GPU", "Wan2.2 + RealVisXL + open models", "Automation enables scale"],
            4: ["Cinema: Human drama | WildHeart: Animal stories | KS: Education | Origins: History", "Shared pipeline, specialized outputs", "Cross-channel character consistency"],
            5: ["MIT licensed, contributions welcome", "Discord community for feedback", "Roadmap public on GitHub"],
        }
        return takeaways.get(episode_number, ["NEXUS AI Studio builds creative AI in public"])

    def _generate_tech_episode(self, *args) -> KSEpisodePlan:
        return KSEpisodePlan(episode_number=6, title="Pipeline Architecture", series_arc="", arc_stage="",
                            characters={}, logline="", theme="", educational_objectives=[],
                            shots=[], total_duration=0, hook={}, cliffhanger="",
                            continuity_notes=[], key_takeaways=[])

    def _generate_team_episode(self, *args) -> KSEpisodePlan:
        return KSEpisodePlan(episode_number=13, title="Meet Alex", series_arc="", arc_stage="",
                            characters={}, logline="", theme="", educational_objectives=[],
                            shots=[], total_duration=0, hook={}, cliffhanger="",
                            continuity_notes=[], key_takeaways=[])

    def _generate_vision_episode(self, *args) -> KSEpisodePlan:
        return KSEpisodePlan(episode_number=21, title="Multi-Language Future", series_arc="", arc_stage="",
                            characters={}, logline="", theme="", educational_objectives=[],
                            shots=[], total_duration=0, hook={}, cliffhanger="",
                            continuity_notes=[], key_takeaways=[])


class KSProfessionalValidator:
    """Validates professional presentation quality for KS."""

    QUALITY_THRESHOLDS = {
        "lighting_consistency": 0.90,
        "audio_visual_sync": 0.95,
        "graphics_clarity": 0.85,
        "brand_consistency": 0.90,
        "professional_framing": 0.85,
        "screen_content_readable": 0.90,
    }

    @classmethod
    def validate_shot(cls, shot: KSShot) -> Dict[str, Any]:
        defects = []
        # Check for professional lighting spec
        if shot.lighting not in ["studio_key_fill", "professional_three_point", "warm_accent", "cool_tech"]:
            defects.append({"type": "non_professional_lighting", "found": shot.lighting, "severity": "minor"})

        # Check graphics overlay for brand consistency
        if shot.graphics_overlay and "NEXUS" not in shot.graphics_overlay.upper():
            defects.append({"type": "missing_branding", "severity": "minor"})

        # Check screen content readability for screen captures
        if shot.shot_type in ["screen_capture", "diagram_animation", "code_visualization"]:
            if not shot.screen_content:
                defects.append({"type": "missing_screen_content", "severity": "major"})

        return {"passed": len(defects) == 0, "defects": defects}


def generate_ks_episode(
    settings: Settings,
    episode_number: int,
    series_bible: Dict[str, Any],
    previous_episode: Optional[Dict] = None,
) -> KSEpisodePlan:
    """Generate a KnowledgeStream AI episode."""
    engine = KnowledgeStreamEngine(settings)
    return engine.generate_episode_plan(episode_number, series_bible, previous_episode)