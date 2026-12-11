import requests
import json

channels = requests.get('http://127.0.0.1:8000/api/channels').json()
for ch in channels['channels']:
    if not ch['is_active'] or ch['slug'] == 'beyond_reality':
        continue
    print(f'Channel: {ch["slug"]} ({ch["id"]})')
    series_resp = requests.get(f'http://127.0.0.1:8000/api/channels/{ch["id"]}/series')
    if series_resp.ok:
        series_data = series_resp.json()
        print(f'  Series response keys: {series_data.keys()}')
        print(json.dumps(series_data, indent=2)[:2000])