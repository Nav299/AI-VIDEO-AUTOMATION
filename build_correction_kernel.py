import base64, io, json
from pathlib import Path
from PIL import Image

# Prepare reference images (compressed JPEG -> base64)
adi_ref = Image.open('storage/upgrade_evidence/nexus_cinema/drama_15s_v1/starts_v1/nexus_outputs/scene1_encounter_start.png').convert('RGB')
buf = io.BytesIO(); adi_ref.save(buf, format='JPEG', quality=85)
adi_b64 = base64.b64encode(buf.getvalue()).decode('ascii')

# Meera reference: crop Scene 2 left portion (rust-orange embroidered female)
meera_src = Image.open('storage/upgrade_evidence/nexus_cinema/drama_15s_v1/starts_v1/nexus_outputs/scene2_conversation_start.png').convert('RGB')
w, h = meera_src.size
meera_crop = meera_src.crop((0, int(h*0.10), int(w*0.50), int(h*0.95)))
buf2 = io.BytesIO(); meera_crop.save(buf2, format='JPEG', quality=85)
meera_b64 = base64.b64encode(buf2.getvalue()).decode('ascii')

print(f'Adi ref base64: {len(adi_b64)} chars')
print(f'Meera ref base64: {len(meera_b64)} chars')
print(f'Total: {len(adi_b64) + len(meera_b64)} chars')

