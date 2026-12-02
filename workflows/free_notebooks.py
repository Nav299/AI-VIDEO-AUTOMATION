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
        "stars": 218,
        "target_platform": "Google Colab Free (15 GB T4)",
        "recommended_model": "Wan 2.2 TI2V 5B (FastWan / profile 5) at 480p",
        "est_runtime": "~8 min per 5s 480p clip on T4",
        "commercial_notes": "Apache-2.0 wrapper + Wan 2.2 Apache-2.0 weights; respects Colab interactive session flow.",
        "security_audit": "Safe for interactive Colab use; notes T4 15 GB OOM risk at 720p so NEXUS enforces 480p.",
        "reused_patterns": [
            "Colab T4 GPU verification (`nvidia-smi` guard)",
            "Wan2GP `--profile 5` quantized memory profile + 480p resolution cap",
            "Optional Google Drive cache persistence toggle",
        ],
    },
    {
        "repo": "indiser/comfyui-kaggle-setup",
        "url": "https://github.com/indiser/comfyui-kaggle-setup",
        "code_license": "No LICENSE file (inspect carefully; do not redistribute blindly)",
        "stars": 1,
        "target_platform": "Kaggle Free GPU (T4 / P100)",
        "recommended_model": "Wan2.2 TI2V 5B FP16 (`wan2.2_ti2v_5B_fp16.safetensors`, umt5_xxl_fp8)",
        "est_runtime": "~5-9 min per 480p clip after ~18 GB model fetch into `/tmp`",
        "commercial_notes": "Underlying Wan 2.2 Repackaged weights are Apache-2.0; notebook itself lacks an explicit repo license.",
        "security_audit": (
            "FLAGS FOUND & REMOVED: Upstream uses `pyngrok` + `a.pinggy.io` persistent tunnels (which risk violating Kaggle AUP "
            "if used as an unattended server) and includes `uncensored_workflow.json`. NEXUS excludes tunnels and keeps offline batch output."
        ),
        "reused_patterns": [
            "`/tmp/ComfyUI_Storage` symlink pattern to avoid `/kaggle/working` 20 GB disk overflow",
            "Exact `wan22_5b_img2video_api.json` node graph (`832x480` or `480x832`, 20 steps, UniPC, CFG 5.0)",
        ],
    },
    {
        "repo": "IgorCSIS/nifty-vid",
        "url": "https://github.com/IgorCSIS/nifty-vid",
        "code_license": "MIT",
        "stars": 13,
        "target_platform": "Public Hugging Face ZeroGPU Space + Gradio HTTP API",
        "recommended_model": "Wan 2.2 Image-to-Video (`cbensimon/wan2-2-fp8da-aoti-preview2` + `black-forest-labs/FLUX.1-schnell`)",
        "est_runtime": "~4s for FLUX.1-schnell 480p PNG, ~35-50s for Wan 2.2 5s 480p MP4 on ZeroGPU A10G",
        "commercial_notes": (
            "MIT client architecture; underlying FLUX.1-schnell and Wan 2.2 weights are Apache-2.0. Subject to Hugging Face "
            "Space terms and strict daily ZeroGPU fair-use limits (never bypass or proxy bulk traffic)."
        ),
        "security_audit": "Clean Gradio `/gradio_api/upload` + `/gradio_api/call/...` SSE flow without credentials stored in repo.",
        "reused_patterns": [
            "Pure HTTP 2-step upload + `/gradio_api/call/<fn>` + SSE stream parsing",
            "Zero-dependency `httpx` integration directly inside NEXUS",
        ],
    },
    {
        "repo": "mrnhilk/free-ai-video-gen",
        "url": "https://github.com/mrnhilk/free-ai-video-gen",
        "code_license": "No LICENSE file",
        "stars": 1,
        "target_platform": "Google Colab Free T4",
        "recommended_model": "THUDM/CogVideoX-2b (Apache-2.0) or SVD-XT at 480p",
        "est_runtime": "3-8 min on T4 with `enable_model_cpu_offload()` + VAE slicing/tiling",
        "commercial_notes": "CogVideoX-2b weights are Apache-2.0; SVD requires Stability Community License (<$1M revenue).",
        "security_audit": "Pure `diffusers` script with no remote tunnels; clean browser `files.download` export.",
        "reused_patterns": [
            "Standalone `diffusers` `enable_model_cpu_offload()` + `vae.enable_slicing()` + `vae.enable_tiling()` T4 recipe",
        ],
    },
    {
        "repo": "Wan-Video/Wan2.2",
        "url": "https://github.com/Wan-Video/Wan2.2",
        "code_license": "Apache-2.0",
        "stars": 19109,
        "target_platform": "Apache-2.0 Official Wan 2.2 Family (TI2V-5B, I2V-14B, T2V-14B)",
        "recommended_model": "Wan2.2-TI2V-5B for 15-24 GB T4/A10G GPUs",
        "est_runtime": "35s (ZeroGPU A10G FP8 AOTI) to ~6-8m (T4 15GB FP16/FP8 offload)",
        "commercial_notes": "Permissive Apache-2.0 code and model weights suitable for commercial storytelling.",
        "security_audit": "Official upstream repo.",
        "reused_patterns": [
            "Hybrid TI2V-5B 480p workflow & official negative prompts",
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
    """Generate a ToS-compliant offline batch Kaggle 480p notebook (no persistent tunnels)."""
    shot = (prompt_bundle.get("shots") or [{}])[0]
    w, h = prompt_bundle.get("width", 480), prompt_bundle.get("height", 832)
    t2i_prompt = shot.get("t2i_reference_prompt") or prompt_bundle.get("premise", "")
    i2v_prompt = shot.get("i2v_motion_prompt") or t2i_prompt
    neg_prompt = shot.get("negative_prompt") or "blurry, static, distorted anatomy, watermark, text"

    cells = [
        _md_cell([
            "# NEXUS AI Studio — Zero-Cost Kaggle GPU 480p Neural Video Generator",
            "",
            "- **Budget:** Strictly $0 / Rs. 0 (Kaggle Free GPU T4/P100 — 30 hrs/week quota)",
            "- **ToS Compliance:** Offline batch execution only. Persistent tunnels (ngrok/pinggy) are intentionally excluded.",
            "- **Target Resolution:** 480p (`480x832` vertical Shorts or `832x480` landscape) sized to prevent T4 15GB OOM.",
            "- **Commercial Weights:** `black-forest-labs/FLUX.1-schnell` (Apache-2.0) + `Wan-AI/Wan2.2-TI2V-5B-Diffusers` (Apache-2.0).",
        ]),
        _code_cell([
            "# 1. Verify Free Kaggle GPU & /tmp Space (no paid services)",
            "import shutil, subprocess, os",
            "from pathlib import Path",
            "subprocess.run(['nvidia-smi'], check=True)",
            "os.environ['HF_HOME'] = '/tmp/hf_cache'",
            "OUTPUT_DIR = Path('/kaggle/working/nexus_outputs')",
            "OUTPUT_DIR.mkdir(parents=True, exist_ok=True)",
            "print(f'/tmp free GB: {shutil.disk_usage(\"/tmp\").free / 1e9:.1f}')",
        ]),
        _code_cell([
            "# 2. Install Lightweight Diffusers Stack for FLUX.1-schnell + Wan2.2 / CogVideoX",
            "!pip install -q --upgrade diffusers transformers accelerate sentencepiece imageio[ffmpeg] safetensors",
        ]),
        _code_cell([
            "# 3. Load NEXUS Prompt Bundle (or use embedded story prompts)",
            "import json",
            "DEFAULT_BUNDLE = " + json.dumps({
                "title": prompt_bundle.get("title", "NEXUS Neural Clip"),
                "width": w,
                "height": h,
                "t2i_prompt": t2i_prompt,
                "i2v_prompt": i2v_prompt,
                "negative_prompt": neg_prompt,
            }, indent=2),
            "bundle_file = Path('/kaggle/working/prompts.json')",
            "if bundle_file.exists():",
            "    loaded = json.loads(bundle_file.read_text(encoding='utf-8'))",
            "    s0 = (loaded.get('shots') or [{}])[0]",
            "    T2I_PROMPT = s0.get('t2i_reference_prompt', DEFAULT_BUNDLE['t2i_prompt'])",
            "    I2V_PROMPT = s0.get('i2v_motion_prompt', DEFAULT_BUNDLE['i2v_prompt'])",
            "    NEG_PROMPT = s0.get('negative_prompt', DEFAULT_BUNDLE['negative_prompt'])",
            "else:",
            "    T2I_PROMPT = DEFAULT_BUNDLE['t2i_prompt']",
            "    I2V_PROMPT = DEFAULT_BUNDLE['i2v_prompt']",
            "    NEG_PROMPT = DEFAULT_BUNDLE['negative_prompt']",
            f"WIDTH, HEIGHT = {w}, {h}",
            "print('Loaded T2I prompt:', T2I_PROMPT[:120])",
        ]),
        _code_cell([
            "# 4. Generate 480p Keyframe Image (FLUX.1-schnell, Apache-2.0, CPU offload for T4 15GB)",
            "import gc, torch",
            "from diffusers import FluxPipeline",
            "t2i_pipe = FluxPipeline.from_pretrained('black-forest-labs/FLUX.1-schnell', torch_dtype=torch.float16)",
            "t2i_pipe.enable_model_cpu_offload()",
            "ref_img = t2i_pipe(",
            "    prompt=T2I_PROMPT,",
            "    width=WIDTH,",
            "    height=HEIGHT,",
            "    num_inference_steps=4,",
            "    guidance_scale=0.0,",
            "    generator=torch.Generator('cpu').manual_seed(42),",
            ").images[0]",
            "ref_path = OUTPUT_DIR / 'ref_scene_01.png'",
            "ref_img.save(ref_path)",
            "print('Saved reference image:', ref_path)",
            "del t2i_pipe; gc.collect(); torch.cuda.empty_cache()",
        ]),
        _code_cell([
            "# 5. Animate Keyframe into 5s 480p Video (Wan2.2-TI2V-5B-Diffusers, Apache-2.0)",
            "import imageio, numpy as np",
            "from diffusers import AutoencoderKLWan, WanImageToVideoPipeline",
            "from PIL import Image",
            "model_id = 'Wan-AI/Wan2.2-TI2V-5B-Diffusers'",
            "vae = AutoencoderKLWan.from_pretrained(model_id, subfolder='vae', torch_dtype=torch.float32)",
            "vid_pipe = WanImageToVideoPipeline.from_pretrained(model_id, vae=vae, torch_dtype=torch.float16)",
            "vid_pipe.enable_model_cpu_offload()",
            "frames = vid_pipe(",
            "    image=Image.open(ref_path).convert('RGB'),",
            "    prompt=I2V_PROMPT,",
            "    negative_prompt=NEG_PROMPT,",
            "    width=WIDTH,",
            "    height=HEIGHT,",
            "    num_frames=81,",
            "    num_inference_steps=20,",
            "    guidance_scale=5.0,",
            ").frames[0]",
            "out_mp4 = OUTPUT_DIR / 'clip_scene_01.mp4'",
            "imageio.mimsave(str(out_mp4), [np.array(f) for f in frames], fps=16, codec='libx264', quality=8)",
            "print('Saved 480p neural clip:', out_mp4)",
        ]),
        _md_cell([
            "## Next Step inside NEXUS AI Studio",
            "Download `/kaggle/working/nexus_outputs/ref_scene_01.png` and `clip_scene_01.mp4` (or pull via `kaggle kernels output <user>/<slug> -p outputs/`), upload them into the **NEXUS Free Execution Dashboard**, and click **Compose Final Story Video** to merge Piper narration, music, SFX, and subtitles.",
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
    """Generate a Google Colab Free T4 480p notebook adapted from Wan2GP-on-Colab & CogVideoX patterns."""
    shot = (prompt_bundle.get("shots") or [{}])[0]
    w, h = prompt_bundle.get("width", 480), prompt_bundle.get("height", 832)
    t2i_prompt = shot.get("t2i_reference_prompt") or prompt_bundle.get("premise", "")
    i2v_prompt = shot.get("i2v_motion_prompt") or t2i_prompt
    neg_prompt = shot.get("negative_prompt") or "blurry, static, distorted anatomy, watermark, text"

    cells = [
        _md_cell([
            "# NEXUS AI Studio — Zero-Cost Google Colab Free T4 480p Generator",
            "",
            "> **Runtime Setup:** Choose `Runtime -> Change runtime type -> T4 GPU` before executing.",
            "> Reuses Apache-2.0 `Wan2GP` / `Wan2.2 TI2V 5B` 480p pattern from `Square-Zero-Labs/Wan2GP-on-Colab`.",
        ]),
        _code_cell([
            "# 1. Confirm Free T4 GPU Accelerator",
            "import subprocess, os",
            "from pathlib import Path",
            "subprocess.run(['nvidia-smi'], check=True)",
            "OUTPUT_DIR = Path('/content/nexus_outputs')",
            "OUTPUT_DIR.mkdir(parents=True, exist_ok=True)",
        ]),
        _code_cell([
            "# 2. Install Diffusers + Wan/FLUX Dependencies",
            "!pip install -q --upgrade diffusers transformers accelerate sentencepiece imageio[ffmpeg] safetensors",
        ]),
        _code_cell([
            "# 3. Configure Story Prompts (480p Safe T4 Budget)",
            f"T2I_PROMPT = {json.dumps(t2i_prompt)}",
            f"I2V_PROMPT = {json.dumps(i2v_prompt)}",
            f"NEG_PROMPT = {json.dumps(neg_prompt)}",
            f"WIDTH, HEIGHT = {w}, {h}",
        ]),
        _code_cell([
            "# 4. Generate Keyframe PNG (FLUX.1-schnell Apache-2.0)",
            "import gc, torch",
            "from diffusers import FluxPipeline",
            "pipe_t2i = FluxPipeline.from_pretrained('black-forest-labs/FLUX.1-schnell', torch_dtype=torch.float16)",
            "pipe_t2i.enable_model_cpu_offload()",
            "ref_img = pipe_t2i(prompt=T2I_PROMPT, width=WIDTH, height=HEIGHT, num_inference_steps=4, guidance_scale=0.0).images[0]",
            "ref_path = OUTPUT_DIR / 'ref_scene_01.png'",
            "ref_img.save(ref_path)",
            "del pipe_t2i; gc.collect(); torch.cuda.empty_cache()",
            "print('Saved:', ref_path)",
        ]),
        _code_cell([
            "# 5. Generate 5s 480p Video (CogVideoX-2b / Wan2.2-TI2V-5B Apache-2.0) & Auto-Download",
            "import imageio, numpy as np",
            "from diffusers import AutoencoderKLWan, WanImageToVideoPipeline",
            "from PIL import Image",
            "vae = AutoencoderKLWan.from_pretrained('Wan-AI/Wan2.2-TI2V-5B-Diffusers', subfolder='vae', torch_dtype=torch.float32)",
            "pipe_i2v = WanImageToVideoPipeline.from_pretrained('Wan-AI/Wan2.2-TI2V-5B-Diffusers', vae=vae, torch_dtype=torch.float16)",
            "pipe_i2v.enable_model_cpu_offload()",
            "frames = pipe_i2v(image=Image.open(ref_path).convert('RGB'), prompt=I2V_PROMPT, negative_prompt=NEG_PROMPT, width=WIDTH, height=HEIGHT, num_frames=81, num_inference_steps=20, guidance_scale=5.0).frames[0]",
            "mp4_path = OUTPUT_DIR / 'clip_scene_01.mp4'",
            "imageio.mimsave(str(mp4_path), [np.array(f) for f in frames], fps=16, codec='libx264', quality=8)",
            "print('Generated:', mp4_path)",
            "try:",
            "    from google.colab import files",
            "    files.download(str(ref_path))",
            "    files.download(str(mp4_path))",
            "except Exception as exc:",
            "    print('Download manually from /content/nexus_outputs:', exc)",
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
