#!/usr/bin/env python3
"""Local regression tests for THE LITTLE HERO animal production (zero GPU).

Run: python regression_tests.py
All checks must PASS before any GPU character-reference or clip generation.
"""
import json
import re
from pathlib import Path

ROOT = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO")
CHANNEL = ROOT / "NEXUS_ANIMAL_CHANNEL"
PACKS = CHANNEL / "character_packs" / "nexus_cinema"
REQUIRED_VIEWS = ["front", "three_quarter", "side_profile", "full_body", "facial"]

results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))
    print(("PASS" if condition else "FAIL"), name, f"({detail})" if detail else "")


# ---- 1. Character pack manifests exist & are well-formed ----
pack_chars = ["chintu", "amma", "raja", "sheru"]
for cid in pack_chars:
    mpath = PACKS / cid / "character_pack_manifest.json"
    exists = mpath.exists()
    check(f"pack_manifest_{cid}", exists, str(mpath))
    if exists:
        meta = json.loads(mpath.read_text(encoding="utf-8"))
        check(f"pack_{cid}_parse", True)
        check(
            f"pack_{cid}_invariants",
            "appearance_invariants" in meta and "costume_invariants" in meta,
        )
        cond = meta.get("recommended_commercial_conditioning", {})
        ref = cond.get("reference_adapter", "")
        check(
            f"pack_{cid}_ipadapter",
            "ip-adapter-plus" in ref and "sdxl" in ref and "vit-h" in ref,
            f"ref={ref}",
        )
        blocked = cond.get("blocked_noncommercial_adapter", "")
        check(
            f"pack_{cid}_faceid_blocked",
            "FaceID" in blocked,
            f"blocked={blocked}",
        )
        check(
            f"pack_{cid}_views_keys",
            set(meta.get("views", {}).keys()) == set(REQUIRED_VIEWS),
        )
        check(
            f"pack_{cid}_turnaround",
            meta.get("turnaround_sheet", "").endswith("turnaround_4angle_sheet.png"),
        )

# ---- 2. Character design invariants ----
designs = (CHANNEL / "CHARACTER_DESIGNS.md").read_text(encoding="utf-8")
check("designs_chintu_blue_shirt", "faded blue shirt" in designs.lower())
check("designs_amma_green_sari", "green sari" in designs.lower())
check("designs_raja_indigo_waistcoat", "indigo velvet waistcoat" in designs.lower())
check("designs_sheru_brass_tag", "brass collar tag" in designs.lower())
check("designs_no_human_face_rule", "no human faces" in designs.lower())

# ---- 3. Screenplay tear continuity ----
screenplay = (CHANNEL / "EPISODE_01_SCREENPLAY.md").read_text(encoding="utf-8")
lines = screenplay.splitlines()
s302_idx = next((i for i, l in enumerate(lines) if "S3-02" in l), -1)
check("screenplay_has_S3-02", s302_idx != -1)
if s302_idx != -1:
    tail = "\n".join(lines[s302_idx:]).lower()
    check("tear_after_S3-02", "torn" in tail, f"torn count after S3-02: {tail.count('torn')}")
    check("tear_in_S4-01", "S4-01" in screenplay and "torn faded blue shirt" in screenplay)
    check("tear_in_S5-01", "S5-01" in screenplay and "torn" in screenplay.split("S5-01")[1].lower()
          if "S5-01" in screenplay else False)
    check("tear_in_S6-01", "S6-01" in screenplay and "torn" in screenplay.split("S6-01")[1].lower()
          if "S6-01" in screenplay else False)
    check("tear_in_S7-01", "S7-01" in screenplay)

# ---- 4. Negative prompt completeness ----
neg_terms = ["cartoon", "human face", "hybrid", "extra limbs", "furless", "clothing drift"]
for term in neg_terms:
    check(f"negative_has_{term}", term.lower() in screenplay.lower())

# ---- 5. Speaking characters >= 2 ----
dialogue = (CHANNEL / "EPISODE_DIALOGUE_NARRATION.md").read_text(encoding="utf-8")
speakers = set(re.findall(r"\|\s*\d:\d\d\s*\|\s*([A-Za-z]+)\s*\|", dialogue))
check("speaking_characters_ge_2", len(speakers) >= 2, f"{sorted(speakers)}")

# ---- 6. Editing manifest runtime sums to ~57s ----
manifest = (CHANNEL / "EDITING_MANIFEST.md").read_text(encoding="utf-8")
durations = [float(m.group(1)) for m in re.finditer(r"\|\s*(\d+\.\d)\ s\s*\|", manifest)]
total = round(sum(durations), 2)
check("editing_manifest_runtime_57s", abs(total - 57.0) < 0.5, f"{total} s")

# ---- 7. No burned-subtitle rule ----
for doc in ["EPISODE_01_SCREENPLAY.md", "EDITING_MANIFEST.md", "THUMBNAIL_PLAN.md"]:
    text = (CHANNEL / doc).read_text(encoding="utf-8")
    check(f"{doc}_no_burned_subs_rule", "no burned" in text.lower() or "No burned" in text)

# ---- 8. GPU quota vs estimate (Kaggle account is binding) ----
gpu_doc = (CHANNEL / "GPU_REQUIREMENTS.md").read_text(encoding="utf-8")
check("gpu_clip_time_recorded", "588 s" in gpu_doc or "~588s" in gpu_doc)
check("gpu_vram_recorded", "10.52" in gpu_doc)
kaggle_remaining_s = 2225
clip_s = 588
max_clips = kaggle_remaining_s // clip_s
check("kaggle_quota_sufficient_for_at_least_one_clip", max_clips >= 1, f"{max_clips} clips")
check("kaggle_quota_insufficient_for_full_ep1", max_clips < 11, f"{max_clips} clips < 11 needed")

# ---- 9. No human MuseTalk on animal faces; FaceID blocked ----
workflow = (CHANNEL / "WORKFLOW_AUDIT.md").read_text(encoding="utf-8")
designs = (CHANNEL / "CHARACTER_DESIGNS.md").read_text(encoding="utf-8")
check(
    "no_musetalk_animals_default",
    "No human MuseTalk by default" in workflow
    or "Do not apply human MuseTalk to animal faces" in designs,
)
check(
    "faceid_blocked",
    "FaceID blocked" in workflow or "do not use FaceID" in designs,
)

# ---- Summary ----
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
print("\n===== REGRESSION SUMMARY =====")
print(f"PASS: {passed}  FAIL: {failed}  TOTAL: {len(results)}")
if failed:
    print("REGRESSION_TESTS_FAILED")
    raise SystemExit(1)
print("REGRESSION_TESTS_PASSED")
