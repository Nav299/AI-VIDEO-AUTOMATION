from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import SeriesEpisode, ChannelProfile

settings = load_settings()
db_mgr = DatabaseManager.from_settings(settings)

with db_mgr.session() as db:
    ch = db.query(ChannelProfile).filter(ChannelProfile.slug == 'origins_uncovered').first()
    eps = db.query(SeriesEpisode).filter(SeriesEpisode.channel_id == ch.id).all()
    for ep in eps:
        if ep.pilot_video_path:
            import json
            gate = json.loads(ep.quality_report_json or '{}')
            print(f'Origins Ep {ep.episode_number}: {ep.title[:60]}')
            print(f'  Passed: {gate.get("overall_passed")}')
            print(f'  Score: {gate.get("overall_score")}')
            print(f'  Realism: {gate.get("realism_score")}')
            print(f'  Models: {gate.get("models_used")}')
            print(f'  Blockers: {gate.get("blockers")}')
            print()