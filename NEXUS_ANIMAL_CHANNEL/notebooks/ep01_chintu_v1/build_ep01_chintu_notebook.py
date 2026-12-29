import json
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from workflows.animal_production_orchestrator import compose_cinematic_shot_prompt

pkg = ROOT / "storage" / "kaggle_packages" / "nexus_little_hero_ep01_chintu_v1"
pkg.mkdir(parents=True, exist_ok=True)

_BASE_S2_01 = (
    "Cinematic 9:16 full-body side tracking shot, a young anthropomorphic brown macaque boy walking "
    "naturally upright on two legs through a realistic Indian village market road, carrying a woven "
    "fruit basket with both hands in front of him, faded blue shirt with rolled sleeves and a small "
    "fabric knot at the left cuff, brown trousers, bare feet, detailed chocolate-brown fur with cream "
    "muzzle and chest, expressive eyes, warm morning sunlight, market stalls and villagers softly "
    "blurred in the background"
)
_SPEC = compose_cinematic_shot_prompt("S2-01", _BASE_S2_01, tear_active=False)

script = r'''
import gc, hashlib, html, json, os, re, time
from pathlib import Path

import imageio
import numpy as np
import torch
from PIL import Image
from transformers import AutoTokenizer, UMT5EncoderModel
from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanTransformer3DModel, UniPCMultistepScheduler
from diffusers import BitsAndBytesConfig as DiffusersBnBConfig

os.environ["HF_HOME"] = "/tmp/hf_cache"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

OUT = Path("/kaggle/working/lh_ep01_chintu")
OUT.mkdir(parents=True, exist_ok=True)
print("cuda:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "-", flush=True)

WAN_ID = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
SEED = 9101
TECHNIQUES_APPLIED = __TECHNIQUES_JSON__
NEG = __NEG_JSON__
# Shot S2-01: market walk — Chintu carries a fruit basket upright through a village market.
PROMPT = __PROMPT_JSON__


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_chintu_reference():
    """Mandatory: load the approved permanent Chintu character reference from the input dataset.
    The dataset `naveen321nrom/lh-chintu-ref-v1` must be created from the charrefs kernel output
    (character_packs/nexus_cinema/chintu/full_body.png or front.png) before this kernel runs.
    """
    in_root = Path("/kaggle/input")
    candidates = []
    for ds in sorted(in_root.iterdir()):
        for p in ds.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}:
                name = p.name.lower()
                if "chintu" in name and ("full_body" in name or "front" in name):
                    candidates.append(p)
    if not candidates:
        # Fallback: any image under a chintu folder.
        for ds in sorted(in_root.iterdir()):
            for p in ds.rglob("*.png"):
                if "chintu" in str(p).lower():
                    candidates.append(p)
    if not candidates:
        raise FileNotFoundError(
            "No Chintu character reference found in /kaggle/input. Create dataset "
            "naveen321nrom/lh-chintu-ref-v1 from the charrefs kernel output before running."
        )
    chosen = sorted(candidates, key=lambda p: (0 if "full_body" in p.name.lower() else 1, str(p)))[0]
    print(f"USING_CHINTU_REF: {chosen}", flush=True)
    return Image.open(chosen).convert("RGB"), str(chosen)


def load_wan():
    try:
        qcfg = DiffusersBnBConfig(load_in_8bit=True)
        tr = WanTransformer3DModel.from_pretrained(
            WAN_ID,
            subfolder="transformer",
            quantization_config=qcfg,
            torch_dtype=torch.float16,
            device_map={"": "cuda:0"},
            low_cpu_mem_usage=True,
        )
        vae = AutoencoderKLWan.from_pretrained(
            WAN_ID, subfolder="vae", torch_dtype=torch.float32, low_cpu_mem_usage=True
        ).to("cuda:0")
        pipe = WanImageToVideoPipeline.from_pretrained(
            WAN_ID,
            text_encoder=None,
            tokenizer=None,
            transformer=tr,
            vae=vae,
            torch_dtype=torch.float16,
        )
        print("Loaded Wan2.2 8-bit GPU-resident pipeline cleanly!", flush=True)
        return pipe, "Wan2.2-TI2V-5B-BnB-INT8-GPU0"
    except Exception as exc:
        print("8-bit load fallback to Two-Phase fp16 offload:", repr(exc), flush=True)
        vae = AutoencoderKLWan.from_pretrained(WAN_ID, subfolder="vae", torch_dtype=torch.float32)
        pipe = WanImageToVideoPipeline.from_pretrained(
            WAN_ID, text_encoder=None, tokenizer=None, vae=vae, torch_dtype=torch.float16,
            low_cpu_mem_usage=True,
        )
        pipe.enable_model_cpu_offload(gpu_id=0)
        return pipe, "Wan2.2-TI2V-5B-fp16-offload"


manifest = {
    "model_wan": WAN_ID,
    "seed": SEED,
    "shot": "S2-01 market walk",
    "runtime_target_s": 5.0625,
    "runs": [],
}

# Load mandatory Chintu reference (identity anchor).
ref_img, ref_path = load_chintu_reference()
ref_img = ref_img.resize((480, 832), Image.Resampling.LANCZOS)
ref_save = OUT / "chintu_reference_used.png"
ref_img.save(ref_save, optimize=True)
manifest["chintu_reference"] = ref_path
manifest["chintu_reference_sha256"] = sha256(ref_save)
manifest["chintu_reference_size"] = f"{ref_img.width}x{ref_img.height}"
print(f"Chintu reference loaded: {ref_path} -> {ref_save}", flush=True)

# Phase 1: Encode prompts via UMT5 (matches proven wildheart_wan22_v3 pattern; avoids text_encoder=None crash)
tok = AutoTokenizer.from_pretrained(WAN_ID, subfolder="tokenizer")
te = UMT5EncoderModel.from_pretrained(
    WAN_ID, subfolder="text_encoder", torch_dtype=torch.float16, low_cpu_mem_usage=True
).to("cuda:0")

def _encode_t5(txt, max_len=512):
    cleaned = re.sub(r"\s+", " ", html.unescape(html.unescape(txt))).strip()
    inp = tok([cleaned], padding="max_length", max_length=max_len, truncation=True,
              add_special_tokens=True, return_attention_mask=True, return_tensors="pt")
    seq_len = int(inp.attention_mask.gt(0).sum(dim=1).item())
    with torch.no_grad():
        emb = te(inp.input_ids.to("cuda:0"), inp.attention_mask.to("cuda:0")).last_hidden_state.to(
            dtype=torch.float16, device="cpu"
        )
    u = emb[0][:seq_len]
    return torch.cat([u, u.new_zeros(max_len - u.size(0), u.size(1))], dim=0).unsqueeze(0)

pos_embeds = _encode_t5(PROMPT)
neg_embeds = _encode_t5(NEG)
del te, tok
gc.collect()
torch.cuda.empty_cache()
print("UMT5 prompt embeddings encoded and freed cleanly.", flush=True)

# Phase 2: Wan2.2 I2V generation using the Chintu reference as the mandatory start image / identity anchor.
pipe, profile = load_wan()
pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=5.0)
pipe.vae.enable_tiling()
pipe.vae.enable_slicing()

torch.cuda.reset_peak_memory_stats()
t0 = time.time()
frames = pipe(
    image=ref_img,
    prompt_embeds=pos_embeds.to("cuda:0"),
    negative_prompt_embeds=neg_embeds.to("cuda:0"),
    width=480,
    height=832,
    num_frames=81,
    num_inference_steps=12,
    guidance_scale=5.0,
    generator=torch.Generator("cuda:0").manual_seed(SEED),
).frames[0]
clip_dt = round(time.time() - t0, 2)
u8 = [
    ((np.clip(np.asarray(f), 0.0, 1.0) * 255.0).round().astype(np.uint8)
     if np.asarray(f).dtype != np.uint8 else np.asarray(f))
    for f in frames
]
clip_path = OUT / "clip_scene_01.mp4"
imageio.mimsave(str(clip_path), u8, fps=16, codec="libx264", quality=8)
for idx, name in [(0, "first.png"), (len(u8) // 2, "middle.png"), (len(u8) - 1, "last.png")]:
    Image.fromarray(u8[idx]).save(OUT / name, optimize=True)
manifest["runs"].append({
    "phase": "i2v_clip_chintu_anchored",
    "file": clip_path.name,
    "start_image": ref_path,
    "techniques_applied": TECHNIQUES_APPLIED,
    "prompt": PROMPT,
    "negative": NEG,
    "seed": SEED,
    "width": 480,
    "height": 832,
    "num_frames": 81,
    "fps": 16,
    "steps": 12,
    "guidance_scale": 5.0,
    "flow_shift": 5.0,
    "scheduler": "UniPCMultistepScheduler",
    "profile": profile,
    "seconds": clip_dt,
    "peak_vram_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2),
    "sha256": sha256(clip_path),
})
print(f"CLIP_DONE {clip_dt}s peak_vram {manifest['runs'][-1]['peak_vram_gb']}GB", flush=True)
(OUT / "clip_scene_01_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print("EP01_CHINTU_FIRST_CLIP_DONE", flush=True)
'''

script = (
    script.replace("__TECHNIQUES_JSON__", json.dumps(_SPEC["techniques_applied"]))
    .replace("__NEG_JSON__", json.dumps(_SPEC["negative_prompt"]))
    .replace("__PROMPT_JSON__", json.dumps(_SPEC["prompt"]))
)

nb = {
    "cells": [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# NEXUS Little Hero — Ep.1 First Clip (Chintu-anchored)\n",
                "\n",
                "Wan2.2-TI2V-5B I2V using the **permanent Chintu character reference** as the mandatory start image / identity anchor.\n",
                "Requires dataset `naveen321nrom/lh-chintu-ref-v1` (created from charrefs kernel output) before running.\n",
                "Output: `clip_scene_01.mp4` + first/middle/last frames + manifest.\n",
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

nb_path = pkg / "nexus-little-hero-ep01-chintu-v1.ipynb"
nb_path.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print("WROTE", nb_path, nb_path.stat().st_size)