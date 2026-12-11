import json

with open('storage/multi_channel/_ep1_repairs_pkg/ep1_repairs.ipynb', 'r', encoding='utf-8') as f:
    nb = json.load(f)

for i, cell in enumerate(nb['cells']):
    if cell['cell_type'] == 'code' and 'Load Apache-2.0' in ''.join(cell['source']):
        new_source = []
        for line in cell['source']:
            if "img_enc = CLIPVisionModelWithProjection.from_pretrained('h94/IP-Adapter', subfolder='models/image_encoder', torch_dtype=torch.float16)" in line:
                new_source.append("img_enc = CLIPVisionModelWithProjection.from_pretrained('h94/IP-Adapter', subfolder='models/image_encoder', torch_dtype=torch.float16, low_cpu_mem_usage=True, device_map='auto')\n")
            elif "if not hasattr(t2i.image_encoder, '_hf_hook'):" in line:
                new_source.append("# Ensure image_encoder is on CUDA with correct dtype before IP-Adapter use\n")
                new_source.append("if hasattr(t2i, 'image_encoder') and t2i.image_encoder is not None:\n")
                new_source.append("    t2i.image_encoder.to(device='cuda:0', dtype=torch.float16)\n")
            else:
                new_source.append(line)
        cell['source'] = new_source
        print(f'Updated cell {i}')
        break

with open('storage/multi_channel/_ep1_repairs_pkg/ep1_repairs.ipynb', 'w', encoding='utf-8') as f:
    json.dump(nb, f, indent=2)

print('Notebook updated successfully')