import base64
import json
from pathlib import Path

ROOT = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO")
PINNED_COMMIT = "69963839c0cdb66f63a6530c98a329dc3015138b"

meera_wav = (ROOT / "storage/upgrade_evidence/nexus_cinema/drama_15s_v1/audio/scene2_female_line.wav").read_bytes()
patch_pre = (ROOT / "patch_preprocessing.py").read_bytes()
meera_b64 = base64.b64encode(meera_wav).decode("ascii")
patch_b64 = base64.b64encode(patch_pre).decode("ascii")

setup = r'''
import base64, json, os, subprocess, sys, time, hashlib, shutil, traceback
from pathlib import Path

T_START = time.time()
DEADLINE = T_START + 15 * 60
PINNED_COMMIT = "__PINNED_COMMIT__"
OUT_ROOT = Path("/kaggle/working/nexus_recovery")
RUN_DIR = OUT_ROOT / ("meera_run_" + time.strftime("%Y%m%d_%H%M%S"))

def log(*a):
    print(f"[{time.time()-T_START:7.1f}s]", *a, flush=True)

def remaining():
    return max(0, DEADLINE - time.time())

def budget_ok(step):
    if remaining() <= 0:
        raise RuntimeError(f"0.25h initial budget exhausted at {step}")

def run(cmd, timeout=300, **kw):
    env = kw.pop("env", None) or os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUNBUFFERED", "1")
    env.setdefault("LC_ALL", "C.UTF-8")
    env.setdefault("LANG", "C.UTF-8")
    kw.setdefault("env", env)
    log("RUN", " ".join(str(x) for x in cmd))
    return subprocess.run([str(x) for x in cmd], text=True, capture_output=True, timeout=timeout, **kw)

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    log("WROTE", path)

def fail(stage, err, extra=None):
    data = {
        "status": "FAIL",
        "stage": stage,
        "error": str(err),
        "traceback": traceback.format_exc(),
        "pinned_commit": PINNED_COMMIT,
        "deadline_remaining_s": remaining(),
        "extra": extra or {},
    }
    write_json(RUN_DIR / "musetalk_recovery_manifest.json", data)
    log("MEERA_RESULT=FAIL")
    sys.exit(1)

try:
    log("=== MUSETALK RECOVERY PREFLIGHT ===")
    log("pinned commit:", PINNED_COMMIT)
    log("initial deadline remaining_s:", remaining())

    nvidia = run(["nvidia-smi", "-L"], timeout=30)
    log("nvidia-smi:", nvidia.stdout.strip() or nvidia.stderr.strip())
    if nvidia.returncode != 0:
        raise RuntimeError("nvidia-smi failed; no GPU")

    import torch
    log("torch:", torch.__version__, "cuda_available:", torch.cuda.is_available())
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA not available")

    ff = run(["ffmpeg", "-version"], timeout=30)
    log("ffmpeg:", ff.stdout.splitlines()[0] if ff.stdout else ff.stderr.strip())
    if ff.returncode != 0:
        raise RuntimeError("ffmpeg not available")
    ffp = run(["ffprobe", "-version"], timeout=30)
    if ffp.returncode != 0:
        raise RuntimeError("ffprobe not available")

    MT_DIR = Path("/tmp/MuseTalk_recovery")
    if MT_DIR.exists():
        shutil.rmtree(MT_DIR)
    log("cloning pinned MuseTalk commit")
    cl = run(["git", "clone", "https://github.com/TMElyralab/MuseTalk.git", str(MT_DIR)], timeout=600)
    if cl.returncode != 0:
        raise RuntimeError("git clone failed: " + cl.stderr[-2000:])
    co = run(["git", "-C", str(MT_DIR), "checkout", "--detach", PINNED_COMMIT], timeout=120)
    if co.returncode != 0:
        raise RuntimeError("git checkout failed: " + co.stderr[-2000:])
    head = run(["git", "-C", str(MT_DIR), "rev-parse", "HEAD"], timeout=30).stdout.strip()
    log("checked out HEAD:", head)
    if head != PINNED_COMMIT:
        raise RuntimeError(f"pin mismatch: {head} != {PINNED_COMMIT}")

    preprocessing = MT_DIR / "musetalk/utils/preprocessing.py"
    preprocessing.write_bytes(base64.b64decode("__PATCH_B64__"))
    pre_text = preprocessing.read_text(encoding="utf-8")
    if "MediaPipe FaceMesh" not in pre_text or "mmpose" in pre_text:
        raise RuntimeError("preprocessing patch not applied cleanly")

    resnet_path = MT_DIR / "musetalk/utils/face_parsing/resnet.py"
    rsrc = resnet_path.read_text(encoding="utf-8")
    old_load = "state_dict = torch.load(model_path)"
    new_load = (
        "try:\n"
        "            state_dict = torch.load(model_path, weights_only=False)\n"
        "        except TypeError:\n"
        "            state_dict = torch.load(model_path)\n"
    )
    if old_load not in rsrc:
        raise RuntimeError("BiSeNet torch.load line not found; pinned revision changed")
    resnet_path.write_text(rsrc.replace(old_load, new_load), encoding="utf-8")
    patched_resnet = resnet_path.read_text(encoding="utf-8")
    if "weights_only=False" not in patched_resnet:
        raise RuntimeError("BiSeNet weights_only patch not applied cleanly")

    inference_path = MT_DIR / "scripts/inference.py"
    src = inference_path.read_text(encoding="utf-8")
    old = '        except Exception as e:\n            print("Error occurred during processing:", e)\n'
    new = '        except Exception as e:\n            import traceback\n            print("Error occurred during processing:", e, flush=True)\n            traceback.print_exc()\n            raise\n'
    if old not in src:
        raise RuntimeError("upstream inference exception block not found; pinned revision changed")
    inference_path.write_text(src.replace(old, new), encoding="utf-8")
    patched_inf = inference_path.read_text(encoding="utf-8")
    if "traceback.print_exc()" not in patched_inf or "raise\n" not in patched_inf:
        raise RuntimeError("inference re-raise patch not applied cleanly")

    log("installing/verifying runtime dependencies")
    run([sys.executable, "-m", "pip", "install", "-q", "mediapipe", "gdown"], timeout=600)
    run([sys.executable, "-m", "pip", "install", "-q", "opencv-python-headless", "decord", "tqdm", "omegaconf", "transformers", "huggingface_hub"], timeout=600)

    from huggingface_hub import hf_hub_download

    def hf_download(repo, filename, dest_dir):
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        log("DOWNLOAD", repo, filename)
        p = hf_hub_download(repo_id=repo, filename=filename, local_dir=str(dest_dir.parent), local_dir_use_symlinks=False)
        target = dest_dir / Path(filename).name
        if Path(p).resolve() != target.resolve():
            shutil.move(str(p), str(target))
        return target

    mt_models = MT_DIR / "models/musetalkV15"
    hf_download("TMElyralab/MuseTalk", "musetalkV15/musetalk.json", mt_models)
    hf_download("TMElyralab/MuseTalk", "musetalkV15/unet.pth", mt_models)

    sd_vae = MT_DIR / "models/sd-vae"
    hf_download("stabilityai/sd-vae-ft-mse", "config.json", sd_vae)
    vae_ok = False
    for fname in ["diffusion_pytorch_model.safetensors", "diffusion_pytorch_model.bin"]:
        try:
            hf_download("stabilityai/sd-vae-ft-mse", fname, sd_vae)
            vae_ok = True
            break
        except Exception as e:
            log("VAE download fallback failed:", fname, str(e)[:500])
    if not vae_ok:
        raise RuntimeError("could not download SD VAE weights")

    whisper_dir = MT_DIR / "models/whisper"
    whisper_files = ["config.json", "pytorch_model.bin", "preprocessor_config.json", "tokenizer.json", "vocab.json", "merges.txt", "special_tokens_map.json", "tokenizer_config.json"]
    for fname in whisper_files:
        try:
            hf_download("openai/whisper-tiny", fname, whisper_dir)
        except Exception as e:
            log("Whisper file fallback via curl:", fname, str(e)[:300])
            run(["curl", "-L", "-o", str(whisper_dir / fname), f"https://huggingface.co/openai/whisper-tiny/resolve/main/{fname}"], timeout=300)

    face_parse = MT_DIR / "models/face-parse-bisent"
    face_parse.mkdir(parents=True, exist_ok=True)
    log("DOWNLOAD BiSeNet parsing weights")
    gd = run([sys.executable, "-m", "gdown", "154JgKpzCPW82qINcVieuPH3fZ2e0P812", "-O", str(face_parse / "79999_iter.pth")], timeout=600)
    if gd.returncode != 0:
        raise RuntimeError("BiSeNet 79999_iter.pth download failed: " + gd.stderr[-2000:])
    urllib_ok = run(["curl", "-L", "-o", str(face_parse / "resnet18-5c106cde.pth"), "https://download.pytorch.org/models/resnet18-5c106cde.pth"], timeout=300)
    if urllib_ok.returncode != 0:
        raise RuntimeError("resnet18 download failed")

    log("DOWNLOAD MediaPipe FaceLandmarker model")
    face_lm = MT_DIR / "models/face_landmarker.task"
    lm_ok = run(["curl", "-L", "-o", str(face_lm), "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"], timeout=300)
    if lm_ok.returncode != 0:
        raise RuntimeError("FaceLandmarker model download failed: " + lm_ok.stderr[-2000:])

    weight_checks = {
        "unet.pth": mt_models / "unet.pth",
        "musetalk.json": mt_models / "musetalk.json",
        "sd-vae config": sd_vae / "config.json",
        "sd-vae weights": next(iter(list(sd_vae.glob("diffusion_pytorch_model.*"))), None),
        "whisper pytorch_model.bin": whisper_dir / "pytorch_model.bin",
        "face-parse 79999_iter.pth": face_parse / "79999_iter.pth",
        "face-parse resnet18": face_parse / "resnet18-5c106cde.pth",
        "face-landmarker": MT_DIR / "models/face_landmarker.task",
    }
    weight_sizes = {}
    for name, p in weight_checks.items():
        if p is None or not p.exists() or p.stat().st_size == 0:
            raise RuntimeError(f"missing/empty weight: {name}")
        weight_sizes[name] = p.stat().st_size
        log("WEIGHT OK", name, p.stat().st_size)
    if weight_sizes["unet.pth"] < 100_000_000:
        raise RuntimeError("unet.pth suspiciously small")
    if weight_sizes["sd-vae weights"] < 50_000_000:
        raise RuntimeError("SD VAE weights suspiciously small")
    if weight_sizes["face-parse 79999_iter.pth"] < 10_000_000:
        raise RuntimeError("BiSeNet parsing weights suspiciously small")

    help_proc = run([sys.executable, "-m", "scripts.inference", "--help"], cwd=MT_DIR, timeout=300)
    log("CLI help exit:", help_proc.returncode)
    if help_proc.returncode != 0 or "--output_vid_name" not in help_proc.stdout or "--result_dir" not in help_proc.stdout:
        raise RuntimeError("inference CLI help failed: " + (help_proc.stdout + help_proc.stderr)[-3000:])

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    RUN_DIR.mkdir(parents=True, exist_ok=False)
    log("RUN_DIR:", RUN_DIR)
    log("pre-run recursive inventory:", len(list(RUN_DIR.rglob("*"))), "entries")
    if any(RUN_DIR.rglob("*_synced.mp4")):
        raise RuntimeError("stale synced output in fresh run directory")

    bad_cfg = RUN_DIR / "preflight_bad_task.yaml"
    bad_cfg.write_text("task_0:\n  video_path: /tmp/preflight_does_not_exist.mp4\n  audio_path: /tmp/preflight_does_not_exist.wav\n", encoding="utf-8")
    bad_cmd = [
        sys.executable, "-m", "scripts.inference",
        "--inference_config", str(bad_cfg),
        "--unet_model_path", str(mt_models / "unet.pth"),
        "--unet_config", str(mt_models / "musetalk.json"),
        "--version", "v15",
        "--vae_type", "sd-vae",
        "--whisper_dir", str(whisper_dir),
        "--result_dir", str(RUN_DIR / "bad_preflight"),
        "--fps", "16",
        "--batch_size", "4",
        "--output_vid_name", "preflight_bad.mp4",
    ]
    log("running inference exit-code preflight with invalid task")
    bad = run(bad_cmd, cwd=MT_DIR, timeout=min(600, max(60, remaining())))
    bad_log = (bad.stdout or "") + "\n" + (bad.stderr or "")
    log("bad-task exit:", bad.returncode)
    if bad.returncode == 0:
        raise RuntimeError("patched inference exited 0 on a failing task; silent failure still present")
    if "Traceback" not in bad_log and "Error occurred during processing" not in bad_log:
        raise RuntimeError("patched inference did not emit a traceback/error for the failing task")
    log("exit-code preflight PASS")

    preflight = {
        "status": "PASS",
        "pinned_commit": head,
        "preprocessing_patch_sha256": sha256(preprocessing),
        "face_parsing_patch_sha256": sha256(resnet_path),
        "inference_patch_sha256": sha256(inference_path),
        "weight_sizes": weight_sizes,
        "ffmpeg": ff.stdout.splitlines()[0] if ff.stdout else "",
        "cli_help_exit": help_proc.returncode,
        "bad_task_exit": bad.returncode,
        "run_dir": str(RUN_DIR),
    }
    write_json(RUN_DIR / "preflight.json", preflight)
    log("PREFLIGHT PASS")
except Exception:
    fail("preflight", traceback.format_exc())
'''

