import importlib.util, json, base64
from pathlib import Path
from kaggle.api.kaggle_api_extended import KaggleApi

BASE = Path('C:/Users/navee/Desktop/NEXUS-AI-STUDIO')
spec = importlib.util.spec_from_file_location('b', str(BASE / 'build_musetalk_new_shots.py'))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

def b64(p):
    return base64.b64encode(Path(p).read_bytes()).decode('ascii')

line6 = b64('C:/Users/navee/Desktop/dialogue/line6_meera_what_truth.wav')
line7 = b64('C:/Users/navee/Desktop/dialogue/line7_adi_not_here_not_now.wav')

jobs = [
    dict(scene_var='SCENE_NAME_5A', scene_val='scene5a_two_shot',
         mp4_var='MP4_NAME_5A', mp4_val='scene5a_two_shot_reveal.mp4',
         wav_var='WAV_NAME_5A', wav_val='line6_meera_what_truth.wav',
         wav_b64=line6,
         kernel_slug='nexus-cinema-drama-musetalk-scene5a',
         kernel_title='nexus-cinema-drama-musetalk-scene5a'),
    dict(scene_var='SCENE_NAME_5B', scene_val='scene5b_adi',
         mp4_var='MP4_NAME_5B', mp4_val='scene5b_adi_brush.mp4',
         wav_var='WAV_NAME_5B', wav_val='line7_adi_not_here_not_now.wav',
         wav_b64=line7,
         kernel_slug='nexus-cinema-drama-musetalk-scene5b',
         kernel_title='nexus-cinema-drama-musetalk-scene5b'),
]

api = KaggleApi()
api.authenticate()

for j in jobs:
    nb = b.build_musetalk_notebook(**j)
    pkg = Path('C:/Users/navee/AppData/Local/Temp/kilo/kernel_musetalk') / j['kernel_slug'].split('-')[-1]
    pkg.mkdir(parents=True, exist_ok=True)
    nb_path = pkg / (j['kernel_slug'] + '.ipynb')
    nb_path.write_text(json.dumps(nb, indent=2), encoding='utf-8')
    meta = {
        "language": "python",
        "kernel_type": "notebook",
        "id": f"naveen321nrom/{j['kernel_slug']}",
        "title": j['kernel_title'],
        "code_source": "notebook",
        "enable_gpu": True,
        "enable_internet": True,
        "gpu_type": "all",
        "dataset_sources": ["naveen321nrom/nexus-cinema-drama-wan22-shots-v2"],
        "kernel_sources": [],
        "code_file": nb_path.name,
    }
    (pkg / 'kernel-metadata.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print('pushing', j['kernel_slug'], 'size', nb_path.stat().st_size, flush=True)
    api.kernels_push(str(pkg))
    print('pushed', j['kernel_slug'], flush=True)