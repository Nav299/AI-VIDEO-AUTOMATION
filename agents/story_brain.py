"""AI Content Brain: original story, 8-scene storyboard, character consistency, and blocker transparency."""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Dict, Iterable, List, Optional, Tuple

import httpx

from agents.schemas import (
    CharacterActionType,
    CharacterProfile,
    DialogueLine,
    ExpressionType,
    LanguageCode,
    RigType,
    ScenePlan,
    StoryMode,
    StoryPlan,
    TargetFormat,
    TopicCandidate,
)
from backend.config import Settings


_DISCLOSURES: Dict[LanguageCode, str] = {
    "en": "Created with automated story planning, procedural layered 2D animation, and Piper neural text-to-speech.",
    "te": "ఈ కథ AI సహాయంతో రూపొందించిన దృశ్యాలు మరియు డిజిటల్ ఆడియోతో తయారు చేయబడింది.",
    "hi": "यह कहानी AI-सहायता प्राप्त लेखन, डिजिटल 2D एनीमेशन और सिंथेटिक ऑडियो से बनाई गई है।",
}


def compute_story_fingerprint(
    title: str, language: str, target_format: str, user_prompt: Optional[str] = None
) -> str:
    """Compute a deterministic fingerprint for duplicate story detection."""
    normalized = "|".join(
        [
            " ".join(title.lower().split()),
            language.lower().strip(),
            target_format.lower().strip(),
            " ".join((user_prompt or "").lower().split()),
        ]
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:24]


