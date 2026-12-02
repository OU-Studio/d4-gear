import unittest

import gear_panel as panel
from gear_engine import Affix, Item, SlotTarget


class SlotCardTest(unittest.TestCase):
    def setUp(self):
        self.target = SlotTarget({"Critical Strike Damage Multiplier": 1, "Willpower": 2,
                                  "Weapon Damage": 3, "Maximum Life": 4})
        self.item = Item("weapon", [Affix("Willpower", ga=True), Affix("Weapon Damage"),
                                    Affix("Maximum Life", enchanted=True)],
                         name="STELLAR BANE", dps=1850, item_power=900, kind="Mace")

    def states(self, card):
        return [(s["name"], s["state"], s["enchanted"]) for s in card["stats"]]

    def test_levelling_card_marks_greater_affixes(self):
        card = panel.slot_card("weapon1", self.target, self.item, core="Willpower")
        self.assertEqual(card["ilvl"], 900)
        self.assertEqual(self.states(card), [
            ("Critical Strike Damage Multiplier", "no", False),
            ("Willpower", "ga", False),
            ("Weapon Damage", "yes", False),
            ("Maximum Life", "yes", True)])

    def test_normal_card_marks_greater_affixes(self):
        card = panel.slot_card("weapon1", self.target, self.item)
        self.assertEqual([s["state"] for s in card["stats"]], ["no", "ga", "yes", "yes"])


if __name__ == "__main__":
    unittest.main()
