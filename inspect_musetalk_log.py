import json, os, re

p = r'C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\upgrade_evidence\nexus_cinema\drama_15s_v2_srs\nexus_outputs\nexus_outputs\nexus-cinema-drama-musetalk-v1.log'
b = open(p, 'rb').read()
print('bytes', len(b))
print('head', b[:1200])
print('\ntail', b[-3000:])

try:
    data = json.loads(b)
    print('\nJSON type', type(data))
    if isinstance(data, dict):
        print('keys', data.keys())
        records = data.get('logs') or data.get('output') or []
    elif isinstance(data, list):
        records = data
    else:
        records = []
    print('records', len(records))
except Exception as e:
    print('json parse error', e)
    records = []

txt = '\n'.join(str(r) for r in records)
print('\nchars', len(txt))
kw = re.compile(r'(NO_OUTPUT|Traceback|Error|Exception|error|failed|failure|not found|Missing|missing|output|manifest|writing|Writing|complete|Complete|saved|Saved|81|166|gpu|CUDA|cuda)', re.I)
shown = 0
for line in txt.splitlines():
    if kw.search(line):
        print(line[:1500])
        shown += 1
        if shown >= 100:
            break
