from engine.canvas import Canvas128x64
from PIL import Image

c = Canvas128x64()
# Let's see what font is actually loaded in c._fonts
print("Loaded fonts in canvas:")
for sz, f in c._fonts.items():
    print(f"  size {sz}: {f.getname() if hasattr(f, 'getname') else f}")

# Render full alphabet and sample templates
c.clear()
c.text(0, 0, "CPU: 34%  GPU: 42%", font_size=8)
c.text(0, 10, "ABCDEFGHIJKLM", font_size=8)
c.text(0, 20, "NOPQRSTUVWXYZ", font_size=8)
c.text(0, 30, "abcdefghijklm", font_size=8)
c.text(0, 40, "nopqrstuvwxyz", font_size=8)
c.text(0, 50, "0123456789%:/.,", font_size=8)
c.image.resize((512, 256), Image.NEAREST).save("current_canvas_render_8.png")

c.clear()
c.text(0, 0, "CPU: 34%  GPU: 42%", font_size=9)
c.text(0, 10, "ABCDEFGHIJKLM", font_size=9)
c.text(0, 20, "NOPQRSTUVWXYZ", font_size=9)
c.text(0, 30, "abcdefghijklm", font_size=9)
c.text(0, 40, "nopqrstuvwxyz", font_size=9)
c.text(0, 50, "0123456789%:/.,", font_size=9)
c.image.resize((512, 256), Image.NEAREST).save("current_canvas_render_9.png")