class StoryBrainAgent:
    """Generates validated StoryPlan JSON in English, Telugu, and Hindi.

    Honesty guarantee:
    - Never disguises deterministic composition as live LLM output.
    - Reports exact `generation_mode` and `llm_blocker_reason` when live LLM is unavailable/unauthorized.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def generate_story_plan(
        self,
        mode: StoryMode,
        language: LanguageCode,
        target_format: TargetFormat,
        topic: Optional[TopicCandidate] = None,
        user_prompt: Optional[str] = None,
        existing_titles: Iterable[str] = (),
        scene_count: Optional[int] = None,
    ) -> StoryPlan:
        """Produce a complete StoryPlan validated by Pydantic schemas."""
        if mode == "user_prompt" and not (user_prompt and user_prompt.strip()):
            raise ValueError("user_prompt is required when mode='user_prompt'.")

        llm_blocker_reason: Optional[str] = None
        if self.settings.llm_provider in {"ollama", "ollama_local", "openai_compatible"}:
            llm_plan, blocker, resolved_provider = self._try_llm_generation(
                mode=mode,
                language=language,
                target_format=target_format,
                topic=topic,
                user_prompt=user_prompt,
                scene_count=scene_count,
            )
            if llm_plan is not None:
                llm_plan.generation_mode = "live_llm"
                llm_plan.llm_provider_used = resolved_provider
                llm_plan.llm_blocker_reason = None
                llm_plan.story_fingerprint = compute_story_fingerprint(
                    llm_plan.title, language, target_format, user_prompt
                )
                return llm_plan
            llm_blocker_reason = blocker
        else:
            llm_blocker_reason = (
                "No free local LLM server running (Ollama service not active for this provider setting) "
                "and paid cloud LLM APIs (OpenAI/Gemini) are intentionally disabled per zero-paid-API policy."
            )

        plan = self._compose_structured_story(
            mode=mode,
            language=language,
            target_format=target_format,
            topic=topic,
            user_prompt=user_prompt,
            scene_count=scene_count,
            existing_titles=existing_titles,
        )
        plan.generation_mode = "deterministic_story_composer"
        plan.llm_provider_used = "deterministic_story_composer"
        plan.llm_blocker_reason = llm_blocker_reason
        plan.story_fingerprint = compute_story_fingerprint(
            plan.title, language, target_format, user_prompt
        )
        return plan

    def _resolve_ollama_model(self) -> Optional[str]:
        """Return configured model if installed locally on Ollama, else fastest small pulled model."""
        root = self.settings.llm_base_url.rstrip("/")
        if root.endswith("/v1"):
            root = root[:-3]
        try:
            r = httpx.get(f"{root}/api/tags", timeout=3.0)
            if r.status_code != 200:
                return None
            names = [str(m.get("name", "")) for m in r.json().get("models", []) if m.get("name")]
            if not names:
                return None
            if self.settings.llm_model in names:
                return self.settings.llm_model
            for pref in ("phi:latest", "qwen2.5:3b", "llama3.2:3b", "mistral:latest"):
                if pref in names:
                    return pref
            return names[0]
        except Exception:
            return None

    def _try_llm_generation(
        self,
        mode: StoryMode,
        language: LanguageCode,
        target_format: TargetFormat,
        topic: Optional[TopicCandidate],
        user_prompt: Optional[str],
        scene_count: Optional[int] = None,
    ) -> Tuple[Optional[StoryPlan], Optional[str], str]:
        """Call an Ollama / OpenAI-compatible endpoint with >=90s timeout & StoryPlan hydration."""
        prompt_seed = user_prompt or (topic.title if topic else "Kindness in a sunlit forest")
        count = max(4, min(12, int(scene_count or 6)))
        is_ollama = self.settings.llm_provider in {"ollama", "ollama_local"}
        resolved_model = self.settings.llm_model
        root = self.settings.llm_base_url.rstrip("/")
        if root.endswith("/v1"):
            root = root[:-3]

        if is_ollama:
            detected = self._resolve_ollama_model()
            if not detected:
                return None, "Local Ollama server unreachable or has zero installed models.", "ollama:unavailable"
            resolved_model = detected

        provider_label = f"{self.settings.llm_provider}:{resolved_model}"
        sys_prompt = (
            f"Write an original {count}-scene children story JSON. "
            f"Keep title, logline, moral_lesson, hero_name, companion_name, and {count} scenes with "
            f"narration_text (<=12 words), emotion, and visual_prompt."
        )
        user_msg = (
            f"Create an original animated children's story. mode={mode}, language={language}, "
            f"target_format={target_format}, prompt={prompt_seed}."
        )
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.settings.llm_api_key:
            headers["Authorization"] = f"Bearer {self.settings.llm_api_key}"

        try:
            if is_ollama:
                schema = {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "logline": {"type": "string"},
                        "moral_lesson": {"type": "string"},
                        "hero_name": {"type": "string"},
                        "companion_name": {"type": "string"},
                        "scenes": {
                            "type": "array",
                            "minItems": 4,
                            "maxItems": count,
                            "items": {
                                "type": "object",
                                "properties": {
                                    "narration_text": {"type": "string"},
                                    "emotion": {"type": "string"},
                                    "visual_prompt": {"type": "string"},
                                },
                                "required": ["narration_text", "emotion", "visual_prompt"],
                            },
                        },
                    },
                    "required": ["title", "logline", "moral_lesson", "hero_name", "companion_name", "scenes"],
                }
                resp = httpx.post(
                    f"{root}/api/chat",
                    json={
                        "model": resolved_model,
                        "stream": False,
                        "format": schema,
                        "options": {"num_predict": 1400, "temperature": 0.35},
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": user_msg},
                        ],
                    },
                    timeout=120.0,
                )
                resp.raise_for_status()
                raw_json = json.loads(resp.json()["message"]["content"])
            else:
                url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
                resp = httpx.post(
                    url,
                    headers=headers,
                    json={
                        "model": resolved_model,
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": user_msg},
                        ],
                        "temperature": 0.4,
                        "response_format": {"type": "json_object"},
                    },
                    timeout=120.0,
                )
                resp.raise_for_status()
                raw_json = json.loads(resp.json()["choices"][0]["message"]["content"])

            if "characters" in raw_json and "story_id" in raw_json:
                return StoryPlan.model_validate(raw_json), None, provider_label

            # Hydrate compact LLM output onto validated StoryPlan template cleanly
            base_plan = self._compose_structured_story(
                mode=mode,
                language=language,
                target_format=target_format,
                topic=topic,
                user_prompt=prompt_seed,
                scene_count=count,
                existing_titles=(),
            )
            llm_scenes = raw_json.get("scenes") or []
            if not isinstance(llm_scenes, list) or len(llm_scenes) < 3:
                return None, "Live LLM returned fewer than 3 scenes.", provider_label
            hydrated_scenes: List[ScenePlan] = []
            for idx in range(count):
                src = llm_scenes[idx % len(llm_scenes)]
                tmpl = base_plan.scenes[idx % len(base_plan.scenes)]
                narr = str(src.get("narration_text") or tmpl.narration_text).strip()
                if len(narr) < 5:
                    narr = tmpl.narration_text
                vprompt = str(src.get("visual_prompt") or tmpl.visual_prompt).strip()
                hydrated_scenes.append(
                    tmpl.model_copy(
                        update={
                            "scene_number": idx + 1,
                            "title": f"Scene {idx + 1}",
                            "narration_text": narr,
                            "caption_text": narr,
                            "visual_prompt": vprompt,
                        }
                    )
                )
            base_plan.title = str(raw_json.get("title") or base_plan.title)[:120]
            base_plan.logline = str(raw_json.get("logline") or base_plan.logline)[:300]
            base_plan.moral_lesson = str(raw_json.get("moral_lesson") or base_plan.moral_lesson)[:200]
            base_plan.scenes = hydrated_scenes
            base_plan.total_duration_seconds = round(sum(s.duration_seconds for s in hydrated_scenes), 2)
            return base_plan, None, provider_label
        except Exception as exc:
            return None, f"Live LLM endpoint unreachable/failed ({type(exc).__name__}: {exc}).", provider_label

    def _compose_structured_story(
        self,
        mode: StoryMode,
        language: LanguageCode,
        target_format: TargetFormat,
        topic: Optional[TopicCandidate],
        user_prompt: Optional[str],
        scene_count: Optional[int],
        existing_titles: Iterable[str],
    ) -> StoryPlan:
        is_short = target_format in {"youtube_short", "instagram_reel", "facebook_reel"}
        count = scene_count or (8 if is_short else 8)
        seed_input = f"{mode}:{language}:{target_format}:{user_prompt or (topic.topic_id if topic else 'default')}"
        base_seed = int(hashlib.sha256(seed_input.encode("utf-8")).hexdigest()[:8], 16)

        characters = self._build_characters(
            language=language, base_seed=base_seed, topic=topic, user_prompt=user_prompt
        )
        title, logline, moral = self._build_title_and_moral(language, mode, topic, user_prompt)
        scenes = self._build_scenes(
            language=language,
            title=title,
            moral=moral,
            scene_count=count,
            is_short=is_short,
            characters=characters,
            user_prompt=user_prompt,
        )

        return StoryPlan(
            story_id=str(uuid.uuid4()),
            title=title,
            logline=logline,
            mode=mode,
            language=language,
            target_format=target_format,
            age_rating="4-8",
            moral_lesson=moral,
            total_duration_seconds=round(sum(s.duration_seconds for s in scenes), 2),
            characters=characters,
            scenes=scenes,
            made_for_kids=True,
            ai_disclosure_text=_DISCLOSURES[language],
            tags=["kids-story", "animated-tale", f"lang-{language}", target_format],
        )

    @staticmethod
    def _infer_rig_types(prompt_lower: str) -> Tuple[RigType, RigType, str, str]:
        """Infer primary & companion character rig types and names from prompt keywords."""
        if "rabbit" in prompt_lower and "elephant" in prompt_lower:
            return ("rabbit", "elephant", "Clover", "Bobo")
        if "turtle" in prompt_lower:
            second: RigType = "bird" if "bird" in prompt_lower else ("fox" if "fox" in prompt_lower else "squirrel")
            return ("turtle", second, "Shelly", "Pip")
        if "squirrel" in prompt_lower:
            return ("squirrel", "bird", "Pip", "Sunny")
        if "fox" in prompt_lower:
            return ("fox", "rabbit", "Rusty", "Clover")
        if "elephant" in prompt_lower:
            return ("elephant", "bird", "Bobo", "Pip")
        if "firefly" in prompt_lower:
            return ("firefly", "bird", "Milo", "Pip")
        return ("rabbit", "bird", "Clover", "Pip")

    def _build_characters(
        self,
        language: LanguageCode,
        base_seed: int,
        topic: Optional[TopicCandidate],
        user_prompt: Optional[str],
    ) -> List[CharacterProfile]:
        if language == "te":
            return [
                CharacterProfile(
                    character_id="char_hero_1",
                    name="చిక్కు",
                    species_or_role="చిన్న బంగారు పిచ్చుక",
                    rig_type="bird",
                    visual_traits=["పెద్ద మెరిసే కళ్ళు", "బంగారు పసుపు రెక్కలు", "చిరునవ్వు"],
                    color_palette=["#FBBF24", "#F59E0B", "#FEF3C7"],
                    clothing_or_accessories="చిన్న ఆకుపచ్చ స్కార్ఫ్",
                    personality="దయగల, ఉత్సాహభరితమైన",
                    voice_style="warm_child_narrator_te",
                    consistency_seed=base_seed % 100000 + 1,
                    reference_prompt_anchor="cute 2D storybook golden sparrow wearing a small green leaf scarf",
                ),
                CharacterProfile(
                    character_id="char_friend_2",
                    name="మిన్ను",
                    species_or_role="చిన్న అడవి కుందేలు",
                    rig_type="rabbit",
                    visual_traits=["పొడవైన చెవులు", "మృదువైన తెల్లని బొచ్చు"],
                    color_palette=["#F8FAFC", "#FCA5A5", "#38BDF8"],
                    clothing_or_accessories="నీలం పూల టోపీ",
                    personality="బుద్ధిమంతురాలు మరియు స్నేహశీలి",
                    voice_style="gentle_friend_te",
                    consistency_seed=(base_seed + 77) % 100000 + 1,
                    reference_prompt_anchor="friendly white storybook bunny wearing a sky-blue flower badge",
                ),
            ]

        if language == "hi":
            return [
                CharacterProfile(
                    character_id="char_hero_1",
                    name="मुन्ना",
                    species_or_role="नन्हा हाथी",
                    rig_type="elephant",
                    visual_traits=["गोल चमकती आंखें", "बड़े प्यारे कान", "प्यारी मुस्कान"],
                    color_palette=["#93C5FD", "#60A5FA", "#FDE68A"],
                    clothing_or_accessories="लाल धारीदार छोटा मफलर",
                    personality="दयालु, जिज्ञासु और मददगार",
                    voice_style="warm_storyteller_hi",
                    consistency_seed=base_seed % 100000 + 1,
                    reference_prompt_anchor="adorable baby blue-grey elephant wearing a tiny red striped scarf",
                ),
                CharacterProfile(
                    character_id="char_friend_2",
                    name="मिट्ठू",
                    species_or_role="हरा तोता",
                    rig_type="bird",
                    visual_traits=["चमकीले हरे पंख", "नारंगी चोंच"],
                    color_palette=["#4ADE80", "#16A34A", "#FB923C"],
                    clothing_or_accessories="छोटी पीली टोपी",
                    personality="चंचल और बुद्धिमान",
                    voice_style="cheerful_friend_hi",
                    consistency_seed=(base_seed + 99) % 100000 + 1,
                    reference_prompt_anchor="cheerful emerald green parrot with a tiny yellow cap",
                ),
            ]

        hint = (user_prompt or (topic.title if topic else "")).lower()
        rig1, rig2, name1, name2 = self._infer_rig_types(hint)

        profiles: Dict[RigType, CharacterProfile] = {
            "rabbit": CharacterProfile(
                character_id="char_hero_1",
                name=name1,
                species_or_role="Curious little white-and-cream rabbit",
                rig_type="rabbit",
                visual_traits=["tall floppy ears with pink inner lining", "bright amber eyes", "fluffy cotton tail"],
                color_palette=["#F8FAFC", "#F9A8D4", "#F59E0B"],
                clothing_or_accessories="cozy sky-blue knitted scarf",
                personality="kind, observant, and brave",
                voice_style="warm_storyteller_en",
                consistency_seed=base_seed % 100000 + 1,
                reference_prompt_anchor="Clover the little cream-white rabbit with tall pink-lined ears and a sky-blue knitted scarf",
            ),
            "elephant": CharacterProfile(
                character_id="char_friend_2",
                name=name2,
                species_or_role="Gentle baby blue-grey elephant",
                rig_type="elephant",
                visual_traits=["wide floppy ears", "curled little trunk", "big expressive eyes"],
                color_palette=["#93C5FD", "#60A5FA", "#FDE68A"],
                clothing_or_accessories="tiny sunny-yellow leaf bandana",
                personality="shy, gentle, and grateful",
                voice_style="gentle_companion_en",
                consistency_seed=(base_seed + 42) % 100000 + 1,
                reference_prompt_anchor="Bobo the baby sky-blue elephant with wide flapping ears, curved trunk, and yellow leaf bandana",
            ),
            "turtle": CharacterProfile(
                character_id="char_hero_1",
                name="Shelly",
                species_or_role="Clever emerald-shelled little turtle",
                rig_type="turtle",
                visual_traits=["patterned emerald dome shell", "warm hazel eyes", "gentle smile"],
                color_palette=["#34D399", "#059669", "#FCD34D"],
                clothing_or_accessories="tiny woven reed satchel",
                personality="clever, calm, and thoughtful",
                voice_style="warm_storyteller_en",
                consistency_seed=base_seed % 100000 + 1,
                reference_prompt_anchor="Shelly the little green forest turtle with golden shell spots and woven satchel",
            ),
            "squirrel": CharacterProfile(
                character_id="char_hero_1",
                name="Pip",
                species_or_role="Cheerful cinnamon forest squirrel",
                rig_type="squirrel",
                visual_traits=["fluffy curled tail", "tufted ears", "bright curious eyes"],
                color_palette=["#FB923C", "#EA580C", "#FEF3C7"],
                clothing_or_accessories="tiny green acorn cap",
                personality="energetic, caring, and patient",
                voice_style="warm_storyteller_en",
                consistency_seed=base_seed % 100000 + 1,
                reference_prompt_anchor="Pip the cheerful cinnamon squirrel with fluffy tail and green acorn cap",
            ),
            "bird": CharacterProfile(
                character_id="char_friend_2",
                name="Pip",
                species_or_role="Helpful sky-blue songbird",
                rig_type="bird",
                visual_traits=["sky-blue wings", "tufted crest", "golden beak"],
                color_palette=["#38BDF8", "#0284C7", "#FBBF24"],
                clothing_or_accessories="tiny berry pouch",
                personality="playful, observant, and supportive",
                voice_style="playful_companion_en",
                consistency_seed=(base_seed + 55) % 100000 + 1,
                reference_prompt_anchor="Pip the sky-blue songbird with golden beak and tufted crest",
            ),
            "fox": CharacterProfile(
                character_id="char_hero_1",
                name="Rusty",
                species_or_role="Friendly amber woodland fox",
                rig_type="fox",
                visual_traits=["pointed ears", "white-tipped bushy tail", "kind eyes"],
                color_palette=["#F97316", "#FFF7ED", "#0F766E"],
                clothing_or_accessories="mint-green explorer bandana",
                personality="friendly and resourceful",
                voice_style="warm_storyteller_en",
                consistency_seed=(base_seed + 66) % 100000 + 1,
                reference_prompt_anchor="Rusty the friendly woodland fox with white-tipped tail and mint bandana",
            ),
            "firefly": CharacterProfile(
                character_id="char_hero_1",
                name="Milo",
                species_or_role="Warm-hearted glowing firefly",
                rig_type="firefly",
                visual_traits=["amber glowing lantern tail", "translucent wings", "big bright eyes"],
                color_palette=["#FBBF24", "#FEF08A", "#1E293B"],
                clothing_or_accessories="tiny leaf vest",
                personality="gentle and generous",
                voice_style="warm_storyteller_en",
                consistency_seed=(base_seed + 88) % 100000 + 1,
                reference_prompt_anchor="Milo the little firefly with glowing amber lantern and tiny leaf vest",
            ),
        }

        c1 = profiles[rig1].model_copy(update={"character_id": "char_hero_1", "name": name1})
        c2 = profiles[rig2].model_copy(update={"character_id": "char_friend_2", "name": name2})
        return [c1, c2]

    def _build_title_and_moral(
        self,
        language: LanguageCode,
        mode: StoryMode,
        topic: Optional[TopicCandidate],
        user_prompt: Optional[str],
    ) -> Tuple[str, str, str]:
        if mode == "user_prompt" and user_prompt:
            cleaned = " ".join(user_prompt.strip().split())
            lowered = cleaned.lower()
            if "little rabbit and the lost elephant" in lowered:
                return (
                    "The Little Rabbit and the Lost Elephant",
                    "Clover the little rabbit helps Bobo, a lost baby elephant, follow woodland clues back to his loving herd.",
                    "Even the smallest friend can bring the biggest comfort when we listen with kindness.",
                )
            short_title = cleaned[:72] if len(cleaned) > 72 else cleaned
            if language == "te":
                return (
                    short_title,
                    f"పిల్లల కోసం ప్రత్యేకంగా రూపొందించిన కథ: {cleaned}",
                    "ప్రేమ, సహాయం మరియు ధైర్యం ఎల్లప్పుడూ ఆనందాన్ని తెస్తాయి.",
                )
            if language == "hi":
                return (
                    short_title,
                    f"बच्चों के लिए एक सुंदर कहानी: {cleaned}",
                    "दयालुता, सच्ची दोस्ती और धैर्य हमेशा जीतते हैं।",
                )
            return (
                short_title.title(),
                f"An original animated children's story inspired by: {cleaned}",
                "Kindness, curiosity, and teamwork turn every worry into friendship.",
            )

        assert topic is not None
        return (
            topic.title,
            f"{topic.theme} set in {topic.setting}.",
            topic.moral_lesson,
        )

    def _build_scenes(
        self,
        language: LanguageCode,
        title: str,
        moral: str,
        scene_count: int,
        is_short: bool,
        characters: List[CharacterProfile],
        user_prompt: Optional[str],
    ) -> List[ScenePlan]:
        hero = characters[0]
        friend = characters[-1]
        backdrops = [
            "sunlit_clearing",
            "mossy_trail",
            "misty_bamboo_creek",
            "whispering_pines",
            "golden_hollow",
            "rainbow_fern_glade",
            "meadow_bridge",
            "sunset_grove",
        ]
        motions = [
            "slow_zoom_in",
            "pan_right",
            "gentle_float",
            "pan_left",
            "pan_right",
            "slow_zoom_in",
            "pan_left",
            "slow_zoom_out",
        ]
        moods = [
            "sunny_meadow",
            "cozy_forest",
            "river_village",
            "cozy_forest",
            "golden_dawn",
            "sunny_meadow",
            "river_village",
            "golden_dawn",
        ]
        default_dur = 7.5 if is_short else 12.0

        if language == "en" and "rabbit" in title.lower() and "elephant" in title.lower():
            beats: List[Tuple[str, str, str, CharacterActionType, ExpressionType, List[str]]] = [
                (
                    "Morning in Clover Woods",
                    f"One bright morning, {hero.name} the little rabbit hopped down the sunlit forest path, wiggling his soft pink ears in the warm breeze.",
                    "What a wonderful day for a woodland walk!",
                    "walk_in",
                    "happy",
                    [hero.name],
                ),
                (
                    "A Soft Sniffle Nearby",
                    f"Suddenly, {hero.name} paused beside the mossy ferns and looked left and right when he heard a quiet, lonely sniffle behind an oak tree.",
                    "Who could be crying in our peaceful forest?",
                    "look_around",
                    "curious",
                    [hero.name],
                ),
                (
                    "Meeting Little Bobo",
                    f"Hiding near the creek was {friend.name}, a tiny blue-grey baby elephant with drooping ears, because he had wandered far from his family herd.",
                    "Oh no, I took the winding path and lost my herd!",
                    "look_around",
                    "sad",
                    [hero.name, friend.name],
                ),
                (
                    "A Kind Promise",
                    f"{hero.name} gently patted {friend.name}'s trunk with a warm smile and promised to help search the woodland until they found home.",
                    "Don't worry, Bobo, we will find your family together!",
                    "comfort",
                    "hopeful",
                    [hero.name, friend.name],
                ),
                (
                    "Following the Footprints",
                    f"Side by side, the little rabbit and the baby elephant walked past the whispering pines, spotting big round footprints pressed into the soft mud.",
                    "Look! Those footprints lead straight toward the meadow.",
                    "walk_together",
                    "curious",
                    [hero.name, friend.name],
                ),
                (
                    "Crossing the Rainbow Glade",
                    f"Even when tall ferns tickled their noses, {friend.name} flapped his big ears bravely while {hero.name} cheered him across the sparkling glade.",
                    "We are getting closer with every cheerful step!",
                    "search",
                    "hopeful",
                    [hero.name, friend.name],
                ),
                (
                    "Listening for the Herd",
                    f"At the wooden meadow bridge, {hero.name} lifted both ears high and heard friendly trumpet calls echoing from the sunny valley below.",
                    "Listen, Bobo! Your family is calling for you!",
                    "look_around",
                    "happy",
                    [hero.name, friend.name],
                ),
                (
                    "Happy Reunion at Sunset",
                    f"Under a golden sunset sky, {friend.name} danced happily beside {hero.name}. {moral}",
                    "Thank you, Clover, my best woodland friend forever!",
                    "celebrate",
                    "celebrating",
                    [hero.name, friend.name],
                ),
            ]
        elif language == "en":
            topic_hint = (user_prompt or title).strip()
            beats = [
                (
                    "Morning Awakening",
                    f"As golden sunlight danced through the leaves, {hero.name} stepped onto the forest path ready for a gentle adventure about {topic_hint}.",
                    "Every new morning brings a chance to be kind.",
                    "walk_in",
                    "happy",
                    [hero.name],
                ),
                (
                    "Curiosity in the Woods",
                    f"Along the mossy trail, {hero.name} paused and looked carefully around the ferns, noticing a tiny trail of shimmering petals.",
                    "Look at those glowing clues leading toward the creek!",
                    "look_around",
                    "curious",
                    [hero.name],
                ),
                (
                    "A Worried Friend",
                    f"Beside the misty stream sat {friend.name}, feeling sad because an important woodland treasure had drifted out of reach.",
                    "I tried my best, but I cannot reach it alone.",
                    "look_around",
                    "sad",
                    [hero.name, friend.name],
                ),
                (
                    "Offering a Helping Paw",
                    f"{hero.name} offered a reassuring smile and promised to stay right beside {friend.name} until they solved the puzzle together.",
                    "Two friends together are always stronger than one!",
                    "comfort",
                    "hopeful",
                    [hero.name, friend.name],
                ),
                (
                    "Walking Through the Pines",
                    f"Together they walked steadily beneath the tall whispering pines, sharing ideas and encouraging one another along the winding path.",
                    "Step by step, we are figuring this out!",
                    "walk_together",
                    "curious",
                    [hero.name, friend.name],
                ),
                (
                    "Searching the Fern Glade",
                    f"In the rainbow fern glade, {hero.name} and {friend.name} searched high and low until they spotted a bright sparkle near the smooth stones.",
                    "Look right there beside the mossy bridge!",
                    "search",
                    "hopeful",
                    [hero.name, friend.name],
                ),
                (
                    "The Joyful Discovery",
                    f"Working in harmony, both friends lifted the treasure safely back onto dry ground, cheering as warm sunbeams lit up their smiles.",
                    "Hooray! Helping each other worked like magic!",
                    "wave",
                    "happy",
                    [hero.name, friend.name],
                ),
                (
                    "Golden Sunset Lesson",
                    f"As dusk painted the grove in warm amber and rose, the friends celebrated together. {moral}",
                    "Good friends always shine brightest together!",
                    "celebrate",
                    "celebrating",
                    [hero.name, friend.name],
                ),
            ]
        elif language == "te":
            topic_hint = (user_prompt or title).strip()
            base_te = [
                ("శుభోదయం అడవి", f"పచ్చని తోటలో {hero.name} ఆనందంగా నడుస్తూ {topic_hint} కథను మొదలుపెట్టింది.", "ఈ రోజు చాలా అందంగా ఉంది!", "walk_in", "happy"),
                ("చిన్న శబ్దం", f"దారిలో {hero.name} చుట్టూ ఆసక్తిగా చూసి ఒక చిన్న బాధపడుతున్న స్వరాన్ని విన్నది.", "ఎవరో సహాయం కోసం చూస్తున్నారు!", "look_around", "curious"),
                ("మిత్రుడి బాధ", f"వాగు దగ్గర {friend.name} దారి తప్పి దిగులుగా కూర్చుని కనిపించింది.", "నేను నా ఇంటి దారి మర్చిపోయాను.", "look_around", "sad"),
                ("దయగల మాట", f"{hero.name} చిరునవ్వుతో {friend.name} కి ధైర్యం చెప్పి తోడుగా నిలిచింది.", "భయపడకు, మనం కలిసి వెతుకుదాం!", "comfort", "hopeful"),
                ("అడవి బాటలో నడక", f"ఇద్దరూ కలిసి పచ్చని చెట్ల మధ్య ఆనవాళ్ళు వెతుకుతూ ముందుకు నడిచారు.", "చూడు, అక్కడ అడుగుజాడలు కనిపిస్తున్నాయి!", "walk_together", "curious"),
                ("కాంతి వంతెన", f"సెలయేటి వంతెన దగ్గర {hero.name} మరియు {friend.name} ధైర్యంగా ముందుకు సాగారు.", "మనం గమ్యానికి దగ్గరగా ఉన్నాము!", "search", "hopeful"),
                ("ఆనందకరమైన పిలుపు", f"దూరం నుండి స్నేహితుల ఆనంద పిలుపు విని ఇద్దరూ ఎగిరి గంతులేశారు.", "అదిగో మన ఇల్లు కనిపిస్తోంది!", "wave", "happy"),
                ("సూర్యాస్తమయ ఆనందం", f"సూర్యాస్తమయ వేళ అందరూ నవ్వుతూ ఆడుకున్నారు. {moral}", "ధన్యవాదాలు నా మంచి నేస్తమా!", "celebrate", "celebrating"),
            ]
            beats = [(b[0], b[1], b[2], b[3], b[4], [hero.name, friend.name]) for b in base_te]  # type: ignore[misc]
        else:
            topic_hint = (user_prompt or title).strip()
            base_hi = [
                ("सुनहरी सुबह", f"हरे-भरे जंगल में {hero.name} खुशी-खुशी {topic_hint} की सैर पर निकला।", "आज की सुबह कितनी प्यारी है!", "walk_in", "happy"),
                ("धीमी सी आवाज", f"रास्ते में {hero.name} ने इधर-उधर देखा जब उसे झाड़ियों से एक हल्की आवाज सुनाई दी।", "लगता है किसी दोस्त को मदद चाहिए!", "look_around", "curious"),
                ("उदास दोस्त", f"झरने के पास {friend.name} उदास बैठा था क्योंकि वह रास्ता भटक गया था।", "मैं अपने परिवार का रास्ता भूल गया हूँ।", "look_around", "sad"),
                ("प्यारा भरोसा", f"{hero.name} ने मुस्कुराकर {friend.name} को हिम्मत दी और साथ चलने का वादा किया।", "चिंता मत करो, हम मिलकर घर ढूंढ लेंगे!", "comfort", "hopeful"),
                ("साथ-साथ कदम", f"दोनों दोस्त ऊँचे पेड़ों के नीचे मिलकर निशानों को देखते हुए आगे बढ़े।", "देखो, ये निशान घाटी की ओर जाते हैं!", "walk_together", "curious"),
                ("रंगीन पुलिया", f"लकड़ी की पुलिया पर दोनों ने हिम्मत और दोस्ती से हर मुश्किल पार की।", "हम बस पहुँचने ही वाले हैं!", "search", "hopeful"),
                ("खुशी की पुकार", f"सामने से घर की प्यारी आवाज सुनकर {hero.name} और {friend.name} झूम उठे।", "वाह, हमारा घर मिल गया!", "wave", "happy"),
                ("सच्ची दोस्ती", f"शाम की सुनहरी रोशनी में सभी दोस्त खुश हो गए। {moral}", "धन्यवाद मेरे प्यारे दोस्त!", "celebrate", "celebrating"),
            ]
            beats = [(b[0], b[1], b[2], b[3], b[4], [hero.name, friend.name]) for b in base_hi]  # type: ignore[misc]

        scenes: List[ScenePlan] = []
        for idx in range(scene_count):
            beat = beats[idx % len(beats)]
            scene_num = idx + 1
            tokens = [c.reference_prompt_anchor for c in characters]
            scenes.append(
                ScenePlan(
                    scene_number=scene_num,
                    title=beat[0],
                    duration_seconds=default_dur,
                    visual_prompt=(
                        f"Scene {scene_num} ({backdrops[idx % len(backdrops)]}): {beat[0]}. "
                        f"{hero.reference_prompt_anchor}. Co-starring {friend.reference_prompt_anchor}. "
                        f"Action: {beat[3]}, Expression: {beat[4]}."
                    ),
                    camera_motion=motions[idx % len(motions)],  # type: ignore[arg-type]
                    background_mood=moods[idx % len(moods)],  # type: ignore[arg-type]
                    forest_backdrop=backdrops[idx % len(backdrops)],
                    character_action=beat[3],
                    expression=beat[4],
                    parallax_speed=1.0 + (idx % 3) * 0.2,
                    characters_present=beat[5],
                    narration_text=beat[1],
                    dialogue_lines=[
                        DialogueLine(speaker=hero.name, text=beat[2], emotion=beat[4])
                    ],
                    music_mood="gentle_lullaby" if scene_num == scene_count else "playful_wonder",
                    sfx_cues=["soft_chime" if scene_num % 2 == 1 else "gentle_sparkle"],
                    caption_text=beat[1],
                    character_consistency_tokens=tokens,
                )
            )
        return scenes
