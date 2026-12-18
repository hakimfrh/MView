import sys
sys.path.insert(0, '.')
from PIL import Image

def analyze_template_lines(img_path):
    img = Image.open(img_path).convert('1')
    # img is 512x256 (4x of 128x64)
    # convert back to 128x64
    small = img.resize((128, 64), Image.NEAREST)
    print(f"\n--- Vertical pixel profile for {img_path} ---")
    row_counts = []
    for y in range(64):
        cnt = sum(1 for x in range(128) if small.getpixel((x, y)))
        row_counts.append(cnt)
    
    # print rows
    for y in range(64):
        bar = '#' * (row_counts[y] // 3)
        print(f"y={y:2d} (px={row_counts[y]:2d}): {bar}")

analyze_template_lines("render_tmpl_5_Gamer_Overclock_HUD.png")
analyze_template_lines("render_tmpl_9_Gamer_Telemetry_Bar_Rack.png")
