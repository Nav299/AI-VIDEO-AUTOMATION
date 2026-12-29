import json, os

log_path = r'C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\upgrade_evidence\nexus_cinema\drama_15s_v2_srs\nexus_outputs\nexus_outputs\nexus-cinema-drama-musetalk-v1.log'
data = json.load(open(log_path, encoding='utf-8'))
out = []
for i, rec in enumerate(data):
    tag = 'OUT' if rec.get('stream_name') == 'stdout' else 'ERR'
    out.append(f'[{i:03d}] t={rec.get("time", 0):8.2f} {tag}: {rec.get("data", "")}')
with open(r'C:\Users\navee\Desktop\musetalk_log_dump.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(out))
print('wrote', len(out), 'records')

nb_path = r'C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\kaggle_packages\nexus-cinema-drama-musetalk-v1\nexus-cinema-drama-musetalk-v1.ipynb'
nb = json.load(open(nb_path, encoding='utf-8'))
src = ''.join(nb['cells'][1].get('source', []))
lines = src.splitlines()
with open(r'C:\Users\navee\Desktop\musetalk_notebook_source.txt', 'w', encoding='utf-8') as f:
    for i, line in enumerate(lines, 1):
        f.write(f'{i:04d}: {line}\n')
print('notebook lines', len(lines))
