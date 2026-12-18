from PIL import Image, ImageDraw, ImageFont

f = ImageFont.truetype("C:/Windows/Fonts/tahoma.ttf", 8)
img = Image.new("1", (128, 64), 0)
draw = ImageDraw.Draw(img)

text_multi = "CPU: 45% 58C\nGPU: 62% 60C\nRAM: 68% 10.8G"
lines = text_multi.split("\n")
curr_y = 2
for line in lines:
    draw.text((2, curr_y), line, font=f, fill=1)
    bbox = draw.textbbox((0, 0), line, font=f)
    lh = max(8, bbox[3] - bbox[1])
    curr_y += lh + 2  # 2px spacing

print("Final curr_y:", curr_y)
for y in range(0, 30):
    row = ''.join(['#' if img.getpixel((x, y)) else ' ' for x in range(65)])
    if row.strip():
        print(f"y={y:2d}: {row}")
