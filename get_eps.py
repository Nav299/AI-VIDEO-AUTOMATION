import requests

channels = requests.get('http://127.0.0.1:8000/api/channels').json()
for ch in channels['channels']:
    if not ch['is_active'] or ch['slug'] == 'beyond_reality':
        continue
    print(f'Channel: {ch["slug"]} ({ch["id"]})')
    series_resp = requests.get(f'http://127.0.0.1:8000/api/channels/{ch["id"]}/series')
    if series_resp.ok:
        series_data = series_resp.json()
        for s in series_data.get('series', []):
            for ep in s.get('episodes', []):
                if ep.get('pilot_video_path'):
                    print(f'  Ep {ep["episode_number"]}: {ep["title"][:50]}')
                    print(f'    ID: {ep["id"]}')
                    print(f'    Video: {ep["pilot_video_path"]}')
                    print(f'    SHA256: {ep["pilot_video_sha256"][:16]}...')