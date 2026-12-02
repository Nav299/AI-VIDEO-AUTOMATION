"""AI Content Brain: original story, script, storyboard, character consistency, and duration planning."""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any, Dict, List, Optional

import httpx

from agents.schemas import (
    CharacterProfile,
    DialogueLine,
    LanguageCode,
    ScenePlan,
    StoryMode,
    StoryPlan,
    TargetFormat,
    TopicCandidate,
)
from backend.config import Settings


_DISCLOSURES: Dict[LanguageCode, str] = {
    "en": "Created with AI-assisted storytelling, procedural 2D animation/motion, and synthetic audio tools.",
    "te": "ఈ కథ AI సహాయంతో రూపొందించిన దృశ్యాలు మరియు డిజిటల్ ఆడియోతో తయారు చేయబడింది.",
    "hi": "यह कहानी AI-सहायता प्राप्त लेखन, डिजिटल 2D एनीमेशन और सिंथेटिक ऑडियो से बनाई गई है।",
}


class StoryBrainAgent:
    """Generates validated StoryPlan JSON in English, Telugu, and Hindi."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def generate_story_plan(
        self,
        mode: StoryMode,
        language: LanguageCode,
        target_format: TargetFormat,
        topic: Optional[TopicCandidate] = None,
        user_prompt: Optional[str] = None,
    ) -> StoryPlan:
        """Produce a complete StoryPlan validated by Pydantic schemas."""
        if mode == "user_prompt" and not (user_prompt and user_prompt.strip()):
            raise ValueError("user_prompt is required when mode='user_prompt'.")

        # Optional live OpenAI-compatible / Ollama endpoint if explicitly configured
        if self.settings.llm_provider in {"ollama", "openai_compatible"}:
            llm_plan = self._try_llm_generation(
                mode=mode,
                language=language,
                target_format=target_format,
                topic=topic,
                user_prompt=user_prompt,
            )
            if llm_plan is not None:
                return llm_plan

        return self._compose_structured_story(
            mode=mode,
            language=language,
            target_format=target_format,
            topic=topic,
            user_prompt=user_prompt,
        )

    def _try_llm_generation(
        self,
        mode: StoryMode,
        language: LanguageCode,
        target_format: TargetFormat,
        topic: Optional[TopicCandidate],
        user_prompt: Optional[str],
    ) -> Optional[StoryPlan]:
        """Call an OpenAI-compatible /chat/completions endpoint and validate StoryPlan JSON."""
        prompt_seed = user_prompt or (topic.title if topic else "Kindness in a magical forest")
        sys_prompt = (
            "You are NEXUS Story Brain for children ages 4-8. Return ONLY valid JSON matching "
            "the StoryPlan schema with characters, scenes, narration_text, and moral_lesson."
        )
        user_msg = (
            f"Create an original animated children's story. mode={mode}, language={language}, "
            f"target_format={target_format}, prompt={prompt_seed}."
        )
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.settings.llm_api_key:
            headers["Authorization"] = f"Bearer {self.settings.llm_api_key}"
        try:
            url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
            resp = httpx.post(
                url,
                headers=headers,
                json={
                    "model": self.settings.llm_model,
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": user_msg},
                    ],
                    "temperature": 0.7,
                    "response_format": {"type": "json_object"},
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return StoryPlan.model_validate(json.loads(content))
        except Exception:
            # Graceful fallback to deterministic composer so local pipeline never crashes
            return None

    def _compose_structured_story(
        self,
        mode: StoryMode,
        language: LanguageCode,
        target_format: TargetFormat,
        topic: Optional[TopicCandidate],
        user_prompt: Optional[str],
    ) -> StoryPlan:
        is_short = target_format in {"youtube_short", "instagram_reel", "facebook_reel"}
        scene_durations = [5.0, 6.0, 6.0, 5.0] if is_short else [15.0, 20.0, 20.0, 20.0, 15.0, 15.0]
        seed_input = f"{mode}:{language}:{target_format}:{user_prompt or (topic.topic_id if topic else 'default')}"
        base_seed = int(hashlib.sha256(seed_input.encode("utf-8")).hexdigest()[:8], 16)

        characters = self._build_characters(language=language, base_seed=base_seed, topic=topic, user_prompt=user_prompt)
        title, logline, moral = self._build_title_and_moral(language, mode, topic, user_prompt)
        scenes = self._build_scenes(
            language=language,
            title=title,
            moral=moral,
            durations=scene_durations,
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

    def _build_characters(
        self,
        language: LanguageCode,
        base_seed: int,
        topic: Optional[TopicCandidate],
        user_prompt: Optional[str],
    ) -> List[CharacterProfile]:
        if language == "te":
            hero = CharacterProfile(
                character_id="char_hero_1",
                name="చిక్కు",
                species_or_role="చిన్న బంగారు పిచ్చుక",
                visual_traits=["పెద్ద మెరిసే కళ్ళు", "బంగారు పసుపు రెక్కలు", "చిరునవ్వు"],
                color_palette=["#FBBF24", "#F59E0B", "#FEF3C7"],
                clothing_or_accessories="చిన్న ఆకుపచ్చ స్కార్ఫ్",
                personality="దయగల, ఉత్సాహభరితమైన",
                voice_style="warm_child_narrator_te",
                consistency_seed=base_seed % 100000 + 1,
                reference_prompt_anchor="cute 2D storybook golden sparrow wearing a small green leaf scarf, big expressive eyes, soft pastel palette",
            )
            friend = CharacterProfile(
                character_id="char_friend_2",
                name="మిన్ను",
                species_or_role="నీలం సీతాకోకచిలుక",
                visual_traits=["నీలం రంగు రెక్కలు", "నక్షత్రపు చుక్కలు"],
                color_palette=["#38BDF8", "#0284C7", "#E0F2FE"],
                clothing_or_accessories="మెరిసే పూల కిరీటం",
                personality="బుద్ధిమంతురాలు మరియు స్నేహశీలి",
                voice_style="gentle_friend_te",
                consistency_seed=(base_seed + 77) % 100000 + 1,
                reference_prompt_anchor="friendly sky-blue butterfly with star patterns on wings, soft children book illustration",
            )
            return [hero, friend]

        if language == "hi":
            hero = CharacterProfile(
                character_id="char_hero_1",
                name="मुन्ना",
                species_or_role="नन्हा हाथी",
                visual_traits=["गोल चमकती आंखें", "बड़े प्यारे कान", "प्यारी मुस्कान"],
                color_palette=["#93C5FD", "#60A5FA", "#FDE68A"],
                clothing_or_accessories="लाल धारीदार छोटा मफलर",
                personality="दयालु, जिज्ञासु और मददगार",
                voice_style="warm_storyteller_hi",
                consistency_seed=base_seed % 100000 + 1,
                reference_prompt_anchor="adorable baby blue-grey elephant wearing a tiny red striped scarf, children picture book style",
            )
            friend = CharacterProfile(
                character_id="char_friend_2",
                name="मिट्ठू",
                species_or_role="हरा तोता",
                visual_traits=["चमकीले हरे पंख", "नारंगी चोंच"],
                color_palette=["#4ADE80", "#16A34A", "#FB923C"],
                clothing_or_accessories="छोटी पीली टोपी",
                personality="चंचल और बुद्धिमान",
                voice_style="cheerful_friend_hi",
                consistency_seed=(base_seed + 99) % 100000 + 1,
                reference_prompt_anchor="cheerful emerald green parrot with a tiny yellow cap, soft children illustration",
            )
            return [hero, friend]

        hero_name = "Milo" if not topic else topic.title.split()[0]
        return [
            CharacterProfile(
                character_id="char_hero_1",
                name=hero_name,
                species_or_role="Little storybook explorer",
                visual_traits=["bright round eyes", "warm amber scarf", "gentle smile"],
                color_palette=["#F59E0B", "#FDE68A", "#0F766E"],
                clothing_or_accessories="tiny knitted star-badge satchel",
                personality="curious, kind, and patient",
                voice_style="warm_storyteller_en",
                consistency_seed=base_seed % 100000 + 1,
                reference_prompt_anchor="whimsical 2D children storybook explorer with warm amber scarf and star-badge satchel, soft gouache style",
            ),
            CharacterProfile(
                character_id="char_friend_2",
                name="Pip",
                species_or_role="Friendly bluebird companion",
                visual_traits=["sky-blue feathers", "tufted crest", "cheerful eyes"],
                color_palette=["#38BDF8", "#BAE6FD", "#FB7185"],
                clothing_or_accessories="tiny woven berry pouch",
                personality="helpful and playful",
                voice_style="playful_companion_en",
                consistency_seed=(base_seed + 55) % 100000 + 1,
                reference_prompt_anchor="cute sky-blue songbird companion with tufted crest, soft storybook art",
            ),
        ]

    def _build_title_and_moral(
        self,
        language: LanguageCode,
        mode: StoryMode,
        topic: Optional[TopicCandidate],
        user_prompt: Optional[str],
    ) -> tuple[str, str, str]:
        if mode == "user_prompt" and user_prompt:
            cleaned = " ".join(user_prompt.strip().split())
            short_title = cleaned[:72] if len(cleaned) > 72 else cleaned
            if language == "te":
                return (
                    f"{short_title}",
                    f"పిల్లల కోసం ప్రత్యేకంగా రూపొందించిన కథ: {cleaned}",
                    "ప్రేమ, సహాయం మరియు ధైర్యం ఎల్లప్పుడూ ఆనందాన్ని తెస్తాయి.",
                )
            if language == "hi":
                return (
                    f"{short_title}",
                    f"बच्चों के लिए एक सुंदर कहानी: {cleaned}",
                    "दयालुता, सच्ची दोस्ती और धैर्य हमेशा जीतते हैं।",
                )
            return (
                short_title.title(),
                f"An original children's adventure inspired by: {cleaned}",
                "Kindness, curiosity, and helping friends make every journey magical.",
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
        durations: List[float],
        characters: List[CharacterProfile],
        user_prompt: Optional[str],
    ) -> List[ScenePlan]:
        hero = characters[0]
        friend = characters[-1]
        motions = ["slow_zoom_in", "pan_right", "gentle_float", "pan_left", "slow_zoom_out", "slow_zoom_in"]
        moods = ["sunny_meadow", "cozy_forest", "river_village", "starry_night", "golden_dawn", "sunny_meadow"]
        topic_hint = (user_prompt or title).strip()

        if language == "te":
            templates = [
                (
                    "శుభోదయం గ్రామం",
                    f"పచ్చని తోటలో {hero.name} తన కొత్త రోజును ఆనందంగా మొదలుపెట్టింది. ({topic_hint})",
                    "ఆకాశం నుండి మెరిసే పూల రేకులు రాలాయి.",
                ),
                (
                    "చిన్న సమస్య",
                    f"దారిలో {friend.name} ఒక చిన్న ఆకు పడవను కోల్పోయి బాధగా కనిపించింది.",
                    "మనం కలిసి వెతుకుదాం అని మిత్రులు నిర్ణయించుకున్నారు.",
                ),
                (
                    "కలిసి చేసిన ప్రయత్నం",
                    f"{hero.name} మరియు {friend.name} ఇద్దరూ ధైర్యంతో కష్టపడి పరిష్కారం కనుగొన్నారు.",
                    "సహాయం చేయడం ఎంత ఆనందంగా ఉందో వారు తెలుసుకున్నారు.",
                ),
                (
                    "ఆనందకరమైన ముగింపు",
                    f"సూర్యాస్తమయం వేళ అందరూ నవ్వుతూ పాడుకున్నారు. {moral}",
                    "శుభరాత్రి చిన్న నేస్తాలారా!",
                ),
            ]
        elif language == "hi":
            templates = [
                (
                    "सुनहरी सुबह",
                    f"हरे-भरे जंगल में {hero.name} अपनी प्यारी सुबह की सैर पर निकला। ({topic_hint})",
                    "चिड़ियों की मीठी चहचहाहट गूंज उठी।",
                ),
                (
                    "एक छोटी उलझन",
                    f"रास्ते में {friend.name} को अपना चमकता हुआ सितारा पत्थर नहीं मिल रहा था।",
                    "मुन्ना ने मुस्कुराकर मदद का हाथ बढ़ाया।",
                ),
                (
                    "मिलजुलकर खोज",
                    f"{hero.name} और {friend.name} ने साथ मिलकर झरने के पास वह सितारा खोज निकाला।",
                    "दोनों खुशी से झूम उठे।",
                ),
                (
                    "प्यारा संदेश",
                    f"शाम होते ही सभी दोस्त एक साथ हंसते-गाते घर लौटे। {moral}",
                    "फिर मिलेंगे अगली कहानी में!",
                ),
            ]
        else:
            templates = [
                (
                    "Morning in the Meadow",
                    f"Under a soft golden sky, {hero.name} set out to explore the story of {topic_hint}.",
                    "Gentle breeze carried warm petals across the path.",
                ),
                (
                    "A Friend in Need",
                    f"Along the mossy trail, {friend.name} lost a glowing acorn lantern near the brook.",
                    "Working together sounded like the best plan!",
                ),
                (
                    "The Kind Solution",
                    f"{hero.name} and {friend.name} followed tiny firefly clues and lifted the lantern safely.",
                    "Both friends cheered as the lantern sparkled brightly.",
                ),
                (
                    "Starry Lesson",
                    f"As twilight painted the hills, every creature smiled together. {moral}",
                    "Sweet dreams and happy adventures!",
                ),
            ]

        scenes: List[ScenePlan] = []
        for idx, dur in enumerate(durations):
            tpl = templates[idx % len(templates)]
            scene_num = idx + 1
            tokens = [c.reference_prompt_anchor for c in characters]
            scenes.append(
                ScenePlan(
                    scene_number=scene_num,
                    title=tpl[0],
                    duration_seconds=dur,
                    visual_prompt=(
                        f"Scene {scene_num}: {tpl[0]}. {hero.reference_prompt_anchor}. "
                        f"Co-starring {friend.reference_prompt_anchor}. Setting mood: {moods[idx % len(moods)]}."
                    ),
                    camera_motion=motions[idx % len(motions)],  # type: ignore[arg-type]
                    background_mood=moods[idx % len(moods)],  # type: ignore[arg-type]
                    characters_present=[hero.name, friend.name],
                    narration_text=tpl[1],
                    dialogue_lines=[
                        DialogueLine(speaker=hero.name, text=tpl[2], emotion="warm")
                    ],
                    music_mood="gentle_lullaby" if scene_num == len(durations) else "playful_wonder",
                    sfx_cues=["soft_chime" if scene_num % 2 == 1 else "gentle_sparkle"],
                    caption_text=tpl[1],
                    character_consistency_tokens=tokens,
                )
            )
        return scenes
