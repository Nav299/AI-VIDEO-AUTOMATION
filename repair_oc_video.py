import subprocess
from pathlib import Path

ep_dir = Path('storage/multi_channel/origins_uncovered/ep_01')

# Original norm clip durations
orig_durations = {}
for i in range(1, 10):
    f = ep_dir / f'norm_{i:02d}_1080x1920.mp4'
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(f)], capture_output=True, text=True)
    orig_durations[i] = float(result.stdout.strip())

repair_dur = 5.0625

# Stretch repair clips to match original durations
for scene_num in [1, 6, 7]:
    repair_clip = ep_dir / f'oc_clip_{scene_num:02d}.mp4'
    target_dur = orig_durations[scene_num]
    stretch_factor = target_dur / repair_dur
    
    output_clip = ep_dir / f'norm_{scene_num:02d}_repaired_1080x1920.mp4'
    
    cmd = [
        'ffmpeg', '-y',
        '-i', str(repair_clip),
        '-vf', f'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setpts={stretch_factor}*PTS',
        '-r', '24',
        '-an',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        str(output_clip)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        dur_result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(output_clip)], capture_output=True, text=True)
        print(f'Scene {scene_num}: stretched to {dur_result.stdout.strip()}s (target: {target_dur}s, factor: {stretch_factor:.3f})')
    else:
        print(f'Scene {scene_num}: FAILED - {result.stderr[:200]}')

# For non-repaired scenes, copy norm clips
for scene_num in [2, 3, 4, 5, 8, 9]:
    src = ep_dir / f'norm_{scene_num:02d}_1080x1920.mp4'
    dst = ep_dir / f'norm_{scene_num:02d}_repaired_1080x1920.mp4'
    import shutil
    shutil.copy2(src, dst)
    print(f'Scene {scene_num}: copied original norm clip')

# Use filter_complex to concat
inputs = ' '.join([f'-i {ep_dir / f"norm_{i:02d}_repaired_1080x1920.mp4"}' for i in range(1, 10)])
filter_complex = '[0:v][1:v][2:v][3:v][4:v][5:v][6:v][7:v][8:v]concat=n=9:v=1:a=0[outv]'
video_out = ep_dir / 'pilot_master_repaired_1080x1920.mp4'

cmd = f'ffmpeg -y {inputs} -filter_complex "{filter_complex}" -map "[outv]" -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -r 24 {video_out}'
print('Running concat...')
result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
if result.returncode == 0:
    dur_result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(video_out)], capture_output=True, text=True)
    print(f'Video concatenated: {dur_result.stdout.strip()}s')
else:
    print(f'Concat failed: {result.stderr[:500]}')

# Combine with audio
audio_in = ep_dir / 'mixed_master.wav'
final_out = ep_dir / 'pilot_master_repaired_final_1080x1920.mp4'
cmd = ['ffmpeg', '-y', '-i', str(video_out), '-i', str(audio_in), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-map', '0:v:0', '-map', '1:a:0', '-shortest', str(final_out)]
result = subprocess.run(cmd, capture_output=True, text=True)
if result.returncode == 0:
    dur_result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(final_out)], capture_output=True, text=True)
    print(f'Final video: {dur_result.stdout.strip()}s')
else:
    print(f'Final combine failed: {result.stderr[:500]}')