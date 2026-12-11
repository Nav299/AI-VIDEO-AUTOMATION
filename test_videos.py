import requests

episode_ids = [
    # KnowledgeStream AI
    ("KS Ep 0", "f08aa58d-ed40-467b-b923-9af62ed28856"),
    ("KS Ep 1", "48afd7af-7fa3-4ed0-992a-c86e10e84c30"),
    ("KS Ep 2", "b9765a5a-9fe9-4098-b494-4e0f73e41a8d"),
    ("KS Ep 3", "4926c6bf-c68e-4795-bb76-2e72feea232d"),
    ("KS Ep 4", "2b5170bd-6f39-4475-bd21-9ee9c545fe11"),
    # NEXUS Cinema
    ("NC Ep 1", "cdbfbfdb-1e6f-4a7a-87f8-1923c998018d"),
    # Origins Uncovered
    ("OC Ep 1", "b4124d21-a313-4c12-b6be-10d0762d4183"),
    ("OC Ep 2", "c2fe79b4-6614-4d7a-a960-2d233185b247"),
    # WildHeart
    ("WH Ep 1", "24ea3981-1b48-4d80-ba0a-a6495768e430"),
]

for name, ep_id in episode_ids:
    url = f'http://127.0.0.1:8000/api/episodes/{ep_id}/pilot/video'
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            size = len(resp.content)
            print(f'{name}: OK - {size:,} bytes')
        else:
            print(f'{name}: HTTP {resp.status_code} - {resp.text[:100]}')
    except Exception as e:
        print(f'{name}: ERROR - {e}')