import sys
sys.path.insert(0, '.')
from PIL import Image, ImageDraw, ImageFont

fonts = {
    "Consolas": "C:/Windows/Fonts/consola.ttf",
    "Segoe UI": "C:/Windows/Fonts/segoeui.ttf",
    "Tahoma": "C:/Windows/Fonts/tahoma.ttf",
    "Verdana": "C:/Windows/Fonts/verdana.ttf",
    "Arial": "C:/Windows/Fonts/arial.ttf",
    "Trebuchet": "C:/Windows/Fonts/trebuc.ttf",
    "MS Sans Serif / Small": "C:/Windows/Fonts/micross.ttf",
}

for name, path in fonts.items():
    print(f"\n==================== {name} (size 9) ====================")
    img = Image.new("1", (80, 20), 0)
    draw = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype(path, 9)
        draw.text((0, 0), "abcdefghijklm", font=f, fill=1)
        draw.text((0, 10), "CPU:34% 52C", font=f, fill=1)
        for y in range(0, 18):
            line = ''.join(['#' if img.getpixel((x, y)) else ' ' for x in range(70)])
            if line.strip():
                print(f"{y:2d}: {line}")
    except Exception as e:
        print("Error:", e)
