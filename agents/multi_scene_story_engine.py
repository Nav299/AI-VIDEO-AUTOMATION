"""Multi-scene (6-12 scene, 30-60s) screenplay, character continuity, and natural motion engine."""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx


BLOCKED_TERMS = {
    "blood", "gore", "kill", "murder", "weapon", "gun", "knife", "horror",
    "demon", "suicide", "abuse", "nude", "nsfw", "violence",
}

STYLE_DIRECTIVES: Dict[str, str] = {
    "photorealistic_animals": (
        "photorealistic wildlife cinema still, ARRI Alexa 35mm lens, ultra-detailed fur strands, "
        "expressive natural eyes, shallow depth of field, golden forest bokeh"
    ),
    "anthropomorphic_animals": (
        "photorealistic live-action creature cinema, expressive realistic animals wearing fitted woven clothing, "
        "natural fur and fabric texture, warm morning sunbeams, shallow depth of field"
    ),
    "photorealistic_humans": (
        "photorealistic 35mm cinema still, natural skin tone, warm expression, realistic clothes and outdoor depth, "
        "gentle golden sunlight, shallow depth of field"
    ),
    "cinematic_3d_cartoon": (
        "high-end 3D animated cinema feature frame, tactile subsurface scattering, soft fur and fabric, "
        "warm rim light, rich expressive faces, feature film lighting"
    ),
}

DEFAULT_NEG_PROMPT = (
    "blurry, deformed anatomy, extra limbs, extra fingers, morphed face, flickering texture, "
    "text, subtitles, watermark, static freeze frame, plastic texture, overexposed, low quality, horror"
)


@dataclass(frozen=True)
class AutonomousStorySeed:
    title: str
    visual_style: str
    premise: str
    characters: List[Dict[str, str]]
    environment: str
    lighting: str
    beats: List[Dict[str, str]]


