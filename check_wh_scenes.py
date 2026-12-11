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
    print('Scenes:', len(sp.get('scenes', [])))
    for i, scene in enumerate(sp.get('scenes', [])):
        desc = scene.get('description', '')
        vp = scene.get('visual_prompt', '')
        print(f'  Scene {i+1}: {desc[:80]}...')
        print(f'    visual_prompt: {vp[:80]}...')