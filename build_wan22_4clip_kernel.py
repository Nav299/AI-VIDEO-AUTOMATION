import base64, io, json
from pathlib import Path

# Four shot definitions: (output_name, start_image_filename_to_find, seed, prompt)
SHOTS = [
    {
        'name': 'scene1_encounter',
        'start_file': 'scene1_encounter_start.png',
        'seed': 42,
        'prompt': ('Cinematic medium-wide shot in a sunlit Indian college courtyard. The young Indian man in the blue denim shirt '
                   'turns subtly toward the approaching young Indian woman in the rust-orange kurta as she walks steadily closer along the path. '
                   'Natural head turn, realistic blinking, gentle breeze in hair and dupatta, believable expressions, stable handheld cinema camera, '
                   'photorealistic, consistent faces and clothing.')
    },
    {
        'name': 'scene2a_meera',
        'start_file': 'scene2a_meera_start.png',
        'seed': 8403,
        'prompt': ('Cinematic medium close-up of the young Indian woman in the rust-orange kurta. She looks camera-left towards the man off-camera '
                   'with hurt questioning expression, natural blinking, subtle head movement, emotional concern visible in her eyes, '
                   'gentle breeze in hair and dupatta, steady camera, photorealistic, consistent face and clothing.')
    },
    {
        'name': 'scene2b_adi',
        'start_file': 'scene2b_adi_start.png',
        'seed': 8402,
        'prompt': ('Cinematic medium close-up of the young Indian man in the blue denim shirt. He looks camera-right towards the woman off-camera '
                   'with tense guarded expression and regret, natural blinking, subtle head movement, emotional weight visible in his expression, '
                   'steady camera, photorealistic, consistent face and clothing.')
    },
    {
        'name': 'scene3_cliffhanger',
        'start_file': 'scene3_cliffhanger_start_corrected.png',
        'seed': 8405,
        'prompt': ('Cinematic medium close-up reaction shot. The young Indian woman in the rust-orange kurta shows quiet surprise, blinking with '
                   'emotional uncertainty as her expression trembles slightly. Beside her, the young Indian man in the blue denim shirt slowly turns '
                   'his gaze away and looks down with suppressed regret. Subtle natural breathing, steady camera, dramatic suspenseful stillness before cut.')
    },
]

cell1_md = """# NEXUS Cinema Drama — Wan2.2 I2V A14B 4-Clip Shot-Reverse-Shot Generation

- Engine: Wan2.2-I2V-A14B GGUF Lightning (proven v4 workflow), ComfyUI v0.49.0 + ComfyUI-GGUF
- 4 sequential clips: Scene 1 Encounter, Scene 2A Meera close-up, Scene 2B Adi close-up, Scene 3 Cliffhanger
- 4 steps (2 high + 2 low), euler/simple, CFG 1.0, shift 5.0, LoRA strength 1.0, 81 frames @16fps, 576x832
- Decoded PNG frames saved BEFORE MP4 encode (per instruction)
- Starting images referenced via kernel_sources from prior kernels (no base64, no composite)
- STOP after delivery for founder visual approval before lip-sync and editing
"""

cell2_code = """import os
os.environ['PYTORCH_CUDA_ALLOC_CONF'] = 'expandable_segments:True'
import torch
print('cuda devices:', torch.cuda.device_count(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())], flush=True)
"""