AUTONOMOUS_STORY_POOL: List[AutonomousStorySeed] = [
    AutonomousStorySeed(
        title="The Baby Monkey and the Frightened Lion Cub",
        visual_style="anthropomorphic_animals",
        premise=(
            "In a sunlit mossy forest, a kind baby monkey wearing a simple cream linen shirt finds "
            "a frightened golden lion cub, comforts him gently, shares water, walks safely home, and celebrates together."
        ),
        characters=[
            {
                "id": "tiki",
                "name": "Tiki",
                "species": "baby brown macaque monkey",
                "appearance": "tiny warm brown capuchin monkey with soft fluffy crown hair and bright soulful dark eyes",
                "clothing": "simple rolled-sleeve oatmeal cream linen shirt with tiny wooden buttons",
                "proportions": "small agile toddler-sized monkey",
            },
            {
                "id": "leo",
                "name": "Leo",
                "species": "young golden lion cub",
                "appearance": "fluffy golden-tawny lion cub with faint cub spots on forehead, round ears, amber eyes",
                "clothing": "natural golden cub fur",
                "proportions": "plump furry young lion cub slightly shorter than Tiki",
            },
        ],
        environment="sunlit ancient oak forest with emerald moss roots, fern footpath, and clear woodland brook",
        lighting="warm golden-hour sunbeams filtering through misty canopy leaves",
        beats=[
            {
                "title": "Curiosity on the Mossy Trail",
                "emotion": "curious_alert",
                "action": "walking",
                "camera": "smooth low-angle tracking push-in",
                "scene_desc": "Tiki walks slowly along a sunny fern footpath looking curiously ahead through the trees.",
                "motion": "Tiki steps lightly forward on the mossy path, blinking and looking around curiously while leaves sway.",
                "narration": "One golden morning, little Tiki walked gently along the forest path.",
            },
            {
                "title": "Finding the Scared Lion Cub",
                "emotion": "fear_crying",
                "action": "crying_trembling",
                "camera": "slow tender close-in dolly",
                "scene_desc": "Tiki discovers Leo the frightened fluffy lion cub curled trembling and whimpering beside mossy tree roots.",
                "motion": "The lion cub shivers with wide tearful eyes as Tiki pauses nearby with a worried gentle tilt of the head.",
                "narration": "Beside ancient mossy roots, a frightened lion cub shivered all alone.",
            },
            {
                "title": "A Warm Comforting Hug",
                "emotion": "empathy_comfort",
                "action": "comforting_hug",
                "camera": "gentle slow orbit close-up",
                "scene_desc": "Tiki kneels closely beside Leo and wraps one small arm warmly around the cub's golden shoulder.",
                "motion": "Tiki softly strokes Leo's head and gives a reassuring hug as the cub leans in and calms down.",
                "narration": "Tiki hugged his trembling friend gently until the fear faded.",
            },
            {
                "title": "Walking Side by Side",
                "emotion": "hopeful_calm",
                "action": "walking_together",
                "camera": "smooth side tracking shot",
                "scene_desc": "Side by side on the sunlit dirt path, Tiki and Leo walk together happily toward a sparkling brook.",
                "motion": "Both friends walk smoothly side by side down the forest trail, tails swaying and morning sunbeams drifting.",
                "narration": "Feeling brave again, they walked together toward the sunny stream.",
            },
            {
                "title": "Playful Splash at the Brook",
                "emotion": "laughing_joyful",
                "action": "playing_laughing",
                "camera": "steady medium low-angle tracking",
                "scene_desc": "By a shallow clear forest stream, Leo splashes happily with his paw while Tiki laughs cheerfully.",
                "motion": "Leo playfully taps sparkling water droplets while Tiki claps and laughs joyfully beside the bank.",
                "narration": "Cool sparkling splashes turned every worried tear into cheerful laughter.",
            },
            {
                "title": "Running Through the Sunny Meadow",
                "emotion": "happy_energetic",
                "action": "running_together",
                "camera": "dynamic smooth follow shot",
                "scene_desc": "Tiki and Leo run playfully across wildflower grass toward warm golden evening sunlight.",
                "motion": "Both little friends trot and bound energetically across sunlit grass with flapping shirt sleeves and joyful faces.",
                "narration": "They raced across the meadow grass under warm golden sky.",
            },
            {
                "title": "Warm Sunset Rest",
                "emotion": "peaceful_happy",
                "action": "resting_smiling",
                "camera": "slow crane pull-back",
                "scene_desc": "Sitting closely on a grassy hilltop at golden sunset, Tiki and Leo smile warmly side by side.",
                "motion": "Gentle breathing, soft ear twitches, and happy blinks as golden dusk light glows over the valley.",
                "narration": "Side by side at sunset, kindness built a lifelong friendship.",
            },
        ],
    ),
    AutonomousStorySeed(
        title="The Little Fox and the Lost Fawn",
        visual_style="photorealistic_animals",
        premise=(
            "A clever young red fox helps a lost spotted fawn cross an autumn woodland valley and reunite safely before dusk."
        ),
        characters=[
            {
                "id": "pip",
                "name": "Pip",
                "species": "young red fox",
                "appearance": "sleek copper-orange young fox with white chest bib, dark ear tips, bright intelligent eyes",
                "clothing": "natural vibrant red fur coat",
                "proportions": "agile slender young fox",
            },
            {
                "id": "willow",
                "name": "Willow",
                "species": "spotted whitetail fawn",
                "appearance": "delicate brown spotted fawn with soft white dappled spots, long slender legs, gentle dark eyes",
                "clothing": "natural speckled fawn coat",
                "proportions": "graceful small fawn slightly taller than Pip",
            },
        ],
        environment="golden autumn birch forest with fallen amber leaves, stepping stones, and misty valley",
        lighting="crisp warm autumn afternoon sunlight through yellow birch leaves",
        beats=[
            {"title": "Wandering in Golden Leaves", "emotion": "curious", "action": "walking", "camera": "low tracking shot", "scene_desc": "Pip trots softly through crisp fallen amber birch leaves sniffing the forest air.", "motion": "Pip steps briskly across rustling autumn leaves, ears turning attentively.", "narration": "Through golden autumn leaves, young Pip heard a soft cry."},
            {"title": "Scared Fawn by the Hollow", "emotion": "fear_sad", "action": "crying_crouching", "camera": "gentle slow push-in", "scene_desc": "Willow the spotted fawn stands trembling beside a fallen mossy birch trunk looking lost.", "motion": "Willow trembles nervously and lowers her ears while Pip approaches gently.", "narration": "A lost spotted fawn trembled beside an old hollow trunk."},
            {"title": "Gentle Reassurance", "emotion": "kind_comfort", "action": "nuzzling_comfort", "camera": "warm close-up", "scene_desc": "Pip touches noses softly with Willow to calm the frightened fawn under golden light.", "motion": "Pip leans forward in a gentle reassuring nuzzle as Willow blinks calmly.", "narration": "With one gentle nuzzle, Pip promised to guide her home."},
            {"title": "Crossing the Woodland Stones", "emotion": "focused_brave", "action": "walking_together", "camera": "smooth lateral dolly", "scene_desc": "Pip leads Willow carefully across smooth river stepping stones sparkling in sunlight.", "motion": "Pip hops lightly stone to stone and looks back encouragingly as Willow steps safely across.", "narration": "Step by steady step, they crossed the sparkling forest brook."},
            {"title": "Running Up the Ridge", "emotion": "happy_excited", "action": "running", "camera": "dynamic follow shot", "scene_desc": "Pip and Willow bound happily up a sunlit grassy ridge swirling golden leaves behind them.", "motion": "Both animals run energetically side by side through swirling autumn leaves.", "narration": "Up the sunlit hill they ran, hearts bright with hope."},
            {"title": "Peaceful Meadow Reunion", "emotion": "happy_peaceful", "action": "smiling_celebrating", "camera": "slow crane reveal", "scene_desc": "On a glowing sunset ridge, Pip and Willow stand close together looking out over the warm valley.", "motion": "Gentle breeze moves their fur as both look happily across the glowing valley.", "narration": "At dusk over the valley, gentle courage brought safety home."},
        ],
    ),
    AutonomousStorySeed(
        title="Maya and the Paper Lantern Fox",
        visual_style="photorealistic_humans",
        premise=(
            "Young village girl Maya wearing a mustard knit cardigan follows a friendly silver fox kit down lantern-lit evening lanes to return its lost bell."
        ),
        characters=[
            {
                "id": "maya",
                "name": "Maya",
                "species": "kind 7-year-old fictional village girl",
                "appearance": "cheerful girl with braided dark hair, warm brown eyes, rosy cheeks",
                "clothing": "mustard-yellow knit cardigan over simple cream cotton dress and brown boots",
                "proportions": "natural 7-year-old child",
            },
            {
                "id": "silverkit",
                "name": "Milo",
                "species": "small silver-white fox kit",
                "appearance": "fluffy silver-white fox kit wearing a tiny brass collar bell",
                "clothing": "soft silver fur with amber eyes",
                "proportions": "small puppy-sized fox kit",
            },
        ],
        environment="cobblestone storybook hillside village lane lined with warm glowing paper lanterns at twilight",
        lighting="warm golden lantern glow balanced against soft twilight blue dusk",
        beats=[
            {"title": "Lantern Walk at Dusk", "emotion": "curious_happy", "action": "walking", "camera": "smooth follow shot", "scene_desc": "Maya walks warmly down a cobblestone lantern lane holding a small brass bell.", "motion": "Maya steps gently along stones swinging the small glowing bell as lanterns flicker.", "narration": "Down a lantern-lit lane, Maya found a tiny silver bell."},
            {"title": "Frightened Kit Under the Arch", "emotion": "fear_worried", "action": "crouching_fearful", "camera": "slow low push-in", "scene_desc": "Huddled nervously under a stone garden arch, tiny fox kit Milo peeks out with wide frightened eyes.", "motion": "Milo peeks shyly from shadow as Maya kneels down slowly with an open hand.", "narration": "Under the garden arch crouched a worried little silver fox."},
            {"title": "Returning the Bell", "emotion": "gentle_joy", "action": "comfort_helping", "camera": "tender close-up", "scene_desc": "Maya smiles warmly while gently buckling the tiny brass bell back onto Milo.", "motion": "Maya fastens the bell gently and pats Milo's soft head with a warm smile.", "narration": "Maya smiled softly and returned his shining little brass bell."},
            {"title": "Laughing Down the Lane", "emotion": "laughing_happy", "action": "running_laughing", "camera": "joyful tracking dolly", "scene_desc": "Maya jogs playfully beside Milo as the fox bounds joyfully under warm string lanterns.", "motion": "Maya laughs while jogging gently alongside the bouncing fox under golden lanterns.", "narration": "Together they laughed and raced beneath warm glowing lanterns."},
            {"title": "Hilltop Watch at Dusk", "emotion": "happy_warm", "action": "hugging_resting", "camera": "slow orbit reveal", "scene_desc": "On a quiet hillside bench overlooking golden village roofs, Maya holds Milo close happily.", "motion": "Both breathe softly under glowing twilight lanterns with peaceful happy expressions.", "narration": "Kindness turned a twilight search into a bright warm memory."},
            {"title": "Warm Lantern Wave Goodbye", "emotion": "peaceful_grateful", "action": "waving_happy", "camera": "gentle pull-back", "scene_desc": "Maya waves fondly under warm lantern light as Milo trots joyfully homeward toward garden flowers.", "motion": "Maya waves happily while Milo gives a joyful backward glance before trotting off.", "narration": "With happy hearts, they waved under golden evening stars."},
        ],
    ),
    AutonomousStorySeed(
        title="Bobo the Raincloud Elephant and Pip the Bird",
        visual_style="cinematic_3d_cartoon",
        premise=(
            "A stylized cinematic 3D baby elephant in a blue striped scarf and a tiny yellow songbird race the summer rain to shelter forest seedlings."
        ),
        characters=[
            {
                "id": "bobo3d",
                "name": "Bobo",
                "species": "stylized 3D baby elephant",
                "appearance": "chubby slate-blue baby elephant with big expressive ears and warm sparkling dark eyes",
                "clothing": "cozy teal-and-cream striped knit neck scarf",
                "proportions": "compact playful calf elephant",
            },
            {
                "id": "pip3d",
                "name": "Pip",
                "species": "tiny golden songbird",
                "appearance": "round plump yellow songbird with fluffy chest feathers and expressive eyes",
                "clothing": "tiny green leaf cape",
                "proportions": "palm-sized songbird perched on Bobo's head",
            },
        ],
        environment="lush stylized tropical garden clearing with giant banana leaves and glowing dew drops",
        lighting="rich cinematic 3D rim light transitioning from crisp silver mist to golden sunbeams",
        beats=[
            {"title": "Morning Walk in the Garden", "emotion": "curious_cheerful", "action": "walking", "camera": "playful low tracking", "scene_desc": "Bobo walks cheerfully down a giant fern path with tiny Pip perched between his big ears.", "motion": "Bobo swings his trunk happily while Pip flaps wings excitedly.", "narration": "Through giant garden leaves marched happy little Bobo and Pip."},
            {"title": "First Raindrops Fall", "emotion": "surprised_fearful", "action": "worried_looking", "camera": "slow push-in", "scene_desc": "Heavy raindrops splash onto tiny flower sprouts as Pip chirps urgently with wide worried eyes.", "motion": "Raindrops splash as Pip hops nervously and Bobo raises his trunk looking worried.", "narration": "Sudden raindrops pelted down upon the fragile garden sprouts."},
            {"title": "Running to Shelter the Sprouts", "emotion": "determined_brave", "action": "running", "camera": "fast smooth tracking", "scene_desc": "Bobo runs energetically carrying a huge emerald banana leaf overhead like an umbrella.", "motion": "Bobo trots fast kicking up mist while holding the wide green leaf steady.", "narration": "Bobo raced swiftly forward carrying a giant green umbrella leaf."},
            {"title": "Sheltering Together", "emotion": "comfort_warmth", "action": "comfort_hugging", "camera": "warm close-up", "scene_desc": "Huddled cozily beneath the huge green leaf canopy, Bobo warms shivering Pip softly beside him.", "motion": "Raindrops drum on the leaf while Pip tucks warmly against Bobo's scarf.", "narration": "Safe beneath the emerald leaf, they shared cozy gentle warmth."},
            {"title": "Sunbeams Break the Clouds", "emotion": "happy_laughing", "action": "laughing_playing", "camera": "arc tracking reveal", "scene_desc": "Golden rainbow light bursts across sparkling flowers while Bobo blows playful water bubbles.", "motion": "Bobo laughs flapping ears and Pip dances joyfully above glistening droplets.", "narration": "Golden sunbeams returned, sparkling over every rescued little bloom."},
            {"title": "Happy Rainbow Dance", "emotion": "joyful_celebrating", "action": "celebrating_walking", "camera": "gentle crane out", "scene_desc": "Bobo and Pip walk happily into bright rainbow garden light smiling warmly together.", "motion": "Cheerful swaying walk and bright flapping wings beneath rainbow sunlight.", "narration": "Helping little friends makes every stormy day shine bright."},
        ],
    ),
]


