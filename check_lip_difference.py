import os, subprocess
import numpy as np
from PIL import Image

RAW = r'C:\Users\navee\Desktop\scene2a_meera.mp4'
SYNC = r'C:\Users\navee\Desktop\scene2a_meera_synced_audio.mp4'
TMP = r'C:\Users\navee\AppData\Local\Temp\kilo\diff_verify'
os.makedirs(TMP, exist_ok=True)


def extract(src, idx, dst):
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', src,
                    '-vf', f'select=eq(n\\,{idx})', '-frames:v', '1', dst], check=True)


def arr(p):
    return np.asarray(Image.open(p).convert('RGB'), dtype=np.int16)


def stats(name, a, b):
    d = np.abs(a - b)
    print(f'\n{name}')
    print(f'  mean abs diff: {d.mean():.3f}/255')
    print(f'  p50/p90/p99/max: {np.percentile(d,50):.1f}/{np.percentile(d,90):.1f}/{np.percentile(d,99):.1f}/{d.max():.0f}')
    print(f'  pixels >20: {(d>20).mean()*100:.3f}%  >40: {(d>40).mean()*100:.4f}%')
    # top 1% mean
    flat = d.ravel()
    k = max(1, int(flat.size * 0.01))
    print(f'  mean of top 1% diff pixels: {np.partition(flat, -k)[-k:].mean():.1f}')


# control: re-encode raw with crf 18, same settings
control = os.path.join(TMP, 'raw_crf18.mp4')
subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', RAW,
                '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', control], check=True)
for idx in [0, 20, 40, 60, 80]:
    rp = os.path.join(TMP, f'raw_{idx:03d}.png')
    sp = os.path.join(TMP, f'sync_{idx:03d}.png')
    cp = os.path.join(TMP, f'ctrl_{idx:03d}.png')
    extract(RAW, idx, rp)
    extract(SYNC, idx, sp)
    extract(control, idx, cp)
    a, b, c = arr(rp), arr(sp), arr(cp)
    stats(f'frame {idx}: raw vs synced', a, b)
    stats(f'frame {idx}: raw vs crf18 control', a, c)
