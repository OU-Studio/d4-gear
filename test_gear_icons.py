"""Runs against full-screen screenshots in test_shots/ (skipped if absent)."""
import unittest
from pathlib import Path

try:
    import cv2
    import gear_icons as icons
except ImportError:
    icons = None

from gear_engine import Affix, Item

SHOTS = Path(__file__).resolve().parent / "test_shots"
# file: (GA flags of the text's stat lines, expected icons that are real stats)
CASES = {
    "22c92c74": ([False] * 4, ["base"] * 4),
    "25207694": ([True], ["ga"]),
    "31adf8ab": ([True, False, False, False], ["ga", "base", "base", "enchanted"]),
    "413f198a": ([False] * 4, ["base", "base", "enchanted", "base"]),
    "561caa74": ([False] * 4, ["base"] * 3 + ["enchanted"]),
    "9a772dc3": ([True, True, True, False], ["ga"] * 3),
    "62f6f833": ([False] * 4, ["base", "base", "enchanted", "base"]),
    "a153d385": ([False] * 4, ["base"] * 4),
}


@unittest.skipUnless(icons and SHOTS.exists(), "needs image libraries and test_shots")
class Screens(unittest.TestCase):
    def test_screenshots(self):
        for name, (gas, expected) in CASES.items():
            with self.subTest(name):
                image = cv2.imread(str(SHOTS / f"{name}-image.png"))
                item = Item("x", [Affix(f"s{i}", ga) for i, ga in enumerate(gas)])
                self.assertTrue(icons.IconReader().read(item, image, cursor_x=3100))
                self.assertEqual(len(item.affixes), len(expected))
                self.assertEqual([a.enchanted for a in item.affixes],
                                 [e == "enchanted" for e in expected])

    def test_no_tooltip_changes_nothing(self):
        image = cv2.imread(str(SHOTS / "7918d7ce-image.png"))
        item = Item("x", [Affix("a"), Affix("b")])
        self.assertFalse(icons.IconReader().read(item, image, cursor_x=3100))
        self.assertEqual(len(item.affixes), 2)


if __name__ == "__main__":
    unittest.main()
