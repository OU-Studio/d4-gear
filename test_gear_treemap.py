import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from gear_live import tree_spots
from gear_treemap import TreeMap

SHOT = str(Path(__file__).resolve().parent / "test_shots" / "f7f65000-image.png")


@unittest.skipUnless(Path(SHOT).exists(), "needs the skill tree screenshot")
class Tree(unittest.TestCase):
    def setUp(self):
        self.tree = cv2.imread(SHOT)
        self.h, self.w = self.tree.shape[:2]

    def view(self, dx, dy, zoom):
        move = np.float32([[zoom, 0, (1 - zoom) * self.w / 2 + dx],
                           [0, zoom, (1 - zoom) * self.h / 2 + dy]])
        return cv2.warpAffine(self.tree, move, (self.w, self.h)), move

    def test_finds_a_skill_after_dragging_and_zooming(self):
        with tempfile.TemporaryDirectory() as d:
            tree = TreeMap(d)
            first, _ = self.view(0, 0, 1)
            tree.learn("dark-shroud", (1600, 752), tree.locate(first, start=True))
            again = TreeMap(d)  # saved and loaded
            for dx, dy, zoom in [(150, -80, 1), (0, 0, 1.3), (200, 100, 0.8), (-600, 50, 1)]:
                picture, move = self.view(dx, dy, zoom)
                found = again.locate(picture)
                self.assertIsNotNone(found)
                x, y, _ = again.on_screen(found)["dark-shroud"]
                want = move @ np.array([1600, 752, 1])
                self.assertLess(np.hypot(x - want[0], y - want[1]), 3)
            spots = tree_spots(again.on_screen(found), {"dark-shroud": ("15", "add")},
                               {"dark-shroud"})
            self.assertEqual(spots[0][3:], ("15", "add"))

    def test_ring_goes_in_the_middle_of_the_node(self):
        from gear_treemap import snap
        for (x, y), skill in [((1608, 748), True), ((1350, 545), False), ((1468, 683), False)]:
            for dx, dy in [(0, 0), (10, 9), (-12, 6), (8, -12)] + ([(30, 30), (-30, 30)] if skill else []):
                sx, sy = snap(self.tree, x + dx, y + dy, 48, skill)
                self.assertLess(np.hypot(sx - x, sy - y), 2.5, (x, y, dx, dy))

    def test_node_picture_pins_the_ring(self):
        tree = TreeMap()
        first, _ = self.view(0, 0, 1)
        tree.learn("dark-shroud", (1590, 760), tree.locate(first, start=True), first, True)
        for dx, dy, zoom in [(237, -91, 1), (0, 0, 1.25), (-310, 120, 0.85)]:
            picture, move = self.view(dx, dy, zoom)
            found = tree.locate(picture)
            x, y, _ = tree.on_screen(found, picture)["dark-shroud"]
            want = move @ np.array([1608, 748, 1])
            self.assertLess(np.hypot(x - want[0], y - want[1]), 2.5, (dx, dy, zoom))

    def test_not_the_tree(self):
        tree = TreeMap()
        tree.locate(self.view(0, 0, 1)[0], start=True)
        noise = np.random.default_rng(1).integers(0, 255, self.tree.shape, np.uint8)
        self.assertIsNone(tree.locate(noise))
        self.assertIsNone(TreeMap().locate(noise))  # an empty map never starts by itself


if __name__ == "__main__":
    unittest.main()
