"""Cuts tools/art/item-sheet.png (Joe's painted item sheet: 5 x 4 items on flat #131313,
in the order below) into assets/slot-icons.png, the sheet gear_panel.py draws slots from:
one 96px cell per item type (columns, in gear_panel.ICONS order) and per rarity (rows, in
gear_panel.ICON_ROWS order). Each rarity gets a glow in its colour; "none" is greyed.

    python tools/make_slot_icons.py
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SHEET = ["helm", "chest", "gloves", "pants", "boots",
         "amulet", "ring", "sword", "dagger", "axe",
         "mace", "staff", "polearm", "scythe", "bow",
         "crossbow", "wand", "focus", "totem", "shield"]
ICONS = ["helm", "chest", "gloves", "pants", "boots", "amulet", "ring", "sword", "dagger",
         "axe", "mace", "staff", "polearm", "scythe", "bow", "crossbow", "wand", "focus",
         "totem", "shield", "item"]   # "item": no picture (an empty off hand)
RARITIES = [("none", None), ("common", "#d9d9d9"), ("magic", "#7c7cff"), ("rare", "#f2e15b"),
            ("legendary", "#ef7d3a"), ("unique", "#c8a96a"), ("mythic", "#b48ae8")]
CELL, ITEM = 96, 76   # cell size, and the longest side of the item inside it


def cut(sheet, index):
    """One item on a transparent background, square, ITEM px across."""
    w, h = sheet.size[0] / 5, sheet.size[1] / 4
    col, row = index % 5, index // 5
    box = sheet.crop((round(col * w), round(row * h), round((col + 1) * w), round((row + 1) * h)))
    rgb = np.asarray(box, dtype=np.int16)
    background = np.median(np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3)]), 0)
    away = np.abs(rgb - background).max(axis=2)
    alpha = np.clip((away - 5) / 16, 0, 1)
    # Drop specks: keep only sizeable pieces of the item.
    count, labels, stats, _ = cv2.connectedComponentsWithStats((alpha > .3).astype(np.uint8))
    biggest = stats[1:, cv2.CC_STAT_AREA].max()
    keep = np.isin(labels, [i for i in range(1, count)
                            if stats[i, cv2.CC_STAT_AREA] > max(300, biggest * .05)])
    keep = cv2.dilate(keep.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    alpha = np.where(keep, alpha, 0)
    # Dark patches inside the item are close to the background colour: fill them in solid,
    # so the glow doesn't show through the item.
    solid = cv2.morphologyEx((alpha > .3).astype(np.uint8), cv2.MORPH_CLOSE,
                             np.ones((9, 9), np.uint8))
    outside = np.zeros((solid.shape[0] + 2, solid.shape[1] + 2), np.uint8)
    flood = solid.copy()
    cv2.floodFill(flood, outside, (0, 0), 2)
    holes = ((flood != 2) & (solid == 0)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(holes)
    big = np.isin(labels, [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] > 300])
    # Small holes only: a bow's string or a crossbow's frame enclose real gaps.
    inside = cv2.erode(((flood != 2) & ~big).astype(np.uint8), np.ones((3, 3), np.uint8))
    alpha = np.maximum(alpha, inside)
    ys, xs = np.nonzero(alpha > .05)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    item = np.dstack([rgb, alpha * 255]).astype(np.uint8)[y0:y1, x0:x1]
    image = Image.fromarray(item, "RGBA")
    scale = ITEM / max(image.size)
    return image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                        Image.LANCZOS)


def colour(hex_colour):
    return tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))


def dress(item, rarity):
    """The item in one rarity's look, centred in a CELL square."""
    cell = Image.new("RGBA", (CELL, CELL))
    at = ((CELL - item.width) // 2, (CELL - item.height) // 2)
    shape = Image.new("L", (CELL, CELL))
    shape.paste(item.getchannel("A"), at)
    if rarity is None:  # nothing wanted: grey and dim
        grey = item.convert("LA").convert("RGBA")
        grey = Image.eval(grey.convert("RGB"), lambda v: int(v * .6)).convert("RGBA")
        grey.putalpha(item.getchannel("A"))
        cell.alpha_composite(grey, at)
        return cell
    tint = colour(rarity)
    glow = shape.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * .75))
    halo = Image.new("RGBA", (CELL, CELL), tint + (0,))
    halo.putalpha(glow)
    cell.alpha_composite(halo)
    cell.alpha_composite(item, at)
    return cell


def main():
    sheet = Image.open(HERE / "art" / "item-sheet.png").convert("RGB")
    items = {name: cut(sheet, i) for i, name in enumerate(SHEET)}
    out = Image.new("RGBA", (CELL * len(ICONS), CELL * len(RARITIES)))
    for row, (_, tint) in enumerate(RARITIES):
        for column, name in enumerate(ICONS):
            if name in items:
                out.alpha_composite(dress(items[name], tint), (column * CELL, row * CELL))
    out.save(ROOT / "assets" / "slot-icons.png", optimize=True)
    print("Wrote assets/slot-icons.png")


if __name__ == "__main__":
    main()
