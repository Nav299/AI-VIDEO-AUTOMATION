# Character Designs — THE LITTLE HERO (NEXUS Cinema)

**Date:** 2026-12-20
**Rule:** Realistic animal faces and detailed fur; believable human-like body proportions; anthropomorphic (bipedal, clothed); **no distorted hybrids, no human faces, no extra limbs, no furless patches.**

## 1. Canon at a Glance

| Character | Species / build | Fur & face | Costume (invariant) | Personality | Voice |
|---|---|---|---|---|---|
| Chintu | Young macaque, slim, long-armed, ~same height as Amma shoulder | Rich chocolate-brown fur, cream muzzle/chest, amber-brown eyes, dark crown tuft | Faded blue shirt (rolled sleeves, small sleeve knot), brown trousers, bare feet | Earnest, loyal, curious, apologetic, brave for age | Young, warm, tremulous when worried |
| Amma | Adult female macaque, sturdier, softer | Warm brown with grey-flecked muzzle, gentle dark eyes, neat bun | Green sari, mustard border, simple pin/bun, bare feet | Nurturing, patient, resilient, hides pain | Soft, measured, hoarse when ill |
| Raja | Adult male macaque, larger, polished | Sleek dark-grey with brown sheen, sharp eyes, well-groomed | Indigo velvet waistcoat, gold-collar ear cuff, silk scarf, gold armband | Arrogant, image-obsessed, cowardly under pressure | Smooth, condescending, polished |
| Sheru | Anthropomorphic dog, medium, sturdy | Golden-fawn fur, floppy ears (left ear slightly droopy), warm brown eyes | Cream cotton shirt, brown leather belt, brass collar tag | Loyal, playful, brave, alert | Friendly, slightly gravelly |

## 2. Chintu — Son's Promise

- **Species/build:** young macaque; slim, long arms and legs, human-like bipedal stance, expressive hands/feet (bare), oversized warm eyes.
- **Fur:** chocolate-brown back/limbs, lighter cream chest/muzzle, darker fingertips/toes; detailed strand-level fur in keyframes.
- **Face:** dark almond eyes, amber-brown iris, small nose, mobile ears; subtle eyebrow-like fur markings for expression.
- **Costume:** faded blue shirt (worn, soft, one sleeve rolled, small fabric knot at left cuff), brown trousers (knee wear), bare feet. Torn at the hem/shoulder after Scene 3 — **the tear must be consistent and visible thereafter**.
- **Personality/acting:** earnest, eager to help, quick to apologize, quietly brave; fear shows as rounded shoulders and lowered head; resolve as straightened spine.
- **Voice:** young warm male; slight tremor when scared/ashamed.
- **Signature:** left-cuff knot; a small wooden toggle he carries.

## 3. Amma — Mother

- **Species/build:** adult female macaque, sturdier build, softer posture.
- **Fur:** warm brown with grey flecks at muzzle/temples; cream muzzle; gentle dark eyes.
- **Costume:** green sari (checked/plain weave) with mustard border, pallu over shoulder; simple pin; bare feet. Sari drape consistent (pallu over right shoulder).
- **Personality/acting:** nurturing, patient, resilient; conceals illness/weakness; warmth in eyes; fear shows as a trembling hand, not panic.
- **Voice:** soft, measured, slightly hoarse when unwell.
- **Signature:** green sari + mustard border; bun pin.

## 4. Raja — Wealthy

- **Species/build:** adult male macaque, larger and upright, proud posture.
- **Fur:** sleek dark-grey with brown sheen, well-groomed, sharp eyes; clean fur (no mats).
- **Costume:** indigo velvet waistcoat, silk scarf, gold armband, gold ear cuff(s); well-shined. Clothing must stay pristine (he never tears his own).
- **Personality/acting:** arrogant, status-conscious, mocking; cowardly when real danger appears; not a cackling villain—cool and cutting.
- **Voice:** smooth, condescending, polished.
- **Signature:** gold ear cuff + indigo waistcoat.

## 5. Sheru — Loyal Dog

- **Species/build:** anthropomorphic dog, medium sturdy, bipedal, dexterous front paws used like hands.
- **Fur:** golden-fawn, shorter fur, bushy tail (expressive), floppy ears (left ear slightly droopy).
- **Costume:** cream cotton shirt, brown leather belt, brass collar tag (signature). Optional simple brown bandana in some episodes (locked per episode).
- **Personality/acting:** loyal, playful, brave, alert; the emotional barometer; supports Chintu.
- **Voice:** friendly, slightly gravelly.
- **Signature:** brass collar tag; left droopy ear.

## 6. Consistency Rules

1. Same species/subspecies, fur palette, eye color, build, and costume in every episode.
2. Costume changes only by scripted story events (e.g., Chintu's tear after Scene 3) and must persist.
3. Lock seeds per character/scene; reuse the same IP-Adapter anchor set; keep a scene manifest.
4. Keyframes: 480x832, 20 steps, RealVisXL_V4.0; four views + turnaround per character.
5. Identity: IP-Adapter (`ip-adapter-plus_sdxl_vit-h`, Apache-2.0); do not use FaceID.
6. No human faces; no animal-human hybrid features; no extra limbs; no furless patches; no anatomy drift between clips.
7. Do not apply human MuseTalk to animal faces; validate separately or use I2V expressive animation + post-dubbed audio.

## 7. Reference / Anchor Plan (pending budget authorization)

- Per character: `front.png`, `three_quarter.png`, `side_profile.png`, `full_body.png`, `turnaround_4angle_sheet.png`.
- Generate with RealVisXL_V4.0 (480x832, 20 steps, locked seed), then build a pack manifest with sha256.
- Use anchors for IP-Adapter identity and as I2V start frames for close-ups; use full_body/turnaround for full-body gait and object-interaction shots.

## 8. Negative Prompt (shared)

`cartoon, humanoid human face, animal-human hybrid, distorted anatomy, extra limbs, missing limbs, malformed paws, furless, patchy fur, blurry, low resolution, flicker, text, watermark, logo, clothing drift, inconsistent costume`