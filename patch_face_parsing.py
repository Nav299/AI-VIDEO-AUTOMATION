class FaceParsing:
    """Stub FaceParsing — blending uses simple elliptical mask instead of segmentation."""
    def __init__(self, left_cheek_width=90, right_cheek_width=90):
        pass

    def __call__(self, image, mode="raw"):
        from PIL import Image, ImageDraw
        w, h = image.size
        mask = Image.new('L', (w, h), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse([int(w*0.12), int(h*0.10), int(w*0.88), int(h*0.95)], fill=255)
        return mask
