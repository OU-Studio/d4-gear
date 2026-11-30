import unittest

import gear_overlay as overlay


class TipRowsTest(unittest.TestCase):
    def test_values_go_right_and_price_goes_to_the_footer(self):
        body, footer = overlay.tip_rows([
            "Gheed: ~4.2M (12 sold)   F8: send to Gheed", "Better than worn",
            "Worn: 52%", "DPS +1,240", "DPS -310", "Craft: Good, up to 80%", ""])
        self.assertEqual(body, [("text", "Better than worn"),
                                ("pair", "Worn", "52%", "muted"),
                                ("pair", "DPS", "+1,240", "good"),
                                ("pair", "DPS", "-310", "bad"),
                                ("pair", "Craft: Good", "up to 80%", "")])
        self.assertEqual(footer, [("price", "~4.2M (12 sold)", "F8: send to Gheed")])

    def test_sentences_stay_text(self):
        body, _ = overlay.tip_rows(["Build: 5 points, you have 3", "", "",
                                    "Starter version: 82%, craft to 90%"])
        self.assertEqual(body, [("text", "Build: 5 points, you have 3"), ("gap",),
                                ("text", "Starter version: 82%, craft to 90%")])

    def test_a_number_after_a_verdict_keeps_its_colour(self):
        self.assertEqual(overlay.verdict_style("Equip 2"), ("EQUIP 2", overlay.GOOD))


if __name__ == "__main__":
    unittest.main()
