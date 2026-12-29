import json, os, re

BASE = r'C:\Users\navee\Desktop\NEXUS-AI-STUDIO'
LOG = os.path.join(BASE, 'storage/upgrade_evidence/nexus_cinema/drama_15s_v2_srs/nexus_outputs/nexus_outputs/nexus-cinema-drama-musetalk-v1.log')
print('LOG exists:', os.path.exists(LOG), 'size:', os.path.getsize(LOG) if os.path.exists(LOG) else 0)

lines = []
with open(LOG, encoding='utf-8', errors='replace') as f:
    for line in f:
        line = line.strip()
        if not line.startswith('{'):
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        d = o.get('data', '')
        tag = 'OUT' if o.get('stream_name') == 'stdout' else 'ERR'
        lines.append((tag, d))

print('records:', len(lines))
kw = re.compile(r'(NO_OUTPUT|Traceback|Error|Exception|error|failed|failure|not found|Missing|missing|NO_OUTPUT|output|manifest|writing|Writing|complete|Complete|saved|Saved|81|166|gpu|CUDA|cuda)', re.I)
shown = 0
for tag, d in lines:
    if kw.search(d):
        print(f'[{tag}] {d[:1200]}')
        shown += 1
        if shown >= 120:
            break
print('\n--- last 40 records ---')
for tag, d in lines[-40:]:
    print(f'[{tag}] {d[:800]}')