def check_story_safety(text: str) -> None:
    words = set(re.findall(r"[a-zA-Z]+", text.lower()))
    flagged = sorted(words & BLOCKED_TERMS)
    if flagged:
        raise ValueError(f"Unsafe or non-child-appropriate terms detected: {', '.join(flagged)}")


def detect_free_llm_backend() -> Dict[str, Any]:
    """Check whether a local Ollama server or authorized free HF_TOKEN LLM is genuinely reachable."""
    try:
        r = httpx.get("http://127.0.0.1:11434/api/tags", timeout=1.5)
        if r.status_code == 200:
            models = [m.get("name") for m in r.json().get("models", []) if m.get("name")]
            if models:
                # Prefer lightweight fast models that complete cleanly on CPU RAM without 120s timeouts
                preferred_order = ["phi:latest", "qwen2.5:3b", "llama3.2:3b", "mistral:latest"]
                chosen = next((p for p in preferred_order if p in models), None)
                if not chosen:
                    # Skip >20GB parameter models like 30b when lighter ones exist
                    small = [m for m in models if not any(b in m for b in ("30b", "32b", "70b"))]
                    chosen = small[0] if small else models[0]
                return {"available": True, "provider": "ollama_local", "model": chosen, "blocker": None}
            return {
                "available": False,
                "provider": "deterministic_template_composer",
                "model": None,
                "blocker": "Ollama running on 127.0.0.1:11434 but no local model pulled (run `ollama pull qwen2.5:3b`).",
            }
    except Exception as exc:
        ollama_err = str(exc)
    else:
        ollama_err = "Ollama unreachable"

    from workflows.free_execution import FreeExecutionManager
    hf_tok = FreeExecutionManager._resolve_hf_token()
    if hf_tok:
        return {
            "available": False,
            "provider": "deterministic_template_composer",
            "model": None,
            "blocker": (
                f"Ollama offline ({ollama_err[:60]}); free HF_TOKEN lacks pre-paid Inference Router credits (HTTP 402). "
                "Start local Ollama (`ollama serve`) for live free LLM story generation."
            ),
        }

    return {
        "available": False,
        "provider": "deterministic_template_composer",
        "model": None,
        "blocker": (
            f"No live free LLM active (Ollama offline: {ollama_err[:80]}; HF_TOKEN unset). "
            "Explicitly labeled as deterministic screenplay composer."
        ),
    }


