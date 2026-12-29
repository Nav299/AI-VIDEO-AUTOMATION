import subprocess, os, json, hashlib, sys
from pathlib import Path

DESKTOP = Path(r"C:\Users\navee\Desktop")
TEMP = Path(r"C:\Users\navee\AppData\Local\Temp\kilo")
TEMP.mkdir(parents=True, exist_ok=True)
AUDIO = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\upgrade_evidence\nexus_cinema\drama_15s_v1\audio")
DIALOGUE = Path(r"C:\Users\navee\Desktop\dialogue\wan22_outputs")
WAN22 = DESKTOP / "wan22_shots"

# (clip, dialogue wav or None, subtitle text or None)
CLIPS = [
    (DESKTOP / "scene1_encounter.mp4", None, None),
    (DESKTOP / "scene2a_meera_genuine.mp4", AUDIO / "scene2_female_line.wav", "MEERA: Why are you avoiding me?"),
    (DESKTOP / "scene2b_adi_genuine.mp4", AUDIO / "scene2_male_line.wav", "ADI: I'm not avoiding you. I'm busy."),
    (DIALOGUE / "musetalk_scene2a/nexus_outputs/scene2a_two_shot_synced.mp4",
     DIALOGUE.parent / "line3_meera_you_havent_answered.wav", "MEERA: You haven't answered my texts in three days."),
    (DIALOGUE / "musetalk_scene3a_line4/nexus_outputs/scene3a_meera_synced.mp4",
     DIALOGUE.parent / "line4_meera_just_tell_truth.wav", "MEERA: Just tell me the truth. Please."),
    (DIALOGUE / "musetalk_scene3b/nexus_outputs/scene3b_adi_synced.mp4",
     DIALOGUE.parent / "line5_adi_because_i_dont_know.wav", "ADI: Because I don't know how to tell you the truth."),
    (WAN22 / "scene4a_meera_shock.mp4", None, None),
    (WAN22 / "scene4b_adi_regret.mp4", None, None),
    (DIALOGUE / "musetalk_scene5a/nexus_outputs/scene5a_two_shot_synced.mp4",
     DIALOGUE.parent / "line6_meera_what_truth.wav", "MEERA: What truth?"),
    (DIALOGUE / "musetalk_scene5b/nexus_outputs/scene5b_adi_synced.mp4",
     DIALOGUE.parent / "line7_adi_not_here_not_now.wav", "ADI: Not here. Not now."),
    (DESKTOP / "scene3_cliffhanger.mp4", None, None),
]

def dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(p)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())

def main():
    timeline = []
    total = 0.0
    for i, (clip, wav, subs) in enumerate(CLIPS):
        if not clip.exists():
            print("MISSING", clip); sys.exit(1)
        d = dur(clip)
        timeline.append({"index": i, "clip": clip.name, "start": round(total, 3),
                         "duration": round(d, 3), "wav": wav, "subtitle": subs})
        total += d
    print("TIMELINE")
    for t in timeline:
        print(" ", t["index"] + 1, t["clip"], t["start"], t["duration"], t["wav"].name if t["wav"] else "")
    print("TOTAL", round(total, 3))
    if total < 45.0:
        print("RUNTIME BELOW 45s — refusing to finalize"); sys.exit(2)

    concat_list = TEMP / "final_concat_v2.txt"
    with open(concat_list, "w") as f:
        for clip, _, _ in CLIPS:
            f.write(f"file '{clip}'\n")
    intermediate = TEMP / "episode_concat_v2.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
                        "-c", "copy", "-an", str(intermediate)], capture_output=True, text=True)
    if r.returncode != 0:
        print("CONCAT FAILED", r.stderr[-3000:]); sys.exit(1)
    print("concat ok:", dur(intermediate))

    srt_path = TEMP / "nexus_ep01_v2.srt"
    entries = []
    for t in timeline:
        if not t["wav"]:
            continue
        start = t["start"] + 0.5
        entries.append((start, start + dur(t["wav"]), t["subtitle"]))
    def ts(s):
        h = int(s // 3600); m = int((s % 3600) // 60); sec = s % 60
        return f"{h:02d}:{m:02d}:{sec:06.3f}".replace(".", ",")
    with open(srt_path, "w", encoding="utf-8") as f:
        for i, (a, b, text) in enumerate(entries, 1):
            f.write(f"{i}\n{ts(a)} --> {ts(b)}\n{text}\n\n")
    print(srt_path.read_text(encoding="utf-8"))

    amb = AUDIO / "courtyard_ambience_15s.wav"
    score = AUDIO / "drama_score_15s.wav"
    sting = AUDIO / "cliffhanger_sting.wav"
    wavs = [t["wav"] for t in timeline if t["wav"]]
    offsets = [round(t["start"] + 0.5, 3) for t in timeline if t["wav"]]

    fc = []
    fc.append(f"[1:a]aloop=loop=-1:size={int(15.2*48000)},atrim=0:{total:.3f},asetpts=N/SR/TB[amb]")
    fc.append(f"[2:a]volume=0.22,aloop=loop=-1:size={int(15.2*48000)},atrim=0:{total:.3f},asetpts=N/SR/TB[score]")
    for i, (w, off) in enumerate(zip(wavs, offsets), start=3):
        fc.append(f"[{i}:a]adelay={int(off*1000)}|{int(off*1000)},volume=1.0[d{i}]")
    mix_inputs = ["[amb]", "[score]"] + [f"[d{i}]" for i in range(3, 3 + len(wavs))]
    fc.append(f"[8:a]adelay={int((total-2.0)*1000)}|{int((total-2.0)*1000)},volume=1.0[ds]")
    mix_inputs = mix_inputs + ["[ds]"]
    fc.append("".join(mix_inputs) + f"amix=inputs={len(mix_inputs)}:duration=first:normalize=0,apad[aout]")

    fc.append("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[vc]")
    fc.append(f"[vc]subtitles=nexus_ep01_v2.srt:force_style='FontName=Arial,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,MarginV=40'[vout]")

    cmd = ["ffmpeg", "-y"]
    for p in [intermediate, amb, score] + wavs + [sting]:
        cmd += ["-i", str(p)]
    cmd += ["-filter_complex", ";".join(fc),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-t", f"{total:.3f}",
            str(DESKTOP / "NEXUS_CINEMA_EP01_FINAL.mp4")]
    print("Running final encode...")
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(TEMP))
    if r.returncode != 0:
        print("FINAL FAILED", r.stderr[-4000:]); sys.exit(1)
    out = DESKTOP / "NEXUS_CINEMA_EP01_FINAL.mp4"
    print("FINAL OK:", out)
    print("duration:", dur(out))
    print("size:", os.path.getsize(out))
    print("sha256:", hashlib.sha256(out.read_bytes()).hexdigest())

if __name__ == "__main__":
    main()