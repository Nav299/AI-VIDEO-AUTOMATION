import json
from pathlib import Path

pkg = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\kaggle_packages\nexus_little_hero_charrefs_v1")
pkg.mkdir(parents=True, exist_ok=True)

script = r'''
import gc, hashlib, json, os, time
from pathlib import Path

import torch
from PIL import Image, ImageDraw, ImageFont
from diffusers import (
    StableDiffusionXLPipeline,
    StableDiffusionXLImg2ImgPipeline,
    DPMSolverMultistepScheduler,
)

os.environ["HF_HOME"] = "/tmp/hf_cache"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

OUT = Path("/kaggle/working/lh_character_packs")
OUT.mkdir(parents=True, exist_ok=True)
print("cuda:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "-", flush=True)

CKPT = "SG161222/RealVisXL_V4.0"
STEPS = 30
CFG = 6.5
NEG = (
    "cartoon, anime, cgi, doll-like, plastic skin, humanoid human face, animal-human hybrid, "
    "distorted anatomy, extra limbs, missing limbs, malformed paws, extra fingers, deformed hands, "
    "furless, patchy fur, blurry, low resolution, text, watermark, logo, clothing drift, "
    "inconsistent costume, deformed face, distorted eyes, crossed eyes, "
    "cropped feet, cropped legs, knees-up, half body, naked, nude, shirtless, bare chest, exposed lower body"
)

BASE = {
    "chintu": {
        "name": "Chintu",
        "seed": 9101,
        "char_block": (
            "young anthropomorphic brown macaque boy, realistic chocolate-brown fur with a cream muzzle and chest, "
            "amber-brown eyes, dark crown tuft, long arms, human-like bipedal standing body, "
            "faded light-blue collared shirt with rolled sleeves and a small fabric knot at the left cuff, "
            "worn khaki-brown trousers, bare monkey feet"
        ),
        "scene": "warm natural morning light, Indian village courtyard ground visible under feet, detailed fur strands, shallow depth of field, photorealistic film still",
        "extra_neg": "",
    },
    "amma": {
        "name": "Amma",
        "seed": 9202,
        "char_block": (
            "adult female anthropomorphic brown macaque, warm brown fur with grey flecks at the muzzle and temples, "
            "cream muzzle, gentle dark eyes, neat hair bun, sturdier human-like bipedal body, "
            "modest dark emerald-green cotton sari with a matching emerald-green fitted sari blouse fully covering her chest and shoulders, "
            "thin mustard-yellow woven border, pallu draped cleanly over her right shoulder, full-length sari skirt down to bare feet"
        ),
        "scene": "soft natural daylight, village courtyard floor visible under bare feet, detailed fur, photorealistic film still",
        "extra_neg": "bare chest, shirtless, nudity, exposed skin, yellow sari, golden sari",
    },
    "raja": {
        "name": "Raja",
        "seed": 9303,
        "char_block": (
            "adult male anthropomorphic macaque, larger upright human-like bipedal body, sleek dark-grey fur with a brown sheen, "
            "sharp eyes, well-groomed, crisp white collared shirt under an indigo velvet waistcoat, gold silk cravat scarf, "
            "tailored dark charcoal trousers covering legs down to bare feet, gold armband, gold ear cuff"
        ),
        "scene": "warm elegant daylight, dusty village market road visible under feet, detailed fur, photorealistic film still",
        "extra_neg": "naked legs, no trousers, exposed groin, bare lower body",
    },
    "sheru": {
        "name": "Sheru",
        "seed": 9404,
        "char_block": (
            "anthropomorphic dog standing upright on two hind legs like a human, bipedal human posture, "
            "golden-fawn fur, floppy ears with the left ear slightly droopy, warm brown eyes, bushy tail, "
            "cream cotton button-up shirt tucked into dark brown trousers with a brown leather belt and brass collar tag, "
            "standing tall on two hind feet, arms at sides with dexterous front paws"
        ),
        "scene": "warm natural daylight, village lane ground visible under feet, detailed fur, photorealistic film still",
        "extra_neg": "sitting, crouching, quadrupedal, four legs on ground, dog sitting",
    },
}

VIEW_SPECS = [
    ("front", 768, 1152, 0, "wide full-body front photograph, standing straight facing camera, entire body visible from top of head to bare feet on the ground, clear headroom and ground below feet"),
    ("three_quarter", 768, 1152, 0, "wide full-body three-quarter view photograph, body turned 45 degrees toward the right, entire body visible from head to bare feet on the ground"),
    ("side_profile", 768, 1152, 0, "wide full-body strict side profile photograph facing right, 90-degree profile view of face and costume silhouette, entire body visible from head to bare feet"),
    ("full_body", 768, 1152, 3, "wide full-body walking mid-stride photograph, upright bipedal gait on two legs, entire body visible from head to bare feet with space around character"),
    ("facial", 832, 1216, 4, "extreme close-up portrait of head and shoulders only, facing camera, expressive eyes, detailed fur strands and realistic animal face texture"),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_txt2img():
    try:
        return StableDiffusionXLPipeline.from_pretrained(
            CKPT, torch_dtype=torch.float16, variant="fp16"
        )
    except Exception as exc:
        print("fp16 variant load failed, loading default:", repr(exc), flush=True)
        return StableDiffusionXLPipeline.from_pretrained(CKPT, torch_dtype=torch.float16)


def load_img2img():
    try:
        return StableDiffusionXLImg2ImgPipeline.from_pretrained(
            CKPT, torch_dtype=torch.float16, variant="fp16", local_files_only=True
        )
    except Exception as exc:
        print("fp16 local img2img load failed, loading default:", repr(exc), flush=True)
        return StableDiffusionXLImg2ImgPipeline.from_pretrained(CKPT, torch_dtype=torch.float16)


def prepare_pipe(pipe):
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(
        pipe.scheduler.config, algorithm_type="dpmsolver++", use_karras_sigmas=True
    )
    pipe.enable_model_cpu_offload()
    if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_slicing"):
        pipe.vae.enable_slicing()
    elif hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()
    return pipe


def run_txt2img(pipe, prompt, neg_prompt, width, height, seed):
    g = torch.Generator("cpu").manual_seed(int(seed))
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    img = pipe(
        prompt=prompt,
        negative_prompt=neg_prompt,
        width=width,
        height=height,
        num_inference_steps=STEPS,
        guidance_scale=CFG,
        generator=g,
    ).images[0]
    dt = round(time.time() - t0, 2)
    vram = round(torch.cuda.max_memory_allocated() / 1e9, 2)
    return img, dt, vram


def save_img(img, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)
    return {"file": path.name, "sha256": sha256(path), "bytes": path.stat().st_size}


def make_turnaround(char_dir, character):
    order = ["front", "three_quarter", "side_profile", "full_body"]
    thumbs = []
    for view in order:
        p = char_dir / f"{view}.png"
        im = Image.open(p).convert("RGB")
        im.thumbnail((480, 720), Image.Resampling.LANCZOS)
        thumbs.append((view.upper(), im))
    tw, th = 480, 720
    pad, label_h = 16, 34
    sheet = Image.new("RGB", (2 * tw + 3 * pad, 2 * th + 3 * pad + label_h), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for idx, (label, im) in enumerate(thumbs):
        col, row = idx % 2, idx // 2
        x = pad + col * (tw + pad)
        y = pad + row * (th + pad) + label_h
        sheet.paste(im, (x + (tw - im.width) // 2, y + (th - im.height) // 2))
        draw.text((x + 6, y - label_h + 6), label, fill=(240, 240, 240), font=font)
    out = char_dir / "turnaround_4angle_sheet.png"
    sheet.save(out, optimize=True)
    return out


manifest = {"model": CKPT, "steps": STEPS, "cfg": CFG, "negative_prompt": NEG, "characters": {}}

# Fresh txt2img per view using identical character_block + locked seed (matches proven nexus-cinema-charrefs-v1)
txt_pipe = prepare_pipe(load_txt2img())
for cid, meta in BASE.items():
    char_dir = OUT / cid
    char_dir.mkdir(parents=True, exist_ok=True)
    entry = manifest["characters"].setdefault(cid, {"name": meta["name"], "runs": []})
    neg_p = NEG + (", " + meta["extra_neg"] if meta["extra_neg"] else "")
    for view, w, h, seed_off, view_desc in VIEW_SPECS:
        prompt = f"{view_desc} of {meta['char_block']}, {meta['scene']}"
        seed = meta["seed"] + seed_off
        img, dt, vram = run_txt2img(txt_pipe, prompt, neg_p, w, h, seed)
        rec = save_img(img, char_dir / f"{view}.png")
        rec.update({
            "character": cid, "view": view, "seed": seed, "strength": None,
            "seconds": dt, "peak_vram_gb": vram, "size": f"{w}x{h}", "method": "fresh_txt2img",
        })
        entry["runs"].append(rec)
        print("OK", cid, view, dt, "s", vram, "GB", flush=True)
        gc.collect()
        torch.cuda.empty_cache()

del txt_pipe
gc.collect()
torch.cuda.empty_cache()

# Assemble turnaround sheets and finalize manifests
for cid, meta in BASE.items():
    char_dir = OUT / cid
    sheet = make_turnaround(char_dir, meta)
    entry = manifest["characters"].setdefault(cid, {"name": meta["name"], "runs": []})
    entry["turnaround_sheet"] = sheet.name
    entry["views"] = {
        "front": "front.png",
        "three_quarter": "three_quarter.png",
        "side_profile": "side_profile.png",
        "full_body": "full_body.png",
        "facial": "facial.png",
    }
    names = ["front.png", "three_quarter.png", "side_profile.png", "full_body.png", "facial.png", sheet.name]
    h = hashlib.sha256()
    for name in names:
        h.update((char_dir / name).read_bytes())
    entry["pack_sha256"] = h.hexdigest()

(OUT / "character_packs_manifest.json").write_text(
    json.dumps(manifest, indent=2), encoding="utf-8"
)
print("CHARREFS_DONE", sum(len(v["runs"]) for v in manifest["characters"].values()), "images")
'''

nb = {
    "cells": [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# NEXUS Little Hero — Permanent Character References\n",
                "\n",
                "RealVisXL_V4.0 text-to-image hero fronts + img2img views (three-quarter, side profile, full body, facial).\n",
                "Output: `/kaggle/working/lh_character_packs/<character>/` with a turnaround sheet and manifest.\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": script.splitlines(keepends=True),
        },
    ],
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

nb_path = pkg / "nexus-little-hero-charrefs-v1.ipynb"
nb_path.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print("WROTE", nb_path, nb_path.stat().st_size)