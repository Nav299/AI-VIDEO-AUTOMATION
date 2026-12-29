import json, os, subprocess, sys
import numpy as np
from PIL import Image

BASE = r'C:\Users\navee\Desktop\NEXUS-AI-STUDIO'
RAW2A = r'C:\Users\navee\Desktop\scene2a_meera.mp4'
SYNC2A = r'C:\Users\navee\Desktop\scene2a_meera_synced_audio.mp4'
RAW2B = r'C:\Users\navee\Desktop\scene2b_adi.mp4'
SYNC2B = r'C:\Users\navee\Desktop\scene2b_adi_synced_audio.mp4'
MT_DIR = r'C:\Users\navee\AppData\Local\Temp\kilo\musetalk_download\nexus_outputs\v15'
MT_A = os.path.join(MT_DIR, 'nexus_cinema_drama_00002_')
MT_B = os.path.join(MT_DIR, 'nexus_cinema_drama_00003_')
LOG = os.path.join(BASE, 'storage/upgrade_evidence/nexus_cinema/drama_15s_v2_srs/nexus_outputs/nexus-cinema-drama-musetalk-v1.log')
TMP = r'C:\Users\navee\AppData\Local\Temp\kilo\cmp_verify'
os.makedirs(TMP, exist_ok=True)


def extract(src, idx, dst):
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', src,
                    '-vf', f'select=eq(n\\,{idx})', '-frames:v', '1', dst], check=True)


def arr(p):
    return np.asarray(Image.open(p).convert('RGB'), dtype=np.float64)


def psnr(x, y):
    mse = np.mean((x - y) ** 2)
    return 99.0 if mse == 0 else 10 * np.log10(255 * 255 / mse)


def compare_pair(name, raw, sync, mt_dir):
    print(f'\n=== {name} ===')
    vals = {'raw_sync': [], 'raw_mt': [], 'sync_mt': []}
    for idx in [0, 20, 40, 60, 80]:
        rp = os.path.join(TMP, f'{name}_raw_{idx:03d}.png')
        sp = os.path.join(TMP, f'{name}_sync_{idx:03d}.png')
        mp = os.path.join(mt_dir, f'{idx:08d}.png')
        extract(raw, idx, rp)
        extract(sync, idx, sp)
        a, b, c = arr(rp), arr(sp), arr(mp)
        vals['raw_sync'].append(psnr(a, b))
        vals['raw_mt'].append(psnr(a, c))
        vals['sync_mt'].append(psnr(b, c))
        print(f'frame {idx:02d}: raw/sync {psnr(a,b):6.2f} dB | raw/musetalk {psnr(a,c):6.2f} dB | sync/musetalk {psnr(b,c):6.2f} dB')
    for k, v in vals.items():
        print(f'{k}: mean {np.mean(v):.2f} dB, min {np.min(v):.2f}, max {np.max(v):.2f}')


compare_pair('2a', RAW2A, SYNC2A, MT_A)
compare_pair('2b', RAW2B, SYNC2B, MT_B)

print('\n=== MuseTalk log summary ===')
if os.path.exists(LOG):
    counts = {}
    interesting = []
    with open(LOG, encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line.startswith('{'):
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            d = o.get('data', '')
            if o.get('stream_name') == 'stdout':
                interesting.append('OUT: ' + d)
            else:
                interesting.append('ERR: ' + d)
    txt = '\n'.join(interesting)
    with open(r'C:\Users\navee\Desktop\musetalk_log_extracted.txt', 'w', encoding='utf-8') as f:
        f.write(txt)
    for kw in ['MuseTalk', 'output', 'writing', 'frame', 'lip', 'success', 'error', 'complete', 'saved', 'video', '81']:
        n = txt.lower().count(kw.lower())
        print(f'keyword {kw!r}: {n}')
    print('\nFirst 60 non-boilerplate lines:')
    shown = 0
    for ln in interesting:
        if any(s in ln for s in ['MuseTalk', 'output', 'Writing', 'writing', 'frame', 'lip', 'success', 'error', 'complete', 'saved', 'video']):
            print(ln[:500])
            shown += 1
            if shown >= 60:
                break
else:
    print('LOG NOT FOUND:', LOG)

print('\n=== File inventory ===')
for p in [RAW2A, SYNC2A, RAW2B, SYNC2B, LOG]:
    print(('OK ' if os.path.exists(p) else 'MISSING ') + p)
