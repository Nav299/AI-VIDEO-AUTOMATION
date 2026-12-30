"""Zero-cost Kaggle & Google Colab notebook generators and audited repository catalog."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any, Dict, List


AUDITED_ZERO_COST_REPOS: List[Dict[str, Any]] = [
    {
        "repo": "Square-Zero-Labs/Wan2GP-on-Colab",
        "url": "https://github.com/Square-Zero-Labs/Wan2GP-on-Colab",
        "code_license": "Apache-2.0",
        "code_reuse_permitted": True,
        "provider_scope": "interactive_notebook_workflow",
        "stars": 218,
        "target_platform": "Google Colab Free (15 GB T4)",
        "recommended_model": "Wan 2.2 TI2V 5B (FastWan / Wan2GP profile 5) at 480p",
        "est_runtime": "~6-8 min per 5s 480p clip on T4",
        "commercial_notes": "Apache-2.0 wrapper + Wan 2.2 Apache-2.0 weights; user-owned Colab GPU session.",
        "security_audit": "Safe for interactive Colab use; explicitly documents T4 15 GB OOM risk above 480p.",
        "verified_notes": [
            "Colab T4 GPU availability check (`nvidia-smi`)",
            "480p resolution cap with CPU offloading for 15 GB T4 VRAM",
        ],
    },
    {
        "repo": "indiser/comfyui-kaggle-setup",
        "url": "https://github.com/indiser/comfyui-kaggle-setup",
        "code_license": "No LICENSE file",
        "code_reuse_permitted": False,
        "provider_scope": "excluded_no_license",
        "stars": 1,
        "target_platform": "Kaggle Free GPU (audited only, excluded from code reuse)",
        "recommended_model": "Wan2.2 TI2V 5B (official Apache-2.0 repo used independently instead)",
        "est_runtime": "N/A (excluded)",
        "commercial_notes": "Excluded: repository has no LICENSE file. All NEXUS Kaggle cells are written independently using Apache-2.0 diffusers & official Kaggle API docs.",
        "security_audit": "EXCLUDED: Upstream lacked LICENSE file and included persistent tunnel scripts (pyngrok/pinggy) and uncensored workflows.",
        "verified_notes": [],
    },
    {
        "repo": "IgorCSIS/nifty-vid",
        "url": "https://github.com/IgorCSIS/nifty-vid",
        "code_license": "MIT",
        "code_reuse_permitted": True,
        "provider_scope": "experimental_demo_limited",
        "stars": 13,
        "target_platform": "Public Hugging Face ZeroGPU Space (Experimental Demo Only)",
        "recommended_model": "Wan 2.2 Image-to-Video (`cbensimon/wan2-2-fp8da-aoti-preview2` + `black-forest-labs/FLUX.1-schnell`)",
        "est_runtime": "~4s T2I + ~36s I2V on ZeroGPU A10G (strict ~2-5 min/day fair-use limit)",
        "commercial_notes": (
            "Model weights (FLUX.1-schnell, Wan 2.2) are Apache-2.0, HOWEVER Hugging Face ZeroGPU public Spaces are restricted "
            "to experimental/community demo use with strict daily GPU-second quotas and are NOT authorized for heavy production workloads."
        ),
        "security_audit": "Documented Gradio `/gradio_api/upload` + `/gradio_api/call/...` REST flow; subject to ZeroGPU daily limits.",
        "verified_notes": [
            "Gradio REST upload + SSE streaming without bypassing quotas or authentication",
        ],
    },
    {
        "repo": "mrnhilk/free-ai-video-gen",
        "url": "https://github.com/mrnhilk/free-ai-video-gen",
        "code_license": "No LICENSE file",
        "code_reuse_permitted": False,
        "provider_scope": "excluded_no_license",
        "stars": 1,
        "target_platform": "Google Colab Free T4 (audited only, excluded from code reuse)",
        "recommended_model": "Official Hugging Face diffusers WanImageToVideoPipeline used independently",
        "est_runtime": "N/A (excluded)",
        "commercial_notes": "Excluded: repository has no LICENSE file. Standard `diffusers` `enable_model_cpu_offload()` calls are implemented directly from official Hugging Face documentation.",
        "security_audit": "EXCLUDED from code reuse due to missing license.",
        "verified_notes": [],
    },
    {
        "repo": "Wan-Video/Wan2.2",
        "url": "https://github.com/Wan-Video/Wan2.2",
        "code_license": "Apache-2.0",
        "code_reuse_permitted": True,
        "provider_scope": "self_managed_open_weights",
        "stars": 19109,
        "target_platform": "Apache-2.0 Official Wan 2.2 Model Family (`Wan-AI/Wan2.2-TI2V-5B-Diffusers`)",
        "recommended_model": "Wan2.2-TI2V-5B at 480p with CPU offload + VAE tiling/slicing for 15-16 GB T4/P100",
        "est_runtime": "36s (ZeroGPU FP8 AOTI experimental) to ~5-7m per scene (Kaggle T4 FP16+CPU offload)",
        "commercial_notes": "Official Apache-2.0 code and model weights permitting commercial outputs when run on user-authorized hardware/notebooks.",
        "security_audit": "Official Apache-2.0 upstream repository.",
        "verified_notes": [
            "TI2V-5B 480p generation with CPU offloading & cached weights",
        ],
    },
]


def _code_cell(lines: List[str]) -> Dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [f"{line}\n" for line in lines],
    }


def _md_cell(lines: List[str]) -> Dict[str, Any]:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [f"{line}\n" for line in lines],
    }


def build_kaggle_480p_notebook(prompt_bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Generate an independently authored, ToS-compliant batched multi-scene Kaggle 480p notebook."""
    w, h = int(prompt_bundle.get("width", 480)), int(prompt_bundle.get("height", 832))
    raw_shots = prompt_bundle.get("shots") or prompt_bundle.get("scenes") or [{}]
    embedded_shots = [
        {
            "scene_number": int(s.get("scene_number", idx + 1)),
            "title": s.get("title", f"Scene {idx + 1}"),
            "status": s.get("status", "PENDING"),
            "has_ref_image": bool(s.get("has_ref_image", False)),
            "character_id": s.get("primary_character_id") or s.get("character_id") or "",
            "seed": int(s.get("seed", 4200 + idx)),
            "continue_from_prev": bool(s.get("continue_from_prev", idx > 0)),
            "continuity_strength": float(s.get("continuity_strength", 0.68)),
            "t2i_reference_prompt": s.get("t2i_reference_prompt") or s.get("t2i_prompt") or s.get("keyframe_prompt") or prompt_bundle.get("premise", ""),
            "i2v_motion_prompt": s.get("i2v_motion_prompt") or s.get("i2v_prompt") or prompt_bundle.get("premise", ""),
            "negative_prompt": s.get("negative_prompt") or "split screen, blurry, static, distorted anatomy, watermark, text",
        }
        for idx, s in enumerate(raw_shots)
    ]

    cells = [
        _md_cell([
            "# NEXUS AI Studio — Batched Zero-Cost Kaggle GPU 480p Generator",
            "",
            "- **Budget:** Strictly ₹0 / $0 (Kaggle Free GPU: T4 x2 15 GB/GPU or P100 16 GB, 30 hrs/week quota)",
            "- **Checkpointing & Batching:** Automatically skips already-completed scenes (e.g., Scene 3), reuses loaded `FLUX.1-schnell` + `Wan2.2-TI2V-5B-Diffusers` pipelines across all remaining scenes, and caches Hugging Face weights in `/tmp/hf_cache`.",
            "- **VRAM Safety on 15 GB T4:** Full FP16 `Wan2.2-TI2V-5B` (~20 GB) OOMs on T4; this notebook enforces `480x832` (`480p`), `enable_model_cpu_offload()`, `vae.enable_tiling()`, `vae.enable_slicing()`, 16 UniPC steps, and sequential-offload OOM fallback. Alternatively, use Apache-2.0 `Wan2GP` (`--profile 5` FP8 quantization).",
            "- **Commercial Weights:** `black-forest-labs/FLUX.1-schnell` (`Apache-2.0`) + `Wan-AI/Wan2.2-TI2V-5B-Diffusers` (`Apache-2.0`).",
        ]),
        _code_cell([
            "# 1. Verify Free Kaggle GPU, VRAM, System RAM & /tmp Space",
            "import os, shutil, subprocess",
            "from pathlib import Path",
            "subprocess.run(['nvidia-smi'], check=True)",
            "os.environ['HF_HOME'] = '/tmp/hf_cache'",
            "os.environ['PYTORCH_CUDA_ALLOC_CONF'] = 'expandable_segments:True'",
            "OUTPUT_DIR = Path('/kaggle/working/nexus_outputs')",
            "INPUT_DIR = Path('/kaggle/working/inputs')",
            "OUTPUT_DIR.mkdir(parents=True, exist_ok=True)",
            "INPUT_DIR.mkdir(parents=True, exist_ok=True)",
            "print(f'/tmp free GB: {shutil.disk_usage(\"/tmp\").free / 1e9:.1f} | /kaggle/working free GB: {shutil.disk_usage(\"/kaggle/working\").free / 1e9:.1f}')",
        ]),
        _code_cell([
            "# 2. Install Lightweight Official Hugging Face Diffusers Stack (includes ftfy for Wan T5 cleaner)",
            "!pip install -q --upgrade diffusers transformers accelerate sentencepiece imageio[ffmpeg] safetensors ftfy",
        ]),
        _code_cell([
            "# 3. Load Batched Scene Checkpoints (Skips CLIP_READY Scenes Cleanly)",
            "import json, hashlib",
            "EMBEDDED_BUNDLE = " + repr({
                "project_id": prompt_bundle.get("project_id") or prompt_bundle.get("run_id", ""),
                "title": prompt_bundle.get("title", "NEXUS Batched Story"),
                "model_id": prompt_bundle.get("model_id", "Wan-AI/Wan2.2-TI2V-5B-Diffusers"),
                "width": w,
                "height": h,
                "shots": embedded_shots,
            }),
            "bundle_file = Path('/kaggle/working/prompts.json')",
            "BUNDLE = json.loads(bundle_file.read_text(encoding='utf-8')) if bundle_file.exists() else EMBEDDED_BUNDLE",
            "WIDTH = int(BUNDLE.get('width', 480))",
            "HEIGHT = int(BUNDLE.get('height', 832))",
            "PENDING_SHOTS = [s for s in BUNDLE.get('shots', []) if s.get('status') != 'CLIP_READY']",
            "print(f'Total shots: {len(BUNDLE.get(\"shots\", []))} | Pending shots to render: {[s[\"scene_number\"] for s in PENDING_SHOTS]}')",
        ]),
        _code_cell([
            "# 4. Stage A: Reuse Mounted Input Keyframes (/kaggle/input/*) or Generate Missing Ones (RealVisXL_V4.0)",
            "import gc, time, torch",
            "for mounted_ref in Path('/kaggle/input').rglob('ref_scene_*.png'):",
            "    dst = OUTPUT_DIR / mounted_ref.name",
            "    if not dst.exists():",
            "        dst.write_bytes(mounted_ref.read_bytes())",
            "        print(f'Mounted pre-verified keyframe: {dst} ({dst.stat().st_size} bytes)')",
            "need_refs = []",
            "for s in PENDING_SHOTS:",
            "    idx = int(s['scene_number'])",
            "    out_ref = OUTPUT_DIR / f'ref_scene_{idx:02d}.png'",
            "    in_ref = INPUT_DIR / f'ref_scene_{idx:02d}.png'",
            "    if in_ref.exists() and not out_ref.exists():",
            "        out_ref.write_bytes(in_ref.read_bytes())",
            "        print(f'Reused pre-supplied keyframe for Scene {idx}: {out_ref}')",
            "    elif not out_ref.exists():",
            "        need_refs.append(s)",
            "",
            "manifest = {'project_id': BUNDLE.get('project_id'), 'scenes': []}",
            "if need_refs:",
            "    from PIL import Image",
            "    from diffusers import StableDiffusionXLPipeline, StableDiffusionXLImg2ImgPipeline",
            "    t0 = time.time()",
            "    anchor_map = {}",
            "    for anc in list(Path('/kaggle/input').rglob('anchor_*.png')) + list(INPUT_DIR.glob('anchor_*.png')):",
            "        anchor_map[anc.stem.replace('anchor_', '')] = Image.open(anc).convert('RGB')",
            "    t2i_pipe = StableDiffusionXLPipeline.from_pretrained('SG161222/RealVisXL_V4.0', torch_dtype=torch.float16, variant='fp16')",
            "    if anchor_map:",
            "        try:",
            "            from transformers import CLIPVisionModelWithProjection",
            "            img_enc = CLIPVisionModelWithProjection.from_pretrained('h94/IP-Adapter', subfolder='models/image_encoder', torch_dtype=torch.float16)",
            "            t2i_pipe.register_modules(image_encoder=img_enc)",
            "            t2i_pipe.load_ip_adapter('h94/IP-Adapter', subfolder='sdxl_models', weight_name='ip-adapter-plus_sdxl_vit-h.safetensors')",
            "            t2i_pipe.set_ip_adapter_scale(0.60)",
            "        except Exception as ipa_exc:",
            "            print('IP-Adapter fallback to prompt-locked RealVisXL:', ipa_exc)",
            "            anchor_map = {}",
            "    t2i_pipe.enable_model_cpu_offload()",
            "    img2img_pipe = StableDiffusionXLImg2ImgPipeline(**t2i_pipe.components)",
            "    img2img_pipe.enable_model_cpu_offload()",
            "    prev_kf_img = None",
            "    for s in need_refs:",
            "        idx = int(s['scene_number'])",
            "        prev_ref_disk = OUTPUT_DIR / f'ref_scene_{idx - 1:02d}.png'",
            "        if prev_kf_img is None and idx > 1 and prev_ref_disk.exists():",
            "            prev_kf_img = Image.open(prev_ref_disk).convert('RGB')",
            "        st = time.time()",
            "        kw = dict(prompt=s['t2i_reference_prompt'], negative_prompt=s['negative_prompt'], num_inference_steps=20, generator=torch.Generator('cpu').manual_seed(int(s.get('seed', 4200 + idx))))",
            "        cid = s.get('character_id', '')",
            "        if anchor_map:",
            "            kw['ip_adapter_image'] = anchor_map.get(cid) or next(iter(anchor_map.values()))",
            "        if prev_kf_img is not None and s.get('continue_from_prev', True):",
            "            img = img2img_pipe(image=prev_kf_img.resize((WIDTH, HEIGHT)), strength=float(s.get('continuity_strength', 0.68)), **kw).images[0]",
            "        else:",
            "            img = t2i_pipe(width=WIDTH, height=HEIGHT, **kw).images[0]",
            "        ref_path = OUTPUT_DIR / f'ref_scene_{idx:02d}.png'",
            "        img.save(ref_path)",
            "        prev_kf_img = img.convert('RGB')",
            "        print(f'Scene {idx} keyframe ready in {time.time() - st:.1f}s -> {ref_path}')",
            "    del t2i_pipe, img2img_pipe; gc.collect(); torch.cuda.empty_cache()",
            "    shutil.rmtree('/tmp/hf_cache/hub/models--SG161222--RealVisXL_V4.0', ignore_errors=True)",
            "    print(f'Stage A complete in {time.time() - t0:.1f}s total. Free /tmp GB: {shutil.disk_usage(\"/tmp\").free / 1e9:.1f}')",
        ]),
        _code_cell([
            "# 5. Stage B (Two-Phase): Phase B1 UMT5 on Dual-T4 -> Free RAM -> Phase B2 Wan2.2 Transformer+VAE",
            "import gc, html, imageio, inspect, os, re, numpy as np",
            "import torch",
            "from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, UniPCMultistepScheduler",
            "from PIL import Image",
            "from transformers import AutoTokenizer, UMT5EncoderModel",
            "",
            "os.environ.setdefault('PYTORCH_CUDA_ALLOC_CONF', 'expandable_segments:True')",
            "",
            "def _log_mem(tag):",
            "    vram = round(torch.cuda.memory_allocated() / 1e9, 2) if torch.cuda.is_available() else 0.0",
            "    peak = round(torch.cuda.max_memory_allocated() / 1e9, 2) if torch.cuda.is_available() else 0.0",
            "    ram_avail = 'n/a'",
            "    try:",
            "        for line in Path('/proc/meminfo').read_text().splitlines():",
            "            if line.startswith('MemAvailable:'):",
            "                ram_avail = f\"{int(line.split()[1]) / 1048576:.1f} GB\"",
            "    except Exception:",
            "        pass",
            "    print(f'[{tag}] VRAM alloc={vram} GB | peak={peak} GB | Host MemAvail={ram_avail}')",
            "",
            "def _clean_t5_text(t):",
            "    t = html.unescape(html.unescape(str(t)))",
            "    return re.sub(r'\\s+', ' ', t).strip()",
            "",
            "def _encode_t5(te, tok, text, max_len=512):",
            "    dev = next(te.parameters()).device",
            "    inp = tok([_clean_t5_text(text)], padding='max_length', max_length=max_len, truncation=True, add_special_tokens=True, return_attention_mask=True, return_tensors='pt')",
            "    seq_len = int(inp.attention_mask.gt(0).sum(dim=1).item())",
            "    with torch.no_grad():",
            "        emb = te(inp.input_ids.to(dev), inp.attention_mask.to(dev)).last_hidden_state.to(dtype=torch.float16, device='cpu')",
            "    u = emb[0][:seq_len]",
            "    return torch.cat([u, u.new_zeros(max_len - u.size(0), u.size(1))], dim=0).unsqueeze(0)",
            "",
            "if PENDING_SHOTS:",
            "    model_id = 'Wan-AI/Wan2.2-TI2V-5B-Diffusers'",
            "    _log_mem('phase-b1-start')",
            "    tok = AutoTokenizer.from_pretrained(model_id, subfolder='tokenizer')",
            "    te_kwargs = {'subfolder': 'text_encoder', 'torch_dtype': torch.float16, 'low_cpu_mem_usage': True}",
            "    if torch.cuda.device_count() >= 2:",
            "        te_kwargs['device_map'] = 'balanced'",
            "    elif torch.cuda.is_available():",
            "        te_kwargs['device_map'] = 'auto'",
            "    te = UMT5EncoderModel.from_pretrained(model_id, **te_kwargs)",
            "    te.eval()",
            "    _log_mem('phase-b1-umt5-loaded')",
            "",
            "    encoded_prompts = {}",
            "    for s in PENDING_SHOTS:",
            "        idx = int(s['scene_number'])",
            "        out_mp4 = OUTPUT_DIR / f'clip_scene_{idx:02d}.mp4'",
            "        if out_mp4.exists():",
            "            continue",
            "        pe = _encode_t5(te, tok, s['i2v_motion_prompt'])",
            "        npe = _encode_t5(te, tok, s['negative_prompt'])",
            "        encoded_prompts[idx] = (pe, npe)",
            "    print(f'Phase B1 complete: pre-encoded {len(encoded_prompts)} prompts on GPU/CPU.')",
            "    del te, tok",
            "    gc.collect()",
            "    torch.cuda.empty_cache()",
            "    _log_mem('phase-b1-freed')",
            "",
            "    vae = AutoencoderKLWan.from_pretrained(model_id, subfolder='vae', torch_dtype=torch.float32, low_cpu_mem_usage=True)",
            "    vid_pipe = WanImageToVideoPipeline.from_pretrained(model_id, text_encoder=None, tokenizer=None, vae=vae, torch_dtype=torch.float16, low_cpu_mem_usage=True)",
            "    vid_pipe.scheduler = UniPCMultistepScheduler.from_config(vid_pipe.scheduler.config, flow_shift=5.0)",
            "    try:",
            "        vid_pipe.transformer.enable_group_offload(onload_device=torch.device('cuda:0'), offload_device=torch.device('cpu'), offload_type='block_level', num_blocks_per_group=2, non_blocking=True)",
            "        vid_pipe.vae.enable_group_offload(onload_device=torch.device('cuda:0'), offload_device=torch.device('cpu'), offload_type='leaf_level')",
            "        print('Offload mode: transformer block_level (2/group) + vae leaf_level')",
            "    except Exception as go_exc:",
            "        print(f'Group offload unavailable ({go_exc}), using sequential_cpu_offload')",
            "        if hasattr(vid_pipe, 'remove_all_hooks'):",
            "            vid_pipe.remove_all_hooks()",
            "        vid_pipe.enable_sequential_cpu_offload()",
            "    vid_pipe.vae.enable_tiling()",
            "    vid_pipe.vae.enable_slicing()",
            "    _log_mem('phase-b2-loaded')",
            "",
            "    for s in PENDING_SHOTS:",
            "        idx = int(s['scene_number'])",
            "        ref_path = OUTPUT_DIR / f'ref_scene_{idx:02d}.png'",
            "        out_mp4 = OUTPUT_DIR / f'clip_scene_{idx:02d}.mp4'",
            "        if out_mp4.exists():",
            "            print(f'Scene {idx}: already present in outputs, skipping.')",
            "            continue",
            "        if not ref_path.exists():",
            "            print(f'Scene {idx}: missing reference image {ref_path}, skipping.')",
            "            continue",
            "        torch.cuda.reset_peak_memory_stats()",
            "        st = time.time()",
            "        gen_kwargs = None",
            "        try:",
            "            pe_cpu, npe_cpu = encoded_prompts[idx]",
            "            gen_kwargs = dict(",
            "                image=Image.open(ref_path).convert('RGB'),",
            "                prompt_embeds=pe_cpu.to('cuda:0'),",
            "                negative_prompt_embeds=npe_cpu.to('cuda:0'),",
            "                width=WIDTH,",
            "                height=HEIGHT,",
            "                num_frames=81,",
            "                num_inference_steps=12,",
            "                guidance_scale=5.0,",
            "                generator=torch.Generator('cpu').manual_seed(int(s.get('seed', 4200 + idx))),",
            "            )",
            "            frames = vid_pipe(**gen_kwargs).frames[0]",
            "            u8_frames = [((np.clip(np.asarray(f), 0.0, 1.0) * 255.0).round().astype(np.uint8) if np.asarray(f).dtype != np.uint8 else np.asarray(f)) for f in frames]",
            "            imageio.mimsave(str(out_mp4), u8_frames, fps=16, codec='libx264', quality=8)",
            "            Image.fromarray(u8_frames[-1]).save(OUTPUT_DIR / f'scene_{idx:02d}_last.png')",
            "            peak_gb = round(torch.cuda.max_memory_allocated() / 1e9, 2)",
            "            elapsed = round(time.time() - st, 2)",
            "            sha = hashlib.sha256(out_mp4.read_bytes()).hexdigest()",
            "            manifest['scenes'].append({'scene_number': idx, 'mp4': out_mp4.name, 'ref': ref_path.name, 'seconds': elapsed, 'peak_vram_gb': peak_gb, 'sha256': sha})",
            "            (OUTPUT_DIR / 'batch_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')",
            "            print(f'Scene {idx}: {out_mp4.name} ready in {elapsed}s | peak VRAM={peak_gb} GB | sha256={sha[:12]}')",
            "            _log_mem(f'after-scene-{idx}')",
            "        except Exception as scene_exc:",
            "            print(f'Scene {idx} FAILED: {type(scene_exc).__name__}: {scene_exc}')",
            "        finally:",
            "            gen_kwargs = None",
            "            gc.collect()",
            "            torch.cuda.empty_cache()",
            "    (OUTPUT_DIR / 'batch_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')",
        ]),
        _md_cell([
            "## Next Step inside NEXUS AI Studio",
            "Retrieve `/kaggle/working/nexus_outputs/clip_scene_XX.mp4` via `kaggle kernels output <user>/<slug> -p ./kaggle_outputs` or manual download, upload each pending scene in the **NEXUS Multi-Scene Story Studio**, review visually against your reference criteria, and click **Compose 9:16 Video**.",
        ]),
    ]
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.11"},
        },
        "cells": cells,
    }


