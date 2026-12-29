from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

outdir = Path('storage/upgrade_evidence/nexus_cinema/drama_15s_v1/starts_v1/nexus_outputs')

# Load accepted/corrected starting images
scene1 = Image.open(outdir / 'scene1_encounter_start.png').convert('RGB')      # Accepted
scene2_fixed = Image.open(outdir / 'scene2_conversation_start_fixed.png').convert('RGB')  # Corrected, delivered
scene3 = Image.open(outdir / 'scene3_cliffhanger_start_corrected.png').convert('RGB')     # Conditionally accepted

# Resize to uniform tiles
tile_size = (416, 608)
tiles = [
    ('Scene 1 — Encounter (Accepted)', scene1.resize(tile_size, Image.Resampling.LANCZOS)),
    ('Scene 2 — Conversation (Fixed)', scene2_fixed.resize(tile_size, Image.Resampling.LANCZOS)),
    ('Scene 3 — Cliffhanger (Conditionally Accepted)', scene3.resize(tile_size, Image.Resampling.LANCZOS)),
]

# Build contact sheet: 3 tiles horizontally + labels
sheet_w = tile_size[0] * 3 + 40
sheet_h = tile_size[1] + 100
sheet = Image.new('RGB', (sheet_w, sheet_h), (16, 18, 24))
d = ImageDraw.Draw(sheet)

try:
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 16)
    title_font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 18)
except Exception:
    font = ImageFont.load_default()
    title_font = ImageFont.load_default()

d.text((12, 8), 'NEXUS Cinema Drama 15s — Starting Images (Scene 1 / Scene 2 Fixed / Scene 3)', fill=(240, 244, 248), font=title_font)

for i, (label, tile) in enumerate(tiles):
    x = 8 + i * 424
    sheet.paste(tile, (x, 34))
    d.text((x + 8, tile_size[1] + 42), label, fill=(200, 200, 200), font=font)

sheet_path = outdir / 'drama_starts_contact_sheet_v2.jpg'
sheet.save(sheet_path, quality=92)
print('Contact sheet saved:', sheet_path)
print('Sheet size:', sheet.size)

# Verify all three images exist and have valid sizes
for name, path in [('Scene 1', scene1), ('Scene 2 fixed', scene2_fixed), ('Scene 3', scene3)]:
    print(f'{name}: {path.size}')
