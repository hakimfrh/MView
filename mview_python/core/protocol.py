"""
MView Communication Protocol
Implements binary frame encoding for SSD1306/SH1106 (1032 bytes)
and text-based bidirectional command handling.
"""

from typing import Tuple, Optional, Callable
import struct
import functools
import operator

HEADER_MAGIC = bytes([0xAA, 0x55])
FRAME_TYPE_OLED = 0x01   # Raw uncompressed 1024-byte frame
FRAME_TYPE_RLE = 0x02    # PackBits RLE compressed frame
PAYLOAD_SIZE = 1024
PACKET_TOTAL_SIZE = 1032
FOOTER_MAGIC = bytes([0x55, 0xAA])


def compress_packbits(data: bytes) -> bytes:
    """
    Ultra-fast PackBits byte-level RLE compression (< 0.1ms).
    Significantly shrinks 1024-byte OLED binary buffers down to 200 - 450 bytes.
    Control byte encoding:
    - 0 to 127: (n + 1) literal bytes follow
    - 129 to 255: repeat next byte (257 - n) times
    """
    mv = memoryview(data)
    n = len(data)
    i = 0
    out = bytearray()

    while i < n:
        b = mv[i]
        run = 1
        max_run = min(128, n - i)
        while run < max_run and mv[i + run] == b:
            run += 1

        if run >= 3 or (run >= 2 and b == 0):
            out.append(257 - run)
            out.append(b)
            i += run
        else:
            lit_start = i
            lit_len = 0
            while i < n and lit_len < 128:
                rem = n - i
                if rem >= 3 and mv[i] == mv[i + 1] == mv[i + 2]:
                    break
                if rem >= 2 and mv[i] == 0 and mv[i + 1] == 0:
                    break
                lit_len += 1
                i += 1
            out.append(lit_len - 1)
            out.extend(mv[lit_start:lit_start + lit_len])

    return bytes(out)


def decompress_packbits(comp: bytes, expected_len: int = 1024) -> bytes:
    """Decompresses PackBits RLE byte stream back to exact uncompressed buffer"""
    out = bytearray()
    i = 0
    n = len(comp)

    while i < n and len(out) < expected_len:
        b = comp[i]
        i += 1
        if b <= 127:
            count = b + 1
            out.extend(comp[i:i + count])
            i += count
        elif b > 128:
            count = 257 - b
            val = comp[i]
            i += 1
            out.extend(bytes([val]) * count)

    if len(out) < expected_len:
        out.extend(bytes(expected_len - len(out)))

    return bytes(out[:expected_len])


def build_frame_packet(page_buffer_1024: bytes, compress: bool = True) -> bytes:
    """
    Encapsulates 1024-byte SSD1306 page buffer into MView packet.
    If compress=True, dynamically applies PackBits RLE compression:
    - FRAME_TYPE_RLE (0x02): typically 200 - 450 bytes (enables rock-solid 30 FPS over Bluetooth)
    - FRAME_TYPE_OLED (0x01): raw 1024 bytes (fallback if buffer has low compressibility)
    """
    if len(page_buffer_1024) != PAYLOAD_SIZE:
        raise ValueError(f"Payload size must be {PAYLOAD_SIZE} bytes, got {len(page_buffer_1024)}")

    if compress:
        compressed = compress_packbits(page_buffer_1024)
        if len(compressed) < PAYLOAD_SIZE - 16:
            payload = compressed
            frame_type = FRAME_TYPE_RLE
        else:
            payload = page_buffer_1024
            frame_type = FRAME_TYPE_OLED
    else:
        payload = page_buffer_1024
        frame_type = FRAME_TYPE_OLED

    p_len = len(payload)
    checksum = functools.reduce(operator.xor, payload, 0)

    packet = bytearray(5 + p_len + 3)
    packet[0:2] = HEADER_MAGIC
    packet[2] = frame_type
    packet[3] = (p_len >> 8) & 0xFF
    packet[4] = p_len & 0xFF
    packet[5:5 + p_len] = payload
    packet[5 + p_len] = checksum
    packet[5 + p_len + 1:5 + p_len + 3] = FOOTER_MAGIC

    return bytes(packet)


def parse_esp32_message(raw_line: str) -> Tuple[str, Optional[str]]:
    """
    Parses incoming ASCII lines from ESP32.
    Returns: (event_type, value)
    e.g.
    'CMD:NEXT' -> ('NEXT', None)
    'CMD:TEMPLATE_NEXT' -> ('TEMPLATE_NEXT', None)
    'BAT:85' -> ('BATTERY', '85')
    'PING' -> ('PING', None)
    """
    line = raw_line.strip()
    if not line:
        return ("", None)

    if line == "PING":
        return ("PING", None)

    if line.startswith("BAT:"):
        val = line.split(":", 1)[1]
        return ("BATTERY", val)

    if line.startswith("CMD:"):
        cmd = line.split(":", 1)[1]
        return (cmd, None)

    if line.startswith("RES:"):
        return ("RESPONSE", line)

    return ("UNKNOWN", line)


def build_response(command_type: str, arg: Optional[str] = None) -> bytes:
    """
    Builds the standard response string to send back to ESP32:
    e.g. RES:OK:NEXT\n, RES:OK:TEMPLATE:Music\n, RES:OK:BAT:85\n, PONG\n
    """
    if command_type == "PING":
        res = "PONG\n"
    elif command_type == "BATTERY" and arg is not None:
        res = f"RES:OK:BAT:{arg}\n"
    elif command_type == "TEMPLATE" and arg is not None:
        res = f"RES:OK:TEMPLATE:{arg}\n"
    elif command_type == "CONTRAST" and arg is not None:
        res = f"CMD:CONTRAST:{arg}\n"
    else:
        res = f"RES:OK:{command_type}\n"

    return res.encode("ascii")
