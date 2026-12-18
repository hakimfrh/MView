from PIL import Image, ImageDraw, ImageFont

fonts_to_test = [
    ("Segoe UI", "C:/Windows/Fonts/segoeui.ttf", 9, 105),
    ("Segoe UI Bold", "C:/Windows/Fonts/segoeuib.ttf", 9, 110),
    ("Tahoma", "C:/Windows/Fonts/tahoma.ttf", 9, 100),
    ("Arial", "C:/Windows/Fonts/arial.ttf", 9, 100),
]

def render_sample(font_path, size, thresh, text):
    scale = 4
    f = ImageFont.truetype(font_path, size * scale)
    bbox = f.getbbox(text)
    w = bbox[2] - bbox[0] + 8
    h = bbox[3] - bbox[1] + 8
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    d.text((-bbox[0] + 4, -bbox[1] + 4), text, font=f, fill=255)
    im_small = im.resize((w // scale, h // scale), Image.LANCZOS)
    return im_small.point(lambda p: 255 if p > thresh else 0, mode="1")

for name, path, sz, th in fonts_to_test:
    print(f"\n=================== {name} {sz}pt ===================")
    for sample in ["CPU: 34%  3480MHz 52C", "abcdefghijklmnopqrstuvwxyz", "0123456789 -+/\\%:.,#"]:
        res = render_sample(path, sz, th, sample)
        print(f"Sample: {sample}")
        for y in range(res.height):
            line = ''.join(['#' if res.getpixel((x, y)) else ' ' for x in range(res.width)])
            if line.strip():
                print(f"  {y:2d}: {line}")