cell3_code = """import json, time, subprocess, sys, shutil, hashlib, urllib.request, urllib.error
from pathlib import Path

T_START = time.time()
def log(*a):
    print(f'[{time.time()-T_START:7.1f}s]', *a, flush=True)

log(subprocess.run(['nvidia-smi', '-L'], capture_output=True, text=True).stdout.strip())
import torch
log('torch', torch.__version__, 'cuda devices:', torch.cuda.device_count(),
    [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
mem = {}
for ln in Path('/proc/meminfo').read_text().splitlines()[:3]:
    k, v = ln.split(':'); mem[k] = int(v.split()[0]) // 1024
log('RAM MB total/avail:', mem.get('MemTotal'), mem.get('MemAvailable'))
du = shutil.disk_usage('/tmp'); log(f'/tmp free GB: {du.free/1e9:.1f}')
du = shutil.disk_usage('/kaggle/working'); log(f'/kaggle/working free GB: {du.free/1e9:.1f}')

COMFY = Path('/tmp/ComfyUI')
COMFY_TAG = 'v0.49.0'
if not (COMFY / 'main.py').exists():
    log('cloning ComfyUI', COMFY_TAG)
    subprocess.check_call(['git', 'clone', '--depth', '1', '--branch', COMFY_TAG,
                           'https://github.com/Comfy-Org/ComfyUI.git', str(COMFY)])
log('comfy commit:', subprocess.run(['git', '-C', str(COMFY), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip())

cn = COMFY / 'custom_nodes'
if not (cn / 'ComfyUI-GGUF').exists():
    subprocess.check_call(['git', 'clone', '--depth', '1', 'https://github.com/city96/ComfyUI-GGUF.git', str(cn / 'ComfyUI-GGUF')])
log('installing comfy requirements + gguf')
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', '-r', str(COMFY / 'requirements.txt')])
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', '--upgrade', 'gguf'])
import gguf as _gguf  # noqa
log('gguf python package OK')

from huggingface_hub import hf_hub_download
def dl(repo, fname, dest):
    dest = Path(dest); dest.mkdir(parents=True, exist_ok=True)
    if (dest / Path(fname).name).exists():
        log('already have', Path(fname).name); return
    t = time.time()
    p = hf_hub_download(repo, fname, local_dir='/tmp/hfdl')
    shutil.move(p, dest / Path(fname).name)
    log(f'downloaded {Path(fname).name} ({(dest / Path(fname).name).stat().st_size/1e9:.2f}GB) in {time.time()-t:.0f}s')

dl('QuantStack/Wan2.2-I2V-A14B-GGUF', 'HighNoise/Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf', COMFY / 'models/unet')
dl('QuantStack/Wan2.2-I2V-A14B-GGUF', 'LowNoise/Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf', COMFY / 'models/unet')
dl('lightx2v/Wan2.2-Lightning', 'Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1/high_noise_model.safetensors', COMFY / 'models/loras')
dl('lightx2v/Wan2.2-Lightning', 'Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1/low_noise_model.safetensors', COMFY / 'models/loras')
dl('Comfy-Org/Wan_2.2_ComfyUI_Repackaged', 'split_files/text_encoders/umt5_xxl_fp16.safetensors', COMFY / 'models/text_encoders')
dl('Comfy-Org/Wan_2.2_ComfyUI_Repackaged', 'split_files/vae/wan_2.1_vae.safetensors', COMFY / 'models/vae')
log('all model files in place')

# Find starting images from kernel_sources under /kaggle/input/
SHOTS_JSON = '''SHOTS_PLACEHOLDER'''
shots = json.loads(SHOTS_JSON)

def find_start_image(fname):
    for root in ('/kaggle/input', '/kaggle/working'):
        for p in Path(root).rglob(fname):
            return p
    raise FileNotFoundError(f'start image {fname} not found under /kaggle/input')

COMFY_INPUT = COMFY / 'input'
COMFY_INPUT.mkdir(parents=True, exist_ok=True)

start_images = {}
for s in shots:
    src = find_start_image(s['start_file'])
    img_bytes = src.read_bytes()
    sha = hashlib.sha256(img_bytes).hexdigest()
    log('start image:', s['start_file'], 'from', str(src), '| sha256:', sha[:16])
    dst = COMFY_INPUT / s['start_file']
    dst.write_bytes(img_bytes)
    start_images[s['name']] = {'path': src, 'sha256': sha, 'bytes': len(img_bytes)}

WIDTH, HEIGHT, LENGTH, FPS = 576, 832, 81, 16

def make_workflow(start_file, prompt_text, seed):
    return {
        "1":  {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf"}},
        "2":  {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "high_noise_model.safetensors", "strength_model": 1.0}},
        "3":  {"class_type": "ModelSamplingSD3", "inputs": {"model": ["2", 0], "shift": 5.0}},
        "4":  {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf"}},
        "5":  {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["4", 0], "lora_name": "low_noise_model.safetensors", "strength_model": 1.0}},
        "6":  {"class_type": "ModelSamplingSD3", "inputs": {"model": ["5", 0], "shift": 5.0}},
        "7":  {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp16.safetensors", "type": "wan", "device": "default"}},
        "8":  {"class_type": "CLIPTextEncode", "inputs": {"text": prompt_text, "clip": ["7", 0]}},
        "9":  {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["7", 0]}},
        "10": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "11": {"class_type": "LoadImage", "inputs": {"image": start_file}},
        "12": {"class_type": "WanImageToVideo", "inputs": {"positive": ["8", 0], "negative": ["9", 0], "vae": ["10", 0],
             "width": WIDTH, "height": HEIGHT, "length": LENGTH, "batch_size": 1, "start_image": ["11", 0]}},
        "13": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["3", 0], "positive": ["12", 0], "negative": ["12", 1],
             "latent_image": ["12", 2], "add_noise": "enable", "noise_seed": seed, "control_after_generate": "fixed",
             "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "start_at_step": 0, "end_at_step": 2, "denoise": 1.0,
             "return_with_leftover_noise": "disable"}},
        "14": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["6", 0], "positive": ["12", 0], "negative": ["12", 1],
             "latent_image": ["13", 0], "add_noise": "disable", "noise_seed": seed, "control_after_generate": "fixed",
             "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "start_at_step": 2, "end_at_step": 4, "denoise": 1.0,
             "return_with_leftover_noise": "disable"}},
        "15": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["10", 0]}},
        "16": {"class_type": "CreateVideo", "inputs": {"images": ["15", 0], "fps": float(FPS), "bit_depth": 8}},
        "17": {"class_type": "SaveVideo", "inputs": {"video": ["16", 0], "filename_prefix": "nexus_cinema_drama", "format": "mp4", "codec": "h264"}},
        "18": {"class_type": "SaveImage", "inputs": {"images": ["15", 0], "filename_prefix": "nexus_cinema_frame"}},
    }

server_log = open('/tmp/comfy_server.log', 'w')
proc = subprocess.Popen([sys.executable, 'main.py', '--listen', '127.0.0.1', '--port', '8188', '--disable-auto-launch'],
                        cwd=str(COMFY), stdout=server_log, stderr=subprocess.STDOUT)
try:
    up = False
    for _ in range(90):
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen('http://127.0.0.1:8188/system_stats', timeout=5) as r:
                stats = json.loads(r.read()); up = True; break
        except Exception:
            time.sleep(4)
    server_log.flush()
    if not up:
        log('SERVER FAILED TO START. log tail:')
        log(Path('/tmp/comfy_server.log').read_text(errors='replace')[-3000:])
        raise RuntimeError('comfy server failed to start')
    log('server up')

    outdir = Path('/kaggle/working/nexus_outputs'); outdir.mkdir(parents=True, exist_ok=True)
    all_manifests = []

    for s in shots:
        log('=== GENERATING SHOT:', s['name'], 'seed:', s['seed'], '===')
        wf = make_workflow(s['start_file'], s['prompt'], s['seed'])
        (outdir / f'workflow_{s["name"]}.json').write_text(json.dumps(wf, indent=2), encoding='utf-8')

        payload = json.dumps({'prompt': wf, 'client_id': f'nexus-drama-{s["name"]}'}).encode()
        req = urllib.request.Request('http://127.0.0.1:8188/prompt', data=payload, headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                resp = json.loads(r.read())
        except urllib.error.HTTPError as e:
            log('PROMPT REJECTED', e.code, e.read().decode(errors='replace')[:3000]); raise
        pid = resp['prompt_id']
        log('prompt_id:', pid)
        t_gen = time.time(); done = False; err = None
        while time.time() - t_gen < 10800:
            time.sleep(20)
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:8188/history/{pid}', timeout=30) as r:
                    hist = json.loads(r.read())
            except Exception as e:
                log('history poll retry:', type(e).__name__); continue
            if pid in hist:
                st = hist[pid].get('status', {})
                if st.get('status_str') == 'error':
                    err = hist[pid]; break
                if st.get('completed'):
                    done = True; break
            smi = subprocess.run(['nvidia-smi', '--query-gpu=memory.used,utilization.gpu', '--format=csv,noheader'],
                                 capture_output=True, text=True).stdout.strip().replace('\n', ' | ')
            log(f'gen polling {time.time()-t_gen:.0f}s | GPU mem/util: {smi}')
        gen_s = time.time() - t_gen
        if err is not None:
            log('EXECUTION ERROR:', json.dumps(err)[:4000])
            raise RuntimeError(f'comfy execution error for {s["name"]}')
        assert done, f'generation timeout for {s["name"]}'
        log(f'{s["name"]} generation complete in {gen_s:.0f}s')

        outs = hist[pid]['outputs']
        log('outputs nodes:', {k: list(v.keys()) for k, v in outs.items()})

        # Copy decoded PNG frames FIRST
        frames = outs.get('18', {}).get('images', [])
        n_copied = 0
        shot_dir = outdir / s['name']
        shot_dir.mkdir(parents=True, exist_ok=True)
        for fr in frames:
            src = COMFY / 'output' / fr.get('subfolder', '') / fr['filename']
            if src.exists():
                shutil.copy(src, shot_dir / fr['filename']); n_copied += 1
        log('copied decoded frames:', n_copied, '/', len(frames))

        # Resolve video
        vids = []
        for key in ('videos', 'images', 'gifs'):
            if outs.get('17', {}).get(key):
                vids = outs['17'][key]; log('video entries via key', key, ':', vids); break
        if vids:
            video_name = vids[0]['filename']
            video_sub = vids[0].get('subfolder', '')
            shutil.copy(COMFY / 'output' / video_sub / video_name, shot_dir / video_name)
        else:
            cands = sorted((COMFY / 'output').rglob('*.mp4'), key=lambda p: p.stat().st_mtime)
            assert cands, 'no video output found anywhere'
            video_name = cands[-1].name
            shutil.copy(cands[-1], shot_dir / video_name)
            log('video via glob fallback:', str(cands[-1]))

        assert (shot_dir / video_name).exists(), 'video copy failed'
        vsha = hashlib.sha256((shot_dir / video_name).read_bytes()).hexdigest()
        log('copied video:', video_name, '| sha256:', vsha[:16])

        man = {
            'scene': s['name'],
            'start_image': s['start_file'],
            'start_sha256': start_images[s['name']]['sha256'],
            'seed': s['seed'],
            'width': WIDTH, 'height': HEIGHT, 'length': LENGTH, 'fps': FPS,
            'gen_seconds': round(gen_s, 1),
            'video': video_name,
            'video_sha256': vsha,
            'n_frames_saved': len(frames),
            'prompt': s['prompt'],
        }
        all_manifests.append(man)
        (shot_dir / 'manifest.json').write_text(json.dumps(man, indent=2), encoding='utf-8')
        log(f'{s["name"]} DONE', video_name)

    # Master manifest
    master = {
        'kernel': 'nexus-cinema-drama-wan22-4clip-v1',
        'model': 'Wan2.2-I2V-A14B GGUF Q4_K_M Lightning',
        'comfy_tag': COMFY_TAG,
        'config': '4 steps (2 high + 2 low), euler/simple, CFG 1.0, shift 5.0, LoRA strength 1.0',
        'output_format': '576x832, 16 FPS, 81 frames (5.0625s) per clip',
        'shots': all_manifests,
        'total_seconds': round(time.time() - T_START, 1),
    }
    (outdir / 'wan22_4clip_manifest.json').write_text(json.dumps(master, indent=2), encoding='utf-8')
    (outdir / 'comfy_server_log_tail.txt').write_text(Path('/tmp/comfy_server.log').read_text(errors='replace')[-20000:], encoding='utf-8')
    log('ALL 4 SHOTS DONE')
finally:
    try:
        proc.terminate(); proc.wait(timeout=30)
    except Exception:
        try: proc.kill()
        except Exception: pass
"""

# Inject shots JSON into cell3
cell3_code_injected = cell3_code.replace("'''SHOTS_PLACEHOLDER'''", "'" + json.dumps(SHOTS) + "'")
cell3_code_injected = cell3_code_injected.replace("'\n'", "'\\n'")

nb = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
    "cells": [
        {"cell_type": "markdown", "metadata": {}, "source": [line + '\n' for line in cell1_md.splitlines()]},
        {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": [line + '\n' for line in cell2_code.splitlines()]},
        {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": [line + '\n' for line in cell3_code_injected.splitlines()]},
    ],
}

pkg_dir = Path('storage/kaggle_packages/nexus-cinema-drama-wan22-4clip-v1')
pkg_dir.mkdir(parents=True, exist_ok=True)
nb_path = pkg_dir / 'nexus-cinema-drama-wan22-4clip-v1.ipynb'
nb_path.write_text(json.dumps(nb, indent=2), encoding='utf-8')
print('Notebook written: {}'.format(nb_path))
print('Notebook size: {:.1f} KB'.format(nb_path.stat().st_size / 1024))
print('Shots:', len(SHOTS))
for s in SHOTS:
    print(f'  {s["name"]}: start={s["start_file"]}, seed={s["seed"]}')