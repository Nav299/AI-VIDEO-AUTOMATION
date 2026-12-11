from pathlib import Path
ep_dir = Path('storage/multi_channel/wildheart_stories/ep_01').resolve()
concat_file = ep_dir / 'v_concat_repaired.txt'
with open(concat_file, 'w') as f:
    for i in range(1, 10):
        clip_path = ep_dir / f'norm_{i:02d}_repaired_1080x1920.mp4'
        f.write(f"file '{clip_path.as_posix()}'\n")
print('Concat file written')
with open(concat_file) as f:
    print(f.read())