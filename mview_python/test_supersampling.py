from PIL import Image, ImageDraw, ImageFont

# Let's test rendering with 4x supersampling + threshold
def render_supersampled(text, font_path, size, threshold=128):
    scale = 4
    f_large = ImageFont.truetype(font_path, size * scale)
    # create L image at 4x
    dummy = Image.new("L", (1, 1))
    d_dummy = ImageDraw.Draw(dummy)
    bbox = d_dummy.textbbox((0, 0), text, font=f_large)
    w_large = bbox[2] - bbox[0] + 8
    h_large = bbox[3] - bbox[1] + 8
    
    img_l = Image.new("L", (w_large, h_large), 0)
    d_l = ImageDraw.Draw(img_l)
    d_l.text((-bbox[0] + 4, -bbox[1] + 4), text, font=f_large, fill=255)
    
    # Downscale to 1x with LANCZOS / BILINEAR
    w_1x = w_large // scale
    h_1x = h_large // scale
    img_small = img_l.resize((w_1x, h_1x), Image.LANCZOS)
    
    # Threshold to 1-bit
    img_bin = img_small.point(lambda p: 255 if p > threshold else 0, mode="1")
    return img_bin

img_ss = render_supersampled("CPU: 34%  3480MHz", "C:/Windows/Fonts/segoeui.ttf", 9, threshold=100)
print("=== Segoe UI 9pt with 4x Supersampling ===")
for y in range(img_ss.height):
    line = ''.join(['#' if img_ss.getpixel((x, y)) else ' ' for x in range(img_ss.width)])
    if line.strip():
        print(f"{y:2d}: {line}")
