"""Multi-angle character reference packs, commercial IP-Adapter export, CV defect detection & selective repair."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps


CHANNEL_VISUAL_BIBLES: Dict[str, Dict[str, Any]] = {
    "knowledgestream_ai": {
        "visual_style": "Clean technical educational studio & accurate vector UI/system diagrams",
        "style_directive": "crisp educational tech visualization, accurate system diagram overlays, clean obsidian-slate studio backdrop, zero chaotic painterly clutter",
        "lighting_palette": [
            "crisp neutral cobalt-white studio key light",
            "clean slate dark-mode UI contrast illumination",
            "balanced overhead softbox clarity lighting",
            "focused screen telemetry rim highlight",
        ],
        "camera_movements": [
            "steady subtle push-in over live diagram focal point",
            "smooth horizontal pan across workflow modules",
            "locked tripod presenter medium close-up with gentle zoom",
        ],
        "ambient_cues": ["clean studio room tone", "subtle soft keyboard clicks", "gentle UI confirmation hum"],
        "negative_additions": "blurry illegible text, garbled map labels, surreal fantasy landscape, heavy film sepia",
        "ffmpeg_colorbalance": "rs=-0.04:gs=0.00:bs=0.06:rm=-0.03:gm=0.00:bm=0.05",
        "ffmpeg_grade": {"contrast": 1.07, "saturation": 1.04, "brightness": 0.01},
        "target_motion_min": 0.5,
        "transition_mode": "dissolve",
    },
    "nexus_cinema": {
        "visual_style": "Anthropomorphic animal live-action 35mm cinema with locked fur/markings, tailored human clothing & emotional acting",
        "style_directive": "photorealistic anthropomorphic animal cinema still, expressive realistic animals (macaques, lions, tigers, wolves, foxes, rabbits, dogs, cats, bears) walking upright in fitted human wardrobe, detailed strand-level fur, expressive ears, tail and eyes, warm tungsten-amber practicals against teal shadow depth, shallow depth of field, animal cast only",
        "lighting_palette": [
            "warm amber tungsten practical key against moody rain-blue lantern shadows",
            "soft window-diffused golden rim light catching fine fur strands and whiskers",
            "intimate moody chiaroscuro interior bounce light in artisan workshop",
            "golden dusk streetlamp reflection with deep atmospheric depth",
        ],
        "camera_movements": [
            "slow intimate dolly push-in on expressive animal face, ears and blinking eyes",
            "smooth lateral tracking shot following natural upright bipedal stride",
            "steady over-the-shoulder two-shot with subtle tail sway and breathing motion",
        ],
        "ambient_cues": ["gentle rain on lantern cafe glass", "quiet ambient market murmur", "warm interior wooden creak"],
        "negative_additions": "human actor, human face, human skin, humanoid face, animal-human skin hybrid, furless face, patchy fur, extra limbs, static slideshow, robotic stiff pose, cartoon, anime, plastic CGI",
        "ffmpeg_colorbalance": "rs=0.03:gs=0.01:bs=-0.03:rm=0.02:gm=0.00:bm=-0.02",
        "ffmpeg_grade": {"contrast": 1.06, "saturation": 1.05, "brightness": 0.005},
        "target_motion_min": 0.65,
        "transition_mode": "dissolve",
        "required_species_rule": "anthropomorphic_animals_only",
    },
    "origins_uncovered": {
        "visual_style": "Historically accurate archaeological & documentary reconstructions",
        "style_directive": "museum-grade historical documentary cinematography, authentic ancient material textures (stone, ash, ochre, ember, terracotta), realistic period accuracy, natural chiaroscuro",
        "lighting_palette": [
            "warm firelight ember glow across carved stone and bone texture",
            "natural diffused archaeological dig overcast daylight",
            "cool slate laboratory spectroscopy illumination with amber specimen spot",
            "golden dusk ancient horizon light across weathered rock",
        ],
        "camera_movements": [
            "smooth documentary slow crane reveal across excavation layer",
            "steady macro pan over artifact stratigraphy and ash bands",
            "controlled slow push-in toward primary historical subject",
        ],
        "ambient_cues": ["subtle cave breeze resonance", "soft crackling hearth ember", "quiet museum archive tone"],
        "negative_additions": "modern neon plastics, sci-fi holograms, bright synthetic cartoon colors, anachronistic clothing",
        "ffmpeg_colorbalance": "rs=0.04:gs=0.01:bs=-0.05:rm=0.03:gm=0.00:bm=-0.04",
        "ffmpeg_grade": {"contrast": 1.06, "saturation": 0.98, "brightness": 0.0},
        "target_motion_min": 0.6,
        "transition_mode": "dissolve",
    },
    "wildheart_stories": {
        "visual_style": "Expressive stylized animal animation with locked character markings & forest continuity",
        "style_directive": "expressive 3D/painterly wildlife cinema still, locked animal anatomy, crisp soft fur detail, emerald scarf continuity, warm sunlit forest depth of field",
        "lighting_palette": [
            "warm golden morning light filtering through forest canopy",
            "soft dappled sunlit moss clearing glow",
            "warm cozy twilight golden rim around fur silhouettes",
            "gentle amber sunrise rays across woodland path",
        ],
        "camera_movements": [
            "gentle eye-level tracking alongside animal protagonists",
            "smooth slow push-in capturing expressive ear and eye emotion",
            "soft crane rise over sunlit forest clearing",
        ],
        "ambient_cues": ["soft woodland breeze through leaves", "gentle distant forest birdsong", "soft mossy footsteps"],
        "negative_additions": "morphed extra limbs, distorted snout, dark horror gloom, floating neon glyphs, photoreal human office",
        "ffmpeg_colorbalance": "rs=0.03:gs=0.02:bs=-0.03:rm=0.02:gm=0.02:bm=-0.02",
        "ffmpeg_grade": {"contrast": 1.05, "saturation": 1.09, "brightness": 0.015},
        "target_motion_min": 0.7,
        "transition_mode": "dissolve",
    },
    "beyond_reality": {
        "visual_style": "Scientifically grounded orbital physics & speculative Earth simulation cinema",
        "style_directive": "scientifically grounded orbital & planetary simulation still, unified deep-space obsidian sky (#060B18) with cyan holographic telemetry rim (#22D3EE) and subtle solar amber horizon glow (#F59E0B), realistic atmospheric scattering, persistent observatory & Earth visual language",
        "lighting_palette": [
            "cool deep-space orbital horizon rim light with subtle solar amber terminator",
            "dark-obsidian orbital bridge cyan telemetry bounce light on matte slate metal",
            "unified atmospheric twilight blue-slate contrast across planetary surface",
            "clean orbital starlight key with subtle cyan instrumentation reflection",
        ],
        "camera_movements": [
            "slow weightless orbital arc gliding smoothly around subject",
            "steady slow push-in through observatory viewport onto planetary curvature",
            "smooth continuous planetary drift matching orbital mechanics velocity",
        ],
        "ambient_cues": ["deep orbital observatory hum", "subtle telemetry pulse", "soft atmospheric wind simulation"],
        "negative_additions": "harsh neon orange-red cartoon desert, disjointed stock wallpaper clash, garbled unreadable text screens, bright chartreuse jungle mismatch, sunlit canopy",
        "ffmpeg_colorbalance": "rs=-0.05:gs=-0.01:bs=0.06:rm=-0.04:gm=-0.01:bm=0.05",
        "ffmpeg_grade": {"contrast": 1.08, "saturation": 0.94, "brightness": 0.005},
        "target_motion_min": 2.4,
        "transition_mode": "dissolve",
    },
}


def get_channel_visual_bible(channel_slug: str) -> Dict[str, Any]:
    """Return channel-specific visual aesthetic, lighting, camera & continuity profile."""
    slug = "wildheart_stories" if channel_slug == "wildheart_tales" else str(channel_slug or "").strip()
    return dict(CHANNEL_VISUAL_BIBLES.get(slug, CHANNEL_VISUAL_BIBLES["nexus_cinema"]))


ANGLE_SPECS: List[Tuple[str, str, Tuple[float, float, float, float]]] = [
    ("front", "front facing close portrait looking straight at camera", (0.18, 0.05, 0.82, 0.55)),
    ("three_quarter", "three-quarter 45-degree portrait warm directional rim light", (0.14, 0.06, 0.86, 0.58)),
    ("side_profile", "clean side-profile 90-degree silhouette preserve jawline & nose", (0.20, 0.06, 0.80, 0.56)),
    ("full_body", "full-body standing frame preserving exact costume and proportions", (0.04, 0.02, 0.96, 0.96)),
]


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for cand in (
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
    ):
        if cand.exists():
            return ImageFont.truetype(str(cand), size=size)
    return ImageFont.load_default()


def _rgb_hist_cosine(im_a: Image.Image, im_b: Image.Image) -> float:
    a = np.asarray(im_a.convert("RGB").resize((64, 64)), dtype=np.float32)
    b = np.asarray(im_b.convert("RGB").resize((64, 64)), dtype=np.float32)
    ha, _ = np.histogramdd(a.reshape(-1, 3), bins=(8, 8, 8), range=((0, 256), (0, 256), (0, 256)))
    hb, _ = np.histogramdd(b.reshape(-1, 3), bins=(8, 8, 8), range=((0, 256), (0, 256), (0, 256)))
    va = ha.flatten()
    vb = hb.flatten()
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    return round(float(np.dot(va, vb) / denom), 4) if denom > 1e-8 else 0.0


def _structural_gray_corr(im_a: Image.Image, im_b: Image.Image) -> float:
    ga = np.asarray(im_a.convert("L").resize((32, 32)), dtype=np.float32).flatten()
    gb = np.asarray(im_b.convert("L").resize((32, 32)), dtype=np.float32).flatten()
    ga = (ga - ga.mean()) / (ga.std() + 1e-6)
    gb = (gb - gb.mean()) / (gb.std() + 1e-6)
    corr = float(np.mean(ga * gb))
    return round(max(-1.0, min(1.0, corr)), 4)


def _detect_floating_glyph_anomaly(img: Image.Image) -> float:
    """Detect isolated neon-yellow/red artifact glyphs in the upper sky/margin (e.g. WildHeart Sc8)."""
    rgb = np.asarray(img.convert("RGB").resize((240, 426)), dtype=np.float32)
    top_band = rgb[15:105, 40:200, :]  # isolated upper-center sky band excluding edge rim light
    r, g, b = top_band[:, :, 0], top_band[:, :, 1], top_band[:, :, 2]
    neon_glyph = (r > 225) & (g > 170) & (b < 35)
    return round(float(np.mean(neon_glyph)), 5)


def _hair_silver_drift(ref_img: Image.Image, cand_img: Image.Image) -> float:
    """Measure sudden desaturated bright-silver shift in hair zone vs reference image."""
    def _silver_ratio(im: Image.Image) -> float:
        w, h = im.size
        crop = np.asarray(im.convert("RGB").crop((int(w * 0.2), int(h * 0.05), int(w * 0.8), int(h * 0.26))), dtype=np.float32)
        mean_l = crop.mean(axis=2)
        sat = crop.max(axis=2) - crop.min(axis=2)
        silver = (mean_l > 125.0) & (sat < 26.0)
        return float(np.mean(silver))

    return round(abs(_silver_ratio(cand_img) - _silver_ratio(ref_img)), 4)


class CharacterConsistencyManager:
    """Builds 4-angle persistent character packs, exports Apache-2.0 IP-Adapter configs & audits frames."""

    def __init__(self, storage_dir: Path) -> None:
        self.packs_root = storage_dir / "character_packs"

    def build_character_reference_pack(
        self,
        channel_slug: str,
        character: Dict[str, Any],
        source_portrait_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Create persistent front, 3/4, side-profile, full-body reference views & locked costume metadata."""
        cid = str(character.get("id") or "lead")
        pack_dir = self.packs_root / channel_slug / cid
        pack_dir.mkdir(parents=True, exist_ok=True)

        views: Dict[str, str] = {}
        sheet_tiles: List[Image.Image] = []
        base_img: Optional[Image.Image] = None
        if source_portrait_path and Path(source_portrait_path).exists():
            base_img = Image.open(source_portrait_path).convert("RGB")

        for angle_name, angle_desc, crop_box in ANGLE_SPECS:
            out_p = pack_dir / f"{angle_name}.png"
            if base_img is not None:
                bw, bh = base_img.size
                x0, y0, x1, y1 = crop_box
                cropped = base_img.crop((int(bw * x0), int(bh * y0), int(bw * x1), int(bh * y1)))
                if angle_name == "side_profile":
                    cropped = ImageOps.mirror(cropped.resize((512, 768), Image.Resampling.LANCZOS))
                view_img = ImageOps.fit(cropped, (512, 768), Image.Resampling.LANCZOS)
                if angle_name == "three_quarter":
                    view_img = ImageEnhance.Contrast(view_img).enhance(1.06)
            else:
                view_img = Image.new("RGB", (512, 768), (16, 24, 44))
            draw = ImageDraw.Draw(view_img)
            draw.rectangle([0, 718, 512, 768], fill=(8, 13, 24))
            draw.text((16, 730), f"{character.get('name', cid)} | {angle_name.upper()} VIEW", fill="#38BDF8", font=_load_font(20))
            view_img.save(out_p)
            views[angle_name] = str(out_p)
            sheet_tiles.append(view_img.resize((280, 420), Image.Resampling.LANCZOS))

        sheet = Image.new("RGB", (280 * 4 + 40, 480), (10, 15, 28))
        sd = ImageDraw.Draw(sheet)
        sd.text(
            (12, 12),
            f"Character Reference Pack: {character.get('name', cid)} ({channel_slug}) — {character.get('clothing', '')[:58]}",
            fill="#F8FAFC",
            font=_load_font(18),
        )
        for idx, tile in enumerate(sheet_tiles):
            sheet.paste(tile, (8 + idx * 288, 48))
        sheet_path = pack_dir / "turnaround_4angle_sheet.png"
        sheet.save(sheet_path)

        manifest = {
            "channel_slug": channel_slug,
            "character_id": cid,
            "name": character.get("name", cid),
            "appearance_invariants": character.get("appearance", ""),
            "costume_invariants": character.get("clothing", ""),
            "voice_id": character.get("voice_id", "narrator_warm"),
            "recommended_commercial_conditioning": {
                "base_model": "SG161222/RealVisXL_V4.0",
                "base_license": "CreativeML Open RAIL++-M",
                "reference_adapter": "h94/IP-Adapter (ip-adapter-plus_sdxl_vit-h)",
                "adapter_license": "Apache-2.0",
                "blocked_noncommercial_adapter": "h94/IP-Adapter-FaceID (InsightFace dependency)",
                "note": "Reference conditioning anchors facial structure & costume palette beyond raw seed/prompt matching.",
            },
            "views": views,
            "turnaround_sheet": str(sheet_path),
            "pack_sha256": hashlib.sha256(sheet_path.read_bytes()).hexdigest(),
        }
        (pack_dir / "character_pack_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest

    def evaluate_scene_sequence(
        self,
        reference_image_path: Path,
        scene_image_paths: List[Path],
        wardrobe_cosine_min: float = 0.45,
        hair_drift_max: float = 0.16,
        glyph_blob_max: float = 0.0009,
    ) -> Dict[str, Any]:
        """Audit wardrobe stability, hair color drift, floating artifacts & structural consistency vs reference."""
        ref_img = Image.open(reference_image_path).convert("RGB")
        rw, rh = ref_img.size
        ref_torso = ref_img.crop((int(rw * 0.15), int(rh * 0.52), int(rw * 0.85), int(rh * 0.92)))
        ref_face = ref_img.crop((int(rw * 0.22), int(rh * 0.08), int(rw * 0.78), int(rh * 0.46)))

        scene_reports: List[Dict[str, Any]] = []
        defective_indices: List[int] = []
        for idx, p in enumerate(scene_image_paths, start=1):
            im = Image.open(p).convert("RGB")
            iw, ih = im.size
            torso = im.crop((int(iw * 0.15), int(ih * 0.52), int(iw * 0.85), int(ih * 0.92)))
            face = im.crop((int(iw * 0.22), int(ih * 0.08), int(iw * 0.78), int(ih * 0.46)))

            wardrobe_sim = _rgb_hist_cosine(ref_torso, torso)
            face_corr = _structural_gray_corr(ref_face, face)
            hair_drift = _hair_silver_drift(ref_img, im)
            glyph_score = _detect_floating_glyph_anomaly(im)

            flags: List[str] = []
            if wardrobe_sim < wardrobe_cosine_min:
                flags.append(f"wardrobe_drift(sim={wardrobe_sim})")
            if hair_drift > hair_drift_max:
                flags.append(f"hair_morph_drift(delta={hair_drift})")
            if glyph_score > glyph_blob_max:
                flags.append(f"floating_glyph_artifact(ratio={glyph_score})")

            if flags:
                defective_indices.append(idx)

            scene_reports.append({
                "scene_index": idx,
                "image_path": str(p),
                "wardrobe_hist_cosine": wardrobe_sim,
                "face_structural_corr": face_corr,
                "hair_silver_drift": hair_drift,
                "floating_glyph_ratio": glyph_score,
                "passed": len(flags) == 0,
                "defect_flags": flags,
            })

        return {
            "reference_image": str(reference_image_path),
            "scenes_checked": len(scene_reports),
            "defective_scene_indices": defective_indices,
            "identity_consistent": len(defective_indices) == 0,
            "evaluator_note": (
                "Quantitative CV wardrobe/hair/glyph/structural audit (PIL+NumPy). "
                "Local InsightFace embeddings intentionally excluded due to Non-Commercial licensing."
            ),
            "scene_reports": scene_reports,
        }

    def register_visual_references(
        self,
        channel_slug: str,
        characters: Optional[List[Dict[str, Any]]] = None,
        environments: Optional[List[str]] = None,
        key_objects: Optional[List[str]] = None,
        anchor_images: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Persist recurring characters, environments, objects & channel visual bible into registry JSON."""
        bible = get_channel_visual_bible(channel_slug)
        ch_dir = self.packs_root / channel_slug
        ch_dir.mkdir(parents=True, exist_ok=True)
        reg_path = ch_dir / "visual_references.json"
        existing: Dict[str, Any] = {}
        if reg_path.exists():
            try:
                existing = json.loads(reg_path.read_text(encoding="utf-8"))
            except Exception:
                existing = {}

        char_map: Dict[str, Any] = dict(existing.get("characters") or {})
        for c in characters or []:
            cid = str(c.get("id") or c.get("name") or "").strip()
            if cid:
                char_map[cid] = {
                    "id": cid,
                    "name": c.get("name") or cid,
                    "appearance": c.get("appearance") or "",
                    "clothing": c.get("clothing") or "",
                    "voice_id": c.get("voice_id") or "",
                }

        env_list = sorted({*(existing.get("environments") or []), *(str(e).strip() for e in (environments or []) if str(e).strip())})
        obj_list = sorted({*(existing.get("key_objects") or []), *(str(o).strip() for o in (key_objects or []) if str(o).strip())})
        img_map = dict(existing.get("anchor_images") or {})
        for k, p_str in (anchor_images or {}).items():
            if p_str and Path(p_str).exists():
                img_map[k] = str(p_str)

        payload = {
            "channel_slug": channel_slug,
            "visual_style": bible["visual_style"],
            "style_directive": bible["style_directive"],
            "characters": char_map,
            "environments": env_list,
            "key_objects": obj_list,
            "anchor_images": img_map,
        }
        reg_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return {"registry_path": str(reg_path), **payload}

    @staticmethod
    def _extract_clip_boundary_frames(clip_path: Path, tmp_dir: Path, idx: int) -> Tuple[Optional[Image.Image], Optional[Image.Image], Optional[Image.Image], float]:
        """Extract start, mid, end frames + duration cleanly via FFmpeg without requiring OpenCV."""
        pr = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(clip_path)],
            capture_output=True, text=True, timeout=20,
        )
        dur = 0.0
        try:
            dur = float(json.loads(pr.stdout or "{}").get("format", {}).get("duration") or 0.0)
        except Exception:
            dur = 0.0
        p0 = tmp_dir / f"b_{idx:02d}_start.png"
        pm = tmp_dir / f"b_{idx:02d}_mid.png"
        pe = tmp_dir / f"b_{idx:02d}_end.png"
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "0.05", "-i", str(clip_path), "-frames:v", "1", str(p0)], check=True, capture_output=True, timeout=20)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(0.1, dur * 0.5):.2f}", "-i", str(clip_path), "-frames:v", "1", str(pm)], check=True, capture_output=True, timeout=20)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-sseof", "-0.1", "-i", str(clip_path), "-frames:v", "1", str(pe)], check=True, capture_output=True, timeout=20)
            return (
                Image.open(p0).convert("RGB"),
                Image.open(pm).convert("RGB"),
                Image.open(pe).convert("RGB"),
                dur,
            )
        except Exception:
            return None, None, None, dur

    @classmethod
    def audit_scene_continuity_sequence(
        cls,
        clip_paths: List[Path],
        channel_slug: str = "nexus_cinema",
        dialogue_lines: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Audit consecutive scene color/lighting continuity, motion energy & narration alignment."""
        bible = get_channel_visual_bible(channel_slug)
        min_motion = float(bible.get("target_motion_min", 0.5))
        transitions: List[Dict[str, Any]] = []
        clip_reports: List[Dict[str, Any]] = []
        defective_indices: List[int] = []

        valid_clips = [Path(c) for c in clip_paths if Path(c).exists()]
        if not valid_clips:
            return {
                "checked": False,
                "clips_audited": 0,
                "transitions": [],
                "clip_reports": [],
                "defective_scene_indices": [],
                "min_transition_similarity": 0.0,
                "mean_transition_similarity": 0.0,
                "mean_motion": 0.0,
                "passed": False,
            }

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            prev_end_img: Optional[Image.Image] = None
            prev_luma: Optional[float] = None
            sims: List[float] = []
            motions: List[float] = []

            for idx, cp in enumerate(valid_clips, start=1):
                im0, imm, ime, dur = cls._extract_clip_boundary_frames(cp, td_p, idx)
                if im0 is None or imm is None or ime is None:
                    clip_reports.append({"scene_index": idx, "clip": cp.name, "error": "frame_extract_failed"})
                    defective_indices.append(idx)
                    continue

                a0 = np.asarray(im0.resize((128, 224)), dtype=np.float32)
                am = np.asarray(imm.resize((128, 224)), dtype=np.float32)
                ae = np.asarray(ime.resize((128, 224)), dtype=np.float32)
                motion_mid = float(np.mean(np.abs(am - a0)))
                motion_end = float(np.mean(np.abs(ae - a0)))
                mean_luma = float(np.mean(a0))
                motions.append(motion_mid)

                flags: List[str] = []
                sim_prev = 1.0
                luma_jump = 0.0
                if prev_end_img is not None and prev_luma is not None:
                    sim_prev = _rgb_hist_cosine(prev_end_img, im0)
                    luma_jump = abs(mean_luma - prev_luma)
                    sims.append(sim_prev)
                    if sim_prev < 0.42 or (sim_prev < 0.58 and luma_jump > 36.0):
                        flags.append("abrupt_scene_continuity_break")
                    transitions.append({
                        "from_scene": idx - 1,
                        "to_scene": idx,
                        "prev_end_to_start_sim": round(sim_prev, 3),
                        "luma_jump": round(luma_jump, 2),
                        "continuous": "abrupt_scene_continuity_break" not in flags,
                    })

                if motion_mid < min_motion:
                    flags.append("near_static_or_low_motion")

                if flags:
                    defective_indices.append(idx)

                clip_reports.append({
                    "scene_index": idx,
                    "clip": cp.name,
                    "duration_s": round(dur, 2),
                    "mean_luma": round(mean_luma, 2),
                    "motion_mid": round(motion_mid, 2),
                    "motion_end": round(motion_end, 2),
                    "prev_end_to_start_sim": round(sim_prev, 3),
                    "luma_jump": round(luma_jump, 2),
                    "flags": flags,
                })
                prev_end_img = ime
                prev_luma = float(np.mean(ae))

        min_sim = min(sims) if sims else 1.0
        mean_sim = float(np.mean(sims)) if sims else 1.0
        mean_mot = float(np.mean(motions)) if motions else 0.0
        passed = (len(defective_indices) == 0) and (min_sim >= 0.42)
        return {
            "checked": True,
            "clips_audited": len(clip_reports),
            "transitions": transitions,
            "clip_reports": clip_reports,
            "defective_scene_indices": sorted(set(defective_indices)),
            "min_transition_similarity": round(min_sim, 3),
            "mean_transition_similarity": round(mean_sim, 3),
            "mean_motion": round(mean_mot, 2),
            "passed": bool(passed),
        }

    @staticmethod
    def repair_discontinuous_scene_clip(
        src_clip: Path,
        out_clip: Path,
        channel_slug: str,
        target_duration_s: float = 5.05,
        enhance_motion: bool = True,
        target_luma: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Selectively re-grade & inject smooth optical motion on ONE defective clip without touching healthy scenes."""
        out_clip.parent.mkdir(parents=True, exist_ok=True)
        bible = get_channel_visual_bible(channel_slug)
        cb = bible["ffmpeg_colorbalance"]
        gr = bible["ffmpeg_grade"]

        gamma_val = 1.0
        bright_val = float(gr.get("brightness", 0.0))
        with tempfile.TemporaryDirectory() as td:
            probe_png = Path(td) / "probe.png"
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-ss", "0.2", "-i", str(src_clip), "-frames:v", "1", str(probe_png)],
                    check=True, capture_output=True, timeout=20,
                )
                luma = float(np.mean(np.asarray(Image.open(probe_png).convert("RGB").resize((64, 64)), dtype=np.float32)))
                if target_luma is not None and luma > 1.0:
                    ratio = max(0.75, min(1.30, target_luma / luma))
                    gamma_val = round(0.88 if ratio < 0.88 else (1.16 if ratio > 1.16 else ratio), 3)
                elif channel_slug == "beyond_reality" and luma > 105.0:
                    gamma_val = 0.84
                    bright_val = -0.04
            except Exception:
                pass

        vf_parts = [
            f"eq=gamma={gamma_val:.3f}:contrast={gr['contrast']:.2f}:saturation={gr['saturation']:.2f}:brightness={bright_val:.3f}",
            f"colorbalance={cb}",
        ]
        if enhance_motion:
            vf_parts.append(
                "scale=1188:2112:flags=bicubic,"
                "crop=w='1080':h='1920':x='round(54*(1-t/5.2))':y='round(48*(t/5.2))'"
            )
        else:
            vf_parts.append("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920")
        vf_parts.append("setsar=1,fps=24")

        subprocess.run(
            [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(src_clip),
                "-t", f"{max(4.5, target_duration_s):.3f}",
                "-vf", ",".join(vf_parts),
                "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                str(out_clip),
            ],
            check=True, capture_output=True, timeout=90,
        )
        return {"repaired_clip": str(out_clip), "channel_slug": channel_slug, "gamma_applied": gamma_val}

    @staticmethod
    def selective_scene_repair(
        existing_clips: List[Path],
        replacement_map: Dict[int, Path],
        out_dir: Path,
        before_frame_path: Optional[Path] = None,
        after_frame_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Replace ONLY specified scene indices (1-based) and re-mux cleanly without regenerating intact scenes."""
        out_dir.mkdir(parents=True, exist_ok=True)
        repaired_clips = list(existing_clips)
        repaired_indices: List[int] = []
        for s_idx, rep_clip in sorted(replacement_map.items()):
            zero_i = int(s_idx) - 1
            if 0 <= zero_i < len(repaired_clips) and Path(rep_clip).exists():
                repaired_clips[zero_i] = Path(rep_clip)
                repaired_indices.append(int(s_idx))

        concat_txt = out_dir / "repair_concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{Path(c).resolve().as_posix()}'" for c in repaired_clips),
            encoding="utf-8",
        )
        repaired_mp4 = out_dir / "repaired_video_master.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                str(repaired_mp4),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )

        comp_path: Optional[Path] = None
        if before_frame_path and after_frame_path and before_frame_path.exists() and after_frame_path.exists():
            ba = Image.open(before_frame_path).convert("RGB").resize((420, 746), Image.Resampling.LANCZOS)
            ab = Image.open(after_frame_path).convert("RGB").resize((420, 746), Image.Resampling.LANCZOS)
            comp = Image.new("RGB", (880, 810), (10, 15, 28))
            cd = ImageDraw.Draw(comp)
            cd.text((16, 12), "BEFORE (Defective Drift/Artifact)          AFTER (Selective Scene Repair)", fill="#F8FAFC", font=_load_font(20))
            comp.paste(ba, (12, 50))
            comp.paste(ab, (448, 50))
            comp_path = out_dir / "before_after_scene_repair.png"
            comp.save(comp_path)

        return {
            "repaired_indices": repaired_indices,
            "total_scenes": len(repaired_clips),
            "repaired_video_path": str(repaired_mp4),
            "before_after_comparison_png": str(comp_path) if comp_path else None,
        }

    @staticmethod
    def export_ip_adapter_multi_angle_kaggle_package(
        package_dir: Path,
        channel_slug: str,
        character_pack: Dict[str, Any],
        scenes: List[Dict[str, Any]],
        kaggle_username: str = "naveen321nrom",
        anchor_images_b64: Optional[Dict[str, str]] = None,
        prev_end_anchors_b64: Optional[Dict[int, str]] = None,
        channel_negative_additions: Optional[str] = None,
        num_frames: int = 113,
        kernel_slug: Optional[str] = None,
    ) -> Dict[str, Path]:
        """Export complete commercial Apache-2.0 h94/IP-Adapter-Plus + RealVisXL + LTX-Video Kaggle package."""
        package_dir.mkdir(parents=True, exist_ok=True)
        bible = get_channel_visual_bible(channel_slug)
        neg_extra = (
            channel_negative_additions
            if channel_negative_additions is not None
            else str(bible.get("negative_additions") or "")
        )
        cfg = {
            "channel_slug": channel_slug,
            "character": character_pack.get("name"),
            "base_model": "SG161222/RealVisXL_V4.0",
            "adapter": "h94/IP-Adapter (sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors)",
            "image_encoder": "laion/CLIP-ViT-H-14-laion2B-s32B-b79K",
            "video_model": "Lightricks/LTX-Video-0.9.5",
            "adapter_scale": 0.62,
            "num_frames": int(num_frames),
            "reference_angles": ["front", "three_quarter", "side_profile", "full_body"],
            "channel_negative_additions": neg_extra,
            "scenes": scenes,
            "anchors_b64": anchor_images_b64 or {},
            "prev_end_anchors_b64": {str(k): v for k, v in (prev_end_anchors_b64 or {}).items()},
        }
        (package_dir / "ip_adapter_spec.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        import base64 as _b64

        spec_b64 = _b64.b64encode(json.dumps(cfg).encode("utf-8")).decode("ascii")
        cell1 = (
            "!nvidia-smi\n"
            "!pip install -q --upgrade diffusers transformers accelerate sentencepiece imageio[ffmpeg] safetensors huggingface_hub\n"
        )
        cell2 = (
            "import base64, gc, io, json, time\n"
            "from pathlib import Path\n"
            "import imageio, numpy as np, torch\n"
            "from PIL import Image\n"
            "from transformers import CLIPVisionModelWithProjection\n"
            "from diffusers import AutoencoderKL, StableDiffusionXLPipeline, StableDiffusionXLImg2ImgPipeline, LTXImageToVideoPipeline\n\n"
            "OUT_DIR = Path('/kaggle/working/ipadapter_outputs')\n"
            "OUT_DIR.mkdir(parents=True, exist_ok=True)\n"
            f"SPEC_B64 = '{spec_b64}'\n"
            "spec = json.loads(base64.b64decode(SPEC_B64).decode('utf-8'))\n"
            "base_neg = 'silver hair, grey streaks, old aged skin, deformed teeth, malformed hands, extra fingers, text artifact, watermark, abrupt neon color clash, static frozen frame'\n"
            "extra_neg = str(spec.get('channel_negative_additions') or '').strip()\n"
            "neg = f'{base_neg}, {extra_neg}' if extra_neg else base_neg\n\n"
            "anchors = {}\n"
            "for k, b64s in (spec.get('anchors_b64') or {}).items():\n"
            "    im = Image.open(io.BytesIO(base64.b64decode(b64s))).convert('RGB')\n"
            "    im.save(OUT_DIR / f'anchor_{k}.png')\n"
            "    anchors[k] = im\n\n"
            "prev_end_seeds = {}\n"
            "for k, b64s in (spec.get('prev_end_anchors_b64') or {}).items():\n"
            "    im_p = Image.open(io.BytesIO(base64.b64decode(b64s))).convert('RGB')\n"
            "    im_p.save(OUT_DIR / f'seed_prev_end_scene_{int(k):02d}.png')\n"
            "    prev_end_seeds[int(k)] = im_p\n\n"
            "vae = AutoencoderKL.from_pretrained('madebyollin/sdxl-vae-fp16-fix', torch_dtype=torch.float16)\n"
            "img_enc = CLIPVisionModelWithProjection.from_pretrained('h94/IP-Adapter', subfolder='models/image_encoder', torch_dtype=torch.float16)\n"
            "pipe = StableDiffusionXLPipeline.from_pretrained('SG161222/RealVisXL_V4.0', vae=vae, image_encoder=img_enc, torch_dtype=torch.float16, variant='fp16', use_safetensors=True)\n"
            "pipe.load_ip_adapter('h94/IP-Adapter', subfolder='sdxl_models', weight_name='ip-adapter-plus_sdxl_vit-h.safetensors')\n"
            "pipe.set_ip_adapter_scale(float(spec.get('adapter_scale', 0.62)))\n"
            "pipe.enable_model_cpu_offload()\n"
            "img2img = StableDiffusionXLImg2ImgPipeline(**pipe.components)\n"
            "img2img.enable_model_cpu_offload()\n\n"
            "# 1. Phase 1 (SDXL + IP-Adapter-Plus): multi-angle refs + chained scene keyframes\n"
            "angle_prompts = {\n"
            "    'front': 'front facing close portrait looking straight at camera, consistent hair & signature wardrobe, matched scene lighting',\n"
            "    'three_quarter': 'three-quarter 45-degree portrait directional rim light, consistent costume and age',\n"
            "    'side_profile': 'clean 90-degree side profile portrait preserving jawline nose and hair',\n"
            "    'full_body': 'full-body standing frame preserving exact attire and proportions',\n"
            "}\n"
            "for ck, ref_im in anchors.items():\n"
            "    if 'observatory' in ck or 'env' in ck:\n"
            "        continue\n"
            "    for a_name in spec.get('reference_angles', ['front', 'three_quarter', 'side_profile', 'full_body']):\n"
            "        out_a = OUT_DIR / f'{ck}_{a_name}_ipadapter.png'\n"
            "        img_a = pipe(prompt=f\"{ck}, {angle_prompts.get(a_name, a_name)}\", ip_adapter_image=ref_im, negative_prompt=neg, width=512, height=896, num_inference_steps=20, guidance_scale=5.5, generator=torch.Generator('cpu').manual_seed(7701)).images[0].resize((480, 832))\n"
            "        img_a.save(out_a)\n\n"
            "prev_end_img = None\n"
            "last_idx = None\n"
            "for sc in spec.get('scenes', []):\n"
            "    idx = int(sc.get('scene_index', 1))\n"
            "    seed_img = prev_end_seeds.get(idx)\n"
            "    if seed_img is None and prev_end_img is not None and last_idx is not None and idx == last_idx + 1:\n"
            "        seed_img = prev_end_img\n"
            "    ck = sc.get('character_key') or (next(iter(anchors.keys()), None))\n"
            "    ref_im = anchors.get(ck) or (next(iter(anchors.values()), None))\n"
            "    sc_neg = f\"{neg}, {sc.get('negative_prompt')}\" if sc.get('negative_prompt') else neg\n"
            "    base_kw = {'prompt': sc.get('prompt', 'cinematic continuous shot'), 'negative_prompt': sc_neg, 'guidance_scale': 5.8, 'generator': torch.Generator('cpu').manual_seed(8100 + idx)}\n"
            "    if ref_im is not None:\n"
            "        base_kw['ip_adapter_image'] = ref_im\n"
            "    if seed_img is not None and sc.get('continue_from_prev', True):\n"
            "        kf = img2img(image=seed_img.resize((512, 896)), strength=float(sc.get('continuity_strength', 0.62)), num_inference_steps=22, **base_kw).images[0].resize((480, 832))\n"
            "    else:\n"
            "        kf = pipe(width=512, height=896, num_inference_steps=22, **base_kw).images[0].resize((480, 832))\n"
            "    kf_p = OUT_DIR / f'repaired_ref_{idx:02d}.png'\n"
            "    kf.save(kf_p)\n"
            "    prev_end_img = kf\n"
            "    last_idx = idx\n"
            "    print(f'Phase 1 keyframe ready: {kf_p.name}')\n\n"
            "# Free ALL SDXL weights from CPU RAM + GPU before loading T5-XXL / LTX-Video\n"
            "del pipe, img2img, vae, img_enc\n"
            "gc.collect()\n"
            "if torch.cuda.is_available():\n"
            "    torch.cuda.empty_cache()\n\n"
            "# 2. Phase 2A: Pre-encode LTX motion prompts -> unload T5-XXL -> Phase 2B: LTX DiT+VAE\n"
            "ltx = LTXImageToVideoPipeline.from_pretrained('Lightricks/LTX-Video-0.9.5', torch_dtype=torch.float16, low_cpu_mem_usage=True)\n"
            "has_dual = torch.cuda.device_count() >= 2\n"
            "enc_dev = torch.device('cuda:1') if has_dual else torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')\n"
            "if has_dual:\n"
            "    ltx.text_encoder.to(enc_dev)\n"
            "else:\n"
            "    ltx.enable_sequential_cpu_offload()\n"
            "ltx_embeds = {}\n"
            "for sc in spec.get('scenes', []):\n"
            "    idx = int(sc.get('scene_index', 1))\n"
            "    sc_neg = f\"{neg}, {sc.get('negative_prompt')}\" if sc.get('negative_prompt') else neg\n"
            "    mp = sc.get('motion_prompt', 'smooth continuous natural subject and environmental motion')\n"
            "    with torch.no_grad():\n"
            "        pe, pm, npe, npm = ltx.encode_prompt(prompt=mp, negative_prompt=sc_neg, do_classifier_free_guidance=True, max_sequence_length=128, device=enc_dev)\n"
            "    ltx_embeds[idx] = (pe.cpu(), pm.cpu(), npe.cpu(), npm.cpu())\n"
            "ltx.text_encoder = None\n"
            "ltx.tokenizer = None\n"
            "gc.collect()\n"
            "if torch.cuda.is_available():\n"
            "    torch.cuda.empty_cache()\n"
            "    run_dev = torch.device('cuda:0')\n"
            "    if has_dual:\n"
            "        ltx.transformer.to(run_dev)\n"
            "        ltx.vae.to(run_dev)\n"
            "else:\n"
            "    run_dev = torch.device('cpu')\n"
            "ltx.vae.enable_tiling(); ltx.vae.enable_slicing()\n\n"
            "manifest = []\n"
            "num_ltx_frames = int(spec.get('num_frames', 113))\n"
            "gen_dev = getattr(ltx, '_execution_device', run_dev)\n"
            "for sc in spec.get('scenes', []):\n"
            "    idx = int(sc.get('scene_index', 1))\n"
            "    kf = Image.open(OUT_DIR / f'repaired_ref_{idx:02d}.png').convert('RGB')\n"
            "    pe, pm, npe, npm = [t.to(run_dev) for t in ltx_embeds[idx]]\n"
            "    t0 = time.time()\n"
            "    frames = ltx(image=kf, prompt_embeds=pe, negative_prompt_embeds=npe, prompt_attention_mask=pm, negative_prompt_attention_mask=npm, width=480, height=832, num_frames=num_ltx_frames, num_inference_steps=20, guidance_scale=3.2, generator=torch.Generator(device=gen_dev).manual_seed(8100 + idx)).frames[0]\n"
            "    u8 = [((np.clip(np.asarray(f), 0.0, 1.0) * 255.0).round().astype(np.uint8) if np.asarray(f).dtype != np.uint8 else np.asarray(f)) for f in frames]\n"
            "    out_mp4 = OUT_DIR / f'repaired_clip_{idx:02d}.mp4'\n"
            "    imageio.mimsave(str(out_mp4), u8, fps=24, codec='libx264', quality=8)\n"
            "    Image.fromarray(u8[-1]).convert('RGB').save(OUT_DIR / f'prev_end_{idx:02d}.png')\n"
            "    manifest.append({'scene_index': idx, 'file': out_mp4.name, 'infer_s': round(time.time() - t0, 2), 'adapter': 'h94/IP-Adapter-Plus-SDXL+PrevEndFrame', 'cost_inr': 0})\n"
            "    (OUT_DIR / 'ipadapter_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')\n"
            "    print(f'Phase 2B clip ready: {out_mp4.name} ({manifest[-1][\"infer_s\"]}s)')\n"
            "    del frames, u8, pe, pm, npe, npm\n"
            "    gc.collect()\n"
            "    if torch.cuda.is_available():\n"
            "        torch.cuda.empty_cache()\n"
            "del ltx\n"
            "gc.collect()\n"
            "if torch.cuda.is_available():\n"
            "    torch.cuda.empty_cache()\n"
            "(OUT_DIR / 'ipadapter_manifest.json').write_text(json.dumps(manifest, indent=2))\n"
            "print('IP-ADAPTER CONTINUITY MULTI-ANGLE COMPLETE:', manifest)\n"
        )
        nb = {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
            "cells": [
                {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": cell1},
                {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": cell2},
            ],
        }
        nb_path = package_dir / "nexus_ip_adapter_consistent_v1.ipynb"
        nb_path.write_text(json.dumps(nb, indent=2), encoding="utf-8")
        slug_final = kernel_slug or f"nexus-ip-adapter-multi-angle-{channel_slug.replace('_', '-')}"
        meta = {
            "id": f"{kaggle_username}/{slug_final}",
            "title": slug_final if kernel_slug else f"NEXUS IP-Adapter Multi-Angle ({channel_slug})",
            "code_file": nb_path.name,
            "language": "python",
            "kernel_type": "notebook",
            "is_private": "true",
            "enable_gpu": "true",
            "enable_tpu": "false",
            "enable_internet": "true",
        }
        meta_path = package_dir / "kernel-metadata.json"
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return {"spec": package_dir / "ip_adapter_spec.json", "notebook": nb_path, "metadata": meta_path}