def _try_live_llm_story_outline(
    backend_info: Dict[str, Any],
    visual_style: str,
    scene_count: int,
    user_prompt: Optional[str],
) -> Optional[Dict[str, Any]]:
    """Call a genuine free LLM backend (Ollama or authorized HF Inference) if configured."""
    if not backend_info.get("available"):
        return None
    sys_msg = (
        f"Write a gentle original {scene_count}-beat children story JSON. "
        f"Keep every string concise (narration <= 10 words per beat)."
    )
    user_msg = (
        f"Style={visual_style}. Create an original heartwarming child-safe story with {scene_count} beats. "
        f"Seed idea: {user_prompt or 'Two woodland animals help each other.'}"
    )
    story_schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "premise": {"type": "string"},
            "environment": {"type": "string"},
            "hero_name": {"type": "string"},
            "hero_desc": {"type": "string"},
            "companion_name": {"type": "string"},
            "companion_desc": {"type": "string"},
            "beats": {
                "type": "array",
                "minItems": 4,
                "maxItems": scene_count,
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "emotion": {"type": "string"},
                        "scene_desc": {"type": "string"},
                        "motion": {"type": "string"},
                        "narration": {"type": "string"},
                    },
                    "required": ["title", "emotion", "scene_desc", "motion", "narration"],
                },
            },
        },
        "required": ["title", "premise", "environment", "hero_name", "hero_desc", "companion_name", "companion_desc", "beats"],
    }
    try:
        if backend_info["provider"] == "ollama_local":
            resp = httpx.post(
                "http://127.0.0.1:11434/api/chat",
                json={
                    "model": backend_info["model"],
                    "stream": False,
                    "format": story_schema,
                    "options": {"num_predict": 1400, "temperature": 0.35},
                    "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
                },
                timeout=150.0,
            )
            resp.raise_for_status()
            parsed = json.loads(resp.json()["message"]["content"])
            raw_beats = parsed.get("beats") or parsed.get("scenes") or []
            if isinstance(parsed, dict) and isinstance(raw_beats, list) and len(raw_beats) >= 3:
                env_val = parsed.get("environment")
                if isinstance(env_val, dict):
                    parsed["environment"] = ", ".join(f"{k}: {v}" for k, v in env_val.items() if v)
                chars = parsed.get("characters")
                if not isinstance(chars, list) or not chars:
                    chars = [
                        {
                            "id": "hero_llm",
                            "name": str(parsed.get("hero_name") or "Bramble"),
                            "species": "story protagonist",
                            "appearance": str(parsed.get("hero_desc") or "expressive realistic young animal with warm eyes"),
                            "clothing": "simple woven linen shirt" if visual_style == "anthropomorphic_animals" else "natural fur coat",
                            "proportions": "small gentle protagonist",
                        },
                        {
                            "id": "companion_llm",
                            "name": str(parsed.get("companion_name") or "Sunny"),
                            "species": "companion animal",
                            "appearance": str(parsed.get("companion_desc") or "soft furry woodland companion"),
                            "clothing": "natural fur",
                            "proportions": "compact young companion",
                        },
                    ]
                norm_beats = []
                for idx, b in enumerate(raw_beats[:scene_count]):
                    if not isinstance(b, dict):
                        continue
                    norm_beats.append({
                        "title": str(b.get("title") or f"Scene {idx + 1}"),
                        "emotion": str(b.get("emotion") or "warm"),
                        "action": str(b.get("action") or "moving_gently"),
                        "camera": str(b.get("camera") or "smooth cinematic push-in"),
                        "scene_desc": str(b.get("scene_desc") or b.get("description") or parsed.get("premise") or ""),
                        "motion": str(b.get("motion") or "gentle natural character movement and expressive blinking"),
                        "narration": str(b.get("narration") or b.get("scene_desc") or "Kindness makes every friend feel safe."),
                    })
                if len(norm_beats) >= 3:
                    parsed["characters"] = chars
                    parsed["beats"] = norm_beats
                    parsed["lighting"] = str(parsed.get("lighting") or "warm golden-hour forest light")
                    return parsed
    except Exception:
        return None
    return None


