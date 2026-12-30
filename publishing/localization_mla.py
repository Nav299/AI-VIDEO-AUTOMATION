"""English & Natural Telugu localization, Multi-Language Audio (MLA) track exporter & timeline sync audit."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from agents.dialogue_screenplay_engine import build_dialogue_screenplay
from backend.config import Settings
from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode
from engines.pro_video_editor import ProVideoEditor


_TE_PRONUNCIATION_MAP = {
    "NEXUS": "నెక్సస్",
    "AI": "ఏఐ",
    "ONNX": "ఆనిక్స్",
    "GPU": "జీపీయూ",
    "CPU": "సీపీయూ",
    "VRAM": "వీర్యామ్",
    "Wan2.2": "వాన్ టూ పాయింట్ టూ",
    "LTX": "ఎల్‌టీఎక్స్",
    "FTIR": "ఎఫ్‌టీఐఆర్",
    "PNAS": "పీఎన్ఏఎస్",
    "Wonderwerk": "వండర్‌వర్క్",
    "Qesem": "కేసెమ్",
    "Gesher": "గెషెర్",
    "Kabir": "కబీర్",
    "Meera": "మీరా",
    "Tiki": "టికీ",
    "Leo": "లియో",
    "Rajan": "రాజన్",
    "Aria": "ఆర్య",
    "Rao": "రావ్",
    "Dev": "దేవ్",
    "Nair": "నాయర్",
    "Codexa": "కొడెక్సా",
    "Virtual Teacher": "వర్చువల్ టీచర్",
    "SCERT": "ఎస్‌సీఈఆర్‌టీ",
    "Sha-256": "షా టూ ఫిఫ్టీ సిక్స్",
    "API": "ఏపీఐ",
    "OAuth": "ఓఆత్",
    "UI": "యూఐ",
    "LUFS": "లఫ్స్",
    "Ep": "భాగం",
    "Dr": "డాక్టర్",
    "Elena": "ఎలెనా",
    "Morales": "మొరేల్స్",
    "Julian": "జూలియన్",
    "Vance": "వాన్స్",
    "Sarah": "సారా",
    "Mitchell": "మిచెల్",
    "James": "జేమ్స్",
    "Okafor": "ఒకాఫర్",
    "Arjun": "అర్జున్",
    "Priya": "ప్రియ",
    "Rohit": "రోహిత్",
    "Earth": "భూమి",
    "Cooking": "వంట",
    "Humans": "మానవులు",
    "Animals": "జంతువులు",
    "Animal": "జంతువు",
    "Plant": "మొక్కల",
    "Fats": "కొవ్వులు",
    "Oils": "నూనెలు",
    "Umbrellas": "గొడుగులు",
    "Platform": "ప్లాట్‌ఫారమ్",
    "Cloud": "క్లౌడ్",
    "Local": "స్థానిక",
    "Curriculum": "పాఠ్యప్రణాళిక",
    "Library": "గ్రంథాలయం",
    "Without": "లేకుండా",
    "Fees": "రుసుము",
    "Live": "ప్రత్యక్ష",
    "Attendance": "హాజరు",
    "Classroom": "తరగతి గది",
    "Grounding": "ధ్రువీకరణ",
    "Meeting": "కలయిక",
    "Rotation": "భ్రమణం",
    "Halved": "సగానికి తగ్గితే",
    "Gradually": "క్రమంగా",
}

_HI_PRONUNCIATION_MAP = {
    "NEXUS": "नेक्सस",
    "AI": "एआई",
    "ONNX": "ऑनिक्स",
    "GPU": "जीपीयू",
    "CPU": "सीपीयू",
    "VRAM": "वीरैम",
    "Wan2.2": "वान टू पॉइंट टू",
    "LTX": "एलटीएक्स",
    "FTIR": "एफटीआईआर",
    "PNAS": "पीएनएएस",
    "Wonderwerk": "वंडरवर्क",
    "Qesem": "केसेम",
    "Gesher": "गेशेर",
    "Kabir": "कबीर",
    "Meera": "मीरा",
    "Tiki": "टिकी",
    "Leo": "लियो",
    "Rajan": "राजन",
    "Aria": "आर्या",
    "Rao": "राव",
    "Dev": "देव",
    "Nair": "नायर",
    "Codexa": "कोडेक्सा",
    "Virtual Teacher": "वर्चुअल टीचर",
    "SCERT": "एससीईआरटी",
    "Sha-256": "शा टू फिफ्टी सिक्स",
    "API": "एपीआई",
    "OAuth": "ओऑथ",
    "UI": "यूआई",
    "LUFS": "लफ़्स",
    "Ep": "भाग",
    "Dr": "डॉक्टर",
    "Elena": "एलेना",
    "Morales": "मोरालेस",
    "Julian": "जूलियन",
    "Vance": "वांस",
    "Sarah": "सारा",
    "Mitchell": "मिशेल",
    "James": "जेम्स",
    "Okafor": "ओकाफ़ोर",
    "Arjun": "अर्जुन",
    "Priya": "प्रिया",
    "Rohit": "रोहित",
    "Earth": "पृथ्वी",
    "Cooking": "खाना पकाने",
    "Humans": "इंसानों",
    "Plant": "पौधों",
    "Fats": "चर्बी",
    "Oils": "तेल",
    "Umbrellas": "छतरियाँ",
    "Platform": "प्लेटफ़ॉर्म",
    "Cloud": "क्लाउड",
    "Local": "स्थानीय",
    "Curriculum": "पाठ्यक्रम",
    "Library": "पुस्तकालय",
    "Without": "बिना",
    "Fees": "शुल्क",
    "Live": "लाइव",
    "Attendance": "उपस्थिति",
    "Classroom": "कक्षा",
    "Grounding": "सत्यापन",
    "Meeting": "मुलाक़ात",
    "Rotation": "घूर्णन",
    "Halved": "आधी हो जाए",
    "Gradually": "धीरे-धीरे",
    "Animals": "जानवरों",
    "Animal": "जानवर",
}

_TE_CHANNEL_LINES: Dict[str, List[str]] = {
    "knowledgestream_ai": [
        "స్థానిక ఆనిక్స్ స్వర నమూనాలు ఎటువంటి ఆలస్యం లేకుండా తక్షణమే పని చేస్తాయి.",
        "నెక్సస్ స్టూడియోలో ప్రతి సంభాషణ స్పష్టంగా ఉచిత హార్డ్‌వేర్‌పైనే నడుస్తుంది.",
        "క్లౌడ్ ఖర్చులు లేకుండానే అత్యంత సహజమైన తెలుగు, ఆంగ్ల స్వరాలను రూపొందించవచ్చు.",
        "ప్రతి సన్నివేశానికి సరిపడే నిశ్శబ్దం మరియు ధ్వని సమతుల్యత ఇక్కడ కనిపిస్తాయి.",
        "వర్చువల్ టీచర్, కొడెక్సా వంటి నెక్సస్ సాధనాలు పూర్తిగా స్థానికంగా పని చేస్తాయి.",
        "చిన్న గ్రాఫిక్స్ కార్డుపై కూడా శక్తివంతమైన దృశ్య నమూనాలు సులభంగా నడుస్తాయి.",
        "ప్రతి ఉపశీర్షిక వినిపించే మాటతో ఖచ్చితంగా సరిపోలుతుందని మన పరీక్షలు చూపుతున్నాయి.",
        "వ్యాపార అనుమతులు కలిగిన ఉచిత నమూనాలతో సురక్షితమైన వీడియో నిర్మాణం సాధ్యమే.",
        "రాబోయే భాగంలో మరిన్ని నెక్సస్ సాంకేతిక ఆవిష్కరణలను ప్రత్యక్షంగా పరిశీలిద్దాం.",
    ],
    "origins_uncovered": [
        "దక్షిణాఫ్రికాలోని వండర్‌వర్క్ గుహ పొరల్లో పది లక్షల ఏళ్ల నాటి తెల్లటి బూడిద ఆనవాళ్లు ఉన్నాయి.",
        "కాలిపోయిన సూక్ష్మ ఎముకల అవశేషాలు నియంత్రిత నిప్పు వాడకాన్ని శాస్త్రీయంగా నిరూపిస్తున్నాయి.",
        "చారిత్రక ఊహా చిత్రణ: తొలి మానవులు సురక్షిత గుహలో గాలి తగలకుండా నిప్పును కాపాడుకున్నారు.",
        "గెషెర్ బెనోట్ యాకోవ్ వద్ద ఏడు లక్షల తొంభై వేల ఏళ్ల నాటి కాలిన రాతి పనిముట్లు లభించాయి.",
        "ఎఫ్‌టీఐఆర్ స్పెక్ట్రోస్కోపీ నాలుగు వందల డిగ్రీల ఉష్ణోగ్రత దాటిన నిజమైన పొయ్యిలను వేరు చేస్తుంది.",
        "పొడి కట్టెలను ముందుగానే సేకరించడం మానవ ఆలోచనా శక్తిలో కీలకమైన మలుపుగా నిలిచింది.",
        "మూడు లక్షల ఏళ్ల నాటి కేసెమ్ గుహలో సమూహాలు మళ్లీ మళ్లీ వాడిన రాతి పొయ్యిలు బయటపడ్డాయి.",
        "నియంత్రిత నిప్పు వెలుతురు చలిని తట్టుకుని, రాత్రివేళల్లో రక్షణ మరియు పోషణను అందించింది.",
        "ఆ నాటి చిన్న నిప్పు రవ్వలే నేటి ఆధునిక లోహశాస్త్రానికి పునాది వేయడం విశేషం.",
    ],
    "wildheart_stories": [
        "అడవిలోని దేవదారు చెట్టు వేరు దగ్గర చిట్టి టికీ ఒక వింత శబ్దాన్ని గమనించింది.",
        "భయపడకుండా మెల్లగా అడుగులు వేస్తూ ఆ నిశ్శబ్దపు రహస్యాన్ని తెలుసుకోవాలనుకుంది.",
        "పచ్చని ఆకుల చాటున దాగి ఉన్న చిన్న ఆనవాలు టికీని ముందుకు నడిపించింది.",
        "ఒక్క క్షణం ఆగి చుట్టూ వినడంతో మిత్రుల జాగ్రత్తలు దానిలో ధైర్యాన్ని నింపాయి.",
        "సహాయం కోసం పిలవగానే మిత్రులు వెంటనే అక్కడికి చేరుకుని అండగా నిలిచారు.",
        "అందరూ కలిసి ఆలోచించడంతో కష్టమైన సమస్య కూడా సులభంగా తేలికపడింది.",
        "ఉదయపు వెలుతురులో చిట్టి ఉడుత టికీ తన ఎమరాల్డ్ ఆకుపచ్చ స్కార్ఫ్‌తో ఆనందంగా చూసింది.",
        "అందరి సహకారంతో ఆ రోజు ఎంతో మధురమైన జ్ఞాపకంగా మిగిలిపోయింది.",
        "మంచి మనసుతో కలిసి నడిస్తే ప్రతి అడుగులో విజయం లభిస్తుందని టికీ తెలుసుకుంది.",
    ],
    "nexus_cinema": [
        "ఉదయపు దీపాల బజారులో అమ్మ ఇచ్చిన పండ్ల బుట్టను చింటు భద్రంగా చేతిలోకి తీసుకున్నాడు.",
        "నీలి చొక్కాలో చింటు నేరుగా నడుస్తుండగా షేరు కుక్క తోడుగా కాపలాగా వచ్చింది.",
        "లాంతర్ల కేఫ్ వద్ద ఎర్ర నక్క తార మెరిసే కళ్లతో ఆ పాత రహస్య ఉత్తరాన్ని గమనించింది.",
        "[pause] ఒక్క క్షణం ఆగిన తర్వాత తార తన మెత్తని గొంతుతో నిజం చెప్పింది.",
        "రాజా కోతి విలువైన కోటు వేసుకుని మార్కెట్ దారిలో చింటును ఎగతాళి చేశాడు.",
        "కిందపడిన ప్రతి పండును ఏరుకుని చింటు తన తల్లికి ఇచ్చిన మాటను నిలబెట్టుకున్నాడు.",
        "విక్రమ్ సింహం మరియు జోయా పులి అక్కడికి చేరుకుని బజారు ప్రజలకు ధైర్యం చెప్పారు.",
        "భోలా ఎలుగుబంటి కేఫ్‌లో వెచ్చని టీతో ఆ సాయంత్రం మళ్లీ నమ్మకం చిగురించింది.",
        "అమ్మ ఇంటి గుమ్మం దగ్గర మెరిసే రహస్య కవరు చూసి చింటు కళ్లు ఆశ్చర్యంతో విప్పారాయి.",
    ],
    "beyond_reality": [
        "భూమి తన చుట్టూ తాను తిరిగే వేగం నెమ్మదిగా సగానికి తగ్గితే ఏం జరుగుతుందో ఊహించండి.",
        "ప్రతి పగలు, రాత్రి ఇరవై నాలుగు గంటల బదులుగా నలభై ఎనిమిది గంటలకు విస్తరిస్తాయి.",
        "సుదీర్ఘమైన ఎండ వేడిమి వల్ల భూమధ్యరేఖ ప్రాంతాల్లో ఉష్ణోగ్రతల వ్యత్యాసం గణనీయంగా పెరుగుతుంది.",
        "కొరియోలిస్ శక్తి తగ్గడంతో మహాసముద్రాల ప్రవాహాలు మరియు గాలుల దిశలు మారిపోతాయి.",
        "దీర్ఘకాల రాత్రి వేళల్లో ధ్రువ ప్రాంతాలు మరియు ఎడారులలో తీవ్రమైన చలి పెరుగుతుంది.",
        "మొక్కలు, జంతువుల జీవ గడియారం కొత్త పగటి వెలుతురుకు అనుగుణంగా మారాల్సి వస్తుంది.",
        "భౌతిక శాస్త్ర నియమాల ప్రకారం గురుత్వాకర్షణ మారకపోయినా వాతావరణ సమతుల్యత మారుతుంది.",
        "విద్యుత్ గ్రిడ్‌లు మరియు వ్యవసాయ ప్రణాళికలు సుదీర్ఘమైన వాతావరణ చక్రాలకు సిద్ధం కావాలి.",
        "మన గ్రహ చలనంలో ఉన్న సున్నితమైన సమతుల్యత ఎంతో అద్భుతమైనదని దీనివల్ల అర్థమవుతుంది.",
    ],
}

_HI_CHANNEL_LINES: Dict[str, List[str]] = {
    "knowledgestream_ai": [
        "स्थानीय ऑनिक्स आवाज़ें बिना किसी देरी के तुरंत स्वाभाविक ढंग से बोलती हैं।",
        "नेक्सस स्टूडियो में हर संवाद बिना क्लाउड शुल्क के आपके कंप्यूटर पर ही चलता है।",
        "मुफ़्त ओपन-सोर्स मॉडलों से अंग्रेज़ी, हिन्दी और तेलुगु में साफ़ आवाज़ें बनती हैं।",
        "[pause] हर दृश्य के बीच स्वाभाविक ठहराव और संतुलित आवाज़ सुनने में सहज लगती है।",
        "वर्चुअल टीचर और कोडेक्सा जैसे लाइव मॉड्यूल स्कूल में ऑफ़लाइन भी काम करते हैं।",
        "कम मेमोरी वाले मुफ़्त जीपीयू पर भी ये वीडियो मॉडल आसानी से रेंडर हो जाते हैं।",
        "हमारे परीक्षण दिखाते हैं कि हर उपशीर्षक बोली गई लाइन के समय से सटीक मेल खाता है।",
        "हर मॉडल और आवाज़ कमर्शियल लाइसेंस जाँच के बाद ही निर्माण में शामिल की जाती है।",
        "अगले एपिसोड में हम नेक्सस की अगली लाइव तकनीक को परखेंगे, जुड़े रहिए।",
    ],
    "origins_uncovered": [
        "दक्षिण अफ़्रीका की वंडरवर्क गुफा में दस लाख साल पुरानी सफ़ेद राख के प्रमाण मिले हैं।",
        "जली हुई हड्डियों के सूक्ष्म अवशेष नियंत्रित आग के शुरुआती इस्तेमाल की पुष्टि करते हैं।",
        "[pause] ऐतिहासिक पुनर्निर्माण: शुरुआती मानवों ने गुफा में तेज़ हवा से आग को सुरक्षित रखा।",
        "गेशेर बेनोत याकोव में सात लाख नब्बे हज़ार साल पुराने तपे हुए पत्थर के औज़ार मिले।",
        "एफटीआईआर स्पेक्ट्रोस्कोपी चार सौ डिग्री से ऊपर की असली आग को प्राकृतिक आग से अलग करती है।",
        "सूखी लकड़ी पहले से इकट्ठा करना मानव योजना और समझदारी में एक बड़ा मोड़ था।",
        "तीन लाख साल पुरानी केसेम गुफा में बार-बार इस्तेमाल हुए सामूहिक चूल्हों के निशान मिले।",
        "नियंत्रित आग ने रात की ठंड से सुरक्षा दी और पके भोजन से बेहतर पोषण मिला।",
        "उस छोटी सी चिंगारी ने आगे चलकर पूरी मानव सभ्यता और धातु विज्ञान की नींव रखी।",
    ],
    "wildheart_stories": [
        "देवदार की जड़ों के पास छोटी गिलहरी टिकी ने अचानक एक हल्की-सी गूँज सुनी।",
        "बिना डरे टिकी ने धीरे से कदम बढ़ाए ताकि इस शांत जंगल का रहस्य जान सके।",
        "हरी पत्तियों के पीछे छिपे छोटे निशान ने नन्ही टिकी को आगे बढ़ने का रास्ता दिखाया।",
        "[pause] एक पल रुककर ध्यान से सुनते ही टिकी को अपने दोस्तों की समझदारी याद आ गई।",
        "आवाज़ लगाते ही सुनहरा शावक लियो और उसके साथी मदद के लिए तुरंत पहुँच गए।",
        "जब सबने मिलकर सोचा तो मुश्किल दिखने वाली पहेली भी चुटकियों में सुलझ गई।",
        "सुबह की सुनहरी धूप में टिकी ने अपने हरे स्कार्फ़ के साथ मुस्कुराकर चारों ओर देखा।",
        "एक-दूसरे के साथ और भरोसे से वह दिन जंगल की सबसे प्यारी याद बन गया।",
        "सच्ची दोस्ती और धैर्य से हर कठिन सफ़र आसान हो जाता है, टिकी ने सीख लिया।",
    ],
    "nexus_cinema": [
        "[sigh] लैंटर्न बाज़ार की सुबह चिंटू बंदर ने अम्मा की फलों की टोकरी बड़े भरोसे से थाम ली।",
        "सीधी चाल से चलते हुए चिंटू के साथ उसका वफ़ादार दोस्त शेरू कुत्ता पहरा दे रहा था।",
        "बारिश के बीच भोला भालू के कैफ़े में लाल लोमड़ी तारा ने वह मुड़ी हुई चिट्ठी देखी।",
        "एक पल ठहरकर तारा ने धीमे से कहा, इस बाज़ार का सबसे बड़ा राज़ अभी खुलना बाकी है।",
        "मखमली कोट में राजा बंदर ने नीली कमीज़ वाले चिंटू का रास्ता रोककर मज़ाक़ उड़ाया।",
        "नीचे गिरे सारे फल चुनकर चिंटू ने साबित कर दिया कि हिम्मत कपड़ों से बड़ी होती है।",
        "कप्तान विक्रम शेर और ज़ोया बाघिन ने छतों पर चढ़कर असली गुनहगार का पीछा शुरू किया।",
        "[warm] अम्मा के आँगन में शाम की हल्की रोशनी के बीच चिंटू ने सच्चाई की कसम खाई।",
        "दरवाज़े के बाहर पड़ा वह रहस्यमयी लिफ़ाफ़ा आखिर किसने और क्यों छोड़ा था?",
    ],
    "beyond_reality": [
        "कल्पना कीजिए—अगर पृथ्वी के घूमने की रफ़्तार पाँच सेकंड के लिए थम जाए तो क्या होगा?",
        "भूमध्य रेखा पर हमारी धरती लगभग एक हज़ार छह सौ सत्तर किलोमीटर प्रति घंटे से घूमती है।",
        "जड़त्व के नियम से हवा और महासागर उसी तेज़ गति से पूर्व की ओर दौड़ते रहेंगे।",
        "वह हवा ध्वनि की गति से भी तेज़ होगी, जिससे महाद्वीपों पर भीषण तूफ़ान उठ खड़े होंगे।",
        "समुद्र का पानी किनारों से टकराकर विशालकाय पूर्वगामी सुनामी में बदल जाएगा।",
        "[pause] और पाँच सेकंड बाद जब पृथ्वी फिर घूमेगी, तो उलटी दिशा में एक और झटका लगेगा।",
        "यह एक काल्पनिक वैज्ञानिक प्रयोग है जो कोणीय संवेग और जड़त्व की असली ताक़त समझाता है।",
        "गुरुत्वाकर्षण वही रहेगा, लेकिन सतह का संतुलन कुछ ही सेकंड में पूरी तरह बदल जाएगा।",
        "हमारी धरती की स्थिर गति कितना बड़ा सुरक्षा कवच है—अगले भाग में ब्रह्मांड का नया रहस्य।",
    ],
}


_STAGE_TAG_RE = re.compile(r"\[[^\]]+\]\s*")


def _strip_stage_tags(text: str) -> str:
    return _STAGE_TAG_RE.sub("", str(text or "")).strip()


def _sanitize_indic_tts_text(
    text: str,
    *,
    pronunciation_map: Dict[str, str],
    conjunction: str,
    doctor_word: str,
    fallback_word: str,
    preserve_stage_tags: bool = False,
) -> str:
    """Transliterate/strip residual Latin words while keeping optional acting stage cues intact."""
    raw = str(text or "").strip()
    tags_found: List[tuple[str, str]] = []
    if preserve_stage_tags:
        def _hold_tag(m: re.Match[str]) -> str:
            tok = f"@@{len(tags_found)}@@"
            tags_found.append((tok, m.group(0)))
            return f" {tok} "
        raw = re.sub(r"\[[a-z_]+\]", _hold_tag, raw, flags=re.IGNORECASE)
    else:
        raw = _strip_stage_tags(raw)
    out = raw.replace("&", f" {conjunction} ")
    out = re.sub(r"\bDr\.", doctor_word, out, flags=re.IGNORECASE)
    for src, dst in pronunciation_map.items():
        out = re.sub(rf"\b{re.escape(src)}\b", dst, out, flags=re.IGNORECASE)
    # Strip any residual Latin words before restoring stage tags so acting cues stay intact.
    out = re.sub(r"[A-Za-z_/-]{2,}", " ", out)
    if preserve_stage_tags:
        for tok, orig in tags_found:
            out = out.replace(tok, orig)
    cleaned = re.sub(r"\s+", " ", out).strip(" .:")
    return cleaned or fallback_word


def sanitize_telugu_tts_text(text: str, preserve_stage_tags: bool = False) -> str:
    """Replace Latin abbreviations/names with phonetic Telugu script so IndicVoices Piper pronounces naturally."""
    return _sanitize_indic_tts_text(
        text,
        pronunciation_map=_TE_PRONUNCIATION_MAP,
        conjunction="మరియు",
        doctor_word="డాక్టర్",
        fallback_word="వ్యాఖ్యాత",
        preserve_stage_tags=preserve_stage_tags,
    )


def sanitize_hindi_tts_text(text: str, preserve_stage_tags: bool = False) -> str:
    """Replace English abbreviations/names with Devanagari phonetics while preserving optional Kokoro acting cues."""
    return _sanitize_indic_tts_text(
        text,
        pronunciation_map=_HI_PRONUNCIATION_MAP,
        conjunction="और",
        doctor_word="डॉक्टर",
        fallback_word="कथावाचक",
        preserve_stage_tags=preserve_stage_tags,
    )


def _resolve_episode_dialogue(
    channel: ChannelProfile,
    series: SeriesBible,
    episode: SeriesEpisode,
    lang: str,
    target_total_dur: float,
) -> List[Dict[str, Any]]:
    chars = json.loads(series.character_registry_json or "[]")
    locs = json.loads(series.locations_json or "[]")
    saved_sp = json.loads(episode.screenplay_json or "{}")
    saved_lines = saved_sp.get("dialogue_lines") or []

    if lang == "en" and saved_lines and not bool(saved_sp.get("is_generic_fallback", False)):
        return [dict(x) for x in saved_lines]

    sp = build_dialogue_screenplay(
        channel_slug=channel.slug,
        channel_name=channel.name,
        visual_style=channel.visual_style_default,
        episode_title=episode.title,
        premise=episode.summary,
        characters=chars,
        locations=locs,
        target_duration_seconds=max(45, int(round(target_total_dur))),
        language=lang,
        use_live_llm=False,
        seed_root=7200 + episode.episode_number * 17,
        episode_number=episode.episode_number,
        previous_episode_summary=str(saved_sp.get("previous_episode_summary") or ""),
    )
    lines = [dict(x) for x in sp["dialogue_lines"]]

    def _sync_speakers_with_saved(target_lines: List[Dict[str, Any]], sanitize_fn: Any) -> None:
        if saved_lines and len(saved_lines) == len(target_lines):
            for i, item in enumerate(target_lines):
                item["speaker_id"] = saved_lines[i].get("speaker_id", item["speaker_id"])
                item["speaker_name"] = sanitize_fn(str(saved_lines[i].get("speaker_name") or item["speaker_name"]), preserve_stage_tags=False)
                item["voice_id"] = saved_lines[i].get("voice_id", item.get("voice_id", "narrator_warm"))
                item["emotion"] = saved_lines[i].get("emotion", item.get("emotion", "calm"))
                if saved_lines[i].get("silent_beat"):
                    item["silent_beat"] = True
                    item["text"] = "..."

    if lang == "te":
        te_pool = _TE_CHANNEL_LINES.get(channel.slug, []) if episode.episode_number == 1 else []
        _sync_speakers_with_saved(lines, sanitize_telugu_tts_text)
        for i, item in enumerate(lines):
            item["speaker_name"] = sanitize_telugu_tts_text(str(item.get("speaker_name") or "వ్యాఖ్యాత"), preserve_stage_tags=False)
            if item.get("silent_beat"):
                item["text"] = "..."
            elif i < len(te_pool):
                item["text"] = te_pool[i]
            else:
                item["text"] = sanitize_telugu_tts_text(item["text"], preserve_stage_tags=False)
            item["is_reaction_shot"] = bool(i % 5 == 3)
            item["silence_hold_s"] = 0.45 if item["is_reaction_shot"] else 0.0
    elif lang == "hi":
        hi_pool = _HI_CHANNEL_LINES.get(channel.slug, []) if episode.episode_number == 1 else []
        _sync_speakers_with_saved(lines, sanitize_hindi_tts_text)
        for i, item in enumerate(lines):
            item["speaker_name"] = sanitize_hindi_tts_text(str(item.get("speaker_name") or "कथावाचक"), preserve_stage_tags=False)
            if item.get("silent_beat"):
                item["text"] = "..."
            elif i < len(hi_pool):
                item["text"] = hi_pool[i]
            else:
                item["text"] = sanitize_hindi_tts_text(item["text"], preserve_stage_tags=True)
            item["is_reaction_shot"] = bool(i % 5 == 3)
            item["silence_hold_s"] = 0.45 if item["is_reaction_shot"] else 0.0

    return lines


def export_episode_localization_and_mla(
    settings: Settings,
    channel: ChannelProfile,
    series: SeriesBible,
    episode: SeriesEpisode,
    languages: List[str] | None = None,
    pre_synthesized_turn_wavs: Optional[Dict[str, List[Path]]] = None,
) -> Dict[str, Any]:
    """Generate English, Telugu, Hindi & extensible localized timeline audio tracks, SFX, music & speech-locked SRT."""
    from engines.human_voice_engine import analyze_audio_realism_metrics
    from engines.multi_voice_audio import voice_inventory_status

    inv = voice_inventory_status()
    installed_langs = set(inv.get("supported_languages") or ["en", "te", "hi"])
    requested = [str(x).strip().lower() for x in (languages or ["en", "te", "hi"]) if str(x).strip()]
    langs = [x for x in requested if x in installed_langs] or ["en"]
    unsupported_requested = [x for x in requested if x not in installed_langs]
    out_root = settings.storage_dir / "multi_channel" / channel.slug / f"ep_{episode.episode_number:02d}" / "localization"
    out_root.mkdir(parents=True, exist_ok=True)

    editor = ProVideoEditor()
    audio_engine = editor.audio_engine

    # Measure exact master video duration so localized MLA tracks match frame-for-frame
    target_total_dur = float(max(45, int(episode.target_duration_seconds or 45)))
    if episode.pilot_video_path and Path(episode.pilot_video_path).exists():
        try:
            probe_out = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(episode.pilot_video_path)],
                text=True,
                timeout=20,
            ).strip()
            target_total_dur = round(float(probe_out), 3)
        except Exception:
            pass

    bundles: Dict[str, Any] = {}

    for lang in langs:
        lang_dir = out_root / lang
        lang_dir.mkdir(parents=True, exist_ok=True)
        dialogue_lines = _resolve_episode_dialogue(channel, series, episode, lang, target_total_dur)

        n_scenes = max(1, len(dialogue_lines))
        per_scene_dur = round(target_total_dur / float(n_scenes), 6)
        clip_durs = [per_scene_dur] * n_scenes
        clip_durs[-1] = round(max(1.0, target_total_dur - sum(clip_durs[:-1])), 3)

        seg_wavs: List[Path] = []
        amb_wavs: List[Path] = []
        sfx_wavs: List[Path] = []
        voice_reports: List[Dict[str, Any]] = []
        speech_durations: List[float] = []
        sfx_delays_ms: List[tuple[int, Path]] = []
        cursor_s = 0.0

        pre_wavs = (pre_synthesized_turn_wavs or {}).get(lang) or []
        caption_lines: List[Dict[str, Any]] = []
        for idx, (dl, slot_dur) in enumerate(zip(dialogue_lines, clip_durs)):
            w_out = lang_dir / f"line_{idx + 1:02d}_{lang}.wav"
            if lang == "te":
                tts_text = sanitize_telugu_tts_text(dl["text"], preserve_stage_tags=False)
            elif lang == "hi":
                tts_text = sanitize_hindi_tts_text(dl["text"], preserve_stage_tags=True)
            else:
                tts_text = str(dl["text"])
            # For reaction shots, tighten usable speech window slightly to preserve intentional silence after speech
            speech_target_window = slot_dur - (0.35 if dl.get("is_reaction_shot") else 0.0)
            is_silent_beat = bool(dl.get("silent_beat")) or not re.search(
                r"[A-Za-z0-9\u0900-\u097F\u0C00-\u0C7F\u0400-\u04FF\u0600-\u06FF\u3040-\u30FF\u4E00-\u9FFF]",
                _strip_stage_tags(tts_text),
            )
            if is_silent_beat:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-f", "lavfi", "-t", f"{slot_dur:.3f}",
                        "-i", "anoisesrc=c=pink:r=24000:a=0.0028",
                        "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(w_out),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                sp_dur = 0.0
                vres = {"backend": "ambient_silent_cutaway", "speech_duration_seconds": 0.0}
            elif idx < len(pre_wavs) and Path(pre_wavs[idx]).exists() and Path(pre_wavs[idx]).stat().st_size > 1000:
                import shutil
                from engines.audio_engines import read_wav_duration

                shutil.copy2(pre_wavs[idx], w_out)
                sp_dur = read_wav_duration(w_out)
                vres = {"backend": "kokoro_onnx_expressive", "speech_duration_seconds": sp_dur}
            else:
                vres = audio_engine.synthesize_line(
                    text=tts_text,
                    voice_id=dl.get("voice_id") or ("telugu_narrator" if lang == "te" else "narrator_warm"),
                    emotion=dl.get("emotion", "calm"),
                    target_window_s=slot_dur,
                    output_wav=w_out,
                    language=lang,
                )
                sp_dur = float(vres.get("speech_duration_seconds") or 0.0)
            seg_wavs.append(w_out)
            # Clamp speech window to leave intentional breathing/reaction silence inside slot
            dl["speech_duration_seconds"] = 0.0 if is_silent_beat else round(min(sp_dur, max(0.8, speech_target_window - 0.25)), 3)
            speech_durations.append(dl["speech_duration_seconds"])
            cap_item = dict(dl)
            cap_item["text"] = "" if is_silent_beat else _strip_stage_tags(dl.get("text") or "")
            caption_lines.append(cap_item)

            amb_p = lang_dir / f"amb_{idx + 1:02d}_{lang}.wav"
            audio_engine.build_ambient_bed(channel.music_style_default or "uplifting_minimal_tech", slot_dur, amb_p)
            amb_wavs.append(amb_p)

            if idx % 3 == 0:
                sfx_p = lang_dir / f"sfx_{idx + 1:02d}_{lang}.wav"
                editor.sfx_engine.generate_sfx("sparkle" if idx == 0 else "chime", 0.55, sfx_p)
                sfx_wavs.append(sfx_p)
                sfx_delays_ms.append((int(round((cursor_s + 0.05) * 1000)), sfx_p))

            intentional_silence_s = round(max(0.0, slot_dur - 0.22 - dl["speech_duration_seconds"]), 3)
            voice_reports.append({
                "line": idx + 1,
                "voice_id": dl.get("voice_id"),
                "backend": vres.get("backend"),
                "speech_duration_s": dl["speech_duration_seconds"],
                "slot_duration_s": slot_dur,
                "intentional_silence_s": intentional_silence_s,
            })
            cursor_s += slot_dur

        # Build SRT/ASS captions AFTER synthesis so caption timings lock cleanly to measured spoken duration
        srt_path, ass_path = editor.build_speaker_aware_captions(
            dialogue_lines=caption_lines,
            clip_durations=clip_durs,
            width=1080,
            height=1920,
            output_dir=lang_dir,
            speech_durations=speech_durations,
        )

        concat_txt = lang_dir / f"concat_{lang}.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_wavs), encoding="utf-8")
        dialogue_full = lang_dir / f"dialogue_full_{lang}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(dialogue_full)],
            check=True,
            capture_output=True,
            timeout=90,
        )

        amb_concat = lang_dir / f"amb_concat_{lang}.txt"
        amb_concat.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in amb_wavs), encoding="utf-8")
        amb_full = lang_dir / f"ambient_full_{lang}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(amb_concat), "-c", "copy", str(amb_full)],
            check=True,
            capture_output=True,
            timeout=90,
        )

        music_wav = lang_dir / f"music_bed_{lang}.wav"
        editor.music_engine.generate_background_music(channel.music_style_default or "uplifting_minimal_tech", target_total_dur + 0.5, music_wav)

        track_wav = lang_dir / f"audio_track_{lang}_48k.wav"
        track_m4a = lang_dir / f"audio_track_{lang}_48k.m4a"
        mix_inputs = ["-i", str(dialogue_full), "-i", str(music_wav), "-i", str(amb_full)]
        sfx_filters: List[str] = []
        sfx_labels: List[str] = []
        for k, (delay_ms, spath) in enumerate(sfx_delays_ms):
            inp_idx = 3 + k
            mix_inputs.extend(["-i", str(spath)])
            sfx_filters.append(f"[{inp_idx}:a]adelay={delay_ms}|{delay_ms},volume=0.30[sx{k}]")
            sfx_labels.append(f"[sx{k}]")
        sfx_block = (";".join(sfx_filters) + ";") if sfx_filters else ""
        n_mix_inputs = 3 + len(sfx_labels)
        filter_complex = (
            "[1:a]volume=0.22[m];[2:a]volume=0.28[amb];"
            "[m][0:a]sidechaincompress=threshold=0.025:ratio=5:attack=15:release=220[duck];"
            + sfx_block
            + f"[0:a][duck][amb]{''.join(sfx_labels)}amix=inputs={n_mix_inputs}:duration=first:dropout_transition=0,atrim=0:{target_total_dur:.3f},loudnorm=I=-14:TP=-1.5:LRA=9[outa]"
        )
        subprocess.run(
            ["ffmpeg", "-y", *mix_inputs, "-filter_complex", filter_complex, "-map", "[outa]", "-ar", "48000", "-ac", "2", str(track_wav)],
            check=True,
            capture_output=True,
            timeout=120,
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(track_wav), "-c:a", "aac", "-b:a", "192k", str(track_m4a)],
            check=True,
            capture_output=True,
            timeout=90,
        )
        actual_m4a_dur = float(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(track_m4a)],
                text=True,
                timeout=20,
            ).strip()
        )

        if lang == "te":
            title_loc = f"{episode.title} (తెలుగు)"
            desc_loc = (
                f"{episode.title} — తెలుగు కథనం మరియు ఉపశీర్షికలతో.\n\n"
                f"{episode.summary}\nAttribution: Telugu Voice CC BY 4.0 (AI4Bharat IndicVoices-R)"
            )
        elif lang == "hi":
            title_loc = f"{episode.title} (हिन्दी)"
            desc_loc = (
                f"{episode.title} — हिन्दी आवाज़ और उपशीर्षक के साथ।\n\n"
                f"{episode.summary}\nAI-assisted synthetic audio & localization disclosure: NEXUS AI Studio."
            )
        else:
            title_loc = episode.title
            desc_loc = f"{episode.title}\n\n{episode.summary}"

        audio_realism = analyze_audio_realism_metrics(track_wav)
        sync_audit = {
            "language": lang,
            "target_video_duration_s": round(target_total_dur, 3),
            "actual_m4a_duration_s": round(actual_m4a_dur, 3),
            "duration_delta_s": round(abs(actual_m4a_dur - target_total_dur), 3),
            "speech_locked_captions": True,
            "sfx_cues_mixed": len(sfx_delays_ms),
            "intentional_silence_total_s": round(sum(r["intentional_silence_s"] for r in voice_reports), 3),
            "distinct_voices_count": len({r.get("voice_id") for r in voice_reports if r.get("voice_id")}),
            "audio_realism": audio_realism,
            "line_timings": voice_reports,
        }
        meta_p = lang_dir / f"metadata_{lang}.json"
        meta_p.write_text(
            json.dumps(
                {
                    "language": lang,
                    "title": title_loc,
                    "description": desc_loc,
                    "captions_srt": str(srt_path),
                    "audio_track_wav": str(track_wav),
                    "audio_track_m4a": str(track_m4a),
                    "attribution_required": (lang == "te"),
                    "sync_audit": sync_audit,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        bundles[lang] = {
            "language": lang,
            "title": title_loc,
            "description": desc_loc,
            "captions_srt_path": str(srt_path),
            "captions_ass_path": str(ass_path),
            "audio_track_wav_path": str(track_wav),
            "audio_track_m4a_path": str(track_m4a),
            "duration_s": round(actual_m4a_dur, 3),
            "voice_segments": len(voice_reports),
            "sample_voices": voice_reports[:3],
            "sync_audit": sync_audit,
        }

    return {
        "channel_slug": channel.slug,
        "episode_id": episode.id,
        "episode_number": episode.episode_number,
        "supported_languages_installed": sorted(installed_langs),
        "unsupported_requested_languages": unsupported_requested,
        "bundles": bundles,
        "youtube_mla_official_status": {
            "channel_advanced_features_required": True,
            "api_auto_upload_audio_track_supported": False,
            "api_supported_fields": ["videos.localizations (translated title/description)", "captions.insert (localized SRT)"],
            "manual_youtube_studio_workflow": (
                "1. Upload localized titles/descriptions via YouTube Data API `localizations` + translated SRT via `captions`. "
                "2. In YouTube Studio -> Languages -> Add Language -> upload the exported `audio_track_<lang>_48k.m4a` cleanly "
                "(YouTube public Data API v3 currently has no self-serve audioTracks.insert endpoint for non-enterprise channels)."
            ),
        },
    }
