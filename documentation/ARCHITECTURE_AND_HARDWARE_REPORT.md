# NEXUS AI Studio — Architecture, Hardware Audit & Licensing Report

## 1. Workstation Hardware Audit (Measured)

- **Operating System:** Microsoft Windows 11 Home Single Language (Build 26300, 64-bit AMD64)
- **CPU:** AMD Ryzen 5 5500U with Radeon Graphics (6 cores / 12 logical processors, 2100 MHz base)
- **RAM:** 13.85 GB usable physical RAM (~16 GB installed, ~2 GB carved out for iGPU; ~3.84 GB free at audit time)
- **GPU:** AMD Radeon(TM) Graphics (`0x164C`, integrated UMA ~2.0 GB shared)
- **CUDA:** Unavailable (`torch.cuda.is_available() == False`, no `nvidia-smi` / `nvcc`)
- **Disk (`C:\`):** 474.72 GB total, 22.78 GB free
- **Runtimes:** Python 3.11.9, Node.js v22.20.0, npm 10.9.3, Git 2.45.1, FFmpeg 9.0.1-essentials (`libx264`, `libx265`, `libass`), Docker not installed.

## 2. Production Mode on Current Hardware vs. Remote GPU

Because this workstation has no NVIDIA CUDA GPU and ~21–22 GB free disk space:
- **Local Workstation Runs:** FastAPI backend, SQLite persistence (with automatic startup column migration), Next.js dashboard, deterministic Content Brain (`deterministic_story_composer` when no free local LLM is running and paid APIs remain disabled), **Piper TTS ONNX** (`en_US-ljspeech-medium`, Public Domain, CPU RTF ~0.27), **Procedural Layered 2D Character Animator** (`engines/layered_animator.py`, 24 fps body/head/ears/eyes/limbs/expression layers + 3-plane parallax), and **FFmpeg** (sidechain music ducking, narration-synced SRT/ASS captions, `loudnorm`, H.264/AAC MP4 & contact sheets).
- **Honesty Policy:** The local visual pipeline is explicitly labeled `procedural_layered_2d_animation` (`is_ai_video_generation=false`) and is never represented as neural diffusion video. Similarly, deterministic story composition is explicitly labeled `deterministic_story_composer` with `llm_blocker_reason` documented whenever a live LLM is unavailable or unauthorized.
- **Remote GPU Expansion:** `ComfyUIRemoteImageEngine` and `RemoteAIVideoEngine` are architected as clean provider interfaces ready to target a remote GPU worker running **FLUX.1-schnell** (Apache 2.0), **Wan2.1/Wan2.2** (Apache 2.0), **ACE-Step 1.5** (MIT), and **Indic Parler-TTS** (Apache 2.0 for English, Telugu, Hindi).

## 3. Licensing Rules

- **Allowed Commercial Stack:** FLUX.1-schnell (Apache 2.0), Wan2.1/Wan2.2 (Apache 2.0), Kokoro-82M (Apache 2.0, EN/HI), Indic Parler-TTS (Apache 2.0, EN/TE/HI), Faster-Whisper (MIT), MoviePy (MIT), ACE-Step 1.5 (MIT), standard CLIP IP-Adapter (Apache 2.0).
- **Restricted / Blocked for Unrestricted Commercial Use:**
  - `MusicGen` weights (`CC-BY-NC 4.0`) — blocked; replaced by procedural audio / `ACE-Step 1.5`.
  - `IP-Adapter-FaceID` (`InsightFace` non-commercial weight restriction) — blocked; use CLIP-only IP-Adapter.
  - `Edge-TTS` (violates Microsoft online service ToS for commercial production) — excluded.
  - `Piper TTS` voice models — GPL-3.0 code; `en_US-ljspeech-medium` verified **Public Domain** via `MODEL_CARD` (non-commercial Blizzard-derived `lessac`/`amy` avoided).

## 4. Phase 3 — Multi-Style 3D, Character Intelligence & Lip-Sync

- **Blender Audit:** Not installed on this workstation (`~350 MB` download / `~1.1 GB` unpacked requires authorization on `~21 GB` free disk). `Blender3DProvider` detects availability, notes mobile AMD Vega iGPU limitations (`Cycles CPU` recommended over headless `Eevee`), and emits complete reproducible `blender_scene.py` scripts.
- **Active Local 3D Engine:** `Software3DRasterizerEngine` (`engines/software_3d_renderer.py`, CPU-native perspective 3D triangle mesh rasterizer using NumPy + Pillow + FFmpeg) renders articulated 3D Clover the Rabbit & Bobo the Baby Elephant, forest trees, directional lighting, cast shadows, camera dolly/orbit, 10-emotion controls, and Piper IPA phoneme-energy lip-sync (`engines/lipsync_engine.py`).
- **Measured 3D Benchmark (`540 × 960`, 24 fps):** `6.223s` clip (`149` frames, `79` phonemes) rendered in `105.16s` (`Peak RAM: 5.89 MB`, `509,484` bytes H.264/AAC MP4). Because CPU software rasterization runs at ~16.9× real-time (~17 min for 60s), full 60s 1080×1920 3D production is deferred until Blender/GPU rendering is authorized; the 2D layered animation engine remains the fast local 60s Short production path.
- **Explicitly Blocked / Unverified Styles:** `realistic_3d_animals`, `realistic_fictional_humans` (MakeHuman CC0 slot), and `neural_ai_video` (`ComfyUI` / `FLUX` / `Wan` / `LTX-Video`) are strictly marked unavailable/unverified until Blender, licensed external rigs, and a CUDA GPU are provisioned.
