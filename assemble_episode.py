import subprocess, sys
from pathlib import Path

CLIPS = [
    r"C:\Users\navee\Desktop\scene1_encounter.mp4",
    r"C:\Users\navee\Desktop\scene2a_meera_genuine.mp4",
    r"C:\Users\navee\Desktop\scene2b_adi_genuine.mp4",
]
OUT = r"C:\Users\navee\Desktop\NEXUS-EPISODE-1-assembly.mp4"

# Concat demuxer: copy each clip to a file list, ffmpeg concat without re-encode
list_file = Path(r"C:\Users\navee\AppData\Local\Temp\kilo\episode_concat.txt")
list_file.parent.mkdir(parents=True, exist_ok=True)
with open(list_file, "w") as f:
    for c in CLIPS:
        f.write(f"file '{c}'\n")

cmd = [
    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
    "-c", "copy", OUT,
]
r = subprocess.run(cmd, capture_output=True, text=True)
print(r.stdout)
print(r.stderr)
if r.returncode != 0:
    sys.exit(r.returncode)

import hashlib, os
sha = hashlib.sha256(open(OUT, "rb").read()).hexdigest()
size = os.path.getsize(OUT)
print(f"Episode: {OUT}")
print(f"Size: {size} bytes, SHA256: {sha}")
