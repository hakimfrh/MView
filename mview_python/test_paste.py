from PIL import Image
import sys

# Test the paste logic for color=1 and color=0
def test_paste():
    # 1. White on black
    bg = Image.new("1", (30, 20), 0)
    glyph = Image.new("1", (10, 8), 0)
    # put a box in glyph
    for x in range(2, 8):
        for y in range(2, 6):
            glyph.putpixel((x, y), 1)
    
    # paste with mask
    bg.paste(glyph, (5, 5), mask=glyph)
    assert bg.getpixel((7, 7)) == 1
    assert bg.getpixel((0, 0)) == 0
    print("White on black passed!")

    # 2. Black on white (inverted)
    bg_inv = Image.new("1", (30, 20), 1) # all white
    # we want to draw glyph in black (0)
    # In PIL: bg.paste(0, (5, 5), mask=glyph)
    bg_inv.paste(0, (5, 5), mask=glyph)
    assert bg_inv.getpixel((7, 7)) == 0  # black
    assert bg_inv.getpixel((0, 0)) == 1  # white
    print("Black on white passed!")

test_paste()
