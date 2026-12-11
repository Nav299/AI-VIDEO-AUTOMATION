from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import SeriesEpisode, ChannelProfile, SeriesBible
from engines.realism_composer import compose_upgraded_realistic_episode
from pathlib import Path
import json

settings = load_settings()
db_mgr = DatabaseManager.from_settings(settings)

# Process WildHeart Ep 1
with db_mgr.session() as db:
    ch = db.query(ChannelProfile).filter(ChannelProfile.slug == 'wildheart_stories').first()
    ep = db.query(SeriesEpisode).filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number == 1).first()
    sr = db.query(SeriesBible).filter(SeriesBible.id == ep.series_id).first()
    
    sp = json.loads(ep.screenplay_json or '{}')
    dialogue_lines = sp.get('dialogue_lines', [])
    scene_count = len(sp.get('scenes', []))
    
    ep_dir = Path(ep.pilot_video_path).parent
    
    # Load repaired clips
    repair_clips = {}
    for i in [3, 5, 6, 7, 8, 9]:
        clip_path = ep_dir / f'wh_clip_{i:02d}.mp4'
        if clip_path.exists():
            repair_clips[i-1] = clip_path  # 0-indexed
    
    print(f'WildHeart Ep 1: {scene_count} scenes, {len(dialogue_lines)} dialogue lines')
    print(f'Repaired clips: {list(repair_clips.keys())}')
    
    # Build scene_clips list with repaired clips
    scene_clips = []
    for i in range(scene_count):
        if i in repair_clips:
            scene_clips.append(repair_clips[i])
            print(f'  Scene {i+1}: REPAIRED ({repair_clips[i].name})')
        else:
            # Need to extract original scene clip from master video
            # For now, use a placeholder - we'll need to extract from master
            print(f'  Scene {i+1}: ORIGINAL (need to extract)')

print("Need to extract original scene clips from master videos for non-repaired scenes.")