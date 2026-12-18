"""
Monochrome Canvas Engine (128x64)
Provides vector rendering, font rasterization, drawing primitives,
NumPy-accelerated SSD1306 page buffer packing, and multi-color OLED simulation.
"""

from typing import Tuple, Optional, Dict
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os

from engine.icons import get_icon


OLED_THEMES: Dict[str, Tuple[Tuple[int, int, int], Tuple[int, int, int]]] = {
    # Name: (Background RGB, Pixel ON RGB)
    "White": ((10, 10, 10), (255, 255, 255)),
    "Cyan":  ((5, 12, 18), (0, 229, 255)),
    "Amber": ((18, 12, 5), (255, 179, 0)),
    "Green": ((5, 18, 8), (0, 255, 102)),
}

# Precomputed C lookup table for ultra-fast 1-bit pixel inversion
_INVERT_LUT = [255 if i == 0 else 0 for i in range(256)]


# Complete ASCII 5x7 Pixel Font Table (Adafruit GFX / u8g2 compatible, hand-crafted integer grid)
FONT_5X7: Dict[str, list] = {
    ' ': [0x00, 0x00, 0x00, 0x00, 0x00],
    '!': [0x00, 0x00, 0x5F, 0x00, 0x00],
    '"': [0x00, 0x07, 0x00, 0x07, 0x00],
    '#': [0x14, 0x7F, 0x14, 0x7F, 0x14],
    '$': [0x24, 0x2A, 0x7F, 0x2A, 0x12],
    '%': [0x23, 0x13, 0x08, 0x64, 0x62],
    '&': [0x36, 0x49, 0x55, 0x22, 0x50],
    "'": [0x00, 0x05, 0x03, 0x00, 0x00],
    '(': [0x00, 0x1C, 0x22, 0x41, 0x00],
    ')': [0x00, 0x41, 0x22, 0x1C, 0x00],
    '*': [0x08, 0x2A, 0x1C, 0x2A, 0x08],
    '+': [0x08, 0x08, 0x3E, 0x08, 0x08],
    ',': [0x00, 0x50, 0x30, 0x00, 0x00],
    '-': [0x08, 0x08, 0x08, 0x08, 0x08],
    '.': [0x00, 0x60, 0x60, 0x00, 0x00],
    '/': [0x20, 0x10, 0x08, 0x04, 0x02],
    '0': [0x3E, 0x51, 0x49, 0x45, 0x3E],
    '1': [0x00, 0x42, 0x7F, 0x40, 0x00],
    '2': [0x42, 0x61, 0x51, 0x49, 0x46],
    '3': [0x21, 0x41, 0x45, 0x4B, 0x31],
    '4': [0x18, 0x14, 0x12, 0x7F, 0x10],
    '5': [0x27, 0x45, 0x45, 0x45, 0x39],
    '6': [0x3C, 0x4A, 0x49, 0x49, 0x30],
    '7': [0x01, 0x71, 0x09, 0x05, 0x03],
    '8': [0x36, 0x49, 0x49, 0x49, 0x36],
    '9': [0x06, 0x49, 0x49, 0x29, 0x1E],
    ':': [0x00, 0x36, 0x36, 0x00, 0x00],
    ';': [0x00, 0x56, 0x36, 0x00, 0x00],
    '<': [0x00, 0x08, 0x14, 0x22, 0x41],
    '=': [0x14, 0x14, 0x14, 0x14, 0x14],
    '>': [0x41, 0x22, 0x14, 0x08, 0x00],
    '?': [0x02, 0x01, 0x51, 0x09, 0x06],
    '@': [0x32, 0x49, 0x79, 0x41, 0x3E],
    'A': [0x7E, 0x11, 0x11, 0x11, 0x7E],
    'B': [0x7F, 0x49, 0x49, 0x49, 0x36],
    'C': [0x3E, 0x41, 0x41, 0x41, 0x22],
    'D': [0x7F, 0x41, 0x41, 0x22, 0x1C],
    'E': [0x7F, 0x49, 0x49, 0x49, 0x41],
    'F': [0x7F, 0x09, 0x09, 0x01, 0x01],
    'G': [0x3E, 0x41, 0x41, 0x51, 0x32],
    'H': [0x7F, 0x08, 0x08, 0x08, 0x7F],
    'I': [0x00, 0x41, 0x7F, 0x41, 0x00],
    'J': [0x20, 0x40, 0x41, 0x3F, 0x01],
    'K': [0x7F, 0x08, 0x14, 0x22, 0x41],
    'L': [0x7F, 0x40, 0x40, 0x40, 0x40],
    'M': [0x7F, 0x02, 0x04, 0x02, 0x7F],
    'N': [0x7F, 0x04, 0x08, 0x10, 0x7F],
    'O': [0x3E, 0x41, 0x41, 0x41, 0x3E],
    'P': [0x7F, 0x09, 0x09, 0x09, 0x06],
    'Q': [0x3E, 0x41, 0x51, 0x21, 0x5E],
    'R': [0x7F, 0x09, 0x19, 0x29, 0x46],
    'S': [0x46, 0x49, 0x49, 0x49, 0x31],
    'T': [0x01, 0x01, 0x7F, 0x01, 0x01],
    'U': [0x3F, 0x40, 0x40, 0x40, 0x3F],
    'V': [0x1F, 0x20, 0x40, 0x20, 0x1F],
    'W': [0x7F, 0x20, 0x18, 0x20, 0x7F],
    'X': [0x63, 0x14, 0x08, 0x14, 0x63],
    'Y': [0x03, 0x04, 0x78, 0x04, 0x03],
    'Z': [0x61, 0x51, 0x49, 0x45, 0x43],
    '[': [0x00, 0x7F, 0x41, 0x41, 0x00],
    '\\': [0x02, 0x04, 0x08, 0x10, 0x20],
    ']': [0x00, 0x41, 0x41, 0x7F, 0x00],
    '^': [0x04, 0x02, 0x01, 0x02, 0x04],
    '_': [0x40, 0x40, 0x40, 0x40, 0x40],
    '`': [0x00, 0x01, 0x02, 0x04, 0x00],
    'a': [0x20, 0x54, 0x54, 0x54, 0x78],
    'b': [0x7F, 0x48, 0x44, 0x44, 0x38],
    'c': [0x38, 0x44, 0x44, 0x44, 0x20],
    'd': [0x38, 0x44, 0x44, 0x48, 0x7F],
    'e': [0x38, 0x54, 0x54, 0x54, 0x18],
    'f': [0x08, 0x7E, 0x09, 0x01, 0x02],
    'g': [0x08, 0x14, 0x54, 0x54, 0x3C],
    'h': [0x7F, 0x08, 0x04, 0x04, 0x78],
    'i': [0x00, 0x44, 0x7D, 0x40, 0x00],
    'j': [0x20, 0x40, 0x44, 0x3D, 0x00],
    'k': [0x00, 0x7F, 0x10, 0x28, 0x44],
    'l': [0x00, 0x41, 0x7F, 0x40, 0x00],
    'm': [0x7C, 0x04, 0x18, 0x04, 0x78],
    'n': [0x7C, 0x08, 0x04, 0x04, 0x78],
    'o': [0x38, 0x44, 0x44, 0x44, 0x38],
    'p': [0x7C, 0x14, 0x14, 0x14, 0x08],
    'q': [0x08, 0x14, 0x14, 0x18, 0x7C],
    'r': [0x7C, 0x08, 0x04, 0x04, 0x08],
    's': [0x48, 0x54, 0x54, 0x54, 0x20],
    't': [0x04, 0x3F, 0x44, 0x40, 0x20],
    'u': [0x3C, 0x40, 0x40, 0x20, 0x7C],
    'v': [0x1C, 0x20, 0x40, 0x20, 0x1C],
    'w': [0x3C, 0x40, 0x30, 0x40, 0x3C],
    'x': [0x44, 0x28, 0x10, 0x28, 0x44],
    'y': [0x0C, 0x50, 0x50, 0x50, 0x3C],
    'z': [0x44, 0x64, 0x54, 0x4C, 0x44],
    '{': [0x00, 0x08, 0x36, 0x41, 0x00],
    '|': [0x00, 0x00, 0x7F, 0x00, 0x00],
    '}': [0x00, 0x41, 0x36, 0x08, 0x00],
    '~': [0x08, 0x08, 0x2A, 0x1C, 0x08],
    '°': [0x06, 0x09, 0x09, 0x06, 0x00],
    '•': [0x00, 0x18, 0x18, 0x00, 0x00],
}