cell1_md = """# NEXUS Cinema Drama — Character Continuity Correction (IP-Adapter Plus)

- Engine: RealVisXL_V5.0 SDXL fp16 + h94/IP-Adapter-Plus (Apache-2.0, commercial OK, no InsightFace/FaceID)
- Corrects Scenes 2 and 3 using reference conditioning instead of seeds alone
- Scene 1 preserved as Adi reference (blue denim shirt, black trousers)
- Meera reference: rust-orange embroidered outfit female from Scene 2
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
    'woman wearing cream button shirt, crowd of people, extra people in background, text, watermark'
)
W, H, STEPS, GUIDANCE = 832, 1216, 30, 7.0
IPA_SCALE = 0.62

ADI_REF_B64 = 'ADI_B64_PLACEHOLDER'
MEERA_REF_B64 = 'MEERA_B64_PLACEHOLDER'

adi_ref = Image.open(io.BytesIO(base64.b64decode(ADI_REF_B64))).convert('RGB')
meera_ref = Image.open(io.BytesIO(base64.b64decode(MEERA_REF_B64))).convert('RGB')
print('Adi ref:', adi_ref.size, 'Meera ref:', meera_ref.size)

# Composite dual-character reference: Adi left + Meera right
composite = Image.new('RGB', (W, H), (0, 0, 0))
composite.paste(adi_ref.resize((W // 2, H)), (0, 0))
composite.paste(meera_ref.resize((W // 2, H)), (W // 2, 0))
composite.save('/tmp/composite_ref.png')
print('Composite reference saved')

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

JOBS = [
    ('scene2_conversation_start_corrected', 8403,
     'photorealistic cinematic medium two-shot film still in a sunlit Indian college courtyard with stone arches and trees, two students standing still facing each other at a three-quarter angle toward the camera so both faces are clearly visible: on the left a 23-year-old Indian male college student with short black hair and light beard wearing a blue denim shirt and black trousers looking at her with tense guarded expression; on the right a 24-year-old Indian female college student with long black hair wearing a rust-orange embroidered kurta top looking at him with hurt questioning eyes, two distinct people, natural eye contact between them, crisp natural facial expressions, soft late-afternoon daylight, shallow depth of field, 85mm cinema lens, true-to-life colors',
     composite),
    ('scene3_cliffhanger_start_corrected', 8405,
     'photorealistic cinematic medium close-up reaction shot in a sunlit Indian college courtyard with blurred courtyard arches behind: on the left a 24-year-old Indian female college student with long black hair wearing a rust-orange embroidered kurta top reacting with quiet shock, slightly parted lips and emotional uncertainty; on the right a 23-year-old Indian male college student with short black hair and light beard wearing a blue denim shirt and black trousers starting to look down and away with heavy guilt, dramatic emotional tension, soft natural daylight, 85mm shallow depth of field film still, true-to-life colors',
     composite),
]

outdir = Path('/kaggle/working/nexus_outputs')
outdir.mkdir(parents=True, exist_ok=True)
entries = []
tiles = []
for name, seed, prompt, ref_img in JOBS:
    g = torch.Generator('cuda').manual_seed(seed)
    t1 = time.time()
    img = pipe(prompt=prompt, negative_prompt=NEGATIVE, width=W, height=H,
               num_inference_steps=STEPS, guidance_scale=GUIDANCE, generator=g,
               ip_adapter_image=ref_img).images[0]
    gen_s = time.time() - t1
    arr = np.asarray(img)
    assert bool(np.isfinite(arr.astype(np.float32)).all()), 'non-finite pixels in {}'.format(name)
    fname = name + '.png'
    png = outdir / fname
    img.save(png)
    sha = hashlib.sha256(png.read_bytes()).hexdigest()
    print('[{}] seed={} gen={:.1f}s -> {} {}'.format(name, seed, gen_s, fname, sha[:12]), flush=True)
    entries.append({'scene': name, 'seed': seed, 'gen_seconds': round(gen_s, 1), 'file': fname, 'sha256': sha, 'prompt': prompt})
    tiles.append(img.resize((416, 608), Image.Resampling.LANCZOS))

# Character continuity contact sheet: Adi ref | Meera ref | Scene 2 | Scene 3
ref_tiles = [adi_ref.resize((416, 608), Image.Resampling.LANCZOS),
             meera_ref.resize((416, 608), Image.Resampling.LANCZOS)] + tiles
sheet = Image.new('RGB', (416 * 4 + 40, 660), (16, 18, 24))
for i, tile in enumerate(ref_tiles):
    sheet.paste(tile, (8 + i * 424, 34))
d = ImageDraw.Draw(sheet)
d.text((12, 8), 'NEXUS Cinema Drama Correction - Character Continuity: Adi Ref | Meera Ref | Scene 2 | Scene 3', fill=(240, 244, 248))
sheet.save(outdir / 'drama_correction_contact_sheet.jpg', quality=92)

man = {'kernel': 'nexus-cinema-drama-correction-v1', 'model': MODEL_ID, 'adapter': 'h94/IP-Adapter ip-adapter-plus_sdxl_vit-h (Apache-2.0)', 'adapter_scale': IPA_SCALE, 'image_encoder': 'laion/CLIP-ViT-H-14-laion2B-s32B-b79K', 'width': W, 'height': H, 'steps': STEPS, 'guidance': GUIDANCE, 'shots': entries}
(outdir / 'drama_correction_manifest.json').write_text(json.dumps(man, indent=2), encoding='utf-8')
print('DRAMA CORRECTION DONE {}'.format(len(entries)), flush=True)
"""

# Replace placeholders with actual base64
cell2_code = cell2_code.replace('ADI_B64_PLACEHOLDER', adi_b64)
cell2_code = cell2_code.replace('MEERA_B64_PLACEHOLDER', meera_b64)

nb = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
    "cells": [
        {"cell_type": "markdown", "metadata": {}, "source": cell1_md},
        {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": cell2_code.split('\\n')},
    ],
}

pkg_dir = Path('storage/kaggle_packages/nexus-cinema-drama-correction-v1')
pkg_dir.mkdir(parents=True, exist_ok=True)
nb_path = pkg_dir / 'nexus-cinema-drama-correction-v1.ipynb'
nb_path.write_text(json.dumps(nb, indent=2), encoding='utf-8')
print('Notebook written: {}'.format(nb_path))
print('Notebook size: {:.1f} KB'.format(nb_path.stat().st_size / 1024))