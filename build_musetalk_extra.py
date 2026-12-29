import importlib.util, json, base64
from pathlib import Path
from kaggle.api.kaggle_api_extended import KaggleApi

BASE = Path('C:/Users/navee/Desktop/NEXUS-AI-STUDIO')
spec = importlib.util.spec_from_file_location('b', str(BASE / 'build_musetalk_new_shots.py'))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

line4_b64 = base64.b64encode(Path('C:/Users/navee/Desktop/dialogue/line4_meera_just_tell_truth.wav').read_bytes()).decode('ascii')

jobs = [
    dict(scene_var='SCENE_NAME_2A', scene_val='scene2a_two_shot',
         mp4_var='MP4_NAME_2A', mp4_val='scene2a_two_shot.mp4',
         wav_var='WAV_NAME_2A', wav_val='line3_meera_you_havent_answered.wav',
         wav_b64=b.meera_b64,
         kernel_slug='nexus-cinema-drama-musetalk-scene2a',
         kernel_title='nexus-cinema-drama-musetalk-scene2a'),
    dict(scene_var='SCENE_NAME_3A2', scene_val='scene3a_meera',
         mp4_var='MP4_NAME_3A2', mp4_val='scene3a_meera_closeup.mp4',
         wav_var='WAV_NAME_3A2', wav_val='line4_meera_just_tell_truth.wav',
         wav_b64=line4_b64,
         kernel_slug='nexus-cinema-drama-musetalk-scene3a-line4',
         kernel_title='nexus-cinema-drama-musetalk-scene3a-line4'),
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
        "dataset_sources": ["naveen321nrom/nexus-cinema-drama-wan22-shots-v1"],
        "kernel_sources": [],
        "code_file": nb_path.name,
    }
    (pkg / 'kernel-metadata.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print('pushing', j['kernel_slug'], 'size', nb_path.stat().st_size, flush=True)
    api.kernels_push(str(pkg))
    print('pushed', j['kernel_slug'], flush=True)