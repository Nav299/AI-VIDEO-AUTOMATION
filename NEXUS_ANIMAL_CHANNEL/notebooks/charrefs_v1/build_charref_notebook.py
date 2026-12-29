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
    "inconsistent costume, deformed face, distorted eyes, crossed eyes"
)

BASE = {
    "chintu": {
        "name": "Chintu",
        "seed": 9101,
        "front": (
            "cinematic full-body photograph of a young anthropomorphic brown macaque boy, "
            "realistic chocolate-brown fur with a cream muzzle and chest, amber-brown eyes, "
            "dark crown tuft, long arms, human-like bipedal body, bare feet, faded blue shirt "
            "with rolled sleeves and a small fabric knot at the left cuff, worn brown trousers, "
            "earnest expression, standing facing camera, head to feet, warm natural morning light, "
            "detailed fur strands, realistic fur texture, shallow depth of field, blurred village "
            "courtyard background, photorealistic film still"
        ),
        "facial": (
            "cinematic close-up portrait of the same young anthropomorphic brown macaque boy, "
            "realistic chocolate-brown fur, cream muzzle, expressive amber-brown eyes, "
            "dark crown tuft, gentle earnest expression, head and shoulders, facing camera, "
            "soft natural window light, detailed fur and face texture, shallow depth of field, "
            "blurred background, photorealistic film still"
        ),
    },
    "amma": {
        "name": "Amma",
        "seed": 9202,
        "front": (
            "cinematic full-body photograph of an adult female anthropomorphic brown macaque, "
            "warm brown fur with grey flecks at the muzzle and temples, cream muzzle, "
            "gentle dark eyes, neat bun, sturdier build, human-like bipedal body, bare feet, "
            "green sari with a mustard border and pallu over the right shoulder, "
            "patient graceful expression, standing facing camera, head to feet, soft natural light, "
            "detailed fur, realistic fur texture, shallow depth of field, blurred village home "
            "background, photorealistic film still"
        ),
        "facial": (
            "cinematic close-up portrait of the same adult female anthropomorphic brown macaque, "
            "warm brown fur with grey flecks, cream muzzle, gentle dark eyes, neat bun, "
            "serene expressive face, head and shoulders, facing camera, soft natural light, "
            "detailed fur and face texture, shallow depth of field, blurred background, "
            "photorealistic film still"
        ),
    },
    "raja": {
        "name": "Raja",
        "seed": 9303,
        "front": (
            "cinematic full-body photograph of an adult male anthropomorphic macaque, "
            "larger and upright, sleek dark-grey fur with a brown sheen, sharp eyes, "
            "well-groomed, human-like bipedal body, bare feet, indigo velvet waistcoat, "
            "silk scarf, gold armband, gold ear cuff, arrogant confident expression, "
            "standing facing camera, head to feet, warm elegant light, detailed fur, "
            "realistic fur texture, shallow depth of field, blurred market background, "
            "photorealistic film still"
        ),
        "facial": (
            "cinematic close-up portrait of the same adult male anthropomorphic macaque, "
            "sleek dark-grey fur with a brown sheen, sharp eyes, gold ear cuff, "
            "cool confident expression, head and shoulders, facing camera, "
            "soft elegant light, detailed fur and face texture, shallow depth of field, "
            "blurred background, photorealistic film still"
        ),
    },
    "sheru": {
        "name": "Sheru",
        "seed": 9404,
        "front": (
            "cinematic full-body photograph of an anthropomorphic dog, medium sturdy build, "
            "golden-fawn fur, floppy ears with the left ear slightly droopy, warm brown eyes, "
            "bushy expressive tail, human-like bipedal body, dexterous front paws, bare paws, "
            "cream cotton shirt, brown leather belt, brass collar tag, loyal alert expression, "
            "standing facing camera, head to feet, warm natural light, detailed fur, "
            "realistic fur texture, shallow depth of field, blurred village street background, "
            "photorealistic film still"
        ),
        "facial": (
            "cinematic close-up portrait of the same anthropomorphic dog, golden-fawn fur, "
            "floppy ears with the left ear slightly droopy, warm brown eyes, "
            "friendly alert expression, head and shoulders, facing camera, "
            "soft natural light, detailed fur and face texture, shallow depth of field, "
            "blurred background, photorealistic film still"
        ),
    },
}

