import json
from pathlib import Path
from kaggle.api.kaggle_api_extended import KaggleApi

api = KaggleApi()
api.authenticate()

for slug in ['scene5a_two_shot_reveal', 'scene5b_adi_brush']:
    d = Path('C:/Users/navee/AppData/Local/Temp/kilo/kernel_single') / slug
    nb_name = f'nexus-cinema-drama-wan22-{slug}.ipynb'
    clean = slug.replace('_', '-')
    meta = {
        'language': 'python',
        'kernel_type': 'notebook',
        'id': f'naveen321nrom/nexus-cinema-drama-wan22-{clean}',
        'title': f'nexus-cinema-drama-wan22-{clean}',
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
    print('pushing', meta['id'], flush=True)
    api.kernels_push(str(d))
    print('pushed', meta['id'], flush=True)