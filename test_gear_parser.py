import unittest
from pathlib import Path

import gear_engine as engine
from gear_parser import parse, read_lines, skipped

STARTER_LOG = Path(__file__).parent / "test_data" / "starter_gear_log.txt"
CHARMS_LOG = Path(__file__).parent / "test_data" / "charms_seals_log.txt"


def block(*body):
    return ["TEST GLOVES", "Ancestral Rare Gloves", "900 Item Power", "801 Armor", "",
            *body, "Requires Level 70", "Sell Value: 1 Gold", "Durability: 100/100. Tempers: 4/4"]


class Parser(unittest.TestCase):
    def test_missing_range_means_ga(self):
        s = parse(["EQUIPPED"] + block("+225 Dexterity", "", "+10.6% Critical Strike Chance [7.0 - 8.0]%"))[0]
        self.assertEqual([(a.name, a.ga) for a in s.item.affixes],
                         [("Dexterity", True), ("Critical Strike Chance", False)])
        self.assertTrue(s.equipped)
        self.assertEqual((s.item.slot, s.max_tempers), ("gloves", 4))

    def test_socket_lines_ignored(self):
        s = parse(block("+3 to Dance of Knives [2 - 3]", "Imprinted: something", "+450 Poison Resistance"))[0]
        self.assertEqual([a.name for a in s.item.affixes], ["Dance of Knives"])

    def test_weapon_damage_dps_and_unmodifiable(self):
        s = parse(["TEST BOW", "Legendary Bow", "850 Item Power", "3,707 Damage Per Second", "",
                   "[2,858 - 3,882] Damage per Hit", "", "1.10 Attacks per Second (Fast)", "",
                   "+300 Weapon Damage [153 - 255]", "Requires Level 70", "Unmodifiable",
                   "Sell Value: 1 Gold", "Durability: 90/100"])[0]
        self.assertEqual([a.name for a in s.item.affixes], ["Weapon Damage"])
        self.assertEqual((s.item.dps, s.item.modifiable), (3707, False))

    def test_white_starter_gear_has_no_rarity_line(self):
        scans = parse(read_lines(STARTER_LOG))
        self.assertEqual([(s.item.name, s.item.rarity, s.item.slot, s.kind) for s in scans],
                         [("HIDE TUNIC", "common", "chest", "Chest Armor"),
                          ("HIDE GLOVES", "common", "gloves", "Gloves"),
                          ("HIDE PANTS", "common", "pants", "Pants"),
                          ("HIDE BOOTS", "common", "boots", "Boots"),
                          ("CLUB", "common", "weapon", "Mace"),
                          ("TOTEM", "common", "weapon", "Totem")])
        self.assertEqual([s.label for s in scans],
                         ["", "Hands", "Legs", "Feet", "Main Hand", "Off-Hand"])
        self.assertEqual([s.item.armor for s in scans[:4]], [26, 8, 19, 8])
        self.assertEqual([s.item.dps for s in scans[4:]], [22, 22])
        for s in scans:
            self.assertEqual((s.item_power, s.item.affixes, s.stat_lines), (10, [], ()))
        self.assertEqual([s.equipped for s in scans], [True] * 6)  # all say "Unequip"

    def test_white_gear_cannot_be_crafted(self):
        pants = parse(read_lines(STARTER_LOG))[2].item
        target = engine.SlotTarget({"Armor": 1, "Maximum Life": 2})
        self.assertEqual(engine.score(pants, target), 0.0)
        self.assertEqual(engine.craft(pants, target).rating, engine.WHITE)

    def test_right_click_action_decides_worn(self):
        bag = parse(["Legs", "EQUIPPED", "HIDE PANTS", "Pants", "10 Item Power", "19 Armor",
                     "Sell Value: 2 Gold", "Durability: 100/100", "Right mouse button", "Equip"])[0]
        self.assertEqual((bag.equipped, bag.label), (False, ""))
        worn = parse(["HIDE TUNIC", "Chest Armor", "10 Item Power", "26 Armor",
                      "Sell Value: 2 Gold", "Durability: 100/100", "Right mouse button", "Unequip"])[0]
        self.assertTrue(worn.equipped)

    def test_comparison_mode_bag_items(self):
        """Shift comparison on: bag items are read under an EQUIPPED heading,
        stats carry (+N) differences, and the worn item's lost stats follow."""
        scans = parse(read_lines(Path(__file__).parent / "test_data" / "compare_bag_log.txt"))
        self.assertEqual([s.item.name for s in scans],
                         ["CRIMSON CLUB", "VIGOROUS CLUB", "DETERMINED CLUB", "FEROCIOUS CLUB",
                          "CRIMSON CLUB", "TOTEM"])
        self.assertFalse(any(s.equipped for s in scans))
        self.assertEqual([[(a.name, a.ga) for a in s.item.affixes] for s in scans],
                         [[("Weapon Damage", False)], [("Maximum Life", False)],
                          [("Willpower", False)], [("All Damage Multiplier", False)],
                          [("Weapon Damage", False)], []])
        self.assertEqual(scans[2].item.values, {"Willpower": 4})
        self.assertEqual([s.item.dps for s in scans], [25, 24, 24, 25, 27, 22])

    def test_title_lines_are_not_white_items(self):
        self.assertEqual(parse(["Legs", "EQUIPPED", "Some Heading", "10 Item Power"]), [])

    def test_charms_and_seals_are_not_gear(self):
        lines = read_lines(CHARMS_LOG)  # set, unique and worn charms, a seal; comparison on
        self.assertEqual(parse(lines), [])
        self.assertTrue(skipped(lines))
        for kind in ("Set Charm", "Unique Charm", "Ancestral Unique Charm", "Legendary Horadric Seal"):
            self.assertEqual(parse(["SOME CHARM", kind, "850 Item Power", "",
                                    "+50% Gold Drop Rate +[50 - 100]%", "Sell Value: 1 Gold"]), [])

    def test_horadric_items_keep_rarity_and_slot(self):
        """"Horadric Legendary Pants": the prefix must not turn them into white weapons."""
        worn, bag = parse(read_lines(Path(__file__).parent / "test_data" / "horadric_pants_log.txt"))
        for s in (worn, bag):
            self.assertEqual((s.item.slot, s.item.rarity, s.item_power, s.item.armor),
                             ("pants", "legendary", 850, 1594))
        self.assertEqual((worn.equipped, bag.equipped), (True, False))
        self.assertEqual([a.name for a in bag.item.affixes],
                         ["Willpower", "Maximum Life", "Armor", "Cold Resistance"])

    def test_charm_slot_lines_do_not_hide_gear(self):
        lines = ["Charm", "EQUIPPED"] + block("+225 Dexterity")
        self.assertFalse(skipped(lines))
        self.assertEqual(len(parse(lines)), 1)


if __name__ == "__main__":
    unittest.main()