execution = r'''
import json, subprocess, sys, time, hashlib, shutil, traceback
from pathlib import Path

from PIL import Image

try:
    log("=== MEERA CONTROLLED RUN ===")
    budget_ok("meera execution")

    def find_input():
        hits = []
        for root in ("/kaggle/input", "/kaggle/working"):
            p = Path(root)
            if not p.exists():
                continue
            hits.extend([x for x in p.rglob("*00002*.mp4") if x.is_file()])
        if not hits:
            raise FileNotFoundError("Meera input MP4 (*00002*.mp4) not found under /kaggle/input or /kaggle/working")
        hits.sort(key=lambda x: (x.stat().st_size, str(x)), reverse=True)
        for h in hits:
            log("CANDIDATE INPUT", h, h.stat().st_size)
        return hits[0]

    src_mp4 = find_input()
    log("source:", src_mp4, "bytes:", src_mp4.stat().st_size, "sha256:", sha256(src_mp4)[:32])

    meera_wav_bytes = base64.b64decode("__MEERA_B64__")
    meera_wav = RUN_DIR / "scene2_female_line.wav"
    meera_wav.write_bytes(meera_wav_bytes)
    log("decoded Meera dialogue:", len(meera_wav_bytes), "bytes")

    # Get source video duration
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", str(src_mp4)
    ], text=True))
    src_duration = float(probe["format"]["duration"])
    log("source duration:", src_duration)

    # Pad audio to source duration
    padded_wav = RUN_DIR / "scene2_female_line_padded.wav"
    pad_cmd = [
        "ffmpeg", "-y", "-i", str(meera_wav),
        "-af", f"apad=pad_dur={src_duration}",
        "-c:a", "pcm_s16le", str(padded_wav)
    ]
    log("padding audio to", src_duration)
    pad_res = subprocess.run(pad_cmd, capture_output=True, text=True, timeout=60)
    if pad_res.returncode != 0:
        raise RuntimeError("audio padding failed: " + pad_res.stderr[-2000:])
    meera_wav = padded_wav
    log("padded audio size:", meera_wav.stat().st_size)

    cfg = RUN_DIR / "scene2a_meera_inference_config.yaml"
    cfg.write_text(
        "task_0:\n"
        f"  video_path: {str(src_mp4)}\n"
        f"  audio_path: {str(meera_wav)}\n"
        "  bbox_shift: 0\n",
        encoding="utf-8",
    )

    mt_dir = Path("/tmp/MuseTalk_recovery")
    mt_models = mt_dir / "models/musetalkV15"
    sd_vae = mt_dir / "models/sd-vae"
    whisper_dir = mt_dir / "models/whisper"

    cmd = [
        sys.executable, "-m", "scripts.inference",
        "--inference_config", str(cfg),
        "--unet_model_path", str(mt_models / "unet.pth"),
        "--unet_config", str(mt_models / "musetalk.json"),
        "--version", "v15",
        "--vae_type", "sd-vae",
        "--whisper_dir", str(whisper_dir),
        "--result_dir", str(RUN_DIR),
        "--fps", "16",
        "--batch_size", "8",
        "--use_float16",
        "--audio_padding_length_left", "28",
        "--audio_padding_length_right", "28",
        "--output_vid_name", "scene2a_meera_synced.mp4",
    ]
    t0 = time.time()
    log("RUN Meera inference")
    p = run(cmd, cwd=mt_dir, timeout=min(900, max(120, remaining())))
    gen_s = time.time() - t0
    log("inference exit:", p.returncode, "seconds:", round(gen_s, 1))
    log("inference stdout tail:", (p.stdout or "")[-4000:])
    log("inference stderr tail:", (p.stderr or "")[-4000:])
    if p.returncode != 0:
        raise RuntimeError(f"inference exited {p.returncode}: {(p.stderr or '')[-2000:]}")

    candidates = sorted(RUN_DIR.rglob("*_synced.mp4"), key=lambda x: (x.stat().st_mtime, x.stat().st_size), reverse=True)
    log("recursive *_synced.mp4 candidates:", len(candidates))
    for c in candidates[:20]:
        log("CANDIDATE", c, c.stat().st_size)
    expected = [c for c in candidates if c.name == "scene2a_meera_synced.mp4"]
    if expected:
        out_vid = expected[0]
    elif candidates:
        out_vid = candidates[0]
    else:
        all_files = sorted(str(x) for x in RUN_DIR.rglob("*") if x.is_file())
        raise RuntimeError("no *_synced.mp4 found recursively; inventory: " + json.dumps(all_files[-50:]))

    log("selected output:", out_vid, out_vid.stat().st_size)

    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-print_format", "json",
        "-show_format", "-show_streams", str(out_vid)
    ], text=True))
    streams = probe.get("streams", [])
    vstreams = [s for s in streams if s.get("codec_type") == "video"]
    astreams = [s for s in streams if s.get("codec_type") == "audio"]
    if not vstreams:
        raise RuntimeError("output has no video stream")
    vs = vstreams[0]
    duration = float(probe.get("format", {}).get("duration", vs.get("duration", 0)) or 0)
    nb_frames = int(vs.get("nb_read_frames") or vs.get("nb_frames") or 0)
    log("ffprobe:", json.dumps({
        "codec": vs.get("codec_name"),
        "width": vs.get("width"),
        "height": vs.get("height"),
        "r_frame_rate": vs.get("r_frame_rate"),
        "nb_read_frames": nb_frames,
        "duration": duration,
        "audio_streams": len(astreams),
        "audio_codec": astreams[0].get("codec_name") if astreams else None,
    }, default=str))
    if vs.get("width") != 576 or vs.get("height") != 832:
        raise RuntimeError(f"unexpected resolution: {vs.get('width')}x{vs.get('height')}")
    if abs(duration - 5.0625) > 0.15:
        raise RuntimeError(f"unexpected duration: {duration}")
    if nb_frames < 80 or nb_frames > 82:
        raise RuntimeError(f"unexpected frame count: {nb_frames}")
    if not astreams:
        raise RuntimeError("output has no audio stream")

    out_sha = sha256(out_vid)
    log("output sha256:", out_sha)
    stable = RUN_DIR / "scene2a_meera_genuine.mp4"
    if out_vid.resolve() != stable.resolve():
        shutil.copy2(out_vid, stable)
    log("stable copy:", stable, stable.stat().st_size)

    import cv2
    import numpy as np
    import mediapipe as mp

    def extract_frame(src, idx, dst):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", f"select=eq(n\\,{idx})", "-frames:v", "1", str(dst)], check=True)

    def arr(path):
        return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)

    from PIL import Image
    face_mesh = mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1, refine_landmarks=True, min_detection_confidence=0.5)

    def face_bbox(path):
        bgr = cv2.imread(str(path))
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        res = face_mesh.process(rgb)
        if not res.multi_face_landmarks:
            return None
        pts = np.array([(lm.x * bgr.shape[1], lm.y * bgr.shape[0]) for lm in res.multi_face_landmarks[0].landmark])
        x1, y1 = pts.min(axis=0)
        x2, y2 = pts.max(axis=0)
        return int(x1), int(y1), int(x2), int(y2)

    def diff_stats(a, b):
        mse = float(np.mean((a - b) ** 2))
        psnr = 99.0 if mse == 0 else 10 * np.log10(255.0 ** 2 / mse)
        return float(np.mean(np.abs(a - b))), psnr

    samples = [0, 20, 40, 60, 80]
    frame_checks = []
    for idx in samples:
        sp = RUN_DIR / f"check_src_{idx:03d}.png"
        op = RUN_DIR / f"check_out_{idx:03d}.png"
        extract_frame(src_mp4, idx, sp)
        extract_frame(out_vid, idx, op)
        sb = face_bbox(sp)
        ob = face_bbox(op)
        if sb and ob:
            x1, y1 = max(0, min(sb[0], ob[0]) - 12), max(0, min(sb[1], ob[1]) - 12)
            x2, y2 = min(sb[2], ob[2]) + 12, min(sb[3], ob[3]) + 12
            sa = arr(sp)[y1:y2, x1:x2]
            oa = arr(op)[y1:y2, x1:x2]
            fdiff, fpsnr = diff_stats(sa, oa)
        else:
            fdiff, fpsnr = 0.0, 99.0
        gdiff, gpsnr = diff_stats(arr(sp), arr(op))
        frame_checks.append({"index": idx, "face_bbox_source": sb, "face_bbox_output": ob, "face_mean_abs_diff": fdiff, "face_psnr": fpsnr, "global_mean_abs_diff": gdiff, "global_psnr": gpsnr})
        log("FRAME CHECK", json.dumps(frame_checks[-1], default=str))

    face_diffs = [c["face_mean_abs_diff"] for c in frame_checks if c["face_bbox_source"] and c["face_bbox_output"]]
    mean_face_diff = float(np.mean(face_diffs)) if face_diffs else 0.0
    changed_frames = sum(1 for d in face_diffs if d > 0.25)
    log("face diff mean:", mean_face_diff, "changed_frames:", changed_frames, "of", len(face_diffs))
    if not face_diffs:
        raise RuntimeError("face could not be detected in sampled source/output pairs")
    if mean_face_diff < 0.75 or changed_frames < 3:
        raise RuntimeError("output frames do not show sufficient genuine facial modification; possible audio-mux decoy")

    manifest = {
        "status": "PASS_OUTPUT_PRODUCED",
        "scene": "scene2a_meera",
        "neural_lip_sync": "PASS_OUTPUT_PRODUCED_LOCAL_RIGOROUS_VERIFICATION_REQUIRED",
        "pinned_commit": PINNED_COMMIT,
        "source": {"path": str(src_mp4), "bytes": src_mp4.stat().st_size, "sha256": sha256(src_mp4)},
        "audio": {"path": str(meera_wav), "bytes": len(meera_wav_bytes)},
        "inference_command": [str(x) for x in cmd],
        "inference_exit_code": p.returncode,
        "inference_seconds": round(gen_s, 1),
        "output": {
            "path": str(out_vid),
            "stable_copy": str(stable),
            "bytes": out_vid.stat().st_size,
            "sha256": out_sha,
            "ffprobe": {
                "width": vs.get("width"),
                "height": vs.get("height"),
                "r_frame_rate": vs.get("r_frame_rate"),
                "nb_read_frames": nb_frames,
                "duration": duration,
                "audio_streams": len(astreams),
            },
        },
        "frame_checks": frame_checks,
        "face_diff_mean": mean_face_diff,
        "face_changed_frames": changed_frames,
        "preflight": json.loads((RUN_DIR / "preflight.json").read_text(encoding="utf-8")),
        "deadline_remaining_s": remaining(),
    }
    write_json(RUN_DIR / "musetalk_recovery_manifest.json", manifest)
    write_json(RUN_DIR / "scene2a_meera_genuine_manifest.json", manifest)
    log("MEERA_RESULT=PASS")
    log("NEXT: local rigorous mouth-region/audio correlation and distortion check before marking neural lip-sync PASS")
except Exception:
    fail("meera execution", traceback.format_exc())
'''

