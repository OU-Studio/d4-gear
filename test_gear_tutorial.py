"""The first-run tutorial's words and its seen flag."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import gear_paths
import gear_tutorial as tutorial


class Tutorial(unittest.TestCase):
    def test_every_page_has_a_title_and_words(self):
        for page in range(len(tutorial.PAGES)):
            title, lines = tutorial.page_lines(page)
            self.assertTrue(title)
            self.assertTrue(lines)

    def test_panel_key_is_filled_in(self):
        text = " ".join(" ".join(tutorial.page_lines(p, "F9")[1]) for p in range(len(tutorial.PAGES)))
        self.assertIn("F9", text)
        self.assertNotIn("{key}", text)

    def test_covers_what_setup_depends_on(self):
        text = " ".join(" ".join(lines) for _, lines in tutorial.PAGES)
        for words in ("3rd Party Screen Reader", "Windowed", "HDR off", "Small or Medium",
                      "English", "browser button", "Unequip", "Clear worn gear",
                      "Levelling mode", "Hover a slot"):
            self.assertIn(words, text)

    def test_seen_once_finished(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(gear_paths, "DATA", Path(folder)):
            self.assertFalse(tutorial.seen())
            tutorial.mark_seen()
            self.assertTrue(tutorial.seen())


if __name__ == "__main__":
    unittest.main()
