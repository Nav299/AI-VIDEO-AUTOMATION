import base64, json, time, hashlib, subprocess, sys, os
from pathlib import Path

# Encode dialogue WAVs as base64
meera_wav = Path('C:/Users/navee/Desktop/dialogue/line3_meera_you_havent_answered.wav').read_bytes()
adi_wav = Path('C:/Users/navee/Desktop/dialogue/line5_adi_because_i_dont_know.wav').read_bytes()
meera_b64 = base64.b64encode(meera_wav).decode('ascii')
adi_b64 = base64.b64encode(adi_wav).decode('ascii')
print(f'Meera WAV: {len(meera_wav)} bytes, base64: {len(meera_b64)} chars')
print(f'Adi WAV: {len(adi_wav)} bytes, base64: {len(adi_b64)} chars')

# Encode patch files as base64
patch_preprocessing = Path('C:/Users/navee/Desktop/NEXUS-AI-STUDIO/patch_preprocessing.py').read_bytes()
patch_blending = Path('C:/Users/navee/Desktop/NEXUS-AI-STUDIO/patch_blending.py').read_bytes()
patch_face_parsing = Path('C:/Users/navee/Desktop/NEXUS-AI-STUDIO/patch_face_parsing.py').read_bytes()
patch_preprocessing_b64 = base64.b64encode(patch_preprocessing).decode('ascii')
patch_blending_b64 = base64.b64encode(patch_blending).decode('ascii')
patch_face_parsing_b64 = base64.b64encode(patch_face_parsing).decode('ascii')
print(f'Patch files: preprocessing={len(patch_preprocessing_b64)} chars, blending={len(patch_blending_b64)} chars, face_parsing={len(patch_face_parsing_b64)} chars')

