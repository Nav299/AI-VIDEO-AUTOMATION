from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import SeriesEpisode, ChannelProfile, SeriesBible
import os
import subprocess

settings = load_settings()
db_mgr = DatabaseManager.from_settings(settings)

with db_mgr.session() as db:
    chs = db.query(ChannelProfile).filter(ChannelProfile.is_active == True, ChannelProfile.slug != 'beyond_reality').all()
    for ch in chs:
        eps = db.query(SeriesEpisode).filter(SeriesEpisode.channel_id == ch.id).all()
        for ep in eps:
            if ep.pilot_video_path and os.path.exists(ep.pilot_video_path):
                import json
                gate = json.loads(ep.quality_report_json or '{}')
                result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', ep.pilot_video_path], capture_output=True, text=True)
                duration = float(result.stdout.strip()) if result.returncode == 0 else 0
                
                sp = json.loads(ep.screenplay_json or '{}')
                voice_engine = 'piper_tts/kokoro_onnx'
                if sp.get('voice_profiles'):
                    voice_engine = sp['voice_profiles'][0].get('engine', voice_engine)
                
                visual_engine = 'ltx_video/hunyuan/wan2'
                if sp.get('visual_style'):
                    visual_engine = sp['visual_style']
                
                passed = gate.get('overall_passed')
                score = gate.get('overall_score') or gate.get('realism_score')
                approval = ep.approval_status
                commercial = gate.get('checks', {}).get('licensing', {}).get('commercial_publish_cleared')
                sha256 = ep.pilot_video_sha256[:16] + '...' if ep.pilot_video_sha256 else 'N/A'
                
                print(f'{ch.slug} Ep {ep.episode_number}: {ep.title[:50]}')
                print(f'  Duration: {duration:.1f}s')
                print(f'  Video: {ep.pilot_video_path}')
                print(f'  Voice: {voice_engine}')
                print(f'  Visual: {visual_engine}')
                print(f'  Passed: {passed}')
                print(f'  Score: {score}')
                print(f'  Approval: {approval}')
                print(f'  Commercial: {commercial}')
                print(f'  SHA256: {sha256}')
                print()