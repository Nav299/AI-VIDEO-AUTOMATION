import json

with open('storage/multi_channel/_ep1_repairs_pkg/ep1_repairs.ipynb', 'r', encoding='utf-8') as f:
    nb = json.load(f)

for i, cell in enumerate(nb['cells']):
    if cell['cell_type'] == 'code' and 'Load Apache-2.0' in ''.join(cell['source']):
        new_source = []
        for line in cell['source']:
            # Skip the old duplicate line
            if "t2i.image_encoder.to('cuda:0')" == line.strip():
                continue
            new_source.append(line)
        cell['source'] = new_source
        print(f'Cleaned cell {i}')
        break

with open('storage/multi_channel/_ep1_repairs_pkg/ep1_repairs.ipynb', 'w', encoding='utf-8') as f:
    json.dump(nb, f, indent=2)

print('Notebook cleaned successfully')