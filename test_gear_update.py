import tempfile
import unittest
from unittest import mock

import gear_paths
import gear_update as update

RELEASE = {"tag_name": "v1.2.0", "body": "Faster tooltips",
           "assets": [{"name": "GheedsGear-Setup-1.2.0.exe", "size": 10,
                       "browser_download_url": "https://example.com/setup.exe"}]}


class Updates(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = mock.patch.object(gear_paths, "DATA", gear_paths.Path(folder.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_versions_compare_as_numbers(self):
        self.assertGreater(update.as_tuple("v1.10.0"), update.as_tuple("1.9.9"))

    def test_offers_only_newer_releases(self):
        found = update.check("1.0.0", fetch=lambda url: RELEASE)
        self.assertEqual((found["version"], found["notes"]), ("1.2.0", "Faster tooltips"))
        self.assertIsNone(update.check("1.2.0", fetch=lambda url: RELEASE))
        self.assertIsNone(update.check("1.0.0", fetch=lambda url: {**RELEASE, "assets": []}))

    def test_a_capital_v_tag_works(self):
        found = update.check("1.0.0", fetch=lambda url: {**RELEASE, "tag_name": "V1.2.0"})
        self.assertEqual(found["version"], "1.2.0")

    def test_a_skipped_version_is_not_offered_again(self):
        update.skip(update.check("1.0.0", fetch=lambda url: RELEASE))
        self.assertIsNone(update.check("1.0.0", fetch=lambda url: RELEASE))
        newer = {**RELEASE, "tag_name": "v1.3.0"}
        self.assertIsNotNone(update.check("1.0.0", fetch=lambda url: newer))


if __name__ == "__main__":
    unittest.main()