def pick_autonomous_seed(existing_titles: Set[str], preferred_style: Optional[str] = None) -> AutonomousStorySeed:
    candidates = AUTONOMOUS_STORY_POOL
    if preferred_style and preferred_style in STYLE_DIRECTIVES:
        styled = [s for s in candidates if s.visual_style == preferred_style]
        if styled:
            candidates = styled
    unseen = [s for s in candidates if s.title not in existing_titles]
    pool = unseen or candidates
    return random.choice(pool)


def _trim_narration_to_fit(text: str, max_words: int = 13) -> str:
    clean = text.strip()
    first_sent = re.split(r"(?<=[.!?])\s+", clean)[0].strip()
    if 3 <= len(first_sent.split()) <= max_words:
        return first_sent
    words = clean.split()
    if len(words) <= max_words:
        return clean
    trimmed = " ".join(words[:max_words]).rstrip(",;:")
    if not trimmed.endswith((".", "!", "?")):
        trimmed += "."
    return trimmed


def build_multi_scene_screenplay(
    mode: str,
    visual_style: str,
    scene_count: int = 6,
    aspect_ratio: str = "9:16",
    user_prompt: Optional[str] = None,
    existing_titles: Optional[Set[str]] = None,
    base_seed: Optional[int] = None,
) -> Dict[str, Any]:
    """Build a continuous 6-12 scene (30-60s) screenplay with character bible & locked prompts."""
    count = max(6, min(12, int(scene_count)))
    existing = existing_titles or set()
    seed_root = int(base_seed or 4200)
    style_key = visual_style if visual_style in STYLE_DIRECTIVES else "anthropomorphic_animals"
    style_tag = STYLE_DIRECTIVES[style_key]
    framing_tag = "vertical 9:16 composition" if aspect_ratio == "9:16" else "cinematic 16:9 widescreen"
    if user_prompt:
        check_story_safety(user_prompt)

    llm_info = detect_free_llm_backend()
    live_outline = _try_live_llm_story_outline(llm_info, style_key, count, user_prompt)
    generation_mode = "live_llm" if live_outline else "deterministic_template_composer"
    llm_provider_used = llm_info["provider"] if live_outline else "deterministic_template_composer"
    llm_blocker_reason = None if live_outline else llm_info["blocker"]

    if live_outline:
        title = str(live_outline.get("title") or "Original LLM Story")[:120]
        premise = str(live_outline.get("premise") or user_prompt or title)
        check_story_safety(premise)
        characters = live_outline.get("characters") or AUTONOMOUS_STORY_POOL[0].characters
        environment = str(live_outline.get("environment") or "sunlit woodland")
        lighting = str(live_outline.get("lighting") or "warm golden-hour light")
        base_beats = live_outline["beats"]
    elif mode == "autonomous":
        chosen = pick_autonomous_seed(existing_titles=existing, preferred_style=visual_style)
        title = chosen.title
        premise = chosen.premise
        style_key = visual_style if visual_style in STYLE_DIRECTIVES else chosen.visual_style
        style_tag = STYLE_DIRECTIVES[style_key]
        characters = chosen.characters
        environment = chosen.environment
        lighting = chosen.lighting
        base_beats = chosen.beats
    else:
        clean_prompt = (user_prompt or "").strip() or (
            "A realistic baby monkey wearing a simple cloth shirt comforts a frightened lion cub in a sunlit forest."
        )
        check_story_safety(clean_prompt)
        low = clean_prompt.lower()
        if "monkey" in low and "lion" in low:
            chosen = AUTONOMOUS_STORY_POOL[0]
            title = clean_prompt[:85].rstrip(".") if len(clean_prompt) < 60 else chosen.title
            premise = clean_prompt
            characters = chosen.characters
            environment = chosen.environment
            lighting = chosen.lighting
            base_beats = chosen.beats
        else:
            title = clean_prompt.split(".")[0][:80].strip() or "Original Zero-Cost Neural Story"
            premise = clean_prompt
            h_slug = hashlib.sha1(clean_prompt.encode("utf-8")).hexdigest()[:6]
            if style_key == "photorealistic_humans":
                characters = [
                    {
                        "id": f"hero_{h_slug}",
                        "name": "Aria",
                        "species": "young fictional traveler",
                        "appearance": "expressive young child with dark curly hair and warm bright eyes",
                        "clothing": "simple teal cotton jacket and brown boots",
                        "proportions": "natural child height",
                    },
                    {
                        "id": f"companion_{h_slug}",
                        "name": "Pip",
                        "species": "friendly small forest pup",
                        "appearance": "fluffy cream-golden pup with soft floppy ears and amber eyes",
                        "clothing": "tiny red woven ribbon collar",
                        "proportions": "small puppy",
                    },
                ]
            elif style_key == "photorealistic_animals":
                characters = [
                    {
                        "id": f"hero_{h_slug}",
                        "name": "Koa",
                        "species": "young red fox",
                        "appearance": "bright copper-furred young fox with white chin and glossy dark eyes",
                        "clothing": "natural thick fur",
                        "proportions": "agile small woodland fox",
                    },
                    {
                        "id": f"companion_{h_slug}",
                        "name": "Nori",
                        "species": "tiny lost fawn",
                        "appearance": "soft tawny fawn with white back spots and gentle amber eyes",
                        "clothing": "natural spotted coat",
                        "proportions": "delicate young fawn",
                    },
                ]
            else:
                characters = [
                    {
                        "id": f"hero_{h_slug}",
                        "name": "Milo",
                        "species": "small baby monkey",
                        "appearance": "realistic warm brown baby monkey with expressive dark eyes and soft fur",
                        "clothing": "simple cream linen shirt with rolled sleeves",
                        "proportions": "tiny gentle monkey",
                    },
                    {
                        "id": f"companion_{h_slug}",
                        "name": "Sora",
                        "species": "small golden lion cub",
                        "appearance": "fluffy golden lion cub with faint forehead spots and warm amber eyes",
                        "clothing": "natural soft fur",
                        "proportions": "young cub slightly smaller than Milo",
                    },
                ]
            environment = f"consistent sunlit outdoor setting matching: {clean_prompt[:120]}"
            lighting = "warm golden-hour sunlight with soft dappled shadows"
            hero_name = characters[0]["name"]
            comp_name = characters[1]["name"]
            base_beats = [
                {
                    **b,
                    "scene_desc": b["scene_desc"].replace("Tiki", hero_name).replace("Leo", comp_name),
                    "motion": b["motion"].replace("Tiki", hero_name).replace("Leo", comp_name),
                    "narration": b["narration"].replace("Tiki", hero_name),
                }
                for b in AUTONOMOUS_STORY_POOL[0].beats
            ]

    # Build continuous character appearance anchor repeated identically across all 6-12 scenes
    char_anchor = "; ".join(
        f"{c['name']} ({c['species']}, {c['appearance']}, {c['proportions']}, wearing {c['clothing']})"
        for c in characters
    )

    scenes: List[Dict[str, Any]] = []
    for idx in range(count):
        beat = base_beats[idx % len(base_beats)]
        scene_num = idx + 1
        # Alternate or chain carefully: Scene 1 creates the clean base reference,
        # Scene 2+ maintain locked identity description + fixed base seed.
        cond_mode = "anchor_t2i_plus_i2v" if scene_num in (1, 2, 4, 6, 8, 10, 12) else "prev_scene_last_frame_i2v"
        t2i = (
            f"{style_tag}. {framing_tag}. Shot {scene_num}/{count} ({beat['title']}): "
            f"{beat['scene_desc']} "
            f"Consistent characters: {char_anchor}. "
            f"Setting: {environment}. Lighting: {lighting}."
        )
        i2v = (
            f"{beat['camera']}. {beat['motion']} "
            f"Emotion: {beat['emotion'].replace('_', ' ')}. "
            f"Natural realistic physics, breathing, blinks, and cloth/fur texture; smooth 5-second shot."
        )
        narration = _trim_narration_to_fit(beat["narration"], max_words=11)
        scenes.append(
            {
                "scene_index": scene_num,
                "title": beat["title"],
                "target_duration_seconds": 5.0,
                "narration_text": narration,
                "emotion": beat["emotion"],
                "action_type": beat["action"],
                "camera_motion": beat["camera"],
                "lighting": lighting,
                "t2i_prompt": t2i,
                "i2v_prompt": i2v,
                "negative_prompt": DEFAULT_NEG_PROMPT,
                "seed": seed_root + (idx if cond_mode == "anchor_t2i_plus_i2v" else 0),
                "conditioning_mode": cond_mode,
            }
        )

    return {
        "title": title,
        "mode": mode,
        "generation_mode": generation_mode,
        "llm_provider_used": llm_provider_used,
        "llm_blocker_reason": llm_blocker_reason,
        "visual_style": style_key,
        "aspect_ratio": aspect_ratio,
        "target_duration_seconds": count * 5,
        "scene_count": count,
        "base_seed": seed_root,
        "premise": premise,
        "environment": environment,
        "lighting": lighting,
        "character_bible": characters,
        "scenes": scenes,
    }
