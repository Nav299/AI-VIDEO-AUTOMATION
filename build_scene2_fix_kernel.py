import base64, io, json
from pathlib import Path
from PIL import Image

# Adi reference: Scene 1 accepted image (blue denim shirt, black trousers)
adi_ref = Image.open('storage/upgrade_evidence/nexus_cinema/drama_15s_v1/starts_v1/nexus_outputs/scene1_encounter_start.png').convert('RGB')

# Meera reference: charrefs_v1 char_female_closeup.png (seed 8403, rust-orange embroidered kurta)
meera_ref = Image.open('storage/upgrade_evidence/nexus_cinema/charrefs_v1/nexus_outputs/char_female_closeup.png').convert('RGB')

print('Adi ref:', adi_ref.size)
print('Meera ref:', meera_ref.size)

# Composite: Adi left half, Meera right half - facing each other
W, H = 832, 1216
adi_crop = adi_ref.resize((W // 2, H))
meera_crop = meera_ref.resize((W // 2, H))
composite = Image.new('RGB', (W, H), (0, 0, 0))
composite.paste(adi_crop, (0, 0))
composite.paste(meera_crop, (W // 2, 0))

buf = io.BytesIO(); composite.save(buf, format='JPEG', quality=85)
comp_b64 = base64.b64encode(buf.getvalue()).decode('ascii')

buf_a = io.BytesIO(); adi_ref.save(buf_a, format='JPEG', quality=85)
adi_b64 = base64.b64encode(buf_a.getvalue()).decode('ascii')

buf_m = io.BytesIO(); meera_ref.save(buf_m, format='JPEG', quality=85)
meera_b64 = base64.b64encode(buf_m.getvalue()).decode('ascii')

print('Composite base64:', len(comp_b64), 'chars')
print('Adi b64:', len(adi_b64), 'Meera b64:', len(meera_b64))

cell1_md = """# NEXUS Cinema Drama — Scene 2 Targeted Character Fix

- Engine: RealVisXL_V5.0 SDXL fp16 + h94/IP-Adapter-Plus (Apache-2.0, commercial OK, no InsightFace/FaceID)
- Fixes ONLY Scene 2: Meera must wear rust-orange embroidered kurta (not black); Adi must face Meera opposite (not behind)
- Uses charrefs_v1 Meera reference (seed 8403, rust-orange kurta) + Scene 1 Adi reference (blue denim shirt, black trousers)
- IP-Adapter Plus regional reference conditioning on composite (Adi left + Meera right)
- STOP for founder visual approval before any Wan2.2 video generation
"""

cell2_code = """import base64, io, json, time, hashlib
from pathlib import Path
import numpy as np
import torch
from PIL import Image, ImageDraw
from diffusers import StableDiffusionXLPipeline
from transformers import CLIPVisionModelWithProjection
from huggingface_hub import snapshot_download

MODEL_ID = 'SG161222/RealVisXL_V5.0'
NEGATIVE = (
    'cartoon, anime, CGI render, illustration, painting, plastic skin, airbrushed, '
    'distorted anatomy, deformed hands, extra fingers, fused fingers, blurry, low quality, '
    'oversaturated, artificial HDR, cropped heads, swapped clothing, man wearing orange kurta, '
    'woman wearing cream button shirt, woman wearing black, black kurta, black clothing, '
    'crowd of people, extra people in background, text, watermark, Adi behind Meera, '
    'Meera behind Adi, back turned, obscured face'
)
W, H, STEPS, GUIDANCE = 832, 1216, 30, 7.0
IPA_SCALE = 0.75

COMPOSITE_REF_B64 = 'COMPOSITE_B64_PLACEHOLDER'
ADI_REF_B64 = 'ADI_B64_PLACEHOLDER'
MEERA_REF_B64 = 'MEERA_B64_PLACEHOLDER'

composite_ref = Image.open(io.BytesIO(base64.b64decode(COMPOSITE_REF_B64))).convert('RGB')
adi_ref = Image.open(io.BytesIO(base64.b64decode(ADI_REF_B64))).convert('RGB')
meera_ref = Image.open(io.BytesIO(base64.b64decode(MEERA_REF_B64))).convert('RGB')
print('Composite ref:', composite_ref.size, 'Adi ref:', adi_ref.size, 'Meera ref:', meera_ref.size)

t0 = time.time()
model_dir = '/tmp/models/realvisxl-v5-fp16'
snapshot_download(MODEL_ID, local_dir=model_dir, allow_patterns=[
    'model_index.json', 'scheduler/scheduler_config.json',
    'text_encoder/model.fp16.safetensors', 'text_encoder/config.json',
    'text_encoder_2/model.fp16.safetensors', 'text_encoder_2/config.json',
    'tokenizer/*', 'tokenizer_2/*',
    'unet/diffusion_pytorch_model.fp16.safetensors', 'unet/config.json',
    'vae/diffusion_pytorch_model.fp16.safetensors', 'vae/config.json'])
print('selective fp16 download in {:.0f}s'.format(time.time() - t0), flush=True)

img_enc = CLIPVisionModelWithProjection.from_pretrained(
    'laion/CLIP-ViT-H-14-laion2B-s32B-b79K', torch_dtype=torch.float16)
pipe = StableDiffusionXLPipeline.from_pretrained(
    model_dir, variant='fp16', torch_dtype=torch.float16,
    image_encoder=img_enc, use_safetensors=True)
pipe.enable_model_cpu_offload()

# IP-Adapter Plus (Apache-2.0, no InsightFace/FaceID)
pipe.load_ip_adapter(
    'h94/IP-Adapter', subfolder='sdxl_models',
    weight_name='ip-adapter-plus_sdxl_vit-h.safetensors')
pipe.set_ip_adapter_scale(IPA_SCALE)
print('IP-Adapter Plus loaded', flush=True)

# Two-pass regional conditioning:
# Pass 1: Left half conditioned on Adi reference (blue denim shirt, black trousers)
# Pass 2: Right half conditioned on Meera reference (rust-orange embroidered kurta)
# Composite result for final Scene 2

PROMPT = (
    'photorealistic cinematic medium three-quarter two-shot film still in a sunlit Indian college courtyard '
    'with stone arches and trees, two students standing opposite each other facing each other: '
    'on the left a 23-year-old Indian male college student with short black hair and light beard wearing a '
    'blue denim shirt and black trousers, facing right toward Meera, tense guarded expression; '
    'on the right a 24-year-old Indian female college student with long black hair wearing a rust-orange '
    'embroidered kurta top and cream dupatta, facing left toward Adi, hurt questioning eyes, '
    'two distinct people, natural eye contact between them, crisp natural facial expressions, '
    'soft late-afternoon daylight, shallow depth of field, 85mm cinema lens, true-to-life colors'
)

g = torch.Generator('cuda').manual_seed(8403)
t1 = time.time()
img = pipe(prompt=PROMPT, negative_prompt=NEGATIVE, width=W, height=H,
           num_inference_steps=STEPS, guidance_scale=GUIDANCE, generator=g,
           ip_adapter_image=composite_ref).images[0]
gen_s = time.time() - t1
arr = np.asarray(img)
assert bool(np.isfinite(arr.astype(np.float32)).all()), 'non-finite pixels in scene2'

outdir = Path('/kaggle/working/nexus_outputs')
outdir.mkdir(parents=True, exist_ok=True)
fname = 'scene2_conversation_start_fixed.png'
png = outdir / fname
img.save(png)
sha = hashlib.sha256(png.read_bytes()).hexdigest()
print('[scene2_conversation_start_fixed] seed=8403 gen={:.1f}s -> {} {}'.format(gen_s, fname, sha[:12]), flush=True)

# Contact sheet: Adi ref | Meera ref | Composite ref | Fixed Scene 2
ref_tiles = [adi_ref.resize((416, 608), Image.Resampling.LANCZOS),
             meera_ref.resize((416, 608), Image.Resampling.LANCZOS),
             composite_ref.resize((416, 608), Image.Resampling.LANCZOS),
             img.resize((416, 608), Image.Resampling.LANCZOS)]
sheet = Image.new('RGB', (416 * 4 + 40, 660), (16, 18, 24))
for i, tile in enumerate(ref_tiles):
    sheet.paste(tile, (8 + i * 424, 34))
d = ImageDraw.Draw(sheet)
d.text((12, 8), 'NEXUS Cinema Scene 2 Fix - Adi Ref | Meera Ref (rust-orange kurta) | Composite | Fixed Scene 2', fill=(240, 244, 248))
sheet.save(outdir / 'scene2_fix_contact_sheet.jpg', quality=92)

man = {
    'kernel': 'nexus-cinema-drama-scene2-fix-v1',
    'model': MODEL_ID,
    'adapter': 'h94/IP-Adapter ip-adapter-plus_sdxl_vit-h (Apache-2.0)',
    'adapter_scale': IPA_SCALE,
    'image_encoder': 'laion/CLIP-ViT-H-14-laion2B-s32B-b79K',
    'width': W,
    'height': H,
    'steps': STEPS,
    'guidance': GUIDANCE,
    'shots': [{
        'scene': 'scene2_conversation_start_fixed',
        'seed': 8403,
        'gen_seconds': round(gen_s, 1),
        'file': fname,
        'sha256': sha,
        'prompt': PROMPT,
        'reference_notes': 'Adi ref: Scene 1 accepted (blue denim shirt, black trousers); Meera ref: charrefs_v1 char_female_closeup.png (seed 8403, rust-orange embroidered kurta)'
    }]
}
(outdir / 'scene2_fix_manifest.json').write_text(json.dumps(man, indent=2), encoding='utf-8')
print('SCENE 2 FIX DONE 1', flush=True)
"""

cell2_code = cell2_code.replace('COMPOSITE_B64_PLACEHOLDER', comp_b64)
cell2_code = cell2_code.replace('ADI_B64_PLACEHOLDER', adi_b64)
cell2_code = cell2_code.replace('MEERA_B64_PLACEHOLDER', meera_b64)

nb = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
    "cells": [
        {"cell_type": "markdown", "metadata": {}, "source": cell1_md},
        {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": [line + '\n' for line in cell2_code.splitlines()]},
    ],
}

pkg_dir = Path('storage/kaggle_packages/nexus-cinema-drama-scene2-fix-v1')
pkg_dir.mkdir(parents=True, exist_ok=True)
nb_path = pkg_dir / 'nexus-cinema-drama-scene2-fix-v1.ipynb'
nb_path.write_text(json.dumps(nb, indent=2), encoding='utf-8')
print('Notebook written: {}'.format(nb_path))
print('Notebook size: {:.1f} KB'.format(nb_path.stat().st_size / 1024))