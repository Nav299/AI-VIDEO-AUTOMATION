from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import SeriesEpisode, ChannelProfile, SeriesBible
import os

settings = load_settings()
db_mgr = DatabaseManager.from_settings(settings)

with db_mgr.session() as db:
    chs = db.query(ChannelProfile).filter(ChannelProfile.is_active == True).all()
    for ch in chs:
        eps = db.query(SeriesEpisode).filter(SeriesEpisode.channel_id == ch.id).all()
        for ep in eps:
            import json
            gate = json.loads(ep.quality_report_json or '{}')
            video_path = ep.pilot_video_path
            duration = 0
            if video_path and os.path.exists(video_path):
                import subprocess
                result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', video_path], capture_output=True, text=True)
                if result.returncode == 0:
                    duration = float(result.stdout.strip())
            
            # Voice engine
            voice_engine = "piper_tts/kokoro_onnx"
            sp = json.loads(ep.screenplay_json or '{}')
            if sp.get('voice_profiles'):
                voice_engine = sp['voice_profiles'][0].get('engine', voice_engine)
            
            # Visual engine
            visual_engine = "ltx_video/hunyuan/wan2"
            if sp.get('visual_style'):
                visual_engine = sp['visual_style']
            
            print(f"CHANNEL: {ch.slug}")
            print(f"  Ep {ep.episode_number}: {ep.title[:60]}")
            print(f"    Duration: {duration:.1f}s")
            print(f"    Video: {video_path}")
            print(f"    Voice: {voice_engine}")
            print(f"    Visual: {visual_engine}")
            print(f"    Passed: {gate.get('overall_passed')}")
            print(f"    Score: {gate.get('overall_score')}")
            print(f"    Approval: {ep.approval_status}")
            print(f"    Commercial: {gate.get('checks', {}).get('licensing', {}).get('commercial_publish_cleared')}")
            print()