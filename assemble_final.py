import subprocess, sys, os
from pathlib import Path

# NEXUS Cinema Episode 1 - Final Assembly
# Usage: python assemble_final.py

DESKTOP = Path(r"C:\Users\navee\Desktop")
TEMP = Path(r"C:\Users\navee\AppData\Local\Temp\kilo")
TEMP.mkdir(parents=True, exist_ok=True)

# Existing verified clips (already on desktop)
EXISTING_CLIPS = [
    DESKTOP / "scene1_encounter.mp4",
    DESKTOP / "scene2a_meera_genuine.mp4",
    DESKTOP / "scene2b_adi_genuine.mp4",
    DESKTOP / "scene3_cliffhanger.mp4",
]

# New clips from Wan2.2 kernel (will be on desktop after download)
NEW_CLIPS = [
    DESKTOP / "scene2a_two_shot.mp4",
    DESKTOP / "scene3a_meera_closeup.mp4",
    DESKTOP / "scene3b_adi_closeup.mp4",
    DESKTOP / "scene4a_meera_shock.mp4",
    DESKTOP / "scene4b_adi_regret.mp4",
    DESKTOP / "scene5a_two_shot_reveal.mp4",
    DESKTOP / "scene5b_adi_brush.mp4",
]

# Audio assets
AUDIO_DIR = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\upgrade_evidence\nexus_cinema\drama_15s_v1\audio")
FEMALE_LINE = AUDIO_DIR / "scene2_female_line.wav"   # Meera line 1 (1.595s)
MALE_LINE = AUDIO_DIR / "scene2_male_line.wav"       # Adi line 2 (2.633s)
AMBIENCE = AUDIO_DIR / "courtyard_ambience_15s.wav"
SCORE = AUDIO_DIR / "drama_score_15s.wav"
STING = AUDIO_DIR / "cliffhanger_sting.wav"

# New dialogue WAVs (need to be generated via Kokoro-82M on Kaggle)
NEW_DIALOGUE_DIR = DESKTOP / "dialogue"
NEW_DIALOGUE_FILES = {
    "line3_meera": NEW_DIALOGUE_DIR / "line3_meera_you_havent_answered.wav",   # "You haven't answered my texts in three days."
    "line4_meera": NEW_DIALOGUE_DIR / "line4_meera_just_tell_truth.wav",       # "Just tell me the truth. Please."
    "line5_adi":   NEW_DIALOGUE_DIR / "line5_adi_because_i_dont_know.wav",     # "Because I don't know how to tell you the truth."
    "line6_meera": NEW_DIALOGUE_DIR / "line6_meera_what_truth.wav",            # "What truth?" (whisper)
    "line7_adi":   NEW_DIALOGUE_DIR / "line7_adi_not_here_not_now.wav",        # "Not here. Not now."
}

def build_clip_list():
    """Build ordered clip list for final episode assembly."""
    clips = []
    # Beat 1: 1.1 encounter + 1.2 meera (existing)
    clips.append(EXISTING_CLIPS[0])  # scene1_encounter
    clips.append(EXISTING_CLIPS[1])  # scene2a_meera_genuine
    # Beat 2: 2.1 adi (existing) + 2.2 two-shot (new)
    clips.append(EXISTING_CLIPS[2])  # scene2b_adi_genuine
    clips.append(NEW_CLIPS[0])       # scene2a_two_shot
    # Beat 3: 3.1 meera (new) + 3.2 adi (new)
    clips.append(NEW_CLIPS[1])       # scene3a_meera_closeup
    clips.append(NEW_CLIPS[2])       # scene3b_adi_closeup
    # Beat 4: 4.1 meera (new) + 4.2 adi (new)
    clips.append(NEW_CLIPS[3])       # scene4a_meera_shock
    clips.append(NEW_CLIPS[4])       # scene4b_adi_regret
    # Beat 5: 5.1 two-shot (new) + 5.2 adi (new)
    clips.append(NEW_CLIPS[5])       # scene5a_two_shot_reveal
    clips.append(NEW_CLIPS[6])       # scene5b_adi_brush
    # Beat 6: cliffhanger (existing)
    clips.append(EXISTING_CLIPS[3])  # scene3_cliffhanger
    return clips

def check_clips(clips):
    """Check which clips exist and report missing ones."""
    existing = []
    missing = []
    for c in clips:
        if c.exists():
            existing.append(c)
        else:
            missing.append(c)
    return existing, missing

def concat_clips(clips, output):
    """Concatenate clips using ffmpeg concat demuxer."""
    list_file = TEMP / "final_concat.txt"
    with open(list_file, "w") as f:
        for c in clips:
            f.write(f"file '{c}'\n")
    
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c", "copy", str(output),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("Concat error:", r.stderr)
        sys.exit(r.returncode)
    print(f"Concat complete: {output}")

def add_audio_and_subtitles(video_input, audio_output):
    """Add dialogue, ambience, score, and subtitles to the video."""
    # Build filter complex for audio mixing
    # This is a placeholder - full implementation depends on available audio files
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_input),
        "-i", str(AMBIENCE),
        "-i", str(SCORE),
        "-filter_complex",
        "[1:a]aloop=loop=-1:size=2*48000[a0];[2:a]volume=0.3[a1];[a0][a1]amix=inputs=2:duration=longest[a2]",
        "-map", "0:v",
        "-map", "[a2]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "128k",
        str(audio_output),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("Audio error:", r.stderr)
        sys.exit(r.returncode)
    print(f"Audio mix complete: {audio_output}")

def upscale_video(input_path, output_path):
    """Upscale 576x832 to 1080x1920."""
    cmd = [
        "ffmpeg", "-y",
        "-i", str(input_path),
        "-vf", "scale=1080:1920:flags=lanczos",
        "-c:a", "copy",
        str(output_path),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("Upscale error:", r.stderr)
        sys.exit(r.returncode)
    print(f"Upscale complete: {output_path}")

if __name__ == "__main__":
    clips = build_clip_list()
    existing, missing = check_clips(clips)
    
    print(f"Existing clips: {len(existing)}/{len(clips)}")
    if missing:
        print("Missing clips:")
        for m in missing:
            print(f"  {m.name}")
    
    if existing:
        concat_video = TEMP / "episode_concat.mp4"
        concat_clips(existing, concat_video)
        
        final_video = DESKTOP / "NEXUS_CINEMA_EP01_FINAL.mp4"
        add_audio_and_subtitles(concat_video, final_video)
        upscale_video(final_video, DESKTOP / "NEXUS_CINEMA_EP01_FINAL_1080.mp4")
        print("Assembly complete!")
