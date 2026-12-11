from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import SeriesEpisode, ChannelProfile

settings = load_settings()
db_mgr = DatabaseManager.from_settings(settings)

with db_mgr.session() as db:
    ch = db.query(ChannelProfile).filter(ChannelProfile.slug == 'wildheart_stories').first()
    ep = db.query(SeriesEpisode).filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number == 1).first()
    import json
    sp = json.loads(ep.screenplay_json or '{}')
    print(json.dumps(sp, indent=2)[:5000])