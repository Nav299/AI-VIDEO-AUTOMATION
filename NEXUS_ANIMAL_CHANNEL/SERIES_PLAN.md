# THE LITTLE HERO — 40–50 Episode Series Plan

**Channel:** NEXUS Cinema (general-audience cinematic) · **Pivot:** anthropomorphic animals, realistic faces/fur, human-like behavior and clothing.
**Episodes:** 40–50 connected stories, each 45–60 s (vertical 9:16), same four core characters, episodic arcs with a central mystery (the envelopes/messages) and emotional growth.

## 1. Core Universe

- **Setting:** a warm, lived-in village of anthropomorphic animals — homes, market road, lanes, fields, a distant town.
- **Core cast:** Chintu (young monkey, son), Amma (mother), Raja (wealthy monkey, rival/complex ally), Sheru (loyal dog, friend).
- **Recurring motif:** mysterious envelopes/messages that hint at a larger story (family secret, lost friend, hidden inheritance, a warning).
- **Tone:** cinematic, emotional, family-friendly; drama/comedy/romance/action/fantasy/motivation as episode arcs require.

## 2. Arc Structure (suggested 5 blocks, 8–10 episodes each)

1. **Episodes 1–8: Chintu's Promise** — duty, courage, first public failures, Raja rivalry, Amma's illness/recovery, the first envelope.
2. **Episodes 9–17: The Market & the Town** — business, travel, friendships, a lost treasure/helping others, Raja's hidden soft side, Sheru's loyalty tested.
3. **Episodes 18–26: The Envelopes** — a series of messages, a mystery, a journey, a mentor figure, a betrayal/redemption.
4. **Episodes 27–38: The Little Hero** — Chintu steps up, community stakes, a crisis, a sacrifice, a reunion.
5. **Episodes 39–50: The Hero's Choice** — climax, resolution, new beginnings, season finale with the envelope mystery resolved or teased for next season.

Each episode: 1 clear emotional goal, 3–5 beats, a small conflict, a turn, a satisfying (or cliffhanger) ending; 45–60 s.

## 3. Character Continuity (locked)

- Chintu: young macaque, chocolate-brown fur, cream muzzle/chest, faded blue shirt (scripted tear persists after Ep1 Scene 3), brown trousers, bare feet, wooden toggle.
- Amma: adult female macaque, warm brown/grey-flecked fur, green sari with mustard border, pallu over right shoulder, bun pin.
- Raja: adult male macaque, dark-grey/brown-sheen fur, indigo velvet waistcoat, silk scarf, gold armband, gold ear cuff; pristine clothing.
- Sheru: anthropomorphic dog, golden-fawn fur, floppy ears (left droopy), cream shirt, brown belt, brass collar tag.
- Same species/fur/eye/build/costume across all episodes; changes only by scripted story events and must persist. Locked seeds + IP-Adapter anchors per character.

## 4. Production Standard (per episode)

- 45–60 s, 1080x1920, 16 fps, cinematic grade, original music + ambience/SFX + post-dubbed dialogue/narration.
- ≥2 speaking characters in most episodes; clear storytelling; natural upright walking; consistent anatomy; no frozen frames/repeated footage; no burned dialogue subtitles in master (optional soft `.srt`).
- Sharp attractive thumbnail, no burned subtitles.
- Proven pipeline: RealVisXL_V4.0 keyframes (480x832, 20 steps) + Wan2.2-TI2V-5B I2V (8-bit, 81f @16 fps, 12 steps, CFG 5, flow_shift 5, UniPC; ~588 s/clip, ~10.52 GB VRAM) + IP-Adapter identity + separate audio + FFmpeg edit.
- No human MuseTalk by default; validate animal-compatible lip-sync separately if needed.

## 5. Episode Template (repeatable)

1. **Cold open (0–4 s):** a striking image/line that sets the emotional hook.
2. **Goal (4–12 s):** Chintu wants/needs something; stakes shown.
3. **Complication (12–30 s):** Raja/weather/circumstance blocks him; a cost.
4. **Choice/Action (30–42 s):** Chintu acts selflessly or cleverly; Sheru helps; a turn.
5. **Resolution/Emotional beat (42–52 s):** outcome, relationship moment, lesson.
6. **Button/Cliffhanger (52–57 s):** final image/line; episode button (or mystery hook).

## 6. 50-Episode Titles (draft)

1. A Son's Promise · 2. The Torn Shirt · 3. Market Day · 4. Amma's Vial · 5. Sheru's Missing Walk · 6. Raja's Roof · 7. The First Envelope · 8. The Borrowed Kite · 9. Rain on the Lane · 10. The Lost Lamb · 11. Chintu's Silence · 12. The River Bridge · 13. A Friend in Need · 14. The Golden Coin · 15. Amma's Garden · 16. The Noisy Neighbor · 17. The Long Shadow · 18. The Second Envelope · 19. The Town Gate · 20. A Letter Home · 21. The Broken Cart · 22. Sheru's Choice · 23. The Hidden Path · 24. Raja's Reckoning · 25. The Storm · 26. The Rescue · 27. The Third Envelope · 28. The Old Tree · 29. A Share of Bread · 30. The Competition · 31. The Winter Fire · 32. The Missing Friend · 33. The Road Home · 34. The Promise Kept · 35. The Fourth Envelope · 36. The Festival · 37. The Test · 38. The Truth · 39. The Little Hero · 40. The Choice · 41. The Far Town · 42. A New Student · 43. The Hidden Door · 44. The Trial · 45. The Return · 46. The Gift · 47. The Storm's End · 48. The Hero's Name · 49. The Next Message · 50. A Son's Future.

*(Titles are a draft; each episode will have a one-line logline and shot list before production.)*

## 7. Batch/Production Policy

- Prepare character packs and a reusable episode template before batching.
- Generate in small validated batches (2–4 clips), inspect, then continue; no duplicate jobs; log seeds/prompts/outputs.
- Track GPU minutes and budget; stop and request authorization before exceeding the approved allocation.
- Preserve all prior human/WildHeart assets; never overwrite evidence.
- Delivery per episode: master, optional soft `.srt`, thumbnail, manifest (shots, seeds, prompts, audio, GPU time, hashes).