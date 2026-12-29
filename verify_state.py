import hashlib, json, os, subprocess
from pathlib import Path

ROOT = Path(r'C:\Users\navee\Desktop\NEXUS-AI-STUDIO')
DESK = Path(r'C:\Users\navee\Desktop')
EVID = ROOT / 'storage/upgrade_evidence/nexus_cinema/drama_15s_v2_srs/nexus_outputs/nexus_outputs'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def probe(p):
    out = subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_entries',
        'format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames',
        '-of', 'json', str(p)
    ], text=True)
    return json.loads(out)


def dur(p):
    try:
        return float(probe(p)['format']['duration'])
    except Exception:
        return None


pairs = [
    ('scene1_encounter.mp4', ROOT / 'storage/upgrade_evidence/nexus_cinema/drama_15s_v2_srs/nexus_outputs/nexus_outputs/scene1_encounter/nexus_cinema_drama_00001_.mp4'),
    ('scene2a_meera.mp4', EVID / 'scene2a_meera/nexus_cinema_drama_00002_.mp4'),
    ('scene2b_adi.mp4', EVID / 'scene2b_adi/nexus_cinema_drama_00003_.mp4'),
    ('scene3_cliffhanger.mp4', EVID / 'scene3_cliffhanger/nexus_cinema_drama_00004_.mp4'),
]
print('=== ORIGINALS vs DESKTOP COPIES ===')
for name, src in pairs:
    dst = DESK / name
    print(f'\n{name}')
    print('  evidence:', src.exists(), src.stat().st_size if src.exists() else '')
    print('  desktop :', dst.exists(), dst.stat().st_size if dst.exists() else '')
    if src.exists() and dst.exists():
        print('  sha match:', sha(src) == sha(dst))
        print('  duration:', dur(dst))

print('\n=== SYNCED DESKTOP FILES ===')
for name in ['scene2a_meera_synced_audio.mp4', 'scene2b_adi_synced_audio.mp4']:
    p = DESK / name
    print(f'\n{name}')
    print('  exists:', p.exists(), 'size:', p.stat().st_size if p.exists() else '')
    if p.exists():
        j = probe(p)
        print('  duration:', j['format']['duration'])
        print('  streams:', [(s.get('codec_type'), s.get('codec_name'), s.get('width'), s.get('height'), s.get('nb_frames')) for s in j.get('streams', [])])

print('\n=== ALL NEXUS MP4s AND DURATIONS ===')
for p in sorted(EVID.rglob('*.mp4')):
    print(f'{dur(p):8.3f}s  {p.stat().st_size:>10}  {p.relative_to(EVID)}')

print('\n=== SEARCH FOR NOTEBOOK OUTPUT NAMES ===')
for base in [ROOT, DESK, Path(r'C:\Users\navee\AppData\Local\Temp\kilo\musetalk_download')]:
    if not base.exists():
        continue
    for pat in ['*scene2a_meera_synced.mp4', '*scene2b_adi_synced.mp4']:
        hits = list(base.rglob(pat))
        for h in hits[:20]:
            print('HIT', h, h.stat().st_size, h.stat().st_mtime)
