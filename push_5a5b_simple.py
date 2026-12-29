import json
from pathlib import Path
from kaggle.api.kaggle_api_extended import KaggleApi

api = KaggleApi()
api.authenticate()

jobs = [
    ('scene5a_two_shot_reveal', 'nexus-cinema-scene5a'),
    ('scene5b_adi_brush', 'nexus-cinema-scene5b'),
]

for slug, simple in jobs:
    d = Path('C:/Users/navee/AppData/Local/Temp/kilo/kernel_single') / slug
    nb_name = f'nexus-cinema-drama-wan22-{slug}.ipynb'
    meta = {
        'language': 'python',
        'kernel_type': 'notebook',
        'id': f'naveen321nrom/{simple}',
        'title': simple,
        'code_source': 'notebook',
        'enable_gpu': True,
        'enable_internet': True,
        'gpu_type': 'all',
        'dataset_sources': [
            'naveen321nrom/nexus-cinema-drama-starts-v1',
            'naveen321nrom/nexus-cinema-drama-new-starts-v1',
        ],
        'kernel_sources': [],
        'code_file': nb_name,
    }
    (d / 'kernel-metadata.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print('pushing', simple, flush=True)
    api.kernels_push(str(d))
    print('pushed', simple, flush=True)