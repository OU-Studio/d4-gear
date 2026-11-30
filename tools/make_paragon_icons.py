"""Cuts tools/art/paragon-sheet.webp (Joe's painted paragon sheet: an exact 8 x 4 grid on
flat #131313) into assets/paragon-icons.png, one 64px cell per picture in the same order:
cells 0-23 symbols (see gear_paragon.SYMBOLS), 24-29 the empty node frames (normal, magic,
rare, legendary, gate, glyph socket). The dark ground is made see-through so a symbol can
sit inside a frame.

    python tools/make_paragon_icons.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
CELL, COLUMNS, COUNT = 64, 8, 30


def main():
    sheet = Image.open(HERE / "art" / "paragon-sheet.webp").convert("RGB")
    step = sheet.size[0] / COLUMNS
    out = Image.new("RGBA", (COLUMNS * CELL, -(-COUNT // COLUMNS) * CELL), (0, 0, 0, 0))
    for i in range(COUNT):
        r, c = divmod(i, COLUMNS)
        box = (round(c * step) + 3, round(r * step) + 3,
               round((c + 1) * step) - 3, round((r + 1) * step) - 3)
        cell = np.asarray(sheet.crop(box).resize((CELL, CELL), Image.LANCZOS)).astype(float)
        light = cell.max(axis=2)
        alpha = np.clip((light - 26) / 40, 0, 1) * 255   # #131313 ground goes clear
        rgba = np.dstack([cell, alpha]).astype(np.uint8)
        out.paste(Image.fromarray(rgba, "RGBA"), (c * CELL, r * CELL))
    path = HERE.parent / "assets" / "paragon-icons.png"
    out.save(path)
    print(path, out.size)


if __name__ == "__main__":
    main()
