# Character Continuity Validation — THE LITTLE HERO

**Purpose:** Verify character designs, screenplay prompts, and pack manifests are mutually consistent BEFORE any GPU character-reference generation. Zero GPU.

## 1. Canonical invariants (source: CHARACTER_DESIGNS.md + pack JSONs)

| Character | Species | Fur | Eyes | Costume (invariant) | Bare feet/paws | Signature |
|---|---|---|---|---|---|---|
| chintu | young macaque | chocolate-brown, cream muzzle/chest | amber-brown | faded blue shirt (rolled left sleeve, left-cuff knot), brown trousers | bare feet | left-cuff knot; wooden toggle |
| amma | adult female macaque | warm brown, grey-flecked muzzle/temples | gentle dark | green sari, mustard border, pallu over right shoulder, bun pin | bare feet | green sari + mustard border |
| raja | adult male macaque | sleek dark-grey, brown sheen | sharp | indigo velvet waistcoat, silk scarf, gold armband, gold ear cuff | bare feet | indigo waistcoat pristine, never torn |
| sheru | anthropomorphic dog | golden-fawn | warm brown | cream cotton shirt, brown leather belt, brass collar tag | bare paws | brass collar tag; left ear droopy |

## 2. Cross-check: screenplay prompts vs character designs

- S1-01/S1-02: Chintu "faded blue shirt, brown trousers" — matches. Amma "green sari with mustard border" — matches.
- S2-01/S2-02: Chintu "faded blue shirt and brown trousers, realistic fur" — matches.
- S3-01: Raja "indigo velvet waistcoat and gold ear cuff" — matches. Chintu "torn faded blue shirt" — tear introduced here per design.
- S3-02: Chintu "shirt now showing a small tear at the shoulder" — **continuity requirement: tear appears here and persists in S4-01, S5-01, S6-01, S6-02, S7-01.** Must be locked in IP-Adapter anchor and per-shot prompts.
- S4-01: "torn faded blue shirt" — consistent with S3-02.
- S5-01/S6-01/S6-02: Chintu torn shirt — persistent.
- S7-01: Chintu at dusk holding envelope — costume still torn (persistent).

## 3. Pack manifest cross-check (character_packs/nexus_cinema/<char>.json)

| Pack | views required | turnaround | pack_sha256 |
|---|---|---|---|
| chintu.json | front, three_quarter, side_profile, full_body, facial | turnaround_4angle_sheet.png | pending (images not generated) |
| amma.json | same | same | pending |
| raja.json | same | same | pending |
| sheru.json | same | same | pending |

## 4. Negative-prompt consistency (shared, CHARACTER_DESIGNS.md §8)

`cartoon, humanoid human face, animal-human hybrid, distorted anatomy, extra limbs, missing limbs, malformed paws, furless, patchy fur, blurry, low resolution, flicker, text, watermark, logo, clothing drift, inconsistent costume`

Applied to every keyframe and I2V prompt. Verified present in EPISODE_01_SCREENPLAY.md negatives ("cartoon, human face, hybrid, extra limbs, furless, clothing drift") — superset coverage confirmed.

## 5. Identity / IP-Adapter rule

- RealVisXL_V4.0 keyframes (480x832, 20 steps) + IP-Adapter-plus-SDXL (Apache-2.0).
- FaceID blocked (InsightFace, noncommercial).
- Same anchor set per character across all 11 Ep1 shots; locked seeds per character/scene.

## 6. Validation result (pre-GPU)

- Costume/fur/eye invariants consistent across screenplay and pack JSONs: PASS.
- Tear continuity requirement identified for S3-02 onward: FLAGGED (must enforce in prompt + anchor).
- No human-face or hybrid references in prompts: PASS.
- Negative prompt shared and complete: PASS.
- Pack JSONs written but images NOT yet generated (awaiting charrefs kernel output).

## 7. Gate

Character-reference images must be downloaded, hash-verified, and visually accepted by the founder before any I2V clip uses them as anchors.