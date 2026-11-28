import unittest
from gear_parser import parse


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


if __name__ == "__main__":
    unittest.main()
