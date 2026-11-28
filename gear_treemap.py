"""Finds the skill tree on screen, wherever it has been dragged or zoomed to.

The first picture of the open tree becomes the map. Later pictures are lined up
with it by matching features (SIFT), and parts of the tree not seen before are
added, so the map grows as you drag around. Hovering a skill records where it
sits on the map, so it can be marked from then on without hovering.

Only reads the screen. Nothing is sent to the game.
"""
import json
from pathlib import Path

import cv2
import numpy as np

WORK_WIDTH = 1280      # pictures are shrunk to this width before matching
MIN_INLIERS = 25       # matched features needed to trust a position
GROW_INLIERS = 40      # ... and to add new parts to the map
CANVAS = 4             # the map can grow to this many screens across and down
NODE_RADIUS = 16       # a skill's size on the map, in map pixels


def tree_mask(height, width):
    """The part of the screen that moves with the tree (not the fixed boxes and bars)."""
    mask = np.full((height, width), 255, np.uint8)
    mask[:int(height * 0.11)] = 0                         # title and tabs
    mask[int(height * 0.89):] = 0                         # skill assignment bar
    mask[:int(height * 0.25), :int(width * 0.18)] = 0     # points spent box
    mask[:int(height * 0.17), int(width * 0.78):] = 0     # keyword search
    return mask


def snap(picture, x, y, r, skill=False):
    """The centre of the skill node under the mouse at (x, y), so its ring sits
    in the middle however the node was hovered. r: a skill node's radius on screen.
    skill: the big square kind (otherwise a diamond or a small round one)."""
    if picture is None or picture.ndim != 3:
        return x, y
    h, w = picture.shape[:2]
    half = int(r * 1.6)
    x0, y0 = max(0, int(x) - half), max(0, int(y) - half)
    crop = picture[y0:min(h, int(y) + half), x0:min(w, int(x) + half)]
    if crop.size == 0:
        return x, y
    mx, my = x - x0, y - y0
    # Squares and diamonds: their bright icons and frames.
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    bright = ((hsv[..., 2] > 105) & (hsv[..., 1] < 110)).astype(np.uint8)
    bright = cv2.morphologyEx(bright, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(bright)
    close = []
    for i in range(1, count):
        bx, by, bw, bh, area = stats[i]
        smallest = 0.6 * r if skill else 0.45 * r  # skills: not the "1/15" under them
        if smallest <= max(bw, bh) <= 2.4 * r and area >= (0.25 * r) ** 2:
            cx, cy = bx + bw / 2, by + bh / 2
            close.append((float(np.hypot(cx - mx, cy - my)), cx, cy))
    reach = 1.1 * r if skill else 0.75 * r
    close = [c for c in close if c[0] <= reach]
    if close:
        _, cx, cy = min(close)
        return cx + x0, cy + y0
    if skill:
        return x, y
    # Small round nodes are dark: find them as circles around the mouse.
    gray = cv2.GaussianBlur(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), (5, 5), 1)
    circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, 1, max(8, int(r * 0.6)),
                               param1=60, param2=18, minRadius=max(4, int(r * 0.25)),
                               maxRadius=max(6, int(r * 0.6)))
    near = [(float(np.hypot(cx - mx, cy - my)), cx, cy) for cx, cy, cr in
            ([] if circles is None else circles[0]) if np.hypot(cx - mx, cy - my) <= cr * 1.15]
    if near:
        _, cx, cy = min(near)
        return float(cx) + x0, float(cy) + y0
    return x, y


def to_gray(picture):
    return picture if picture.ndim == 2 else cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)


