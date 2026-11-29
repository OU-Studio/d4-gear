"""Read the stat icons beside a tooltip: base, Greater Affix, enchanted,
tempered and transfigured. Needs: pip install pillow opencv-python-headless
"""
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ICON_DIR = Path(getattr(__import__("sys"), "_MEIPASS", Path(__file__).resolve().parent)) / "icons"
BASE_WIDTH = 3840       # screen width the icon pictures were cut from
THRESHOLD = 0.80
STAT_ICONS = {"base", "ga", "enchanted"}  # lines that are the item's own stats


@dataclass
class Hit:
    kind: str
    x: float            # centre
    y: float
    score: float


def load_templates(scale=1.0):
    out = {}
    for path in sorted(ICON_DIR.glob("*.png")):
        img = cv2.imread(str(path))
        if scale != 1.0:
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        out[path.stem] = img
    return out


def find_icons(image, templates):
    """All icons in a BGR image, strongest match winning where they overlap."""
    hits = []
    for kind, t in templates.items():
        if image.shape[0] < t.shape[0] or image.shape[1] < t.shape[1]:
            continue
        res = np.nan_to_num(cv2.matchTemplate(image, t, cv2.TM_CCOEFF_NORMED),
                            nan=0.0, posinf=0.0, neginf=0.0)
        for y, x in zip(*np.where(res >= THRESHOLD)):
            hits.append(Hit(kind, x + t.shape[1] / 2, y + t.shape[0] / 2, float(res[y, x])))
    kept = []
    for h in sorted(hits, key=lambda h: -h.score):
        if all(abs(h.x - k.x) > 14 or abs(h.y - k.y) > 14 for k in kept):
            kept.append(h)
    return kept


def find_tooltip_icons(image, templates, scale=1.0):
    """find_icons, but fast: locate stat-icon columns in greyscale first, then
    identify everything in a narrow strip around each column."""
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    xs = []
    for kind in sorted(STAT_ICONS):
        t = cv2.cvtColor(templates[kind], cv2.COLOR_BGR2GRAY)
        if grey.shape[0] < t.shape[0] or grey.shape[1] < t.shape[1]:
            continue
        res = np.nan_to_num(cv2.matchTemplate(grey, t, cv2.TM_CCOEFF_NORMED),
                            nan=0.0, posinf=0.0, neginf=0.0)
        xs += list(np.where(res >= THRESHOLD - 0.03)[1] + t.shape[1] / 2)
    strips = []
    half = int(36 * scale)
    for x in sorted(xs):
        lo, hi = max(0, int(x) - half), int(x) + half
        if strips and lo <= strips[-1][1]:
            strips[-1][1] = max(hi, strips[-1][1])
        else:
            strips.append([lo, hi])
    hits = []
    for lo, hi in strips:
        for h in find_icons(image[:, lo:hi], templates):
            h.x += lo
            hits.append(h)
    return hits


def columns(hits, tolerance):
    cols = []
    for h in sorted(hits, key=lambda h: h.x):
        if cols and h.x - cols[-1][-1].x <= tolerance:
            cols[-1].append(h)
        else:
            cols.append([h])
    return [sorted(c, key=lambda h: h.y) for c in cols]


def stat_runs(hits, scale=1.0):
    """Groups of stat icons stacked in one column: (run, icon that ended it)."""
    for col in columns(hits, 9 * scale):
        run = []
        for h in col:
            if run and h.y - run[-1].y > 140 * scale:
                yield run, None
                run = []
            if h.kind in STAT_ICONS:
                run.append(h)
            elif run:
                yield run, h
                run = []
        if run:
            yield run, None


def other_icon_below(image, templates, last, scale=1.0):
    """True if an icon we have no picture of (tempering has several) sits under
    the last stat icon. A faded or half-hidden stat icon does not count."""
    half = int(24 * scale)
    window = image[int(last.y + 28 * scale):int(last.y + 140 * scale),
                   max(0, int(last.x) - half):int(last.x) + half]
    if window.size == 0:
        return False
    if np.count_nonzero(cv2.cvtColor(window, cv2.COLOR_BGR2GRAY) > 150) < 60 * scale * scale:
        return False
    for kind in STAT_ICONS:
        t = templates[kind]
        if window.shape[0] >= t.shape[0] and window.shape[1] >= t.shape[1]:
            if np.nan_to_num(cv2.matchTemplate(window, t, cv2.TM_CCOEFF_NORMED)).max() >= 0.72:
                return False
    return True


def match_item(hits, affixes, scale=1.0, cursor_x=None, image=None, templates=None):
    """The run of icons that belongs to this item's text, or None if unsure."""
    good = []
    for run, end in stat_runs(hits, scale):
        n = len(run)
        if n > len(affixes):
            continue
        if n < len(affixes) and end is None and not (
                image is not None and other_icon_below(image, templates, run[-1], scale)):
            continue  # a missed icon must not delete a real stat
        # The text already says which lines are Greater Affixes: they must agree.
        if any(h.kind != "enchanted" and (h.kind == "ga") != a.ga
               for h, a in zip(run, affixes)):
            continue
        good.append(run)
    if not good:
        return None
    return max(good, key=lambda r: (len(r), -abs(r[0].x - cursor_x) if cursor_x is not None else 0,
                                    sum(h.score for h in r)))


def apply_icons(item, run):
    """Drop tempered/transfigured lines and mark the enchanted stat."""
    item.affixes = item.affixes[:len(run)]
    for affix, hit in zip(item.affixes, run):
        affix.enchanted = hit.kind == "enchanted"


class IconReader:
    def __init__(self, scale=None):
        self.scale = scale
        self.templates = None

    def read(self, item, image, cursor_x=None):
        """Update item from a BGR screen picture. True if the icons were read."""
        if not item.affixes:
            return True  # no stat lines, so no icons to look for
        scale = self.scale or 1.0
        if self.templates is None:
            self.templates = load_templates(scale)
        full, left = image, 0
        if cursor_x is not None:  # the tooltip is always close to the mouse
            left = max(0, int(cursor_x - 1400 * scale))
            image = image[:, left:int(cursor_x + 900 * scale)]
        hits = find_tooltip_icons(image, self.templates, scale)
        for h in hits:
            h.x += left
        run = match_item(hits, item.affixes, scale, cursor_x, full, self.templates)
        if run:
            apply_icons(item, run)
        return bool(run)


def grab_screen():
    """The primary monitor as a BGR array."""
    from PIL import ImageGrab
    return cv2.cvtColor(np.array(ImageGrab.grab().convert("RGB")), cv2.COLOR_RGB2BGR)
