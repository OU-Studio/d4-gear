"""Moving Documents\\D4Gear to Documents\\Gheed's Gear."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import gear_paths


class MoveOldData(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.old, self.new = self.root / "D4Gear", self.root / "Gheed's Gear"

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_nothing_to_move(self):
        self.assertEqual(gear_paths.move_old_data(self.old, self.new), [])
        self.assertFalse(self.new.exists())

    def test_whole_folder_moves(self):
        self.write(self.old / "config.json", "{}")
        self.write(self.old / "gheed.json", '{"key": "k"}')
        self.write(self.old / "builds" / "a.json", "A")
        self.write(self.old / "skill trees" / "Rogue" / "map.png", "png")
        self.assertEqual(gear_paths.move_old_data(self.old, self.new), [])
        self.assertFalse(self.old.exists())
        self.assertEqual((self.new / "gheed.json").read_text(), '{"key": "k"}')
        self.assertEqual((self.new / "builds" / "a.json").read_text(), "A")
        self.assertEqual((self.new / "skill trees" / "Rogue" / "map.png").read_text(), "png")

    def test_merges_and_never_overwrites(self):
        self.write(self.old / "builds" / "a.json", "old A")
        self.write(self.old / "builds" / "b.json", "B")
        self.write(self.old / "config.json", "old")
        self.write(self.new / "builds" / "a.json", "new A")
        left = gear_paths.move_old_data(self.old, self.new)
        self.assertEqual((self.new / "builds" / "a.json").read_text(), "new A")
        self.assertEqual((self.new / "builds" / "b.json").read_text(), "B")
        self.assertEqual((self.new / "config.json").read_text(), "old")
        self.assertEqual(left, [self.old / "builds" / "a.json"])
        self.assertEqual((self.old / "builds" / "a.json").read_text(), "old A")

    def test_file_in_use_waits_for_next_start(self):
        self.write(self.old / "update-install.log", "log")
        self.write(self.old / "config.json", "{}")
        real_replace = gear_paths.os.replace
        real_unlink = Path.unlink

        def busy_replace(a, b):
            if Path(a).name in ("D4Gear", "update-install.log"):
                raise PermissionError("in use")
            return real_replace(a, b)

        def busy_unlink(self_, *args, **kw):
            if self_.name == "update-install.log" and self_.parent.name == "D4Gear":
                raise PermissionError("in use")
            return real_unlink(self_, *args, **kw)

        with mock.patch.object(Path, "rename", side_effect=PermissionError("in use")), \
                mock.patch.object(gear_paths.os, "replace", busy_replace), \
                mock.patch.object(Path, "unlink", busy_unlink), \
                mock.patch.object(gear_paths.time, "sleep"):
            left = gear_paths.move_old_data(self.old, self.new)
        self.assertEqual(left, [self.old / "update-install.log"])
        self.assertEqual((self.new / "config.json").read_text(), "{}")
        self.assertFalse((self.new / "update-install.log").exists())
        # Next start, once the updater has finished with it.
        self.assertEqual(gear_paths.move_old_data(self.old, self.new), [])
        self.assertEqual((self.new / "update-install.log").read_text(), "log")
        self.assertFalse(self.old.exists())

    def test_names(self):
        self.assertEqual(gear_paths.DATA.name, "Gheed's Gear")
        self.assertEqual(gear_paths.OLD_DATA.name, "D4Gear")
        self.assertEqual(gear_paths.DATA.parent.name, "Documents")


if __name__ == "__main__":
    unittest.main()