# System Font Mapping for high-legibility monochrome OLED rendering
FONT_FAMILIES: Dict[str, str] = {
    "pixel": "pixel",
    "5x7": "pixel",
    "default": "pixel",
    "segoe_bold": "C:/Windows/Fonts/segoeuib.ttf",
    "segoe": "C:/Windows/Fonts/segoeui.ttf",
    "tahoma": "C:/Windows/Fonts/tahoma.ttf",
    "consolas": "C:/Windows/Fonts/consola.ttf",
    "arial": "C:/Windows/Fonts/arial.ttf",
    "verdana": "C:/Windows/Fonts/verdana.ttf",
}


class Canvas128x64:
    def __init__(self):
        self.width = 128
        self.height = 64
        self.image = Image.new("1", (self.width, self.height), 0)
        self.draw = ImageDraw.Draw(self.image)

        # Preloaded font cache: (family_key, size) -> font
        self._fonts: Dict[Tuple[str, int], ImageFont.ImageFont] = {}
        # Rendered bitmap LRU cache for ultra-fast frame renders
        self._text_cache: Dict[Tuple, Image.Image] = {}
        self._init_fonts()

        # Bit weights for NumPy page buffer packing
        self._bit_weights = np.array([1, 2, 4, 8, 16, 32, 64, 128], dtype=np.uint8)

        # Frame and preview caching
        self._frame_id: int = 0
        self._cached_preview_key = None
        self._cached_preview_img: Optional[Image.Image] = None

    def _init_fonts(self):
        """Preloads high-legibility system fonts for common OLED font sizes"""
        for family, path in FONT_FAMILIES.items():
            if path == "pixel":
                continue
            for size in [6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24]:
                try:
                    if os.path.exists(path):
                        self._fonts[(family, size)] = ImageFont.truetype(path, size)
                    else:
                        self._fonts[(family, size)] = ImageFont.load_default()
                except Exception:
                    self._fonts[(family, size)] = ImageFont.load_default()

    def get_font(self, size: int = 10, family: str = "default") -> ImageFont.ImageFont:
        fam_key = (family or "default").lower().split()[0]
        cache_key = (fam_key, size)
        if cache_key in self._fonts:
            return self._fonts[cache_key]

        # Fallback to Segoe UI or Tahoma
        path = FONT_FAMILIES.get(fam_key, FONT_FAMILIES.get("segoe", "C:/Windows/Fonts/tahoma.ttf"))
        try:
            if os.path.exists(path):
                f = ImageFont.truetype(path, size)
            else:
                f = ImageFont.truetype("C:/Windows/Fonts/tahoma.ttf", size)
        except Exception:
            f = ImageFont.load_default()

        self._fonts[cache_key] = f
        return f

    def clear(self):
        self._frame_id += 1
        self.draw.rectangle([0, 0, self.width - 1, self.height - 1], fill=0)

    # ==========================================
    # Drawing Primitives
    # ==========================================
    def point(self, x: int, y: int, color: int = 1):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.draw.point((x, y), fill=color)

    def line(self, x0: int, y0: int, x1: int, y1: int, color: int = 1, width: int = 1):
        self.draw.line([(x0, y0), (x1, y1)], fill=color, width=width)

    def rect(self, x: int, y: int, w: int, h: int, color: int = 1):
        if w <= 0 or h <= 0:
            return
        self.draw.rectangle([x, y, x + w - 1, y + h - 1], outline=color, fill=None)

    def fill_rect(self, x: int, y: int, w: int, h: int, color: int = 1):
        if w <= 0 or h <= 0:
            return
        self.draw.rectangle([x, y, x + w - 1, y + h - 1], fill=color, outline=color)

    def invert_rect(self, x: int, y: int, w: int, h: int):
        """Inverts all pixels in the rectangle (white becomes black, black becomes white) using C-speed LUT"""
        x0 = max(0, min(self.width - 1, x))
        y0 = max(0, min(self.height - 1, y))
        x1 = max(0, min(self.width, x + w))
        y1 = max(0, min(self.height, y + h))

        if x1 <= x0 or y1 <= y0:
            return

        crop = self.image.crop((x0, y0, x1, y1))
        inverted = crop.point(_INVERT_LUT)
        self.image.paste(inverted, (x0, y0))

    def circle(self, cx: int, cy: int, r: int, color: int = 1, fill: bool = False):
        bbox = [cx - r, cy - r, cx + r, cy + r]
        self.draw.ellipse(bbox, outline=color, fill=color if fill else None)

    def _render_pixel_5x7(self, text: str, scale: int = 1) -> Image.Image:
        scale = max(1, scale)
        cache_key = ("pixel", scale, text)
        if cache_key in self._text_cache:
            return self._text_cache[cache_key]

        w = max(1, len(text) * 6 * scale)
        h = max(1, 8 * scale)
        img = Image.new("1", (w, h), 0)
        for i, ch in enumerate(text):
            cols = FONT_5X7.get(ch, [0x00, 0x00, 0x00, 0x00, 0x00])
            for c_idx, col in enumerate(cols):
                for row in range(8):
                    if (col >> row) & 1:
                        x0 = (i * 6 + c_idx) * scale
                        y0 = row * scale
                        if scale == 1:
                            img.putpixel((x0, y0), 1)
                        else:
                            for dx in range(scale):
                                for dy in range(scale):
                                    img.putpixel((x0 + dx, y0 + dy), 1)

        if len(self._text_cache) > 512:
            self._text_cache.clear()
        self._text_cache[cache_key] = img
        return img

    def _render_supersampled_ttf(self, text: str, size: int, family: str) -> Image.Image:
        fam_key = (family or "default").lower().split()[0]
        cache_key = (fam_key, size, text)
        if cache_key in self._text_cache:
            return self._text_cache[cache_key]

        scale = 4
        thresh = 105
        if "bold" in (family or "").lower():
            path = FONT_FAMILIES.get("segoe_bold", "C:/Windows/Fonts/segoeuib.ttf")
        else:
            path = FONT_FAMILIES.get(fam_key, FONT_FAMILIES.get("segoe", "C:/Windows/Fonts/segoeui.ttf"))

        try:
            f_large = ImageFont.truetype(path, size * scale)
        except Exception:
            try:
                f_large = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", size * scale)
            except Exception:
                f_large = ImageFont.load_default()

        bbox = f_large.getbbox(text) if hasattr(f_large, 'getbbox') else (0, 0, len(text) * size * scale, size * scale)
        w_large = max(1, bbox[2] - bbox[0] + 8)
        h_large = max(1, bbox[3] - bbox[1] + 8)
        im_large = Image.new("L", (w_large, h_large), 0)
        d_large = ImageDraw.Draw(im_large)
        d_large.text((-bbox[0] + 4, -bbox[1] + 4), text, font=f_large, fill=255)

        w_1x = max(1, w_large // scale)
        h_1x = max(1, h_large // scale)
        im_small = im_large.resize((w_1x, h_1x), Image.LANCZOS)
        res = im_small.point(lambda p: 255 if p > thresh else 0, mode="1")

        if len(self._text_cache) > 512:
            self._text_cache.clear()
        self._text_cache[cache_key] = res
        return res

    def text(self, x: int, y: int, text_str: str, font_size: int = 10, color: int = 1, font_family: str = "default", line_spacing: int = 2):
        if not text_str:
            return

        fam_key = (font_family or "default").lower().split()[0]
        use_pixel = "pixel" in fam_key or fam_key in ("default", "5x7")

        if use_pixel:
            scale = 1 if font_size <= 10 else (2 if font_size <= 15 else 3)
            lines = text_str.split("\n") if "\n" in text_str else [text_str]
            curr_y = y
            for line in lines:
                if line:
                    glyph_img = self._render_pixel_5x7(line, scale)
                    if color == 1:
                        self.image.paste(glyph_img, (x, curr_y), mask=glyph_img)
                    else:
                        self.image.paste(0, (x, curr_y), mask=glyph_img)
                curr_y += 8 * scale + line_spacing
        else:
            lines = text_str.split("\n") if "\n" in text_str else [text_str]
            curr_y = y
            for line in lines:
                if line:
                    glyph_img = self._render_supersampled_ttf(line, font_size, font_family)
                    if color == 1:
                        self.image.paste(glyph_img, (x, curr_y), mask=glyph_img)
                    else:
                        self.image.paste(0, (x, curr_y), mask=glyph_img)
                    lh = glyph_img.height
                else:
                    lh = font_size
                curr_y += lh + line_spacing

    def text_size(self, text_str: str, font_size: int = 10, font_family: str = "default", line_spacing: int = 2) -> Tuple[int, int]:
        if not text_str:
            return (0, 0)

        fam_key = (font_family or "default").lower().split()[0]
        use_pixel = "pixel" in fam_key or fam_key in ("default", "5x7")

        if use_pixel:
            scale = 1 if font_size <= 10 else (2 if font_size <= 15 else 3)
            lines = text_str.split("\n") if "\n" in text_str else [text_str]
            max_w = max(len(l) * 6 * scale for l in lines)
            total_h = len(lines) * (8 * scale) + (len(lines) - 1) * line_spacing
            return (max_w, total_h)
        else:
            lines = text_str.split("\n") if "\n" in text_str else [text_str]
            max_w = 0
            total_h = 0
            for i, line in enumerate(lines):
                if line:
                    glyph_img = self._render_supersampled_ttf(line, font_size, font_family)
                    max_w = max(max_w, glyph_img.width)
                    total_h += glyph_img.height
                else:
                    total_h += font_size
                if i < len(lines) - 1:
                    total_h += line_spacing
            return (max_w, total_h)

    def icon(self, x: int, y: int, icon_name: str):
        ic = get_icon(icon_name)
        self.image.paste(ic, (x, y))

    # ==========================================
    # SSD1306 Page Buffer Converter
    # ==========================================
    def to_ssd1306_buffer(self) -> bytes:
        """
        Fast vector conversion of 128x64 1-bit image to 1024-byte SSD1306 page buffer.
        Uses NumPy np.packbits with bitorder='little' (< 0.04ms).
        """
        arr = np.asarray(self.image, dtype=bool)
        pages = arr.reshape(8, 8, 128).transpose((0, 2, 1))
        packed = np.packbits(pages, axis=2, bitorder="little")
        return packed.tobytes()

    # ==========================================
    # OLED Preview Generator for UI
    # ==========================================
    def to_rgb_preview(self, scale: int = 3, theme_name: str = "Cyan", grid: bool = True) -> Image.Image:
        """
        Ultra-fast vectorized colored RGB preview generator with intra-frame memoization.
        Prevents redundant re-renders when requested by both PreviewPanel & Floating HUD.
        """
        cache_key = (self._frame_id, scale, theme_name, grid)
        if self._cached_preview_key == cache_key and self._cached_preview_img is not None:
            return self._cached_preview_img

        bg_rgb, on_rgb = OLED_THEMES.get(theme_name, OLED_THEMES["Cyan"])

        # 1-bit boolean array (64, 128)
        arr = np.asarray(self.image, dtype=bool)

        # Vectorized color mapping
        rgb_arr = np.empty((self.height, self.width, 3), dtype=np.uint8)
        rgb_arr[~arr] = bg_rgb
        rgb_arr[arr] = on_rgb

        # Nearest neighbor scaling
        out_w = self.width * scale
        out_h = self.height * scale
        base_img = Image.fromarray(rgb_arr, mode="RGB")
        scaled_img = base_img.resize((out_w, out_h), Image.Resampling.NEAREST)

        # Fast phosphor pixel grid effect using vectorized array slicing
        if grid and scale >= 3:
            s_arr = np.array(scaled_img)
            s_arr[:, ::scale, :] = bg_rgb
            s_arr[::scale, :, :] = bg_rgb
            out_img = Image.fromarray(s_arr)
        else:
            out_img = scaled_img

        self._cached_preview_key = cache_key
        self._cached_preview_img = out_img
        return out_img
