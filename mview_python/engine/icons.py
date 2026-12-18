"""
Bitmap Icons Library (1-bit Monochrome)
Provides embedded bitmaps for CPU, RAM, GPU, WiFi, Audio, Mic, Battery, etc.
"""

from typing import Dict, Tuple, List
from PIL import Image, ImageDraw

# Icons stored as ASCII bitmaps ('.' = 0/black, '#' = 1/white)
BITMAPS: Dict[str, List[str]] = {
    # 8x8 CPU Icon
    "cpu_8": [
        ".######.",
        "#..##..#",
        "#.####.#",
        "##.##.##",
        "##.##.##",
        "#.####.#",
        "#..##..#",
        ".######."
    ],
    # 8x8 RAM Icon
    "ram_8": [
        "########",
        "#.#.#.##",
        "#.#.#.##",
        "#.#.#.##",
        "#.#.#.##",
        "#.#.#.##",
        "#......#",
        "########"
    ],
    # 8x8 GPU Icon
    "gpu_8": [
        "#######.",
        "#.....#.",
        "#.###.#.",
        "#.#.#.#.",
        "#.###.#.",
        "#.....#.",
        "#######.",
        "........"
    ],
    # 8x8 Speaker / Sound Icon
    "speaker_8": [
        "...#....",
        "..##..#.",
        ".###...#",
        "####...#",
        "####...#",
        ".###...#",
        "..##..#.",
        "...#...."
    ],
    # 8x8 Microphone Icon
    "mic_8": [
        "..####..",
        "..####..",
        "..####..",
        "..####..",
        ".#.##.#.",
        ".######.",
        "...##...",
        "..####.."
    ],
    # 8x8 Mute Icon
    "mute_8": [
        "...#.#..",
        "..##..#.",
        ".###.#..",
        "####..#.",
        "####.#..",
        ".###..#.",
        "..##.#..",
        "...#..#."
    ],
    # 8x8 WiFi Icon
    "wifi_8": [
        ".######.",
        "#......#",
        "..####..",
        ".#....#.",
        "...##...",
        "..#..#..",
        "....#...",
        "........"
    ],
    # 8x8 Disk Icon
    "disk_8": [
        ".######.",
        "#......#",
        "#..##..#",
        "#..##..#",
        "#......#",
        "########",
        "#.####.#",
        "########"
    ],
    # 8x8 Play Icon
    "play_8": [
        "#.......",
        "###.....",
        "#####...",
        "#######.",
        "#####...",
        "###.....",
        "#.......",
        "........"
    ],
    # 8x8 Pause Icon
    "pause_8": [
        "##...##.",
        "##...##.",
        "##...##.",
        "##...##.",
        "##...##.",
        "##...##.",
        "##...##.",
        "........"
    ],
    # 8x8 Music Note Icon
    "music_8": [
        "...####.",
        "...##.##",
        "...##..#",
        "...##..#",
        ".####..#",
        "######.#",
        "######..",
        ".####..."
    ],
    # 8x8 Battery Outline
    "battery_8": [
        ".#####..",
        ".#...#..",
        "###..###",
        "#......#",
        "#......#",
        "#......#",
        "#......#",
        "########"
    ],
    # 8x8 Lightning Bolt (Charging)
    "bolt_8": [
        "...##...",
        "..##....",
        ".####...",
        "...##...",
        "..##....",
        ".##.....",
        "#.......",
        "........"
    ],
    # 8x8 Thermometer
    "temp_8": [
        "..##....",
        "..##....",
        "..##....",
        "..##....",
        ".####...",
        ".####...",
        "..##....",
        "........"
    ],
    # 8x8 Clock
    "clock_8": [
        "..####..",
        ".#..#.#.",
        "#...#..#",
        "#...##.#",
        "#......#",
        "#......#",
        ".#....#.",
        "..####.."
    ]
}

_CACHE: Dict[str, Image.Image] = {}


def get_icon(name: str) -> Image.Image:
    """Returns a 1-bit PIL Image for the given icon name"""
    if name in _CACHE:
        return _CACHE[name]

    lines = BITMAPS.get(name, BITMAPS["cpu_8"])
    h = len(lines)
    w = len(lines[0])

    img = Image.new("1", (w, h), 0)
    draw = ImageDraw.Draw(img)

    for y, line in enumerate(lines):
        for x, ch in enumerate(line):
            if ch == "#":
                draw.point((x, y), fill=1)

    _CACHE[name] = img
    return img


def list_icons() -> List[str]:
    return list(BITMAPS.keys())
