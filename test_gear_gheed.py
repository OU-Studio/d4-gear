import unittest

import gear_gheed as gheed
import gear_parser as parser


class Gheed(unittest.TestCase):
    def test_gold(self):
        self.assertEqual(gheed.gold(2_100_000_000), "2.1B")
        self.assertEqual(gheed.gold(750e6), "750M")
        self.assertEqual(gheed.parse_gold("2.5b"), 2_500_000_000)
        self.assertEqual(gheed.parse_gold("1,500,000"), 1_500_000)
        self.assertIsNone(gheed.parse_gold("lots"))

    def test_only_tradeable_items_are_sent(self):
        scans = parser.parse(parser.read_lines("test_data/inventory_log.txt"))
        bound = [s for s in scans if s.bound]
        free = [s for s in scans if not s.bound]
        self.assertTrue(bound and free)
        self.assertIsNone(gheed.payload(bound[0]))
        item = gheed.payload(next(s for s in free if s.item.name == "SCOUT EMBRACE"))
        self.assertEqual((item["name"], item["slot"], item["item_power"]), ("Scout Embrace", "pants", 900))
        self.assertIn({"name": "Maximum Life", "ga": False, "value": 1395.0,
                       "text": "+1,395 Maximum Life"}, item["stats"])

    def test_game_line(self):
        self.assertEqual(gheed.game_line("+17 Dexterity +[16 - 19]"), "+17 Dexterity")
        self.assertEqual(gheed.game_line("x58% Damage Over Time Multiplier [30 - 60]%"),
                         "x58% Damage Over Time Multiplier")
        self.assertEqual(gheed.game_line("+1 to All Skills [1]"), "+1 to All Skills")

    def test_tooltip_line(self):
        self.assertEqual(gheed.Gheed.describe({"price": None, "count": 0}), "Gheed: no price yet")
        self.assertEqual(gheed.Gheed.describe(
            {"price": {"typical": 2.1e9}, "count": 4, "basis": "sold"}), "Gheed: ~2.1B (4 sold)")


class Unlock(unittest.TestCase):
    def test_trading_stays_hidden_until_the_code_is_typed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            g = gheed.Gheed(d)
            self.assertFalse(g.unlocked)
            self.assertIsNone(g.price_line("k", None))   # no price checks while locked
            self.assertFalse(g.unlock("not-the-code"))
            self.assertFalse(gheed.Gheed(d).unlocked)
            g.lock()
            self.assertFalse(gheed.Gheed(d).unlocked)


    def test_the_right_code_turns_trading_on_and_is_remembered(self):
        import hashlib
        import tempfile
        from unittest import mock
        salt = bytes.fromhex("00112233")
        digest = hashlib.pbkdf2_hmac("sha256", b"TEST-CODE", salt, 200_000).hex()
        with mock.patch.object(gheed, "UNLOCK_SALT", salt), \
                mock.patch.object(gheed, "UNLOCK_HASH", digest), \
                tempfile.TemporaryDirectory() as d:
            g = gheed.Gheed(d)
            self.assertTrue(g.unlock(" test-code "))
            self.assertTrue(gheed.Gheed(d).unlocked)
            g.lock()
            self.assertFalse(gheed.Gheed(d).unlocked)


if __name__ == "__main__":
    unittest.main()
