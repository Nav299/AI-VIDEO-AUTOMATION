import json, os

nb_path = r'C:\Users\navee\Desktop\NEXUS-AI-STUDIO\storage\kaggle_packages\nexus-cinema-drama-musetalk-v1\nexus-cinema-drama-musetalk-v1.ipynb'
nb = json.load(open(nb_path, encoding='utf-8'))
print('cells', len(nb.get('cells', [])))
for i, cell in enumerate(nb.get('cells', [])):
    src = ''.join(cell.get('source', []))
    if any(k in src for k in ['find_mp4', 'MuseTalk', 'result_dir', 'output_vid_name', 'no output video', 'OUT_DIR', 'lip-sync complete', 'synced.mp4']):
        print(f'\n===== CELL {i} ({cell.get("cell_type")}) =====')
        print(src[:8000])
        for out in cell.get('outputs', []):
            txt = ''
            if 'text' in out:
                txt = ''.join(out['text']) if isinstance(out['text'], list) else out['text']
            elif 'data' in out and 'text/plain' in out['data']:
                d = out['data']['text/plain']
                txt = ''.join(d) if isinstance(d, list) else d
            if txt:
                print(f'--- output {out.get("output_type")} ---')
                print(txt[:4000])
