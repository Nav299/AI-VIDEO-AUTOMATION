import subprocess
from pathlib import Path

ep_dir = Path('storage/multi_channel/wildheart_stories/ep_01')

# Original norm clip durations
orig_durations = {
    1: 8.125,
    2: 7.041667,
    3: 7.333333,
    4: 6.958333,
    5: 6.666667,
    6: 8.041667,
    7: 8.416667,
    8: 6.416667,
    9: 6.708333,
}

# Repair clips (all 5.0625s)
repair_dur = 5.0625

# Stretch repair clips to match original durations
for scene_num in [3, 5, 6, 7, 8, 9]:
    repair_clip = ep_dir / f'wh_clip_{scene_num:02d}.mp4'
    target_dur = orig_durations[scene_num]
    stretch_factor = target_dur / repair_dur
    
    output_clip = ep_dir / f'norm_{scene_num:02d}_repaired_1080x1920.mp4'
    
    # Upscale to 1080x1920 and stretch duration
    cmd = [
        'ffmpeg', '-y',
        '-i', str(repair_clip),
        '-vf', f'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setpts={stretch_factor}*PTS',
        '-r', '30',  # output 30fps
        '-an',  # no audio
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        str(output_clip)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        # Verify duration
        dur_result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(output_clip)], capture_output=True, text=True)
        print(f'Scene {scene_num}: stretched to {dur_result.stdout.strip()}s (target: {target_dur}s, factor: {stretch_factor:.3f})')
    else:
        print(f'Scene {scene_num}: FAILED - {result.stderr[:200]}')

# For non-repaired scenes, copy norm clips
for scene_num in [1, 2, 4]:
    src = ep_dir / f'norm_{scene_num:02d}_1080x1920.mp4'
    dst = ep_dir / f'norm_{scene_num:02d}_repaired_1080x1920.mp4'
    import shutil
    shutil.copy2(src, dst)
    print(f'Scene {scene_num}: copied original norm clip')

# Create new concat file
concat_file = ep_dir / 'v_concat_repaired.txt'
with open(concat_file, 'w') as f:
    for i in range(1, 10):
        f.write(f"file '{ep_dir / f'norm_{i:02d}_repaired_1080x1920.mp4'}'\n")

print(f'\nConcat file written to {concat_file}')

# Concatenate video
video_out = ep_dir / 'pilot_master_repaired_1080x1920.mp4'
cmd = [
    'ffmpeg', '-y',
    '-f', 'concat', '-safe', '0',
    '-i', str(concat_file),
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
    '-pix_fmt', 'yuv420p',
    str(video_out)
]
result = subprocess.run(cmd, capture_output=True, text=True)
if result.returncode == 0:
    dur_result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(video_out)], capture_output=True, text=True)
    print(f'\nVideo concatenated: {dur_result.stdout.strip()}s')
else:
    print(f'Concat failed: {result.stderr[:500]}')

# Now combine with mixed_master.wav
audio_in = ep_dir / 'mixed_master.wav'
final_out = ep_dir / 'pilot_master_repaired_final_1080x1920.mp4'
cmd = [
    'ffmpeg', '-y',
    '-i', str(video_out),
    '-i', str(audio_in),
    '-c:v', 'copy',
    '-c:a', 'aac', '-b:a', '192k',
    '-map', '0:v:0',
    '-map', '1:a:0',
    '-shortest',
    str(final_out)
]
result = subprocess.run(cmd, capture_output=True, text=True)
if result.returncode == 0:
    dur_result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(final_out)], capture_output=True, text=True)
    print(f'Final video: {dur_result.stdout.strip()}s')
else:
    print(f'Final combine failed: {result.stderr[:500]}')