def build_musetalk_notebook(scene_var, scene_val, mp4_var, mp4_val, wav_var, wav_val, wav_b64, kernel_slug, kernel_title):
    lines = []
    
    # Define string variables at top (no f-string issues)
    lines.append(f"{wav_var} = '{wav_val}'")
    lines.append(f"{mp4_var} = '{mp4_val}'")
    lines.append(f"{scene_var} = '{scene_val}'")
    lines.append('')
    lines.append('import base64, io, json, time, hashlib, subprocess, sys, os, shutil')
    lines.append('from pathlib import Path')
    lines.append('')
    lines.append('T_START = time.time()')
    lines.append("def log(*a):")
    lines.append("    print(f'[{time.time()-T_START:7.1f}s]', *a, flush=True)")
    lines.append('')
    lines.append("log('cuda check:', subprocess.run(['nvidia-smi'], capture_output=True, text=True).stdout.strip())")
    lines.append('')
    lines.append('# Decode WAV from base64')
    lines.append("WAV_B64 = 'WAV_B64_PLACEHOLDER'")
    lines.append("wav_bytes = base64.b64decode(WAV_B64)")
    lines.append("OUT_DIR = Path('/kaggle/working/nexus_outputs')")
    lines.append("OUT_DIR.mkdir(parents=True, exist_ok=True)")
    lines.append(f"(OUT_DIR / {wav_var}).write_bytes(wav_bytes)")
    lines.append(f"log('Decoded WAV: ' + {wav_var} + ' (' + str(len(wav_bytes)) + ' bytes)')")
    lines.append('')
    lines.append('# Find MP4 from dataset mount')
    lines.append("def find_mp4(fname):")
    lines.append("    for root in ('/kaggle/input', '/kaggle/working'):")
    lines.append("        hits = list(Path(root).rglob(fname))")
    lines.append("        if hits:")
    lines.append("            return hits[0]")
    lines.append("    raise FileNotFoundError('MP4 ' + fname + ' not found')")
    lines.append('')
    lines.append(f"mp4_path = find_mp4({mp4_var})")
    lines.append(f"log('MP4: ' + str(mp4_path) + ' (' + str(mp4_path.stat().st_size) + ' bytes)')")
    lines.append('')
    lines.append('# Clone MuseTalk')
    lines.append("MT_DIR = Path('/tmp/MuseTalk')")
    lines.append("if not MT_DIR.exists():")
    lines.append("    log('Cloning MuseTalk v1.5...')")
    lines.append("    subprocess.check_call(['git', 'clone', '--depth', '1', 'https://github.com/TMElyralab/MuseTalk.git', str(MT_DIR)])")
    lines.append("log('MuseTalk cloned')")
    lines.append('')
    lines.append('# Patch MuseTalk modules (MediaPipe replaces mmpose/face-alignment/dwpose)')
    lines.append("PATCH_PREPROCESSING_B64 = 'PATCH_PREPROCESSING_B64_PLACEHOLDER'")
    lines.append("PATCH_BLENDING_B64 = 'PATCH_BLENDING_B64_PLACEHOLDER'")
    lines.append("PATCH_FACE_PARSING_B64 = 'PATCH_FACE_PARSING_B64_PLACEHOLDER'")
    lines.append("import base64 as _b64")
    lines.append("(MT_DIR / 'musetalk' / 'utils' / 'preprocessing.py').write_bytes(_b64.b64decode(PATCH_PREPROCESSING_B64))")
    lines.append("(MT_DIR / 'musetalk' / 'utils' / 'blending.py').write_bytes(_b64.b64decode(PATCH_BLENDING_B64))")
    lines.append("(MT_DIR / 'musetalk' / 'utils' / 'face_parsing' / '__init__.py').write_bytes(_b64.b64decode(PATCH_FACE_PARSING_B64))")
    lines.append("log('MuseTalk modules patched with MediaPipe FaceMesh')")
    lines.append('')
    lines.append('# Download MuseTalk v1.5 weights via huggingface_hub')
    lines.append("MT_MODELS = MT_DIR / 'models' / 'musetalkV15'")
    lines.append("MT_MODELS.mkdir(parents=True, exist_ok=True)")
    lines.append("from huggingface_hub import hf_hub_download")
    lines.append("MT_WEIGHTS = [")
    lines.append("    ('TMElyralab/MuseTalk', 'musetalkV15/musetalk.json', str(MT_MODELS / 'musetalk.json')),")
    lines.append("    ('TMElyralab/MuseTalk', 'musetalkV15/unet.pth', str(MT_MODELS / 'unet.pth')),")
    lines.append("]")
    lines.append("for repo_id, filename, local_path in MT_WEIGHTS:")
    lines.append("    if Path(local_path).exists():")
    lines.append("        log('Already have ' + filename)")
    lines.append("        continue")
    lines.append("    log('Downloading ' + filename + '...')")
    lines.append("    hf_hub_download(repo_id=repo_id, filename=filename, local_dir=str(MT_DIR / 'models'), local_dir_use_symlinks=False)")
    lines.append('')
    lines.append('# Download SD VAE')
    lines.append("SD_VAE = MT_DIR / 'models' / 'sd-vae'")
    lines.append("SD_VAE.mkdir(parents=True, exist_ok=True)")
    lines.append("for fname in ['config.json']:")
    lines.append("    dest = SD_VAE / fname")
    lines.append("    if dest.exists():")
    lines.append("        log('Already have sd-vae/' + fname)")
    lines.append("        continue")
    lines.append("    log('Downloading sd-vae/' + fname + '...')")
    lines.append("    hf_hub_download(repo_id='stabilityai/sd-vae-ft-mse', filename=fname, local_dir=str(SD_VAE), local_dir_use_symlinks=False)")
    lines.append("vae_weights_downloaded = False")
    lines.append("for fname in ['diffusion_pytorch_model.safetensors', 'diffusion_pytorch_model.bin']:")
    lines.append("    dest = SD_VAE / fname")
    lines.append("    if dest.exists():")
    lines.append("        log('Already have sd-vae/' + fname)")
    lines.append("        vae_weights_downloaded = True")
    lines.append("        break")
    lines.append("    log('Downloading sd-vae/' + fname + '...')")
    lines.append("    try:")
    lines.append("        hf_hub_download(repo_id='stabilityai/sd-vae-ft-mse', filename=fname, local_dir=str(SD_VAE), local_dir_use_symlinks=False)")
    lines.append("        vae_weights_downloaded = True")
    lines.append("        break")
    lines.append("    except Exception as e:")
    lines.append("        log('Failed to download ' + fname + ': ' + str(e))")
    lines.append("if not vae_weights_downloaded:")
    lines.append("    raise RuntimeError('Could not download SD VAE weights in any format')")
    lines.append("WHISPER = MT_DIR / 'models' / 'whisper'")
    lines.append("WHISPER.mkdir(parents=True, exist_ok=True)")
    lines.append("for fname in ['config.json', 'pytorch_model.bin', 'preprocessor_config.json', 'tokenizer.json', 'vocab.json', 'merges.txt', 'special_tokens_map.json', 'tokenizer_config.json']:")
    lines.append("    dest = WHISPER / fname")
    lines.append("    if dest.exists():")
    lines.append("        log('Already have whisper/' + fname)")
    lines.append("        continue")
    lines.append("    log('Downloading whisper/' + fname + '...')")
    lines.append("    subprocess.check_call(['curl', '-L', '-o', str(dest), 'https://huggingface.co/openai/whisper-tiny/resolve/main/' + fname], timeout=600)")
    lines.append('')
    lines.append("log('All MuseTalk v1.5 weights downloaded')")
    lines.append('')
    lines.append('# Install dependencies')
    lines.append("log('Installing MuseTalk dependencies...')")
    lines.append("subprocess.run(['apt-get', 'update', '-qq'], capture_output=True, timeout=120)")
    lines.append("subprocess.run(['apt-get', 'install', '-y', '-qq', 'ffmpeg'], capture_output=True, timeout=180)")
    lines.append("subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'opencv-python-headless', 'decord', 'tqdm', 'omegaconf', 'transformers', 'huggingface_hub'], timeout=300)")
    lines.append("subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'mediapipe'], timeout=300)")
    lines.append("log('Dependencies installed')")
    lines.append('')
    lines.append('# Run lip-sync')
    lines.append(f"scene_out = OUT_DIR / {scene_var}")
    lines.append(f"{scene_var}_out = scene_out")
    lines.append(f"{scene_var}_out.mkdir(parents=True, exist_ok=True)")
    lines.append('')
    lines.append(f"inf_cfg = {scene_var}_out / 'inference_config.yaml'")
    lines.append(f"cfg_text = 'task_0:\\n  video_path: ' + repr(str(mp4_path)) + '\\n  audio_path: ' + repr(str(OUT_DIR / {wav_var})) + '\\n  bbox_shift: 0\\n'")
    lines.append(f"inf_cfg.write_text(cfg_text, encoding='utf-8')")
    lines.append('')
    lines.append("inf_cmd = [")
    lines.append("    sys.executable, '-m', 'scripts.inference',")
    lines.append("    '--inference_config', str(inf_cfg),")
    lines.append("    '--unet_model_path', str(MT_MODELS / 'unet.pth'),")
    lines.append("    '--unet_config', str(MT_MODELS / 'musetalk.json'),")
    lines.append("    '--version', 'v15',")
    lines.append("    '--vae_type', 'sd-vae',")
    lines.append("    '--whisper_dir', str(WHISPER),")
    lines.append("    '--result_dir', str(OUT_DIR),")
    lines.append("    '--fps', '16',")
    lines.append("    '--batch_size', '8',")
    lines.append("    '--use_float16',")
    lines.append(f"    '--output_vid_name', {scene_var} + '_synced.mp4',")
    lines.append("]")
    lines.append("t0 = time.time()")
    lines.append("try:")
    lines.append("    p = subprocess.run(inf_cmd, capture_output=True, text=True, timeout=900, cwd=str(MT_DIR))")
    lines.append("    gen_s = time.time() - t0")
    lines.append(f"    if p.returncode != 0:")
    lines.append(f"        log({scene_var} + ' FAILED: ' + p.stderr[-2000:])")
    lines.append(f"        raise RuntimeError({scene_var} + ' lip-sync failed')")
    lines.append(f"    # Find PNG frames written by MuseTalk (writes to OUT_DIR/v15/<scene>/00000001.png)")
    lines.append(f"    png_frames = sorted(OUT_DIR.rglob('*.png'), key=lambda p: int(p.stem))")
    lines.append(f"    log({scene_var} + ' PNG frames found (all): ' + str(len(png_frames)))")
    lines.append(f"    if not png_frames:")
    lines.append(f"        # Also search for any output files at all")
    lines.append(f"        all_out = list(OUT_DIR.rglob('*'))")
    lines.append(f"        log({scene_var} + ' total output files: ' + str(len(all_out)))")
    lines.append(f"        for f in all_out[:30]:")
    lines.append(f"            log({scene_var} + '  file: ' + str(f.relative_to(OUT_DIR)) + ' (' + str(f.stat().st_size) + ' bytes)')")
    lines.append(f"        raise RuntimeError({scene_var} + ': no PNG frames found')")
    lines.append(f"    # Determine output frame dir")
    lines.append(f"    frame_dir = png_frames[0].parent")
    lines.append(f"    log({scene_var} + ' frame dir: ' + str(frame_dir) + ' (' + str(len(png_frames)) + ' frames)')")
    lines.append(f"    # Assemble PNG frames into MP4 using ffmpeg")
    lines.append(f"    ffmpeg_out = OUT_DIR / ({scene_var} + '_synced.mp4')")
    lines.append(f"    ffmpeg_cmd = [")
    lines.append(f"        'ffmpeg', '-y',")
    lines.append(f"        '-framerate', '16',")
    lines.append(f"        '-start_number', '1',")
    lines.append(f"        '-i', str(frame_dir / '%08d.png'),")
    lines.append(f"        '-c:v', 'libx264',")
    lines.append(f"        '-pix_fmt', 'yuv420p',")
    lines.append(f"        '-crf', '18',")
    lines.append(f"        str(ffmpeg_out),")
    lines.append(f"    ]")
    lines.append(f"    log({scene_var} + ' running ffmpeg to assemble MP4...')")
    lines.append(f"    pf = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=120)")
    lines.append(f"    if pf.returncode != 0:")
    lines.append(f"        log({scene_var} + ' ffmpeg FAILED: ' + pf.stderr[-2000:])")
    lines.append(f"        raise RuntimeError({scene_var} + ' ffmpeg assembly failed')")
    lines.append(f"    log({scene_var} + ' ffmpeg assembled MP4: ' + ffmpeg_out.name + ' (' + str(ffmpeg_out.stat().st_size) + ' bytes)')")
    lines.append(f"    vsha = hashlib.sha256(ffmpeg_out.read_bytes()).hexdigest()")
    lines.append(f"    log({scene_var} + ' output sha256: ' + vsha[:16])")
    lines.append("except subprocess.TimeoutExpired:")
    lines.append("    gen_s = time.time() - t0")
    lines.append(f"    log({scene_var} + ': TIMEOUT after ' + str(round(gen_s, 0)) + 's')")
    lines.append(f"    raise RuntimeError({scene_var} + ' lip-sync timed out')")
    lines.append('')
    lines.append("master = {")
    lines.append(f"    'kernel': '{kernel_slug}',")
    lines.append(f"    'engine': 'TMElyralab/MuseTalk-v1.5 (MIT)',")
    lines.append(f"    'scene': '{scene_val}',")
    lines.append(f"    'mp4': '{mp4_val}',")
    lines.append(f"    'wav': '{wav_val}',")
    lines.append("    'gen_seconds': round(gen_s, 1),")
    lines.append("    'total_seconds': round(time.time() - T_START, 1),")
    lines.append("}")
    lines.append("(OUT_DIR / 'musetalk_manifest.json').write_text(json.dumps(master, indent=2), encoding='utf-8')")
    lines.append("log('LIP-SYNC DONE')")

    # Replace base64 placeholders only
    cell_text = '\n'.join(lines)
    cell_text = cell_text.replace('WAV_B64_PLACEHOLDER', wav_b64)
    cell_text = cell_text.replace('PATCH_PREPROCESSING_B64_PLACEHOLDER', patch_preprocessing_b64)
    cell_text = cell_text.replace('PATCH_BLENDING_B64_PLACEHOLDER', patch_blending_b64)
    cell_text = cell_text.replace('PATCH_FACE_PARSING_B64_PLACEHOLDER', patch_face_parsing_b64)

    md_lines = [
        f'# NEXUS Cinema Drama — MuseTalk v1.5 Neural Lip-Sync: {scene_val}',
        '',
        '- Engine: MuseTalk v1.5 (MIT license) + MediaPipe FaceMesh (Apache-2.0)',
        '- Single speaker lip-sync',
        f'- Shot: {mp4_val}',
        f'- Audio: {wav_val}',
    ]

    nb = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": [l + '\n' for l in md_lines]},
            {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": [l + '\n' for l in cell_text.split('\n')]},
        ],
    }

    return nb