class TreeMap:
    """One class's tree: the map picture and where each known skill sits on it."""

    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else None
        self.sift = cv2.SIFT_create(nfeatures=2500)
        self.matcher = cv2.BFMatcher()
        self.image = self.cover = None
        self.points = np.zeros((0, 2), np.float32)
        self.descriptors = None
        self.nodes = {}
        self.patches = {}          # node -> (its picture, the zoom it was taken at)
        if self.folder:
            self._load()

    # Saving -----------------------------------------------------------------
    def _load(self):
        try:
            self.nodes = json.loads((self.folder / "nodes.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.nodes = {}
        try:
            zooms = json.loads((self.folder / "patches.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            zooms = {}
        for key, zoom in zooms.items():
            patch = cv2.imread(str(self.folder / "nodes" / f"{key}.png"), cv2.IMREAD_GRAYSCALE)
            if patch is not None and key in self.nodes:
                self.patches[key] = (patch, zoom)
        if not (self.folder / "map.png").exists():
            return
        image = cv2.imread(str(self.folder / "map.png"), cv2.IMREAD_GRAYSCALE)
        cover = cv2.imread(str(self.folder / "cover.png"), cv2.IMREAD_GRAYSCALE)
        if image is not None and cover is not None and image.shape == cover.shape:
            self.image, self.cover = image, cover > 0
            kp, des = self.sift.detectAndCompute(image, cover.astype(np.uint8) * 255)
            self._set_features(np.float32([k.pt for k in kp]).reshape(-1, 2), des)

    def save(self, picture=True):
        if not self.folder:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "nodes.json").write_text(json.dumps(self.nodes, indent=1),
                                                encoding="utf-8")
        if picture and self.image is not None:
            cv2.imwrite(str(self.folder / "map.png"), self.image)
            cv2.imwrite(str(self.folder / "cover.png"), self.cover.astype(np.uint8) * 255)

    def forget(self):
        """Start the map again (for example after changing screen size)."""
        self.image = self.cover = self.descriptors = None
        self.points = np.zeros((0, 2), np.float32)
        self.nodes, self.patches = {}, {}
        if self.folder:
            for name in ("map.png", "cover.png", "nodes.json", "patches.json"):
                (self.folder / name).unlink(missing_ok=True)

    def _set_features(self, points, descriptors):
        self.points = points if descriptors is not None else np.zeros((0, 2), np.float32)
        self.descriptors = descriptors

    # Lining up ----------------------------------------------------------------
    def locate(self, picture, start=False):
        """The screen-to-map transform (2x3) for a screenshot, or None if the tree
        isn't on screen. start=True lets an empty map begin with this picture."""
        gray = to_gray(picture)
        height, width = gray.shape
        scale = WORK_WIDTH / width
        small = cv2.resize(gray, (WORK_WIDTH, round(height * scale)), interpolation=cv2.INTER_AREA)
        mask = tree_mask(*small.shape)
        to_small = np.array([[scale, 0, 0], [0, scale, 0], [0, 0, 1]])
        if self.image is None:
            if not start:
                return None
            return self._begin(small, mask) @ to_small
        kp, des = self.sift.detectAndCompute(small, mask)
        if des is None or self.descriptors is None or len(kp) < MIN_INLIERS:
            return None
        pairs = [m[0] for m in self.matcher.knnMatch(des, self.descriptors, k=2)
                 if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
        if len(pairs) < MIN_INLIERS:
            return None
        here = np.float32([kp[p.queryIdx].pt for p in pairs])
        there = self.points[[p.trainIdx for p in pairs]]
        move, kept = cv2.estimateAffinePartial2D(here, there, method=cv2.RANSAC,
                                                 ransacReprojThreshold=3.0)
        if move is None or int(kept.sum()) < MIN_INLIERS:
            return None
        zoom = float(np.hypot(move[0, 0], move[1, 0]))
        if not 0.2 < zoom < 5:
            return None
        if int(kept.sum()) >= GROW_INLIERS:
            self._grow(small, mask, move, kp, des)
        return np.vstack([move, [0, 0, 1]]) @ to_small

    def _begin(self, small, mask):
        h, w = small.shape
        self.image = np.zeros((h * CANVAS, w * CANVAS), np.uint8)
        self.cover = np.zeros(self.image.shape, bool)
        place = np.float32([[1, 0, w * (CANVAS - 1) / 2], [0, 1, h * (CANVAS - 1) / 2]])
        kp, des = self.sift.detectAndCompute(small, mask)
        self._grow(small, mask, place, kp, des, first=True)
        return np.vstack([place, [0, 0, 1]])

    def _grow(self, small, mask, move, kp, des, first=False):
        """Add the parts of this picture the map hasn't got yet."""
        size = self.image.shape[::-1]
        seen = cv2.warpAffine(mask, move, size, flags=cv2.INTER_NEAREST) > 0
        new = seen & ~self.cover
        if not first and new.sum() < 0.15 * seen.sum():
            return
        picture = cv2.warpAffine(small, move, size)
        self.image[new] = picture[new]
        self.cover |= seen
        if des is None:
            return
        spots = cv2.transform(np.float32([k.pt for k in kp]).reshape(-1, 1, 2), move)
        spots = spots.reshape(-1, 2)
        inside = [i for i, (x, y) in enumerate(spots)
                  if 0 <= int(y) < size[1] and 0 <= int(x) < size[0] and new[int(y), int(x)]]
        if inside:
            self._set_features(
                np.vstack([self.points, spots[inside]]).astype(np.float32),
                des[inside] if self.descriptors is None else
                np.vstack([self.descriptors, des[inside]]))
        self.changed = True

    # Skills ---------------------------------------------------------------------
    def learn(self, key, cursor, transform, picture=None, skill=False):
        """Remember that the skill `key` is under the mouse at `cursor`.
        With the screenshot, the spot is moved to the middle of the node."""
        zoom = float(np.hypot(transform[0, 0], transform[1, 0]))
        cursor = snap(picture, cursor[0], cursor[1], NODE_RADIUS / zoom, skill)
        x, y = (transform @ np.array([cursor[0], cursor[1], 1.0]))[:2]
        # One node per spot: anything placed on top of this one was placed wrongly.
        for other in [k for k, (ox, oy) in self.nodes.items()
                      if k != key and np.hypot(ox - x, oy - y) < NODE_RADIUS * 0.6]:
            del self.nodes[other]
        self.nodes[key] = [round(float(x), 1), round(float(y), 1)]
        self.patches.pop(key, None)
        if picture is not None and picture.ndim == 3:
            self._keep_patch(key, picture, cursor, NODE_RADIUS / zoom)
        self.save(picture=getattr(self, "changed", True))
        self.changed = False

    def _keep_patch(self, key, picture, centre, r):
        """A small picture of the node, to find it exactly on later screenshots."""
        x, y, half = int(centre[0]), int(centre[1]), int(r * 1.1)
        patch = to_gray(picture)[max(0, y - half):y + half, max(0, x - half):x + half]
        if patch.shape[0] < half or patch.shape[1] < half:
            return
        zoom = NODE_RADIUS / r      # map pixels per screen pixel when it was taken
        self.patches[key] = (patch, zoom)
        if self.folder:
            (self.folder / "nodes").mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(self.folder / "nodes" / f"{key}.png"), patch)
            (self.folder / "patches.json").write_text(
                json.dumps({k: z for k, (_, z) in self.patches.items()}), encoding="utf-8")

    def on_screen(self, transform, picture=None):
        """Every known skill's screen position and radius for this transform.
        With a screenshot, each node with a saved picture is looked for close to
        where the map puts it, and placed exactly where it is found."""
        back = cv2.invertAffineTransform(transform[:2])
        zoom = float(np.hypot(back[0, 0], back[1, 0]))
        gray = to_gray(picture) if picture is not None else None
        out = {}
        for key, (x, y) in self.nodes.items():
            sx, sy = back @ np.array([x, y, 1.0])
            r = NODE_RADIUS * zoom
            if gray is not None and key in self.patches:
                sx, sy = self._find_patch(gray, key, sx, sy, r, transform)
            out[key] = (float(sx), float(sy), r)
        return out

    def _find_patch(self, gray, key, x, y, r, transform):
        patch, taken = self.patches[key]
        now = float(np.hypot(transform[0, 0], transform[1, 0]))
        size = taken / now          # how much bigger the node is now than when taken
        if abs(size - 1) > 0.03:
            if not 0.4 < size < 2.5:
                return x, y
            patch = cv2.resize(patch, None, fx=size, fy=size, interpolation=cv2.INTER_AREA)
        ph, pw = patch.shape
        reach = int(r * 0.6)
        x0, y0 = int(x - pw / 2 - reach), int(y - ph / 2 - reach)
        if x0 < 0 or y0 < 0:
            return x, y
        area = gray[y0:y0 + ph + 2 * reach, x0:x0 + pw + 2 * reach]
        if area.shape[0] < ph + 2 or area.shape[1] < pw + 2:
            return x, y
        scores = cv2.matchTemplate(area, patch, cv2.TM_CCOEFF_NORMED)
        _, best, _, (bx, by) = cv2.minMaxLoc(scores)
        if best < 0.6:              # covered by the game's tooltip, or changed a lot
            return x, y
        return x0 + bx + pw / 2, y0 + by + ph / 2
