import sys
sys.path.insert(0, '.')
from PIL import Image, ImageDraw, ImageFont
import os

FONT_MAP = {
    "default": "C:/Windows/Fonts/tahoma.ttf",
    "tahoma": "C:/Windows/Fonts/tahoma.ttf",
    "segoe": "C:/Windows/Fonts/segoeui.ttf",
    "consolas": "C:/Windows/Fonts/consola.ttf",
    "arial": "C:/Windows/Fonts/arial.ttf",
    "verdana": "C:/Windows/Fonts/verdana.ttf",
}

print("Testing available font files:")
for k, v in FONT_MAP.items():
    print(f"  {k}: {v} (exists: {os.path.exists(v)})")
