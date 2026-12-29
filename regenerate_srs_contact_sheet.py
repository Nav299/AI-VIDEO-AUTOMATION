from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

v1_dir = Path('storage/upgrade_evidence/nexus_cinema/drama_15s_v1/starts_v1/nexus_outputs')
v2_dir = Path('storage/upgrade_evidence/nexus_cinema/drama_15s_v2_srs/nexus_outputs/nexus_outputs')
outdir = v2_dir

# Load all 4 starting images
scene1 = Image.open(v1_dir / 'scene1_encounter_start.png').convert('RGB')      # Accepted
scene2a = Image.open(v2_dir / 'scene2a_meera_start.png').convert('RGB')        # New
scene2b = Image.open(v2_dir / 'scene2b_adi_start.png').convert('RGB')          # New
scene3 = Image.open(v1_dir / 'scene3_cliffhanger_start_corrected.png').convert('RGB')  # Conditionally accepted

tile_size = (416, 608)
tiles = [
    ('Scene 1 — Encounter (Accepted)', scene1.resize(tile_size, Image.Resampling.LANCZOS)),
    ('Scene 2A — Meera Close-Up (New)', scene2a.resize(tile_size, Image.Resampling.LANCZOS)),
    ('Scene 2B — Adi Close-Up (New)', scene2b.resize(tile_size, Image.Resampling.LANCZOS)),
    ('Scene 3 — Cliffhanger (Conditionally Accepted)', scene3.resize(tile_size, Image.Resampling.LANCZOS)),
]

sheet_w = tile_size[0] * 4 + 50
sheet_h = tile_size[1] + 110
sheet = Image.new('RGB', (sheet_w, sheet_h), (16, 18, 24))
d = ImageDraw.Draw(sheet)

try:
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 15)
    title_font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 18)
except Exception:
    font = ImageFont.load_default()
    title_font = ImageFont.load_default()

d.text((12, 8), 'NEXUS Cinema Drama 15s — Shot-Reverse-Shot Starting Images (Scene 1 / 2A / 2B / Scene 3)', fill=(240, 244, 248), font=title_font)

for i, (label, tile) in enumerate(tiles):
    x = 8 + i * 424
    sheet.paste(tile, (x, 34))
    d.text((x + 8, tile_size[1] + 42), label, fill=(200, 200, 200), font=font)

sheet_path = outdir / 'drama_srs_starts_contact_sheet_v2.jpg'
sheet.save(sheet_path, quality=92)
print('Contact sheet saved:', sheet_path)
print('Sheet size:', sheet.size)

for name, img in [('Scene 1', scene1), ('Scene 2A', scene2a), ('Scene 2B', scene2b), ('Scene 3', scene3)]:
    print(f'{name}: {img.size}')
