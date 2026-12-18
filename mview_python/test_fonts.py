from PIL import Image, ImageDraw, ImageFont
import os

fonts_to_test = [
    ("Consolas (Current)", "C:/Windows/Fonts/consola.ttf"),
    ("Segoe UI", "C:/Windows/Fonts/segoeui.ttf"),
    ("Arial", "C:/Windows/Fonts/arial.ttf"),
    ("Tahoma", "C:/Windows/Fonts/tahoma.ttf"),
    ("Trebuchet MS", "C:/Windows/Fonts/trebuc.ttf"),
    ("Verdana", "C:/Windows/Fonts/verdana.ttf"),
]

sizes = [8, 9, 10, 12]
sample_texts = [
    "CPU: 34% 3480MHz 52C",
    "GPU: 42% 55C AMD",
    "Now Playing - Artist (Track)",
    "abcdefghijklmnopqrstuvwxyz",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "0123456789%:/.,-",
]

for font_name, font_path in fonts_to_test:
    if not os.path.exists(font_path):
        continue
    img = Image.new("1", (256, 128), 0)
    draw = ImageDraw.Draw(img)
    y = 2
    for sz in [8, 9, 10]:
        try:
            f = ImageFont.truetype(font_path, sz)
            txt = f"{font_name[:8]} {sz}pt: CPU 34% 52C {sample_texts[0]}"
            draw.text((2, y), txt, font=f, fill=1)
            bbox = draw.textbbox((2, y), txt, font=f)
            y += (bbox[3] - bbox[1]) + 3
        except Exception as e:
            pass
    clean_name = font_name.split()[0].lower()
    img.resize((512, 256), Image.NEAREST).save(f"test_font_{clean_name}.png")
    print(f"Saved test_font_{clean_name}.png")
