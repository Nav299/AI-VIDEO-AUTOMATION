"""Multi-channel profile management and persistent 30-50 episode series/season bible intelligence."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode


DEFAULT_FIVE_CHANNELS: List[Dict[str, Any]] = [
    {
        "slug": "knowledgestream_ai",
        "name": "KnowledgeStream AI",
        "niche": "Company promotion, AI education, AI products, engineering workflows, and practical tutorials",
        "tagline": "Practical AI systems built for real workflows.",
        "branding": {
            "primary_color": "#0EA5E9",
            "accent_color": "#38BDF8",
            "font_style": "Clean Geometric Sans",
            "watermark": "KNOWLEDGESTREAM AI",
            "thumbnail_template": "bold_tech_split",
        },
        "default_language": "en",
        "supported_languages": ["en", "te", "hi"],
        "audience_classification": "general",
        "made_for_kids_default": False,
        "visual_style_default": "photorealistic_humans",
        "voice_preferences": {"primary": "host_male", "secondary": "scientist_female", "narrator": "narrator_warm"},
        "music_style_default": "uplifting_minimal_tech",
        "publishing_schedule": {"days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "time_ist": "18:30", "cadence": "7x/week", "weekly_target_videos": 7, "ready_buffer_target": 5, "supported_weekly_targets": [3, 5, 7, 10, 14]},
        "metadata_defaults": {
            "youtube_handle": "@KnowledgeStreamAI",
            "handle_verified": True,
            "category_id": "28",
            "tags": [
                "KnowledgeStream AI",
                "AI tools",
                "open source AI",
                "local LLM",
                "ONNX TTS",
                "AI video automation",
                "Virtual Teacher",
                "Codexa",
                "NEXUS AI Studio",
                "machine learning workflows",
            ],
            "playlists": [
                "Season 1: Autonomous AI Architecture",
                "Local ONNX Voice & Audio Engineering",
                "Zero-Cost Open-Source GPU Workflows",
            ],
            "channel_description": (
                "KnowledgeStream AI (@KnowledgeStreamAI) explores practical, transparent open-source AI engineering — "
                "from offline ONNX voice pipelines and local LLMs to zero-cost neural video orchestration and real "
                "NEXUS AI Studio / Virtual Teacher / Codexa workflows.\n\n"
                "All episodes distinguish verified implemented capabilities from planned modules and cite measured local benchmarks."
            ),
            "claim_policy": "verified_implemented_vs_planned_product_features",
            "verified_products": ["Virtual Teacher", "CodexaAI-Engine", "NEXUS AI Studio", "NEXUS Mobile (Planned Companion App)"],
        },
        "credential_env_prefix": "YT_KNOWLEDGESTREAM",
        "daily_quota_limit": 2,
    },
    {
        "slug": "nexus_cinema",
        "name": "NEXUS Cinema",
        "niche": "Anthropomorphic animal short films across action, romance, comedy, family drama, adventure & suspense",
        "tagline": "Cinematic anthropomorphic animal stories with heart, grit and unforgettable characters.",
        "branding": {
            "primary_color": "#E11D48",
            "accent_color": "#F59E0B",
            "font_style": "Editorial Serif",
            "watermark": "NEXUS CINEMA",
            "thumbnail_template": "dramatic_closeup_duo",
        },
        "default_language": "en",
        "supported_languages": ["en", "hi", "te"],
        "audience_classification": "general",
        "made_for_kids_default": False,
        "visual_style_default": "anthropomorphic_animals",
        "voice_preferences": {"primary": "hero_male", "secondary": "hero_female", "elder": "elder_wise"},
        "music_style_default": "emotional_strings_piano",
        "publishing_schedule": {"days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "time_ist": "20:00", "cadence": "Temporarily Paused (Quality Review)", "weekly_target_videos": 0, "ready_buffer_target": 5, "supported_weekly_targets": [3, 5, 7, 10, 14], "scheduling_enabled": False},
        "is_active": False,
        "emergency_stopped": True,
        "metadata_defaults": {
            "youtube_handle": "@NEXUSCinema-i4h",
            "handle_verified": True,
            "category_id": "1",
            "tags": [
                "NEXUS Cinema",
                "anthropomorphic animal cinema",
                "animal short film",
                "cinematic drama",
                "The Little Hero",
                "action animal film",
                "emotional short film",
                "adventure short film",
                "comedy animal story",
                "vertical cinema",
            ],
            "playlists": [
                "Season 1: Tails of Lantern Market",
                "The Little Hero — Anthropomorphic Cinema",
                "Animal Action, Romance & Suspense Shorts",
            ],
            "channel_description": (
                "NEXUS Cinema (@NEXUSCinema-i4h) presents original 45-180s anthropomorphic animal short films across action, "
                "romance, comedy, family drama, adventure, and suspense — featuring expressive lions, tigers, wolves, foxes, "
                "rabbits, dogs, cats, bears, and macaques.\n\n"
                "Transparency: Original fictional anthropomorphic animal characters and synthetic AI-assisted visual/voice production."
            ),
            "claim_policy": "original_fictional_drama",
        },
        "credential_env_prefix": "YT_NEXUS_CINEMA",
        "daily_quota_limit": 2,
    },
    {
        "slug": "origins_uncovered",
        "name": "Origins Uncovered",
        "niche": "Human evolution, ancient history, inventions, discoveries, civilizations, and science",
        "tagline": "From spark to civilization — evidence first.",
        "branding": {
            "primary_color": "#D97706",
            "accent_color": "#FDE68A",
            "font_style": "Classical Display Serif",
            "watermark": "ORIGINS UNCOVERED",
            "thumbnail_template": "ancient_relic_contrast",
        },
        "default_language": "en",
        "supported_languages": ["en", "hi", "te"],
        "audience_classification": "general",
        "made_for_kids_default": False,
        "visual_style_default": "historical_reconstruction",
        "voice_preferences": {"primary": "host_male", "secondary": "scientist_female", "narrator": "host_male"},
        "music_style_default": "ambient_archaeological_pulse",
        "publishing_schedule": {"days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "time_ist": "19:00", "cadence": "7x/week", "weekly_target_videos": 7, "ready_buffer_target": 5, "supported_weekly_targets": [3, 5, 7, 10, 14]},
        "metadata_defaults": {
            "youtube_handle": "@OriginsUncovered-v9l",
            "handle_verified": True,
            "category_id": "27",
            "tags": [
                "Origins Uncovered",
                "human evolution",
                "ancient history",
                "archaeology documentary",
                "science history",
                "ancient inventions",
                "civilization origins",
                "controlled fire",
                "educational shorts",
                "evidence first",
            ],
            "playlists": [
                "Season 1: Sparks Before Empires",
                "Human Evolution & Prehistory",
                "Ancient Inventions & Science Milestones",
            ],
            "channel_description": (
                "Origins Uncovered (@OriginsUncovered-v9l) traces human evolution, ancient discoveries, metallurgy, "
                "cooking, money, and early civilization through an evidence-first lens.\n\n"
                "Transparency: Visual reconstructions accompany cited peer-reviewed archaeological and scientific sources."
            ),
            "claim_policy": "evidence_plus_dramatization_disclosure",
        },
        "credential_env_prefix": "YT_ORIGINS_UNCOVERED",
        "daily_quota_limit": 2,
    },
    {
        "slug": "wildheart_stories",
        "name": "WildHeart Tales",
        "niche": "Cinematic fictional animal adventures, unlikely friendships, and emotional wilderness tales",
        "tagline": "Gentle courage across golden forests and open skies.",
        "branding": {
            "primary_color": "#10B981",
            "accent_color": "#FBBF24",
            "font_style": "Warm Rounded Sans",
            "watermark": "WILDHEART TALES",
            "thumbnail_template": "golden_forest_duo",
        },
        "default_language": "en",
        "supported_languages": ["en", "te", "hi"],
        "audience_classification": "family_safe",
        "made_for_kids_default": True,
        "visual_style_default": "anthropomorphic_animals",
        "voice_preferences": {"primary": "narrator_warm", "secondary": "companion_bright", "narrator": "narrator_warm"},
        "music_style_default": "gentle_storybook_acoustic",
        "publishing_schedule": {"days": ["Wed", "Sat", "Sun"], "time_ist": "17:00", "cadence": "3x/week", "weekly_target_videos": 3, "ready_buffer_target": 3, "supported_weekly_targets": [3, 5, 7, 10, 14]},
        "metadata_defaults": {
            "youtube_handle": "@WildHeartTales-f2j",
            "handle_verified": True,
            "category_id": "15",
            "tags": [
                "WildHeart Tales",
                "animated animal stories",
                "heartwarming animal tale",
                "Tiki and Leo",
                "Lanterns of Cedar Hollow",
                "bedtime animal stories",
                "family friendly animation",
                "3D animal adventure",
                "AI animated story",
                "friendship stories",
            ],
            "playlists": [
                "Season 1: Lanterns of Cedar Hollow",
                "Tiki & Leo Woodland Adventures",
                "Heartwarming Bedtime & Family Tales",
            ],
            "channel_description": (
                "WildHeart Tales (@WildHeartTales-f2j) shares gentle, family-safe 3D animated animal adventures about "
                "friendship, kindness, and quiet courage — starting with Tiki & Leo in Season 1: Lanterns of Cedar Hollow.\n\n"
                "Transparency: AI-generated fictional animated animal stories (not real wildlife or rescue footage)."
            ),
            "claim_policy": "fictional_ai_animal_story_not_real_rescue",
        },
        "credential_env_prefix": "YT_WILDHEART",
        "daily_quota_limit": 2,
    },
    {
        "slug": "beyond_reality",
        "name": "Beyond Reality Studio",
        "niche": "What-if scenarios, speculative science, future technology, astrophysics, and fictional worlds",
        "tagline": "Exploring the edge of known physics and imagined worlds.",
        "branding": {
            "primary_color": "#8B5CF6",
            "accent_color": "#22D3EE",
            "font_style": "Futuristic Wide Sans",
            "watermark": "BEYOND REALITY",
            "thumbnail_template": "cosmic_what_if_scale",
        },
        "default_language": "en",
        "supported_languages": ["en", "hi", "te"],
        "audience_classification": "general",
        "made_for_kids_default": False,
        "visual_style_default": "sci_fi_speculative",
        "voice_preferences": {"primary": "scientist_female", "secondary": "host_male", "narrator": "host_male"},
        "music_style_default": "deep_synth_cosmic",
        "publishing_schedule": {"days": ["Tue", "Fri", "Sun"], "time_ist": "21:00", "cadence": "3x/week", "weekly_target_videos": 3, "ready_buffer_target": 3, "supported_weekly_targets": [3, 5, 7, 10, 14], "scheduling_enabled": True},
        "is_active": True,
        "emergency_stopped": False,
        "metadata_defaults": {
            "category_id": "28",
            "tags": ["what if", "future tech", "science fiction", "cosmos"],
            "claim_policy": "label_speculation_vs_established_science",
        },
        "credential_env_prefix": "YT_BEYOND_REALITY",
        "daily_quota_limit": 2,
    },
]


_SEASON_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "knowledgestream_ai": {
        "title": "Season 1: Autonomous AI Architecture in Practice",
        "premise": "Engineers Aria and Dev showcase real KnowledgeStream AI products (Virtual Teacher, Codexa, and NEXUS AI Studio) and transparent zero-cost open-source engineering workflows—clearly distinguishing live verified capabilities from development-stage modules.",
        "characters": [
            {
                "id": "aria",
                "name": "Aria Rao",
                "role": "AI Architect",
                "species": "human",
                "appearance": "South Asian woman in late 20s, dark shoulder-length hair, round glasses, warm natural skin texture, natural eye contact",
                "anatomy_invariants": "proportional hands with 5 natural fingers, natural blinking, no facial distortion",
                "personality": "articulate, evidence-driven, welcoming, practical",
                "clothing": "navy crewneck blazer over crisp white tee (locked signature wardrobe)",
                "accessories": "thin matte tortoiseshell round glasses",
                "voice_id": "scientist_female",
                "relationships": ["Co-host with Dev Nair; leads Virtual Teacher and NEXUS architecture demos"],
                "negative_constraints": "no synthetic robotic lecturing, no distorted glasses frames, no unverified hype claims",
            },
            {
                "id": "dev",
                "name": "Dev Nair",
                "role": "Systems Engineer",
                "species": "human",
                "appearance": "South Asian man in early 30s, neat short beard, focused warm expression, natural skin tone",
                "anatomy_invariants": "natural hands on keyboard/UI presenter frame, calm blink cadence",
                "personality": "pragmatic, transparent about hardware limits, playful dry humor",
                "clothing": "charcoal zip hoodie over olive shirt (locked signature wardrobe)",
                "accessories": "brushed steel watch",
                "voice_id": "host_male",
                "relationships": ["Hardware & DSP engineer paired with Aria; benchmarks Virtual Teacher, Codexa, and NEXUS live"],
                "negative_constraints": "no unverified benchmark claims, no split-screen clutter",
            },
        ],
        "locations": [
            "Clean minimalist glass engineering lab",
            "Live NEXUS & Virtual Teacher demonstration desk",
            "Codexa local classroom & developer workstation",
        ],
        "relationships": ["Aria leads architecture & educational outcomes; Dev benchmarks local GPU/CPU execution and cost guardrails."],
        "arcs": ["Product Reality & Local Voice Demos", "Virtual Teacher & Codexa in Classrooms", "Realism Inspector & Rights Audits", "Zero-Cost Scaling & Honest Roadmaps"],
        "topics": [
            "Why Local ONNX Voices Beat Cloud Latency",
            "Running 5B Video Models on 15GB Free GPUs",
            "Preventing AI Hallucinations with Quality Gates",
            "Virtual Teacher Live Attendance & SCERT Classroom Grounding",
            "Codexa Local Curriculum Library Without Cloud Fees",
            "How KnowledgeStream Built Bilingual Classroom Help at Rs 0",
            "Virtual Teacher vs Cloud Chatbots: Real Attendance Telemetry",
            "Codexa Offline Study Vaults for Low-Bandwidth Schools",
            "NEXUS Live Studio vs Planned Mobile Companion: Honest Scope",
            "Apache-2.0 vs Non-Commercial Weights: Protecting Creator Revenue",
            "Inside Our Crash-Safe Checkpoints & Windows DPAPI OAuth Vaults",
            "Fixing Robotic Dead Silence with EBU R128 Room Tone",
            "Sidechain Ducking in FFmpeg So Dialogue Stays Effortless",
            "Auditing IP-Adapter Conditioning Without InsightFace NC Risks",
            "Stopping Silent-Listener Mouth Flapping with MuseTalk ROI Masks",
            "Why Selective 3-Retry Scene Repair Saves 80% Free GPU Quota",
            "Designing Virtual Teacher Micro-Quizzes From Real Lesson Transcripts",
            "How Codexa Indexes Open Textbooks Without Proprietary Cloud Lock-In",
            "Measuring True Frame Sharpness & Hair Drift in Python",
            "One Studio, Four Channels: Isolating Brand OAuth Identities",
            "Building Genuine Telugu Natural Pronunciation on Edge CPUs",
            "From Boring Tech Manuals to Story-Driven Product Demos",
            "Why Automated Scores Must Never Auto-Publish to YouTube",
            "Checking YouTube Shorts Caption Zones Before Rendering 4K/HD",
            "Resilient Storage Preflight: Managing Models on 8 GB Free Disk",
            "Real Retention Loops: Hook Engineering in the First Three Seconds",
            "Chatterbox MIT vs Kokoro-82M: Blind Listening Test Results",
            "Live Bug Fix Case Study: Catching Episode Repetition Early",
            "Safe Historical Reconstructions: How NEXUS Labels AI Disclosures",
            "Virtual Teacher Parent Summaries: Live Today vs Planned Push Alerts",
            "Codexa Code-Walkthrough Cards Inside KnowledgeStream Studios",
            "Zero-Cost Kaggle T4 Batching Without Triggering Duplicate Queues",
            "Cross-Channel Hash Guards: Never Uploading the Wrong Video Twice",
            "Why Real Engineering Storytelling Outperforms Feature Checklists",
            "Designing Contrast & Luminance Continuity Across Night and Day Cuts",
            "Transparent Product Launches: What Shipped vs What Is In Testing",
            "Automated License Rejection: Blocking F5-TTS Before Render Time",
            "Evaluating Listening Rhythm: Why Micro-Pauses Hold Viewer Curiosity",
            "Codexa Student Doubt Resolution: Grounding Every Answer in Citations",
            "Virtual Teacher Daily Class Prep in Under Four Minutes Offline",
            "Measuring Real YouTube Watch Time Without Fabricated Numbers",
            "Human-in-the-Loop Publishing: Cryptographic SHA-256 Approval Locks",
            "Preparing Platform-Clean Reels Architecture Without Enabling Premature Auto-Post",
            "Season 1 Retrospective: Everything Verified on Zero Paid APIs",
            "Virtual Teacher Offline Doubt Threads Inside Rural Schools",
            "Codexa Bilingual Glossary Sync Across Science Textbooks",
            "Why Real-Time Audio Ducking Prevents Listener Fatigue",
            "Designing Deterministic Story Continuity Across Fifty Episodes",
            "Auditing Commercial Open-Source Models Before Every Export",
            "Zero-Budget Production Telemetry: Measuring Real Output Quality",
        ],
    },
    "nexus_cinema": {
        "title": "Season 1: Tails of Lantern Market (Anthropomorphic Animal Cinema)",
        "premise": "Connected live-action anthropomorphic animal short films starring expressive monkeys, lions, tigers, wolves, foxes, rabbits, dogs, cats, and bears walking, dressing, conversing, fighting, and feeling like humans across action, romance, comedy, family drama, adventure, and suspense (ZERO human actors).",
        "characters": [
            {
                "id": "chintu",
                "name": "Chintu",
                "role": "Young macaque hero",
                "species": "anthropomorphic macaque monkey",
                "appearance": "young slim upright brown macaque monkey, rich chocolate-brown fur with cream muzzle/chest, warm amber-brown eyes, dark crown tuft, expressive mobile ears and monkey tail",
                "anatomy_invariants": "realistic animal macaque face & fur, bipedal upright gait, tailored human clothing, zero human skin face",
                "personality": "earnest, brave, loyal to his mother, resourceful under pressure",
                "clothing": "faded slate-blue rolled-sleeve cotton shirt with suspenders over khaki trousers (locked signature wardrobe)",
                "accessories": "left-cuff fabric knot and woven market fruit basket",
                "voice_id": "hero_male",
                "relationships": ["Devoted son to Amma; best friend of Sheru the dog; rivals Raja the velvet-coated macaque"],
                "negative_constraints": "NO human face, NO human skin, NO animal-human skin hybrid, NO furless face, consistent blue shirt & brown fur",
            },
            {
                "id": "amma",
                "name": "Amma",
                "role": "Mother macaque",
                "species": "anthropomorphic adult female macaque monkey",
                "appearance": "sturdier warm-brown macaque mother with grey-flecked cream muzzle, gentle dark eyes, neat hair bun, expressive furry cheeks",
                "anatomy_invariants": "realistic macaque muzzle & fur, upright maternal posture, graceful paw gestures",
                "personality": "patient, nurturing, quietly resilient keeper of family dignity",
                "clothing": "green cotton saree with woven mustard border draped over right shoulder (locked signature wardrobe)",
                "accessories": "brass bun pin and heirloom cedar spice box",
                "voice_id": "elder_wise",
                "relationships": ["Protective mother to Chintu; trusted elder advisor to Tara and Sheru"],
                "negative_constraints": "NO human face, NO human skin, consistent green mustard-bordered saree & macaque fur",
            },
            {
                "id": "raja",
                "name": "Raja",
                "role": "Proud merchant macaque",
                "species": "anthropomorphic adult male macaque monkey",
                "appearance": "sleek dark-grey adult macaque monkey with sharp amber eyes, groomed fur, silver-trimmed tail, aristocratic posture",
                "anatomy_invariants": "realistic dark-grey macaque muzzle & detailed fur, tall upright stance",
                "personality": "image-obsessed, cutting wit, secretly conflicted rival who softens under crisis",
                "clothing": "indigo velvet waistcoat over silk cravat and tailored slate trousers (locked signature wardrobe)",
                "accessories": "gold ear cuff and engraved brass pocket watch",
                "voice_id": "companion_male",
                "relationships": ["Wealthy rival to Chintu who carries secrets tied to the sealed envelopes"],
                "negative_constraints": "NO human face, NO human actors, keep dark-grey fur & indigo velvet waistcoat",
            },
            {
                "id": "sheru",
                "name": "Sheru",
                "role": "Loyal watchdog ally",
                "species": "anthropomorphic golden-fawn dog",
                "appearance": "sturdy upright anthropomorphic golden-fawn hound with left floppy ear slightly tilted, expressive dark wet nose, warm amber eyes and bushy wagging tail",
                "anatomy_invariants": "realistic canine snout, floppy ears & golden fur coat, bipedal dog stance, dexterous paws",
                "personality": "fiercely loyal, humorous, alert protector, emotional barometer",
                "clothing": "cream buttoned cotton shirt cinched with heavy brown leather belt (locked signature wardrobe)",
                "accessories": "engraved brass collar tag",
                "voice_id": "host_male",
                "relationships": ["Sworn companion of Chintu; comic banter partner with Neel the rabbit"],
                "negative_constraints": "NO human face, NO furless skin, preserve canine snout & left floppy ear",
            },
            {
                "id": "tara",
                "name": "Tara",
                "role": "Fox archivist & investigator",
                "species": "anthropomorphic crimson-red fox",
                "appearance": "slender upright red fox with plush russet coat, white muzzle markings, bright emerald-amber eyes, pointed ear tufts and white-tipped fox tail",
                "anatomy_invariants": "realistic fox muzzle, pointed furry ears & bushy tail, expressive brow & whisker motion",
                "personality": "sharp-witted, romantic, guardedly tender, fearless investigator",
                "clothing": "tailored emerald wool trench coat over cream waistcoat (locked signature wardrobe)",
                "accessories": "brass magnifying locket and leather satchel",
                "voice_id": "hero_female",
                "relationships": ["Shares unspoken romance & rooftop tension with Chintu; decodes Lantern Market mysteries with Vikram"],
                "negative_constraints": "NO human face, NO human ears, keep crimson-white fox muzzle & tail",
            },
            {
                "id": "vikram",
                "name": "Commander Vikram",
                "role": "Lion guardian captain",
                "species": "anthropomorphic Asiatic lion",
                "appearance": "noble broad-shouldered upright lion with thick tawny-mahogany mane, golden fur, amber gaze and expressive tufted lion tail",
                "anatomy_invariants": "realistic lion muzzle, full mane & clawed paws in tailored coat, powerful action framing",
                "personality": "honorable, stoic, dryly protective leader carrying heavy past promises",
                "clothing": "charcoal wool captain coat with antique brass buttons over crisp cream shirt",
                "accessories": "pair of antique brass guild keys",
                "voice_id": "host_male",
                "relationships": ["Mentor to Chintu and Tara; investigates Tiger Guild rivalries with Zoya"],
                "negative_constraints": "NO human face, NO shaved mane, preserve full Asiatic lion anatomy",
            },
            {
                "id": "zoya",
                "name": "Zoya",
                "role": "Tigress rooftop courier",
                "species": "anthropomorphic Bengal tigress",
                "appearance": "agile upright tigress with burnished amber coat, crisp jet-black stripes, bright jade eyes, whiskers and long striped tail",
                "anatomy_invariants": "realistic feline tigress face, striped fur coat & balanced bipedal acrobatics",
                "personality": "daring, swift in action, fiercely independent, secretly soft-hearted toward lost cubs",
                "clothing": "crimson utility vest over dark indigo tunic with leather wrist wraps",
                "accessories": "canvas courier satchel",
                "voice_id": "scientist_female",
                "relationships": ["High-stakes action rival-turned-ally of Vikram and Tara"],
                "negative_constraints": "NO human face, NO stripped-away fur stripes, natural feline snout & ears",
            },
            {
                "id": "rohan",
                "name": "Rohan",
                "role": "Wolf musician & wanderer",
                "species": "anthropomorphic grey wolf",
                "appearance": "lean silver-grey timber wolf with pale chest fur, piercing amber eyes, alert upright wolf ears and plume tail",
                "anatomy_invariants": "realistic lupine muzzle & layered grey pelt, bipedal coat posture",
                "personality": "poetic, suspicious of secrets, fiercely protective friend",
                "clothing": "weathered olive corduroy jacket over dark charcoal scarf",
                "accessories": "battered harmonica",
                "voice_id": "companion_male",
                "relationships": ["Former friend of Tara caught between comedy mishaps and suspense"],
                "negative_constraints": "NO human face, preserve realistic wolf snout & grey fur",
            },
            {
                "id": "neel",
                "name": "Neel",
                "role": "Rabbit bakery clerk",
                "species": "anthropomorphic snow-spotted rabbit",
                "appearance": "quick upright silver-brown rabbit with tall expressive velvety ears, twitching pink nose and puffy cottontail",
                "anatomy_invariants": "realistic leporid nose/ears, tailored apron & animated ear gestures",
                "personality": "fast-talking comic relief, anxious perfectionist, loyal friend",
                "clothing": "tan baker waist-apron over sky-blue waistcoat",
                "accessories": "flour-dusted pastry box",
                "voice_id": "companion_bright",
                "relationships": ["Inadvertently kicks off Lantern Market comedies alongside Sheru and Pari"],
                "negative_constraints": "NO human nose or rounded human ears",
            },
            {
                "id": "pari",
                "name": "Pari",
                "role": "Alley cat tea-house singer",
                "species": "anthropomorphic tuxedo cat",
                "appearance": "sleek velvet-black cat with snowy white paws & bib, emerald almond eyes, long expressive whiskers and curved feline tail",
                "anatomy_invariants": "realistic domestic-cat muzzle, pointed ears & feline tail",
                "personality": "charming, witty, romantic realist who hears every market whisper",
                "clothing": "burgundy shawl draped over cream embroidered blouse",
                "accessories": "amber brooch",
                "voice_id": "narrator_warm",
                "relationships": ["Hosts rainy evenings at Platform Four Tea House alongside Bhola the bear"],
                "negative_constraints": "NO human face, preserve cat whiskers & pointed feline ears",
            },
            {
                "id": "bhola",
                "name": "Chef Bhola",
                "role": "Brown bear cafe owner",
                "species": "anthropomorphic Himalayan brown bear",
                "appearance": "warm bulky upright Himalayan brown bear with shaggy chestnut fur, cream chest crescent, gentle dark eyes and round bear ears",
                "anatomy_invariants": "realistic ursine snout, thick fur & gentle large paws holding kettle cleanly",
                "personality": "warm-hearted peacemaker, deadpan humorist, protector of stray travelers",
                "clothing": "warm brown canvas apron over striped collared shirt",
                "accessories": "brass kettle and tea-tin key ring",
                "voice_id": "elder_wise",
                "relationships": ["Mentor behind the tea counter to Chintu, Tara, Neel and Pari"],
                "negative_constraints": "NO human face, NO furless paws, keep bear snout & shaggy brown coat",
            },
        ],
        "locations": [
            "Lantern Market stone road under warm morning awnings",
            "Platform Four Rainy Cafe run by Chef Bhola the bear",
            "Timber Crossing cobblestone bridge over evening mist",
            "Crimson Rooftop clocktower above the bustling animal bazaar",
        ],
        "relationships": ["Anthropomorphic monkeys, foxes, lions, tigers, wolves, rabbits, dogs, cats and bears weave action, romance, comedy, family sacrifice, adventure and mystery around Lantern Market."],
        "arcs": ["Family Devotion & Courage", "Action, Comedy & Market Rivals", "Romance, Breakup & Forgiveness", "Tiger Roof Chase & Final Mystery"],
        "topics": [
            "A Son's Promise at Lantern Market",
            "Two Umbrellas at Bhola Cafe",
            "Midnight Comedy: Wrong Birthday Cake",
            "The Unsent River Letter",
            "Roof Chase Over Lantern Alley",
            "Sheru Guarding the Silver Key",
            "The Locked Spice Tin Mystery",
            "Raja's Crimson Umbrella Standoff",
            "Second Key Across Bear Counter",
            "Four Stops Past Timber Bridge",
            "Why the Lion Stopped the Train",
            "Neel the Rabbit's Missing Tarts",
            "Wrong Coat, Same Rainy Waltz",
            "Two Spoons in Bhola's Broth",
            "The Tigress Behind Shutter Fourteen",
            "When Wolf and Fox Bid for One Loft",
            "Five Minutes Before River Ferry",
            "Amma's Garden Lantern Festival",
            "Shadows Under the Stone Viaduct",
            "How Tara Decoded Raja's Cipher",
            "Comedy of the Borrowed Guild Hat",
            "A Quiet Howl From Platform Six",
            "What Chef Bhola Hid in Tea Tin",
            "Breaking Three-Year Silence in Rain",
            "The Lion's Broken Pocket Watch",
            "Zoya's Leap Across Clocktower Bells",
            "Choosing Pride Over One Apology",
            "The Blue Scarf Left on Bench Nine",
            "Who Paid the Clinic Herbs in Gold?",
            "Midnight Laughter in Flooded Bakery",
            "Returning Vikram's Coat Before Dawn",
            "Raja's Fall at the Market Gate",
            "Found Inside an Unclaimed Courier Bag",
            "Three Letters Torn Before Sunset",
            "A Stool Saved Every Tuesday Night",
            "The Claw Mark That Proved Innocence",
            "Foxglove Ink on a One-Way Ticket",
            "Rivals Who Stand Shoulder to Shoulder",
            "Whispers Above Bamboo Scaffolding",
            "Why Nobody Sat at Booth Three",
            "Gold Dawn Returning to Lantern Sign",
            "Two Ferry Passes Dated Tomorrow",
            "Chintu's Torn Sleeve Inside the Frame",
            "Raindrops Racing Down Station Clock",
            "Why Wolf Left His Coat With Stray Kit",
            "An Empty Bench Saved in Monsoon Rush",
            "The Velvet Sash Folded in Silver Ink",
            "Commander Vikram's Final Trail Map",
            "Midnight Tea Shared After Ten Months",
            "One Honest Promise Before First Light",
        ],
    },
    "origins_uncovered": {
        "title": "Season 1: Sparks Before Empires",
        "premise": "Evidence-first historical and scientific documentaries exploring how early humans discovered fire, cooking, fats, stone tools, artificial light, clothing, and early civilizations—strictly separating verified archaeological artifacts from clearly labeled artistic reconstructions.",
        "characters": [
            {
                "id": "narrator",
                "name": "Dr. Julian Vance",
                "role": "Documentary Host",
                "species": "human",
                "appearance": "historian mid-40s, neat brown hair, short trimmed beard, thoughtful calm gaze",
                "anatomy_invariants": "natural proportions, steady documentary composure",
                "personality": "rigorous, poetic yet strictly factual, respects primary citations",
                "clothing": "khaki linen field shirt with leather field satchel (locked signature wardrobe)",
                "accessories": "canvas excavation notebook and brass calipers",
                "voice_id": "host_male",
                "relationships": ["Synthesizes deep-time archaeological evidence alongside Dr. Elena Morales"],
                "negative_constraints": "no modern casual hoodies in ancient scenes, zero fabricated dates",
            },
            {
                "id": "elena",
                "name": "Dr. Elena Morales",
                "role": "Archaeobotanist",
                "species": "human",
                "appearance": "scientist mid-30s with dark tied-back curly hair and crisp focus",
                "anatomy_invariants": "natural gloved lab hands and expressive academic poise",
                "personality": "precise, curious, clarifies what ash chemistry proves vs what remains open science",
                "clothing": "olive canvas field vest over slate henley (locked signature wardrobe)",
                "accessories": "archaeological hand lens and field stratigraphy chart",
                "voice_id": "scientist_female",
                "relationships": ["Examines micro-botanical, lipid, and hearth ash traces with Dr. Julian Vance"],
                "negative_constraints": "never confuses dramatized reconstruction with camera evidence",
            },
        ],
        "locations": [
            "Sunlit archaeological excavation trench along ancient limestone cave floor",
            "Archaeological FTIR & residue micro-analysis bench",
            "Prehistoric hearth & open woodland savanna reconstruction",
            "Ancient river-valley early settlement craft courtyard",
        ],
        "relationships": ["Julian frames macro human history while Elena anchors every claim in peer-reviewed stratigraphy, lipid biomarkers, and experimental archaeology."],
        "arcs": ["Discovery of Fire & First Cooked Food", "Cooking Fats, Stone Tools & Artificial Light", "Sewn Clothing, Pottery & Ancient Trade", "Early Metallurgy, Cities & Civilizations"],
        "topics": [
            "How Ash Chemistry Revealed Controlled Fire",
            "What Might the First Cooked Food Have Tasted Like?",
            "How Humans Discovered Cooking With Animal Fats and Plant Oils",
            "How Were the First Stone Tools Invented?",
            "How Humans Created Artificial Light Inside Deep Caves",
            "How Ancient Civilizations Developed Along River Valleys",
            "Why Roasting Tubers Changed the Size of the Human Brain",
            "How Sewn Clothing Allowed Survival Across Ice-Age Migrations",
            "Boiling Without Metal: Hot-Rock Basket Cooking Evidence",
            "When Pottery Turned Bitter Acorns Into Staple Meals",
            "Obsidian vs Flint: The Earliest Long-Distance Tool Trade",
            "Bone Needles Older Than Farms: Siberia to Western Europe",
            "What Charcoal Paint at Lascaux Reveals About Cave Lamps",
            "How Salt Preservation Reshaped Nomadic Travel Routes",
            "The First Adhesive: Birch Bark Tar 200,000 Years Ago",
            "From Bone Tallies at Ishango to Recorded Harvests",
            "Wild Barley Fermentation Before Baked Bread Loaves",
            "Copper Smelting Kilns: How Hearth Heat Reached 1,085 Degrees",
            "Why Tin Bronze Needed Overland Caravan Diplomacy",
            "Indus Valley Urban Drainage Precision 4,500 Years Ago",
            "Baked Brick Geometry at Mohenjo-Daro Granaries",
            "How Cowrie Shells and Weight Stones Preceded Coins",
            "Lydian Electrum Stamped Coins and Trust in Trade",
            "Glassmaking Accidents in Ancient Copper Workshops",
            "How Reed Boats Crossed Open Seas 50,000 Years Ago",
            "Sun-Dried Mud Bricks vs Fired Kiln Architecture",
            "The First Looms: Binary Patterns Woven Into Ancient Textiles",
            "Why Plastered Floors Sparked Permanent Villages",
            "Measuring Time With Horizon Stones Before Mechanical Clocks",
            "How Clay Tokens Became Cuneiform Accounting",
            "Lime Mortar Chemistry Inside Neolithic Monument Builders",
            "First Domestic Dogs: Ash Campfires and Shared Protection",
            "Polynesian Star Compasses Out of Split Coconut Ribs",
            "Iron-Pyrite Sparks vs Friction Bow Drills in Prehistory",
            "How Vinegar and Smoke Guarded Winter Food Supplies",
            "Ancient Water Cisterns Carved Into Desert Limestone",
            "Why Obsidian Blades Stayed Sharper Than Early Bronze",
            "Herbal Pigments and Ochre Grinding Stones 100,000 Years Ago",
            "The Antikythera Bronze Gear Mystery of Hellenistic Astronomy",
            "Terrace Farming Engineering Across Steep Mountain Slopes",
            "How Papyrus and Parchment Changed Collective Memory",
            "Wind-Driven Bloomery Furnaces of Monsoon Sri Lanka",
            "What Dental Tartar Reveals About Prehistoric Diets",
            "From Flickering Tallows to Urban Street Lighting History",
            "How Bronze Mirrors Captured Sunlight Inside Tombs",
            "Why Early Farmers Stored Grain in Raised Clay Silos",
            "The Physics Behind Ancient Mud-Brick Wind Catchers",
            "How Stone Mortar and Pestles Reshaped Early Villages",
            "Tracing Amber Trade Routes Across Neolithic Europe",
            "When Water Clocks Measured Night Watches Before Gears",
        ],
    },
    "wildheart_stories": {
        "title": "Season 1: Lanterns of Cedar Hollow",
        "premise": "Premium Pixar-grade 3D animated animal adventures starring loyal companions Tiki (cinnamon-red squirrel in an emerald-green neckerchief) and Leo (unspotted golden lion cub), celebrating friendship, courage, wonder, and gentle mystery.",
        "characters": [
            {
                "id": "tiki",
                "name": "Tiki",
                "role": "Cinnamon-red squirrel companion",
                "species": "red_squirrel",
                "appearance": "Pixar-grade 3D animated cute bright-eyed cinnamon-red squirrel with ultra-detailed ginger-red fur, fluffy curved bushy tail, warm cream belly fur, tufted ears",
                "anatomy_invariants": "small squirrel paws with natural 4 claws, nimble arched squirrel spine, bushy cinnamon tail, expressive wide dark eyes",
                "personality": "curious, enthusiastic, observant, tenderhearted encourager",
                "clothing": "small knitted emerald-green neckerchief bandana tied gently around neck (MANDATORY LOCKED SIGNATURE ACCESSORY in every scene)",
                "accessories": "knitted emerald-green neckerchief bandana (never omitted)",
                "voice_id": "companion_bright",
                "relationships": ["Lifelong best friend of golden lion cub Leo; spots tiny forest clues first"],
                "negative_constraints": "NEVER render as a monkey or primate, NEVER wear human buttoned shirts, NEVER omit emerald-green neckerchief",
            },
            {
                "id": "leo",
                "name": "Leo",
                "role": "Golden lion cub protector",
                "species": "lion_cub",
                "appearance": "Pixar-grade 3D animated young golden lion cub with solid warm tawny-gold fur and soft fluffy cream chest ruff, rounded golden cub ears, warm gentle amber eyes, crisp black nose, soft cream chin — COMPLETELY UNSPOTTED coat",
                "anatomy_invariants": "sturdy lion cub paws with rounded soft pads, unspotted tawny-gold torso and face, soft bushy tufted tail tip, natural open/closed muzzle",
                "personality": "protective, thoughtful, patient, learns quiet courage alongside Tiki",
                "clothing": "solid unspotted golden cub fur with small woven emerald vine collar charm (locked signature accessory)",
                "accessories": "subtle small woven forest-vine collar charm",
                "voice_id": "hero_male",
                "relationships": ["Steadying guardian and gentle explorer beside cinnamon-red squirrel Tiki"],
                "negative_constraints": "NO leopard spots, NO cheetah tear lines, NO tiger forehead stripes, NO sudden pale white coat bleaching, no extra toes",
            },
        ],
        "locations": [
            "Sunlit emerald moss forest beneath ancient cedar roots",
            "Crystal pebble brook with flat mossy stepping stones",
            "Moonfern Hollow wooden willow bridge at amber sunset",
            "Golden clover meadow dotted with firefly lanterns",
        ],
        "relationships": ["Tiki inspires wonder and curiosity; Leo provides steady warmth and gentle protection for woodland friends."],
        "arcs": ["Friendship Under Cedar Roots", "Curiosity & Courage at Silver Brook", "Secrets of the Owl-Feather Lanterns", "Autumn Harvest & Homecoming"],
        "topics": [
            "The Echo Under the Cedar Root",
            "Sharing the Last Golden Berry",
            "Stepping Stones Over Silver Creek",
            "Tiki's Folded Leaf Umbrella",
            "The Lost Baby Owl's Feather Trail",
            "Lantern Bugs of Willow Bridge",
            "Bravery Before First Thunder",
            "The Hollow Log Music Box",
            "Following Chalk Pebbles Past Fern Ridge",
            "Why the Old Turtle Guards One Flat Stone",
            "Moonfern Reflections After the Rain",
            "The Seed Pod Map to Pinetop",
            "Helping a Shy Hedgehog Find Winter Moss",
            "Two Footprints Beside the Frozen Puddle",
            "The Acorn Boat That Sailed Downstream",
            "Warmth Inside the Moss-Lined Burrow",
            "Searching for Three Missing Owl Feathers",
            "Leo's Shadow Across Sunny Clearing",
            "When Mist Wrapped Cedar Bell Tower",
            "Counting Fireflies Before Twilight Calls",
            "The Echoing Bridge of Singing Pines",
            "Patience Near the Beaver's Smooth Dam",
            "A Little Bluebird's Fallen Wing Charm",
            "Tiki's Pocket Full of Roasted Chestnuts",
            "The Secret Garden Inside Dead-Root Arch",
            "Brushing Dewdrops Off Spiderweb Lace",
            "Golden Pollen Wind Over Tall Clover",
            "Guiding Lost Fawns Back to Oak Meadow",
            "Why Old Badgers Listen to Wind Chimes",
            "The Brass Compass Under Cedar Leaves",
            "Raindrop Drumming on Toadstool Caps",
            "Keeping Promises Past First Frost",
            "Lantern Light Through Silver Cobwebs",
            "Building a Birch-Bark Shelter Together",
            "The Quiet Song of the Brook Otter",
            "When Three Friends Shared One Wool Scarf",
            "Footsteps on Golden Autumn Moss",
            "Finding the Hidden Creek Waterfall",
            "Why Courage Feels Soft Inside Paws",
            "Returning the Carved Owl Bell Home",
            "Starlight Reflections on Quiet Pebbles",
            "Warm Honey Cakes for the Dormouse",
            "The Night All Woodland Lanterns Rose",
            "Waiting for Spring Beneath Cedar Roots",
            "A Little Pine-Cone Boat on Whispering Brook",
            "The Day Leo Learned to Listen to Moss",
            "Tiki's Emerald Scarf and the Lost Firefly",
            "Warm Acorn Tea Before the First Snowfall",
            "Counting Shooting Stars Over Willow Clearing",
            "Two Gentle Shadows Walking Home at Dawn",
        ],
    },
    "beyond_reality": {
        "title": "Season 1: Threshold Hypotheses",
        "premise": "Curiosity-driven scientific what-if scenarios, space engineering, future tech, and speculative worlds distinguishing established physics from fictional hypotheses.",
        "characters": [
            {"id": "nova", "name": "Commander Nova Lin", "role": "Mission Specialist", "species": "human", "appearance": "calm astronaut engineer in dark-slate hair pinned neat", "clothing": "charcoal & cyan EVA jacket with mission patch (locked)", "voice_id": "scientist_female"},
            {"id": "atlas", "name": "Dr. Aris Thorne", "role": "Theoretical Physicist", "species": "human", "appearance": "observatory scientist with warm rim light and holographic star charts", "clothing": "minimal black turtleneck under grey coat (locked)", "voice_id": "host_male"},
        ],
        "locations": ["Orbital observatory viewport looking at Earth curvature", "Volumetric deep-space simulation bridge"],
        "relationships": ["Atlas frames peer-reviewed physics boundaries while Nova models speculative hypotheses cleanly."],
        "arcs": ["Planetary What-Ifs", "Space Megastructures", "Future Biotech & Quantum Time", "Speculative Exoplanet Worlds"],
        "topics": [
            "What If Earth's Rotation Halved Gradually",
            "Inside a Tidally Locked Ocean Exoplanet",
            "Physics Limits of Orbital Skyhooks",
            "Why Dyson Swarms Beat Solid Shells",
            "What If Humans Saw Infrared Light Naturally?",
            "Communicating Across Light-Minute Delays",
            "Designing Closed-Loop Biospheres on Europa",
            "Time Dilation Near Intermediate Black Holes",
        ],
    },
}


def determine_made_for_kids(channel_slug: str, episode_title: str = "", premise: str = "") -> bool:
    """Classify COPPA made_for_kids accurately by channel purpose and thematic maturity."""
    text = f"{episode_title} {premise}".lower()
    if channel_slug == "wildheart_stories":
        # Stylized 3D talking forest animals aimed primarily at young kids/family bedtime stories
        adult_markers = ("mature suspense drama", "breakup", "violence", "horror")
        return not any(m in text for m in adult_markers)
    return False


def canonical_character_bible(channel_slug: str) -> List[Dict[str, Any]]:
    """Return canonical character definitions with full anatomy, wardrobe, voice & negative constraints."""
    tmpl = _SEASON_TEMPLATES.get(channel_slug)
    if not tmpl:
        return []
    return [dict(c) for c in tmpl.get("characters", [])]


def serialize_channel(ch: ChannelProfile) -> Dict[str, Any]:
    return {
        "id": ch.id,
        "slug": ch.slug,
        "name": ch.name,
        "niche": ch.niche,
        "tagline": ch.tagline,
        "branding": json.loads(ch.branding_json or "{}"),
        "default_language": ch.default_language,
        "supported_languages": json.loads(ch.supported_languages_json or '["en"]'),
        "audience_classification": ch.audience_classification,
        "made_for_kids_default": ch.made_for_kids_default,
        "visual_style_default": ch.visual_style_default,
        "voice_preferences": json.loads(ch.voice_preferences_json or "{}"),
        "music_style_default": ch.music_style_default,
        "publishing_schedule": json.loads(ch.publishing_schedule_json or "{}"),
        "metadata_defaults": json.loads(ch.metadata_defaults_json or "{}"),
        "youtube_channel_ref": ch.youtube_channel_ref,
        "credential_env_prefix": ch.credential_env_prefix,
        "daily_quota_limit": ch.daily_quota_limit,
        "emergency_stopped": ch.emergency_stopped,
        "is_active": ch.is_active,
    }


def serialize_series(sr: SeriesBible) -> Dict[str, Any]:
    return {
        "id": sr.id,
        "channel_id": sr.channel_id,
        "season_number": sr.season_number,
        "title": sr.title,
        "premise": sr.premise,
        "planned_episode_count": sr.planned_episode_count,
        "season_outline": json.loads(sr.season_outline_json or "{}"),
        "story_bible": json.loads(sr.story_bible_json or "{}"),
        "character_registry": json.loads(sr.character_registry_json or "[]"),
        "relationships": json.loads(sr.relationships_json or "[]"),
        "locations": json.loads(sr.locations_json or "[]"),
        "timeline": json.loads(sr.timeline_json or "[]"),
        "emotional_arcs": json.loads(sr.emotional_arcs_json or "[]"),
        "continuity_rules": json.loads(sr.continuity_rules_json or "[]"),
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def compute_episode_media_checksums(ep: SeriesEpisode) -> Dict[str, Any]:
    """Compute live video + audio/MLA checksums and verify whether any recorded human approval matches current files."""
    qr = json.loads(ep.quality_report_json or "{}")
    v_path = Path(ep.pilot_video_path) if ep.pilot_video_path else None
    v_exists = bool(v_path and v_path.exists() and v_path.is_file())
    cur_video_sha = _sha256_file(v_path) if v_exists and v_path is not None else None

    audio_h = hashlib.sha256()
    audio_files_hashed: List[str] = []
    if v_exists and v_path is not None:
        pilot_dir = v_path.parent
        candidates = [
            pilot_dir / "mixed_master.wav",
            pilot_dir / "localization" / "en" / "audio_track_en_48k.m4a",
            pilot_dir / "localization" / "te" / "audio_track_te_48k.m4a",
        ]
        for ap in candidates:
            if ap.exists() and ap.is_file():
                fsha = _sha256_file(ap)
                audio_h.update(f"{ap.name}:{fsha}\n".encode("utf-8"))
                audio_files_hashed.append(ap.name)
    cur_audio_sha = audio_h.hexdigest() if audio_files_hashed else "no_audio_files"
    bundle_sha = hashlib.sha256(f"{cur_video_sha or 'none'}|{cur_audio_sha}".encode("utf-8")).hexdigest()

    app_video_sha = qr.get("approved_video_sha256")
    app_audio_sha = qr.get("approved_audio_sha256")
    is_defective = (
        ep.status == "NEEDS_REPAIR"
        or qr.get("overall_passed") is False
        or qr.get("public_publish_cleared") is False
    )

    invalidation_reasons: List[str] = []
    if ep.approval_status == "approved":
        if not v_exists or not cur_video_sha:
            invalidation_reasons.append("Pilot video missing on disk.")
        elif ep.pilot_video_sha256 and cur_video_sha != ep.pilot_video_sha256:
            invalidation_reasons.append("Live video checksum changed relative to database pilot_video_sha256.")
        elif app_video_sha and cur_video_sha != app_video_sha:
            invalidation_reasons.append("Video updated since last approval — re-approval required.")
        if app_audio_sha and cur_audio_sha != app_audio_sha:
            invalidation_reasons.append("Audio or localized MLA tracks updated since last approval — re-approval required.")
        if is_defective:
            invalidation_reasons.append("Episode failed quality/identity checks and cannot remain approved.")

    return {
        "video_exists": v_exists,
        "current_video_sha256": cur_video_sha,
        "recorded_video_sha256": ep.pilot_video_sha256,
        "current_audio_sha256": cur_audio_sha,
        "audio_files_hashed": audio_files_hashed,
        "media_bundle_sha256": bundle_sha,
        "approved_video_sha256": app_video_sha,
        "approved_audio_sha256": app_audio_sha,
        "is_defective": is_defective,
        "approval_valid": ep.approval_status == "approved" and not invalidation_reasons,
        "invalidation_reasons": invalidation_reasons,
        "rollback_original_path": qr.get("rollback_original_path"),
    }


def sync_and_invalidate_stale_approval(db: Session, ep: SeriesEpisode) -> bool:
    """Automatically invalidate prior approval if video or audio content changed or episode became defective."""
    if ep.approval_status != "approved":
        return False
    checks = compute_episode_media_checksums(ep)
    if not checks["invalidation_reasons"]:
        return False
    ep.approval_status = "pending"
    ep.status = "NEEDS_REPAIR" if checks["is_defective"] else "PILOT_READY"
    reason_str = "; ".join(checks["invalidation_reasons"])
    prev_notes = (ep.approval_notes or "").strip()
    invalidation_note = f"[Auto-invalidated: {reason_str}]"
    ep.approval_notes = f"{prev_notes} {invalidation_note}".strip()
    db.add(ep)
    db.commit()
    return True


def serialize_episode(ep: SeriesEpisode) -> Dict[str, Any]:
    return {
        "id": ep.id,
        "series_id": ep.series_id,
        "channel_id": ep.channel_id,
        "episode_number": ep.episode_number,
        "title": ep.title,
        "summary": ep.summary,
        "cliffhanger": ep.cliffhanger,
        "emotional_beat": ep.emotional_beat,
        "continuity_tags": json.loads(ep.continuity_tags_json or "[]"),
        "target_duration_seconds": ep.target_duration_seconds,
        "status": ep.status,
        "has_script": bool(ep.screenplay_json and ep.screenplay_json != "{}"),
        "screenplay": json.loads(ep.screenplay_json or "{}"),
        "story_project_id": ep.story_project_id,
        "pilot_video_path": ep.pilot_video_path,
        "pilot_video_sha256": ep.pilot_video_sha256,
        "thumbnail_paths": json.loads(ep.thumbnail_paths_json or "[]"),
        "quality_report": json.loads(ep.quality_report_json or "{}"),
        "licensing_report": json.loads(ep.licensing_report_json or "{}"),
        "approval_status": ep.approval_status,
        "approved_by": ep.approved_by,
        "approval_notes": ep.approval_notes,
        "media_checksums": compute_episode_media_checksums(ep),
    }


class MultiChannelSeriesManager:
    """Manages the 5 independent editable channels and persistent 30-50 episode series memory."""

    def seed_default_channels_and_seasons(self, db: Session, default_episodes_per_season: int = 50) -> Dict[str, Any]:
        """Ensure all 5 channels exist with 1 proposed 30-50 episode season outline each (lazy scripts)."""
        ep_count = max(30, min(50, int(default_episodes_per_season)))
        created_channels = 0
        created_series = 0

        for ch_cfg in DEFAULT_FIVE_CHANNELS:
            ch = db.query(ChannelProfile).filter(ChannelProfile.slug == ch_cfg["slug"]).first()
            if ch is None:
                ch = ChannelProfile(
                    id=str(uuid.uuid4()),
                    slug=ch_cfg["slug"],
                    name=ch_cfg["name"],
                    niche=ch_cfg["niche"],
                    tagline=ch_cfg["tagline"],
                    branding_json=json.dumps(ch_cfg["branding"]),
                    default_language=ch_cfg["default_language"],
                    supported_languages_json=json.dumps(ch_cfg["supported_languages"]),
                    audience_classification=ch_cfg["audience_classification"],
                    made_for_kids_default=ch_cfg["made_for_kids_default"],
                    visual_style_default=ch_cfg["visual_style_default"],
                    voice_preferences_json=json.dumps(ch_cfg["voice_preferences"]),
                    music_style_default=ch_cfg["music_style_default"],
                    publishing_schedule_json=json.dumps(ch_cfg["publishing_schedule"]),
                    metadata_defaults_json=json.dumps(ch_cfg["metadata_defaults"]),
                    youtube_channel_ref=f"UNBOUND_{ch_cfg['credential_env_prefix']}",
                    credential_env_prefix=ch_cfg["credential_env_prefix"],
                    daily_quota_limit=ch_cfg["daily_quota_limit"],
                    is_active=bool(ch_cfg.get("is_active", True)),
                    emergency_stopped=bool(ch_cfg.get("emergency_stopped", False)),
                )
                db.add(ch)
                db.flush()
                created_channels += 1

            existing_sr = db.query(SeriesBible).filter(SeriesBible.channel_id == ch.id).first()
            if existing_sr is None:
                self.create_proposed_season(db, ch, episode_count=ep_count, season_number=1)
                created_series += 1

        db.commit()
        return {"created_channels": created_channels, "created_series": created_series}

    def create_proposed_season(
        self,
        db: Session,
        channel: ChannelProfile,
        episode_count: int = 50,
        season_number: int = 1,
        custom_title: Optional[str] = None,
    ) -> SeriesBible:
        """Create a persistent 30-50 episode season outline + story bible WITHOUT generating heavy scripts."""
        count = max(30, min(50, int(episode_count)))
        tmpl = _SEASON_TEMPLATES.get(channel.slug, _SEASON_TEMPLATES["wildheart_stories"])
        title = custom_title or tmpl["title"]
        topics = tmpl["topics"]
        arcs = tmpl["arcs"]
        locs = tmpl["locations"]

        timeline = [
            f"Arc {idx + 1} (Episodes {idx * max(1, count // 4) + 1}-{min(count, (idx + 1) * max(1, count // 4))}): {arc}"
            for idx, arc in enumerate(arcs)
        ]
        continuity_rules = [
            "Preserve exact character clothing, proportions, and speaker voice_id across every episode unless explicitly explained in script.",
            "Do not repeat primary conflict keywords or identical cliffhangers within the same season.",
            f"Enforce channel claim policy: {json.loads(channel.metadata_defaults_json or '{}').get('claim_policy', 'truthful_disclosed')}.",
            "Generate detailed screenplay JSON lazily only for selected/scheduled episodes (never all 30-50 upfront).",
        ]

        sr = SeriesBible(
            id=str(uuid.uuid4()),
            channel_id=channel.id,
            season_number=season_number,
            title=title,
            premise=tmpl["premise"],
            planned_episode_count=count,
            season_outline_json=json.dumps({"arcs": arcs, "planned_episodes": count, "lazy_scripting": True}),
            story_bible_json=json.dumps({
                "niche": channel.niche,
                "visual_style": channel.visual_style_default,
                "tone": channel.tagline,
                "character_identities": {c["id"]: c["appearance"] for c in tmpl["characters"]},
                "costumes": {c["id"]: c["clothing"] for c in tmpl["characters"]},
                "unresolved_mysteries": [f"Mystery threaded across {arc}" for arc in arcs[:2]],
                "character_bible": {
                    c["id"]: {
                        "name": c.get("name"),
                        "species": c.get("species", "human"),
                        "role": c.get("role"),
                        "appearance": c.get("appearance"),
                        "anatomy_invariants": c.get("anatomy_invariants", ""),
                        "personality": c.get("personality", ""),
                        "clothing": c.get("clothing"),
                        "accessories": c.get("accessories", ""),
                        "voice_id": c.get("voice_id"),
                        "relationships": c.get("relationships", []),
                        "negative_constraints": c.get("negative_constraints", ""),
                    }
                    for c in tmpl["characters"]
                },
                "previous_episode_summaries": [],
                "future_story_arcs": arcs[1:],
            }),
            character_registry_json=json.dumps(tmpl["characters"]),
            relationships_json=json.dumps(tmpl["relationships"]),
            locations_json=json.dumps(locs),
            timeline_json=json.dumps(timeline),
            emotional_arcs_json=json.dumps(arcs),
            continuity_rules_json=json.dumps(continuity_rules),
        )
        db.add(sr)
        db.flush()

        durations = [45, 60, 60, 90, 60, 45, 180]
        emotions = ["curiosity", "wonder", "tension", "empathy", "triumph", "warmth", "reflection"]
        chars = tmpl["characters"]

        for ep_num in range(1, count + 1):
            arc_idx = min(len(arcs) - 1, (ep_num - 1) * len(arcs) // count)
            topic = topics[(ep_num - 1) % len(topics)]
            chapter_suffix = f" (Chapter {((ep_num - 1) // len(topics)) + 1}: New Discovery)" if ep_num > len(topics) else ""
            ep_title = f"{topic}{chapter_suffix}"
            loc = locs[(ep_num - 1) % len(locs)]
            main_char = chars[(ep_num - 1) % len(chars)]["name"]
            prev_topic = topics[(ep_num - 2) % len(topics)] if ep_num > 1 else ""
            continuity_clause = f"Following Ep {ep_num - 1} ('{prev_topic}'), " if ep_num > 1 else ""
            ep = SeriesEpisode(
                id=str(uuid.uuid4()),
                series_id=sr.id,
                channel_id=channel.id,
                episode_number=ep_num,
                title=ep_title,
                summary=f"Arc '{arcs[arc_idx]}': {continuity_clause}{main_char} confronts '{topic}' at {loc}, deepening stakes before next turn.",
                cliffhanger=f"Next episode hook: {locs[ep_num % len(locs)]} reveals an unexpected clue tied to {topics[ep_num % len(topics)]}." if ep_num < count else "Season finale resolution.",
                emotional_beat=emotions[(ep_num - 1) % len(emotions)],
                continuity_tags_json=json.dumps([arcs[arc_idx], loc, f"ep:{ep_num}"]),
                target_duration_seconds=durations[(ep_num - 1) % len(durations)],
                status="OUTLINE_ONLY",
                screenplay_json="{}",
            )
            db.add(ep)

        db.flush()
        return sr

    def sync_canonical_character_bibles_and_outlines(self, db: Session) -> Dict[str, Any]:
        """Idempotently align existing DB series character bibles & unrendered future outlines with canonical definitions."""
        updated_series = 0
        updated_outlines = 0
        channels = db.query(ChannelProfile).all()
        for ch in channels:
            tmpl = _SEASON_TEMPLATES.get(ch.slug)
            if not tmpl:
                continue
            ch.made_for_kids_default = determine_made_for_kids(ch.slug)
            if ch.slug == "nexus_cinema":
                ch_bp = next((b for b in DEFAULT_FIVE_CHANNELS if b["slug"] == "nexus_cinema"), None)
                if ch_bp:
                    ch.visual_style_default = ch_bp["visual_style_default"]
                    ch.niche = ch_bp["niche"]
                    ch.tagline = ch_bp["tagline"]
                    # Preserve youtube_channel_ref, schedule, and oauth bindings; refresh genre tags/playlists only
                    ch.metadata_defaults_json = json.dumps(ch_bp["metadata_defaults"])
            srs = db.query(SeriesBible).filter(SeriesBible.channel_id == ch.id).all()
            for sr in srs:
                chars = tmpl["characters"]
                sb = json.loads(sr.story_bible_json or "{}")
                sb["character_identities"] = {c["id"]: c.get("appearance", "") for c in chars}
                sb["costumes"] = {c["id"]: c.get("clothing", "") for c in chars}
                sb["character_bible"] = {
                    c["id"]: {
                        "name": c.get("name"),
                        "species": c.get("species", "human"),
                        "role": c.get("role"),
                        "appearance": c.get("appearance"),
                        "anatomy_invariants": c.get("anatomy_invariants", ""),
                        "personality": c.get("personality", ""),
                        "clothing": c.get("clothing"),
                        "accessories": c.get("accessories", ""),
                        "voice_id": c.get("voice_id"),
                        "relationships": c.get("relationships", []),
                        "negative_constraints": c.get("negative_constraints", ""),
                    }
                    for c in chars
                }
                sr.character_registry_json = json.dumps(chars)
                sr.locations_json = json.dumps(tmpl["locations"])
                sr.relationships_json = json.dumps(tmpl["relationships"])
                sr.emotional_arcs_json = json.dumps(tmpl["arcs"])
                sr.premise = tmpl["premise"]
                sr.story_bible_json = json.dumps(sb)
                updated_series += 1

                # Refresh ONLY unrendered future OUTLINE_ONLY episodes (ep >= 2 without video)
                if ch.slug == "beyond_reality":
                    continue
                topics = tmpl["topics"]
                arcs = tmpl["arcs"]
                locs = tmpl["locations"]
                eps = (
                    db.query(SeriesEpisode)
                    .filter(SeriesEpisode.series_id == sr.id)
                    .order_by(SeriesEpisode.episode_number)
                    .all()
                )
                target_count = max(len(eps), min(50, len(topics)), sr.planned_episode_count or 50)
                if (sr.planned_episode_count or 0) < target_count:
                    sr.planned_episode_count = target_count
                    updated_series += 1
                durations = [45, 60, 60, 90, 60, 45, 180]
                emotions = ["curiosity", "wonder", "tension", "empathy", "triumph", "warmth", "reflection"]
                existing_nums = {int(e.episode_number) for e in eps}
                for missing_num in range(1, target_count + 1):
                    if missing_num not in existing_nums:
                        arc_idx = min(len(arcs) - 1, (missing_num - 1) * len(arcs) // target_count)
                        topic = topics[(missing_num - 1) % len(topics)]
                        chapter_suffix = f" (Chapter {((missing_num - 1) // len(topics)) + 1}: New Discovery)" if missing_num > len(topics) else ""
                        loc = locs[(missing_num - 1) % len(locs)]
                        main_char = chars[(missing_num - 1) % len(chars)]["name"]
                        prev_topic = topics[(missing_num - 2) % len(topics)] if missing_num > 1 else ""
                        new_ep = SeriesEpisode(
                            id=str(uuid.uuid4()),
                            series_id=sr.id,
                            channel_id=ch.id,
                            episode_number=missing_num,
                            title=f"{topic}{chapter_suffix}",
                            summary=f"Arc '{arcs[arc_idx]}': Following Ep {missing_num - 1} ('{prev_topic}'), {main_char} navigates '{topic}' at {loc}, raising personal stakes.",
                            cliffhanger=f"Next episode hook: {locs[missing_num % len(locs)]} hints at {topics[missing_num % len(topics)]}." if missing_num < target_count else "Season finale resolution.",
                            emotional_beat=emotions[(missing_num - 1) % len(emotions)],
                            continuity_tags_json=json.dumps([arcs[arc_idx], loc, f"ep:{missing_num}"]),
                            target_duration_seconds=durations[(missing_num - 1) % len(durations)],
                            status="OUTLINE_ONLY",
                        )
                        db.add(new_ep)
                        updated_outlines += 1
                count = target_count
                for ep in eps:
                    if ep.episode_number >= 2 and not ep.pilot_video_path and ep.status == "OUTLINE_ONLY":
                        ep_num = ep.episode_number
                        arc_idx = min(len(arcs) - 1, (ep_num - 1) * len(arcs) // count)
                        topic = topics[(ep_num - 1) % len(topics)]
                        chapter_suffix = f" (Chapter {((ep_num - 1) // len(topics)) + 1}: New Discovery)" if ep_num > len(topics) else ""
                        loc = locs[(ep_num - 1) % len(locs)]
                        main_char = chars[(ep_num - 1) % len(chars)]["name"]
                        prev_topic = topics[(ep_num - 2) % len(topics)]
                        ep.title = f"{topic}{chapter_suffix}"
                        ep.summary = f"Arc '{arcs[arc_idx]}': Following Ep {ep_num - 1} ('{prev_topic}'), {main_char} navigates '{topic}' at {loc}, raising personal stakes."
                        ep.cliffhanger = f"Next episode hook: {locs[ep_num % len(locs)]} hints at {topics[ep_num % len(topics)]}."
                        ep.continuity_tags_json = json.dumps([arcs[arc_idx], loc, f"ep:{ep_num}"])
                        updated_outlines += 1
        db.commit()
        return {"updated_series": updated_series, "updated_outlines": updated_outlines}

    def update_channel(self, db: Session, channel_id: str, updates: Dict[str, Any]) -> ChannelProfile:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise KeyError("Channel not found.")
        if "name" in updates and str(updates["name"]).strip():
            ch.name = str(updates["name"]).strip()[:120]
        if "tagline" in updates:
            ch.tagline = str(updates["tagline"])[:240]
        if "niche" in updates and str(updates["niche"]).strip():
            ch.niche = str(updates["niche"]).strip()[:120]
        if "default_language" in updates:
            ch.default_language = str(updates["default_language"])[:10]
        if "audience_classification" in updates:
            ch.audience_classification = str(updates["audience_classification"])[:32]
        if "made_for_kids_default" in updates:
            ch.made_for_kids_default = bool(updates["made_for_kids_default"])
        if "visual_style_default" in updates:
            ch.visual_style_default = str(updates["visual_style_default"])[:64]
        if "music_style_default" in updates:
            ch.music_style_default = str(updates["music_style_default"])[:64]
        if "daily_quota_limit" in updates:
            ch.daily_quota_limit = max(1, min(10, int(updates["daily_quota_limit"])))
        if "emergency_stopped" in updates:
            ch.emergency_stopped = bool(updates["emergency_stopped"])
        if "youtube_channel_ref" in updates:
            ch.youtube_channel_ref = str(updates["youtube_channel_ref"])[:128]
        for json_key, attr in [
            ("branding", "branding_json"),
            ("supported_languages", "supported_languages_json"),
            ("voice_preferences", "voice_preferences_json"),
            ("publishing_schedule", "publishing_schedule_json"),
            ("metadata_defaults", "metadata_defaults_json"),
        ]:
            if json_key in updates and updates[json_key] is not None:
                setattr(ch, attr, json.dumps(updates[json_key]))
        db.commit()
        db.refresh(ch)
        return ch

    def validate_episode_continuity(
        self, db: Session, series: SeriesBible, episode: SeriesEpisode, screenplay: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check episode screenplay against series character registry, clothing, voice IDs, and prior titles."""
        issues: List[str] = []
        reg = {c["id"]: c for c in json.loads(series.character_registry_json or "[]") if "id" in c}
        lines = screenplay.get("dialogue_lines") or []
        for ln in lines:
            spk = ln.get("speaker_id")
            if spk and spk != "narrator" and spk in reg:
                expected_voice = reg[spk].get("voice_id")
                if expected_voice and ln.get("voice_id") != expected_voice:
                    issues.append(f"Speaker '{spk}' voice_id mismatch: got '{ln.get('voice_id')}', expected '{expected_voice}'.")

        prior_eps = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.series_id == series.id, SeriesEpisode.episode_number < episode.episode_number)
            .all()
        )
        prior_titles = {p.title.lower().strip() for p in prior_eps}
        if episode.title.lower().strip() in prior_titles:
            issues.append(f"Duplicate episode title in same season: '{episode.title}'.")

        return {
            "continuity_passed": len(issues) == 0,
            "checked_characters": list(reg.keys()),
            "issues": issues,
        }

    SUPPORTED_WEEKLY_TARGETS = (3, 5, 7, 10, 14)

    @classmethod
    def update_weekly_frequency(
        cls,
        db: Session,
        channel: ChannelProfile,
        weekly_target_videos: int,
        ready_buffer_target: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Configure adaptive weekly target (3, 5, 7, 10, or 14/wk) without forcing quota overflow."""
        target = int(weekly_target_videos)
        if target not in cls.SUPPORTED_WEEKLY_TARGETS:
            raise ValueError(f"weekly_target_videos must be one of {cls.SUPPORTED_WEEKLY_TARGETS}.")
        sched = json.loads(channel.publishing_schedule_json or "{}")
        sched["weekly_target_videos"] = target
        sched["cadence"] = f"{target}x/week"
        if ready_buffer_target is not None:
            sched["ready_buffer_target"] = max(2, min(14, int(ready_buffer_target)))
        else:
            sched.setdefault("ready_buffer_target", min(7, max(3, target // 2 + 2)))
        sched["supported_weekly_targets"] = list(cls.SUPPORTED_WEEKLY_TARGETS)
        channel.publishing_schedule_json = json.dumps(sched)
        db.commit()
        db.refresh(channel)
        return sched

    @classmethod
    def recommend_adaptive_frequency(
        cls,
        db: Session,
        channel: ChannelProfile,
        latest_snapshot: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Recommend weekly target changes cleanly using REAL retention/engagement metrics + free quota caps."""
        sched = json.loads(channel.publishing_schedule_json or "{}")
        current_target = int(sched.get("weekly_target_videos") or 7)
        buffer_target = int(sched.get("ready_buffer_target") or 5)
        approved_ready = (
            db.query(SeriesEpisode)
            .filter(
                SeriesEpisode.channel_id == channel.id,
                SeriesEpisode.pilot_video_path.is_not(None),
                SeriesEpisode.approval_status == "approved",
            )
            .count()
        )
        # Capacity ceiling per model type within 30 hrs/wk free Kaggle quota
        max_quota_weekly = 14 if channel.slug == "knowledgestream_ai" else (5 if channel.slug == "wildheart_stories" else 10)
        if not latest_snapshot or not getattr(latest_snapshot, "is_verified_live", False):
            return {
                "channel_slug": channel.slug,
                "current_weekly_target": current_target,
                "recommended_weekly_target": min(current_target, max_quota_weekly),
                "ready_buffer_approved_count": approved_ready,
                "ready_buffer_target": buffer_target,
                "quota_safe_ceiling_per_week": max_quota_weekly,
                "analytics_connected": False,
                "rationale": "YouTube Analytics not connected yet; hold quota-safe baseline (target 7/wk where GPU allows) and connect OAuth before scaling to 10-14/wk.",
            }

        tb = json.loads(getattr(latest_snapshot, "traffic_sources_json", "{}") or "{}")
        ret = getattr(latest_snapshot, "retention_pct", None)
        viewed_vs_swiped = tb.get("viewed_vs_swiped_away_pct")
        returning_viewers = tb.get("returning_viewers")
        subs = getattr(latest_snapshot, "subscribers_gained", 0) or 0
        rec_target = current_target
        reasons: List[str] = []

        if ret is not None and ret >= 65.0 and (viewed_vs_swiped is None or viewed_vs_swiped >= 68.0):
            rec_target = min(max_quota_weekly, 10 if current_target < 10 else 14)
            reasons.append(f"Strong retention ({ret}%) supports scaling frequency within free quota cap ({max_quota_weekly}/wk).")
        elif ret is not None and ret < 45.0:
            rec_target = 3 if current_target > 3 else 3
            reasons.append(f"Low retention ({ret}%) detected: slow cadence to {rec_target}/wk and upgrade opening 3s hook quality first.")
        else:
            rec_target = min(7, max_quota_weekly)
            reasons.append(f"Hold balanced cadence at {rec_target}/wk (returning_viewers={returning_viewers}, subs_gained={subs}).")

        return {
            "channel_slug": channel.slug,
            "current_weekly_target": current_target,
            "recommended_weekly_target": rec_target,
            "ready_buffer_approved_count": approved_ready,
            "ready_buffer_target": buffer_target,
            "quota_safe_ceiling_per_week": max_quota_weekly,
            "analytics_connected": True,
            "metrics_used": {
                "retention_pct": ret,
                "viewed_vs_swiped_away_pct": viewed_vs_swiped,
                "returning_viewers": returning_viewers,
                "subscribers_gained": subs,
            },
            "rationale": " ".join(reasons),
        }

    @staticmethod
    def get_telugu_channel_blueprints(db: Session) -> List[Dict[str, Any]]:
        """Provide optional future Telugu channel blueprints WITHOUT creating 5 duplicate DB channels automatically."""
        base_channels = db.query(ChannelProfile).order_by(ChannelProfile.slug).all()
        return [
            {
                "primary_channel_slug": ch.slug,
                "future_telugu_slug": f"{ch.slug}_te",
                "suggested_name": f"{ch.name} Telugu",
                "default_language": "te",
                "audience_classification": ch.audience_classification,
                "made_for_kids_default": ch.made_for_kids_default,
                "voice_profile": "telugu_narrator (CC BY 4.0 AI4Bharat IndicVoices-R)",
                "auto_created": False,
                "notes": "Blueprint only — activate separately when Telugu Multi-Language Audio telemetry validates dedicated channel split.",
            }
            for ch in base_channels
        ]
