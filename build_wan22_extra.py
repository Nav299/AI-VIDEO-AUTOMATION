import json, re
from pathlib import Path
from kaggle.api.kaggle_api_extended import KaggleApi

SRC = Path('C:/Users/navee/AppData/Local/Temp/kilo/kernel_single/scene2a_two_shot/nexus-cinema-drama-wan22-scene2a.ipynb')
nb = json.loads(SRC.read_text())
cell3 = nb['cells'][3]
src = ''.join(cell3['source'])

shots_def = {
    'scene4a_meera_shock': dict(
        start_file='meera_mcu_start.png', seed=8404,
        prompt='Cinematic medium close-up of the young Indian woman in the rust-orange kurta and cream dupatta, three-quarter angle to camera, in a sunlit Indian college courtyard with stone arches and trees behind her. She freezes in quiet shock, lips slightly parted, expression trembling, slow blink, subtle breathing, natural micro-movement. Golden-hour backlight, shallow depth of field, steady camera, photorealistic, consistent face and clothing, no camera shake.'),
    'scene4b_adi_regret': dict(
        start_file='adi_mcu_start.png', seed=8405,
        prompt='Cinematic medium close-up of the young Indian man in the cream button-up shirt with rolled sleeves and dark trousers, three-quarter angle to camera, in a sunlit Indian college courtyard with stone arches and trees behind him. He turns his gaze away and looks down with suppressed regret, jaw tight, subtle breathing, natural micro-movement. Golden-hour backlight, shallow depth of field, steady camera, photorealistic, consistent face and clothing, no camera shake.'),
    'scene5a_two_shot_reveal': dict(
        start_file='two_shot_start.png', seed=8406,
        prompt='Cinematic medium two-shot in a sunlit Indian college courtyard. The young Indian woman in the rust-orange kurta and cream dupatta and the young Indian man in the cream button-up shirt stand chest-up at a three-quarter angle, both faces visible. Meera reaches out toward Adi, almost touches his sleeve, then pulls her hand back with a quiet, hopeful expression. Adi watches her, guarded and thoughtful. Natural blinking, subtle head movement, steady camera, photorealistic, consistent faces and clothing, golden-hour backlight.'),
    'scene5b_adi_brush': dict(
        start_file='adi_mcu_start.png', seed=8407,
        prompt='Cinematic medium close-up of the young Indian man in the cream button-up shirt with rolled sleeves, three-quarter angle to camera, in a sunlit Indian college courtyard. He opens his mouth to speak, closes it again, and shakes his head slightly with suppressed regret, subtle breathing, natural micro-movement. Golden-hour backlight, shallow depth of field, steady camera, photorealistic, consistent face and clothing, no camera shake.'),
}

api = KaggleApi()
api.authenticate()

for slug, s in shots_def.items():
    new_cell = (
        "shots = [\n"
        f"    {{'name': '{slug}', 'start_file': '{s['start_file']}', 'seed': {s['seed']},\n"
        f"     'prompt': {s['prompt']!r}}}\n"
        "]\n"
        + src.split(']\n\ndef find_start_image', 1)[1]
        .join(['\n\ndef find_start_image', '']) if False else None
    )
    # simpler: rebuild cell3 fully
    tail = src.split(']\n\ndef find_start_image', 1)[1]
    new_cell3 = (
        "shots = [\n"
        f"    {{'name': '{slug}', 'start_file': '{s['start_file']}', 'seed': {s['seed']},\n"
        f"     'prompt': {s['prompt']!r}}}\n"
        "]\n\ndef find_start_image" + tail
    )
    nb['cells'][3]['source'] = new_cell3

    pkg = Path('C:/Users/navee/AppData/Local/Temp/kilo/kernel_single') / slug
    pkg.mkdir(parents=True, exist_ok=True)
    nb_name = f'nexus-cinema-drama-wan22-{slug}.ipynb'
    (pkg / nb_name).write_text(json.dumps(nb, indent=2), encoding='utf-8')
    meta = {
        "language": "python",
        "kernel_type": "notebook",
        "id": f"naveen321nrom/nexus-cinema-drama-wan22-{slug}",
        "title": f"nexus-cinema-drama-wan22-{slug}",
        "code_source": "notebook",
        "enable_gpu": True,
        "enable_internet": True,
        "gpu_type": "all",
        "dataset_sources": [
            "naveen321nrom/nexus-cinema-drama-starts-v1",
            "naveen321nrom/nexus-cinema-drama-new-starts-v1",
        ],
        "kernel_sources": [],
        "code_file": nb_name,
    }
    (pkg / 'kernel-metadata.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print('pushing', slug, 'size', (pkg / nb_name).stat().st_size, flush=True)
    api.kernels_push(str(pkg))
    print('pushed', slug, flush=True)