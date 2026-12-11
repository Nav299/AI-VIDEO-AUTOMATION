from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import SeriesEpisode, ChannelProfile
import json

settings = load_settings()
db_mgr = DatabaseManager.from_settings(settings)

with db_mgr.session() as db:
    ch = db.query(ChannelProfile).filter(ChannelProfile.slug == 'knowledgestream_ai').first()
    ep = db.query(SeriesEpisode).filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number == 4).first()
    print(f'Episode: {ep.id}')
    print(f'Status: {ep.status}')
    print(f'pilot_video_path: {ep.pilot_video_path}')
    print(f'approval_status: {ep.approval_status}')
    if ep.quality_report_json:
        qr = json.loads(ep.quality_report_json)
        print(f'quality overall_passed: {qr.get("overall_passed")}')
        print(f'quality realism_overall_score: {qr.get("realism_overall_score")}')
        print(f'checks keys: {list(qr.get("checks", {}).keys())}')