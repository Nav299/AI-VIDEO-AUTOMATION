from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import ChannelProfile
from publishing.multi_channel_youtube import MultiChannelYouTubeService

settings = load_settings()
db_mgr = DatabaseManager.from_settings(settings)

with db_mgr.session() as db:
    chs = db.query(ChannelProfile).filter(ChannelProfile.is_active == True).all()
    for ch in chs:
        if ch.slug == 'beyond_reality':
            print(f'{ch.slug}: PAUSED - skipping OAuth check')
            continue
        yt_svc = MultiChannelYouTubeService(settings)
        cred = yt_svc.channel_credentials_status(ch)
        print(f'{ch.slug}: oauth_configured={cred.get("oauth_configured")} youtube_channel_ref={ch.youtube_channel_ref}')
        if cred.get('oauth_configured'):
            try:
                yt = yt_svc._get_service(ch)
                resp = yt.channels().list(part='id,snippet', mine=True).execute()
                items = resp.get('items', [])
                if items:
                    item = items[0]
                    print(f'  Channel: {item["snippet"]["title"]} ({item["id"]})')
            except Exception as e:
                print(f'  Error: {e}')