md = """# NEXUS Cinema Drama — MuseTalk Recovery (Meera only)

- Pinned upstream: `TMElyralab/MuseTalk` commit `69963839c0cdb66f63a6530c98a329dc3015138b`.
- Minimal local patch: MediaPipe FaceMesh preprocessing replaces mmpose/dwpose/face-detection imports.
- Upstream BiSeNet face parsing and blending are retained; the old elliptical-mask patches are not used.
- `musetalk/utils/face_parsing/resnet.py` loads the legacy BiSeNet `.pth` with `weights_only=False` for PyTorch 2.6+.
- `scripts/inference.py` is patched to re-raise task exceptions instead of exiting 0 silently.
- This kernel processes **only Meera** under a hard 15-minute initial budget (0.25h including setup).
- Adi and Wan2.2 are separate controlled runs after Meera passes.
"""

cell1 = {
    "cell_type": "markdown",
    "metadata": {},
    "source": [line + "\n" for line in md.splitlines()],
}
cell2 = {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": [line + "\n" for line in setup.splitlines()]}
cell3 = {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": [line + "\n" for line in execution.splitlines()]}

nb = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
    "cells": [cell1, cell2, cell3],
}

setup_text = setup.replace("__PINNED_COMMIT__", PINNED_COMMIT).replace("__PATCH_B64__", patch_b64)
execution_text = execution.replace("__MEERA_B64__", meera_b64)
cell2["source"] = [line + "\n" for line in setup_text.splitlines()]
cell3["source"] = [line + "\n" for line in execution_text.splitlines()]

pkg = ROOT / "storage/kaggle_packages/nexus-cinema-drama-musetalk-recovery-v1"
pkg.mkdir(parents=True, exist_ok=True)
nb_path = pkg / "nexus-cinema-drama-musetalk-recovery-v1.ipynb"
nb_path.write_text(json.dumps(nb, indent=2), encoding="utf-8")

metadata = {
    "id": "naveen321nrom/nexus-cinema-drama-musetalk-recovery-v1",
    "title": "nexus-cinema-drama-musetalk-recovery-v1",
    "code_file": "nexus-cinema-drama-musetalk-recovery-v1.ipynb",
    "language": "python",
    "kernel_type": "notebook",
    "is_private": "true",
    "enable_gpu": "true",
    "enable_tpu": "false",
    "enable_internet": "true",
    "dataset_sources": [],
    "competition_sources": [],
    "kernel_sources": [
        "naveen321nrom/nexus-cinema-drama-wan22-4clip-v1",
        "naveen321nrom/nexus-cinema-drama-musetalk-v1",
    ],
    "model_sources": [],
}
(pkg / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

print("notebook:", nb_path)
print("size KB:", round(nb_path.stat().st_size / 1024, 1))
print("pinned commit:", PINNED_COMMIT)
print("meera wav bytes:", len(meera_wav))
print("preprocessing patch bytes:", len(patch_pre))