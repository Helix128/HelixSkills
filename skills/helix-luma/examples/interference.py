"""Render the Interference Plate as an RGB PNG using only Python's standard library."""

import argparse
import math
from pathlib import Path
import struct
import zlib


INK = (13, 23, 32)
PAPER = (36, 84, 89)
CONTOUR = (238, 195, 123)


def smoothstep(start, end, value):
    t = min(1, max(0, (value - start) / (end - start)))
    return t * t * (3 - 2 * t)


def render(width, height, phase):
    rows = bytearray()
    for row in range(height):
        rows.append(0)  # PNG scanline filter: none.
        y = (height / 2 - row - 0.5) / height
        for column in range(width):
            x = (column + 0.5 - width / 2) / height
            left = math.hypot(x + 0.29, y - 0.10)
            right = math.hypot(x - 0.25, y + 0.07)
            level = 12 * (left + 0.68 * right) + phase * math.sin(7 * y + 4 * x)
            distance = abs(level - math.floor(level + 0.5))
            line = 1 - smoothstep(0.035, 0.035 + 20 / height, distance)
            vignette = 1 - smoothstep(0.12, 0.82, math.hypot(x, y))
            for ink, paper, contour in zip(INK, PAPER, CONTOUR):
                base = ink + (paper - ink) * vignette
                rows.append(round(base + (contour - base) * line * vignette))

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"sRGB", b"\x00")
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="path to a new PNG")
    parser.add_argument("--width", type=int, default=900)
    parser.add_argument("--height", type=int, default=600)
    parser.add_argument("--phase", type=float, default=0.6, help="contour displacement in cycles")
    args = parser.parse_args()
    if not (1 <= args.width <= 4096 and 1 <= args.height <= 4096):
        parser.error("width and height must be between 1 and 4096")
    if not -4 <= args.phase <= 4:
        parser.error("phase must be between -4 and 4")
    if args.output.suffix.lower() != ".png":
        parser.error("output must end in .png")
    if args.output.exists():
        parser.error("output already exists")
    try:
        pixels = render(args.width, args.height, args.phase)
        with args.output.open("xb") as output:
            output.write(pixels)
    except OSError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
