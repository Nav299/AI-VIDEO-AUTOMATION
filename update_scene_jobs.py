import json
from pathlib import Path

scene_jobs_path = Path('storage/multi_channel/origins_uncovered/ep_02/scene_jobs.json')
with open(scene_jobs_path, 'r') as f:
    scene_jobs = json.load(f)

for sj in scene_jobs:
    idx = sj['scene_index']
    sj['status'] = 'CLIP_READY'
    sj['clip_path'] = f'storage/multi_channel/origins_uncovered/ep_02/clip_scene_{idx:02d}.mp4'

with open(scene_jobs_path, 'w') as f:
    json.dump(scene_jobs, f, indent=2)

print('Updated scene_jobs.json')
for sj in scene_jobs:
    print(f"  Scene {sj['scene_index']}: {sj['status']} -> {sj['clip_path']}")