VIEW_APPEND = {
    "three_quarter": "three-quarter view, body turned slightly to one side, face visible, full body head to feet",
    "side_profile": "perfect side profile facing right, full body head to feet, clear profile and costume silhouette",
    "full_body": "full body standing with arms relaxed at sides, slightly wider framing, full body head to feet",
    "facial": "same character, close-up head and shoulders, expressive eyes, detailed fur and face",
}

VIEW_SEED_OFFSETS = {"three_quarter": 1, "side_profile": 2, "full_body": 3, "facial": 4}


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
    pipe.enable_vae_slicing()
    return pipe


def run_txt2img(pipe, prompt, width, height, seed, tag, manifest):
    g = torch.Generator("cpu").manual_seed(int(seed))
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    img = pipe(
        prompt=prompt,
        negative_prompt=NEG,
        width=width,
        height=height,
        num_inference_steps=STEPS,
        guidance_scale=CFG,
        generator=g,
    ).images[0]
    dt = round(time.time() - t0, 2)
    vram = round(torch.cuda.max_memory_allocated() / 1e9, 2)
    return img, dt, vram


def run_img2img(pipe, init_img, prompt, width, height, seed, strength, tag, manifest):
    g = torch.Generator("cpu").manual_seed(int(seed))
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    img = pipe(
        prompt=prompt,
        negative_prompt=NEG,
        image=init_img,
        strength=float(strength),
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

# Phase 1: hero front full-body images (text-to-image)
txt_pipe = prepare_pipe(load_txt2img())
for cid, meta in BASE.items():
    char_dir = OUT / cid
    char_dir.mkdir(parents=True, exist_ok=True)
    img, dt, vram = run_txt2img(
        txt_pipe, meta["front"], 768, 1152, meta["seed"], "front", manifest
    )
    rec = save_img(img, char_dir / "front.png")
    rec.update({"character": cid, "view": "front", "seed": meta["seed"], "strength": None,
                "seconds": dt, "peak_vram_gb": vram, "size": "768x1152"})
    manifest["characters"].setdefault(cid, {"name": meta["name"], "runs": []})["runs"].append(rec)
    print("OK", cid, "front", dt, "s", vram, "GB", flush=True)
    gc.collect()
    torch.cuda.empty_cache()

del txt_pipe
gc.collect()
torch.cuda.empty_cache()

# Phase 2: variant views (img2img from cached RealVisXL weights — zero hook conflict)
pipe = prepare_pipe(load_img2img())
for cid, meta in BASE.items():
    char_dir = OUT / cid
    front_path = char_dir / "front.png"
    front_img = Image.open(front_path).convert("RGB")
    entry = manifest["characters"].setdefault(cid, {"name": meta["name"], "runs": []})
    for view, strength in [
        ("three_quarter", 0.55),
        ("side_profile", 0.65),
        ("full_body", 0.50),
        ("facial", 0.45),
    ]:
        w, h = (832, 1216) if view == "facial" else (768, 1152)
        init = front_img.resize((w, h), Image.Resampling.LANCZOS)
        prompt = meta["front"] + "; " + VIEW_APPEND[view]
        if view == "facial":
            prompt = meta["facial"] + "; " + VIEW_APPEND[view]
        img, dt, vram = run_img2img(
            pipe, init, prompt, w, h, meta["seed"] + VIEW_SEED_OFFSETS[view], strength, view, manifest
        )
        rec = save_img(img, char_dir / f"{view}.png")
        rec.update({"character": cid, "view": view, "seed": meta["seed"] + VIEW_SEED_OFFSETS[view],
                    "strength": strength, "seconds": dt, "peak_vram_gb": vram,
                    "size": f"{w}x{h}", "source": "front.png"})
        entry["runs"].append(rec)
        print("OK", cid, view, dt, "s", vram, "GB", flush=True)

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