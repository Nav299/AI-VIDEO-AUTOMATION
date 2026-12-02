"""Autonomous topic selection with anti-repetition memory."""

from __future__ import annotations

from typing import Iterable, List
from agents.schemas import LanguageCode, TopicCandidate


_TOPIC_POOL: List[TopicCandidate] = [
    TopicCandidate(
        topic_id="en_firefly_sharing",
        title="Milo the Little Firefly Who Shared His Glow",
        theme="Kindness and sharing light with friends in need",
        moral_lesson="Sharing what we have makes everyone shine brighter.",
        language="en",
        setting="Whispering Bamboo Grove at dusk",
        hero_archetype="Milo, a shy amber-winged firefly",
    ),
    TopicCandidate(
        topic_id="en_clockwork_squirrel",
        title="Pip the Squirrel and the Patient Acorn Tree",
        theme="Patience and caring for nature",
        moral_lesson="Good things grow step by step when we care for them.",
        language="en",
        setting="Golden Oak Hill",
        hero_archetype="Pip, a curious cinnamon-red squirrel",
    ),
    TopicCandidate(
        topic_id="te_cheeku_sparrow",
        title="చిట్టి పిచ్చుక చిక్కు మరియు వర్షపు చినుకు",
        theme="Helping neighbors during the first monsoon rain",
        moral_lesson="సహాయం చేయడం వల్ల స్నేహం మరింత బలపడుతుంది.",
        language="te",
        setting="పచ్చని గోదావరి తీర గ్రామం",
        hero_archetype="చిక్కు అనే చిన్న బంగారు పిచ్చుక",
    ),
    TopicCandidate(
        topic_id="te_tara_lantern",
        title="తార మరియు వెన్నెల దీపం",
        theme="Courage and curiosity under the night sky",
        moral_lesson="నిజాయితీ మరియు ధైర్యం ఎప్పుడూ మంచి మార్గాన్ని చూపుతాయి.",
        language="te",
        setting="వెన్నెల కొండల లోయ",
        hero_archetype="తార అనే చిన్న నక్షత్ర మిత్రుడు",
    ),
    TopicCandidate(
        topic_id="hi_munna_elephant",
        title="नन्हा हाथी मुन्ना और जादुई झरना",
        theme="Teamwork and keeping the forest clean",
        moral_lesson="मिलजुलकर काम करने से हर मुश्किल आसान हो जाती है।",
        language="hi",
        setting="हराभरा चंदन वन",
        hero_archetype="मुन्ना, एक दयालु नन्हा हाथी",
    ),
    TopicCandidate(
        topic_id="hi_chintu_kite",
        title="चिंटू की पीली पतंग और नन्ही गिलहरी",
        theme="Empathy and rescuing a lost friend",
        moral_lesson="सच्ची दोस्ती मुसीबत में साथ निभाती है।",
        language="hi",
        setting="सूरजमुखी पहाड़ी और नीला आसमान",
        hero_archetype="चिंटू, एक हंसमुख नन्हा लड़का",
    ),
]


class AutonomousTopicSelector:
    """Selects fresh, culturally grounded children's story topics by language."""

    def select_topic(
        self, language: LanguageCode, existing_titles: Iterable[str] = ()
    ) -> TopicCandidate:
        normalized_existing = {t.strip().lower() for t in existing_titles if t}
        candidates = [t for t in _TOPIC_POOL if t.language == language]
        if not candidates:
            candidates = _TOPIC_POOL

        for candidate in candidates:
            if candidate.title.strip().lower() not in normalized_existing:
                return candidate
        # Cycle deterministically if all pool items have already been produced
        idx = len(normalized_existing) % len(candidates)
        return candidates[idx]
