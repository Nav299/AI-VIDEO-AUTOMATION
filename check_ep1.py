from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import SeriesEpisode, ChannelProfile, SeriesBible

settings = load_settings()
db_mgr = DatabaseManager.from_settings(settings)

with db_mgr.session() as db:
    chs = db.query(ChannelProfile).filter(ChannelProfile.is_active == True).all()
    for ch in chs:
        eps = db.query(SeriesEpisode).filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number == 1).all()
        for ep in eps:
            import json
            gate = json.loads(ep.quality_report_json or '{}')
            print(f'{ch.slug} Ep 1: id={ep.id[:8]} status={ep.status} approval={ep.approval_status} passed={gate.get("overall_passed")} score={gate.get("overall_score")} path={ep.pilot_video_path}')