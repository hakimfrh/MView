import sys
sys.path.insert(0, '.')
from PIL import Image, ImageDraw, ImageFont

fonts = [
    ("Consolas", "C:/Windows/Fonts/consola.ttf"),
    ("Segoe UI", "C:/Windows/Fonts/segoeui.ttf"),
    ("Segoe UI Semibold", "C:/Windows/Fonts/seguisb.ttf"),
    ("Tahoma", "C:/Windows/Fonts/tahoma.ttf"),
    ("Verdana", "C:/Windows/Fonts/verdana.ttf"),
    ("Arial", "C:/Windows/Fonts/arial.ttf"),
    ("Trebuchet MS", "C:/Windows/Fonts/trebuc.ttf"),
    ("Franklin Gothic", "C:/Windows/Fonts/framd.ttf"),
]

# Create a big image comparing all fonts side-by-side
canvas_w = 400
canvas_h = 30 * len(fonts)
big_img = Image.new("1", (canvas_w, canvas_h), 0)
draw = ImageDraw.Draw(big_img)

y = 4
for name, path in fonts:
    try:
        f8 = ImageFont.truetype(path, 8)
        f9 = ImageFont.truetype(path, 9)
        f10 = ImageFont.truetype(path, 10)
        
        # Label
        draw.text((4, y), f"[{name}]", font=f8, fill=1)
        # Sample text size 8
        draw.text((110, y), "CPU: 45% 58C 3450MHz | RAM: 68%", font=f8, fill=1)
        # Sample text size 9
        draw.text((110, y + 10), "GPU: 62% 60C VRAM: 45% (3.6G)", font=f9, fill=1)
        # Alphabet sample size 8
        draw.text((110, y + 20), "abcdefghijklm nopqrstuvwxyz 0123456789", font=f8, fill=1)
        
        y += 34
    except Exception as e:
        y += 34

big_img.resize((canvas_w * 2, canvas_h * 2), Image.NEAREST).save("font_comparison_all.png")
print("Saved font_comparison_all.png")