# Build scene3a_meera kernel
nb3a = build_musetalk_notebook(
    scene_var='SCENE_NAME_3A', scene_val='scene3a_meera',
    mp4_var='MP4_NAME_3A', mp4_val='scene3a_meera_closeup.mp4',
    wav_var='WAV_NAME_3A', wav_val='line3_meera_you_havent_answered.wav',
    wav_b64=meera_b64,
    kernel_slug='nexus-cinema-drama-musetalk-scene3a',
    kernel_title='nexus-cinema-drama-musetalk-scene3a'
)

pkg_dir_3a = Path('C:/Users/navee/AppData/Local/Temp/kilo/kernel_musetalk/scene3a_meera')
pkg_dir_3a.mkdir(parents=True, exist_ok=True)
nb_path_3a = pkg_dir_3a / 'nexus-cinema-drama-musetalk-scene3a.ipynb'
nb_path_3a.write_text(json.dumps(nb3a, indent=2), encoding='utf-8')
print(f'Notebook written: {nb_path_3a}')
print(f'Notebook size: {nb_path_3a.stat().st_size / 1024:.1f} KB')

# Build scene3b_adi kernel
nb3b = build_musetalk_notebook(
    scene_var='SCENE_NAME_3B', scene_val='scene3b_adi',
    mp4_var='MP4_NAME_3B', mp4_val='scene3b_adi_closeup.mp4',
    wav_var='WAV_NAME_3B', wav_val='line5_adi_because_i_dont_know.wav',
    wav_b64=adi_b64,
    kernel_slug='nexus-cinema-drama-musetalk-scene3b',
    kernel_title='nexus-cinema-drama-musetalk-scene3b'
)

pkg_dir_3b = Path('C:/Users/navee/AppData/Local/Temp/kilo/kernel_musetalk/scene3b_adi')
pkg_dir_3b.mkdir(parents=True, exist_ok=True)
nb_path_3b = pkg_dir_3b / 'nexus-cinema-drama-musetalk-scene3b.ipynb'
nb_path_3b.write_text(json.dumps(nb3b, indent=2), encoding='utf-8')
print(f'Notebook written: {nb_path_3b}')
print(f'Notebook size: {nb_path_3b.stat().st_size / 1024:.1f} KB')
