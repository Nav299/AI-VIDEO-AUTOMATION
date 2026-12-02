"""Live hardware profiler and AI model feasibility evaluator."""

from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
import winreg
from typing import Any, Dict, List


def _get_ram_info() -> Dict[str, float]:
    if platform.system() != "Windows":
        return {"total_gb": 0.0, "available_gb": 0.0}

    class MEMSTAT(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    m = MEMSTAT(dwLength=ctypes.sizeof(MEMSTAT))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return {
        "total_gb": round(m.ullTotalPhys / (1024**3), 2),
        "available_gb": round(m.ullAvailPhys / (1024**3), 2),
    }


def _get_cpu_name() -> str:
    if platform.system() == "Windows":
        try:
            k = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            )
            return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
        except Exception:
            pass
    return platform.processor() or "Unknown CPU"


def _tool_version(cmd: List[str]) -> str | None:
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return out[0] if out else "installed"
    except Exception:
        return "installed"


def profile_hardware(target_drive: str = "C:\\") -> Dict[str, Any]:
    """Inspect current host hardware, tools, and realistic AI model compatibility."""
    ram = _get_ram_info()
    disk = shutil.disk_usage(target_drive)
    free_disk_gb = round(disk.free / (1024**3), 2)
    total_disk_gb = round(disk.total / (1024**3), 2)

    cuda_available = False
    gpu_count = 0
    gpu_name = "Integrated / Non-CUDA GPU"
    vram_gb = 0.0
    try:
        import torch

        cuda_available = bool(torch.cuda.is_available())
        gpu_count = int(torch.cuda.device_count()) if cuda_available else 0
        if cuda_available and gpu_count > 0:
            gpu_name = torch.cuda.get_device_name(0)
            props = torch.cuda.get_device_properties(0)
            vram_gb = round(props.total_memory / (1024**3), 2)
    except Exception:
        pass

    if not cuda_available and platform.system() == "Windows":
        cpu_name = _get_cpu_name()
        if "Radeon" in cpu_name:
            gpu_name = "AMD Radeon(TM) Graphics (Integrated UMA, ~2.0 GB shared)"
            vram_gb = 2.0

    ffmpeg_ver = _tool_version(["ffmpeg", "-version"])
    docker_ver = _tool_version(["docker", "--version"])
    node_ver = _tool_version(["node", "--version"])
    git_ver = _tool_version(["git", "--version"])

    feasibility = [
        {
            "model": "FLUX.1-schnell",
            "local_feasible": cuda_available and vram_gb >= 12.0 and free_disk_gb >= 30.0,
            "reason": "Requires >=12 GB CUDA VRAM (FP8/NF4) and ~12-24 GB disk; infeasible on CPU/2 GB iGPU.",
            "recommended_mode": "remote_gpu_worker",
        },
        {
            "model": "Wan2.1 / Wan2.2 (1.3B - 14B)",
            "local_feasible": cuda_available and vram_gb >= 8.0 and free_disk_gb >= 25.0,
            "reason": "Minimum 8-12 GB CUDA VRAM for 1.3B/5B variants; 16-80 GB for 14B.",
            "recommended_mode": "remote_gpu_worker",
        },
        {
            "model": "LTX-Video / LTX-2",
            "local_feasible": cuda_available and vram_gb >= 12.0 and free_disk_gb >= 25.0,
            "reason": "Requires 12-16 GB CUDA VRAM for practical inference.",
            "recommended_mode": "remote_gpu_worker",
        },
        {
            "model": "AnimateDiff (SD 1.5)",
            "local_feasible": cuda_available and vram_gb >= 8.0,
            "reason": "Requires >=8 GB CUDA VRAM; CPU video diffusion takes tens of minutes per clip.",
            "recommended_mode": "remote_gpu_worker",
        },
        {
            "model": "Piper TTS (ONNX)",
            "local_feasible": True,
            "reason": "Runs efficiently on Ryzen 5 5500U CPU (RTF ~0.2-0.4, ~60-100 MB per voice).",
            "recommended_mode": "local_cpu",
        },
        {
            "model": "Kokoro-82M TTS",
            "local_feasible": ram["total_gb"] >= 8.0,
            "reason": "Runs on CPU (~0.5-1.8x RTF); supports English & Hindi (no Telugu).",
            "recommended_mode": "local_cpu_en_hi",
        },
        {
            "model": "Faster-Whisper (tiny/base INT8)",
            "local_feasible": True,
            "reason": "Runs at 4-6x real-time on multi-core CPU for caption alignment.",
            "recommended_mode": "local_cpu",
        },
        {
            "model": "FFmpeg Layered 2D Motion Fallback",
            "local_feasible": ffmpeg_ver is not None,
            "reason": "Fast local CPU rendering (Pillow + FFmpeg zoompan/crossfade/captions).",
            "recommended_mode": "local_cpu_fallback",
        },
    ]

    return {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "architecture": platform.machine(),
        "cpu_name": _get_cpu_name(),
        "logical_cpus": os.cpu_count() or 1,
        "ram_total_gb": ram["total_gb"],
        "ram_available_gb": ram["available_gb"],
        "gpu_name": gpu_name,
        "vram_gb": vram_gb,
        "cuda_available": cuda_available,
        "cuda_device_count": gpu_count,
        "disk_total_gb": total_disk_gb,
        "disk_free_gb": free_disk_gb,
        "python_version": platform.python_version(),
        "node_version": node_ver,
        "git_version": git_ver,
        "ffmpeg_available": ffmpeg_ver is not None,
        "ffmpeg_version": ffmpeg_ver,
        "docker_available": docker_ver is not None,
        "docker_version": docker_ver,
        "recommended_visual_mode": (
            "remote_gpu_comfyui" if not cuda_available else "local_gpu_comfyui"
        ),
        "local_fallback_active": not cuda_available,
        "model_feasibility": feasibility,
    }