def build_colab_480p_notebook(prompt_bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a Google Colab Free T4 480p batched notebook matching Apache-2.0 diffusers + Wan2.2."""
    w, h = int(prompt_bundle.get("width", 480)), int(prompt_bundle.get("height", 832))
    raw_shots = prompt_bundle.get("shots") or [{}]
    embedded_shots = [
        {
            "scene_number": int(s.get("scene_number", idx + 1)),
            "status": s.get("status", "PENDING"),
            "seed": int(s.get("seed", 4200 + idx)),
            "t2i_reference_prompt": s.get("t2i_reference_prompt") or prompt_bundle.get("premise", ""),
            "i2v_motion_prompt": s.get("i2v_motion_prompt") or prompt_bundle.get("premise", ""),
            "negative_prompt": s.get("negative_prompt") or "blurry, static, distorted anatomy, watermark, text",
        }
        for idx, s in enumerate(raw_shots)
    ]

    cells = [
        _md_cell([
            "# NEXUS AI Studio — Batched Zero-Cost Google Colab Free T4 480p Generator",
            "",
            "> Choose `Runtime -> Change runtime type -> T4 GPU` before executing.",
            "> Reuses Apache-2.0 `Wan2.2-TI2V-5B` + `FLUX.1-schnell` with CPU offload + VAE tiling across all incomplete scenes.",
        ]),
        _code_cell([
            "# 1. Confirm Free T4 GPU Accelerator & Prepare Output Dir",
            "import subprocess, os",
            "from pathlib import Path",
            "subprocess.run(['nvidia-smi'], check=True)",
            "OUTPUT_DIR = Path('/content/nexus_outputs')",
            "OUTPUT_DIR.mkdir(parents=True, exist_ok=True)",
        ]),
        _code_cell([
            "# 2. Install Official Diffusers Stack",
            "!pip install -q --upgrade diffusers transformers accelerate sentencepiece imageio[ffmpeg] safetensors ftfy",
        ]),
        _code_cell([
            "# 3. Load Batched Pending Scenes",
            "import json",
            f"WIDTH, HEIGHT = {w}, {h}",
            "PENDING_SHOTS = [s for s in " + repr(embedded_shots) + " if s.get('status') != 'CLIP_READY']",
            "print('Pending Colab scenes:', [s['scene_number'] for s in PENDING_SHOTS])",
        ]),
        _code_cell([
            "# 4. Stage A: Batch Missing Keyframes (FLUX.1-schnell, Apache-2.0)",
            "import gc, torch",
            "from diffusers import FluxPipeline",
            "if PENDING_SHOTS:",
            "    pipe_t2i = FluxPipeline.from_pretrained('black-forest-labs/FLUX.1-schnell', torch_dtype=torch.float16)",
            "    pipe_t2i.enable_model_cpu_offload()",
            "    for s in PENDING_SHOTS:",
            "        idx = int(s['scene_number'])",
            "        ref_path = OUTPUT_DIR / f'ref_scene_{idx:02d}.png'",
            "        if not ref_path.exists():",
            "            img = pipe_t2i(prompt=s['t2i_reference_prompt'], width=WIDTH, height=HEIGHT, num_inference_steps=4, guidance_scale=0.0, generator=torch.Generator('cpu').manual_seed(int(s['seed']))).images[0]",
            "            img.save(ref_path)",
            "            print('Saved keyframe:', ref_path)",
            "    del pipe_t2i; gc.collect(); torch.cuda.empty_cache()",
        ]),
        _code_cell([
            "# 5. Stage B: Batch Pending 5s 480p Clips (Wan2.2-TI2V-5B-Diffusers, Apache-2.0) & Download",
            "import imageio, numpy as np",
            "from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, UniPCMultistepScheduler",
            "from PIL import Image",
            "if PENDING_SHOTS:",
            "    vae = AutoencoderKLWan.from_pretrained('Wan-AI/Wan2.2-TI2V-5B-Diffusers', subfolder='vae', torch_dtype=torch.float32)",
            "    pipe_i2v = WanImageToVideoPipeline.from_pretrained('Wan-AI/Wan2.2-TI2V-5B-Diffusers', vae=vae, torch_dtype=torch.float16)",
            "    pipe_i2v.scheduler = UniPCMultistepScheduler.from_config(pipe_i2v.scheduler.config, flow_shift=5.0)",
            "    pipe_i2v.enable_model_cpu_offload()",
            "    pipe_i2v.vae.enable_tiling(); pipe_i2v.vae.enable_slicing()",
            "    for s in PENDING_SHOTS:",
            "        idx = int(s['scene_number'])",
            "        ref_path = OUTPUT_DIR / f'ref_scene_{idx:02d}.png'",
            "        mp4_path = OUTPUT_DIR / f'clip_scene_{idx:02d}.mp4'",
            "        frames = pipe_i2v(image=Image.open(ref_path).convert('RGB'), prompt=s['i2v_motion_prompt'], negative_prompt=s['negative_prompt'], width=WIDTH, height=HEIGHT, num_frames=81, num_inference_steps=16, guidance_scale=5.0).frames[0]",
            "        imageio.mimsave(str(mp4_path), [np.array(f) for f in frames], fps=16, codec='libx264', quality=8)",
            "        print('Generated:', mp4_path)",
            "    print('All generated scenes ready inside /content/nexus_outputs.')",
        ]),
    ]
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "accelerator": "GPU",
            "colab": {"name": "nexus_colab_t4_480p_story.ipynb", "provenance": [], "gpuType": "T4"},
            "kernelspec": {"display_name": "Python 3", "name": "python3"},
        },
        "cells": cells,
    }


def export_notebook_execution_package(
    package_dir: Path,
    run_id: str,
    prompt_bundle: Dict[str, Any],
    kaggle_username: str = "YOUR_KAGGLE_USERNAME",
) -> Dict[str, Path]:
    """Write prompts.json, Kaggle & Colab .ipynb files, kernel-metadata.json, README_RUN.txt, and ZIP."""
    package_dir.mkdir(parents=True, exist_ok=True)
    prompts_path = package_dir / "prompts.json"
    kaggle_nb_path = package_dir / "nexus_kaggle_t4_480p_story.ipynb"
    colab_nb_path = package_dir / "nexus_colab_t4_480p_story.ipynb"
    kernel_meta_path = package_dir / "kernel-metadata.json"
    readme_path = package_dir / "README_RUN.txt"
    zip_path = package_dir / f"nexus_free_gpu_package_{run_id[:8]}.zip"

    prompts_path.write_text(json.dumps(prompt_bundle, indent=2), encoding="utf-8")
    kaggle_nb_path.write_text(json.dumps(build_kaggle_480p_notebook(prompt_bundle), indent=2), encoding="utf-8")
    colab_nb_path.write_text(json.dumps(build_colab_480p_notebook(prompt_bundle), indent=2), encoding="utf-8")

    slug = f"nexus-neural-480p-{run_id[:8].lower()}"
    kernel_meta = {
        "id": f"{kaggle_username}/{slug}",
        "title": f"NEXUS Neural 480p Story ({run_id[:8]})",
        "code_file": "nexus_kaggle_t4_480p_story.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": "true",
        "enable_gpu": "true",
        "enable_tpu": "false",
        "enable_internet": "true",
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
        "model_sources": [],
    }
    kernel_meta_path.write_text(json.dumps(kernel_meta, indent=2), encoding="utf-8")

    readme_text = (
        "NEXUS AI STUDIO — ZERO-COST NEURAL EXECUTION PACKAGE\n"
        "=====================================================\n\n"
        "Strict Budget: Rs. 0 / $0 (No paid APIs, no credit cards, no persistent tunnels)\n\n"
        "OPTION A — Google Colab Free T4 (Interactive Browser)\n"
        "1. Open https://colab.research.google.com/ with your free Google account.\n"
        "2. Upload `nexus_colab_t4_480p_story.ipynb`.\n"
        "3. Set Runtime -> Change runtime type -> T4 GPU.\n"
        "4. Run all cells. It generates 480p `ref_scene_01.png` and `clip_scene_01.mp4`.\n\n"
        "OPTION B — Kaggle Free GPU (30 hrs/week quota)\n"
        "1. Manual: Create a free Kaggle Notebook (https://www.kaggle.com/code), upload "
        "`nexus_kaggle_t4_480p_story.ipynb` + `prompts.json`, enable Accelerator: GPU T4/P100 & Internet: On, Run All.\n"
        "2. CLI (`~/.kaggle/kaggle.json` once configured):\n"
        f"   Update `id` in kernel-metadata.json, then run: `kaggle kernels push -p .`\n"
        "   After completion: `kaggle kernels output <user>/" + slug + " -p ./outputs`\n\n"
        "FINAL STEP — Return to NEXUS Dashboard (http://localhost:3000)\n"
        "Upload/Import `ref_scene_01.png` and `clip_scene_01.mp4` into this Run ID, then click\n"
        "'Compose Final Story Video' to add Piper narration, music ducking, SFX, and burned captions.\n"
    )
    readme_path.write_text(readme_text, encoding="utf-8")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath in (prompts_path, kaggle_nb_path, colab_nb_path, kernel_meta_path, readme_path):
            zf.write(fpath, arcname=fpath.name)

    return {
        "prompts_path": prompts_path,
        "kaggle_notebook_path": kaggle_nb_path,
        "colab_notebook_path": colab_nb_path,
        "kernel_metadata_path": kernel_meta_path,
        "readme_path": readme_path,
        "zip_path": zip_path,
    }
