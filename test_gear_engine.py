import unittest
from gear_engine import *

T = DEMO_TARGET
BUILD = Build("t", {"helm": T})


def it(s, **kw):
    return from_shorthand(s, **kw)


class Table(unittest.TestCase):
    def test_agreed_table(self):
        rows = [("1*2*3*4*", 100, 100, "Perfect"), ("12*34", 87, 87, "Complete"),
                ("1*2*XX", 85, 97, "Good"), ("1234", 80, 80, "Complete"),
                ("12XX", 68, 80, "Good"), ("1*X3*X", 60, 92, "Good"),
                ("1*XXX", 50, 90, "Long shot"), ("1XXX", 40, 80, "Skip"),
                ("X2*XX", 35, 87, "Long shot")]
        for s, now, best, rating in rows:
            with self.subTest(s):
                c = craft(it(s), T)
                self.assertEqual((score(it(s), T), c.best, c.rating), (now, best, rating))

    def test_one_and_four_to_roll(self):
        self.assertEqual(craft(it("123X"), T).rating, "Great")
        self.assertEqual(craft(it("XXXX"), T).rating, "Forget it")
        self.assertEqual(score(it("X*XXX"), T), 2)

    def test_locked_uniques(self):
        t = SlotTarget(T.stats, "U")
        def u(s):
            i = it(s, rarity="unique"); i.name = "U"; return i
        self.assertGreater(score(u("1*XXX"), t), score(u("X234"), t))
        self.assertGreater(score(u("12XX"), t), score(u("1*XXX"), t))
        c = craft(u("1*XXX"), t)
        self.assertEqual((c.rating, c.to_roll, c.best), ("Great", 1, 78))
        i = u("123X"); i.modifiable = False
        self.assertEqual(craft(i, t).rating, "Locked")

    def test_enchanted_line(self):
        def mark(s, index, **kw):
            i = it(s, **kw); i.affixes[index].enchanted = True; return i
        self.assertEqual(craft(mark("123X", 3), T).rating, "Great")      # unwanted line
        self.assertEqual(craft(mark("123X", 0), T).rating, "Good")       # wrong pick
        self.assertEqual(craft(mark("12XX", 0), T).rating, "Long shot")
        u = mark("123X", 0, rarity="unique"); u.name = "U"
        self.assertEqual(craft(u, SlotTarget(T.stats, "U")).rating, "Locked")

    def test_legendary_can_still_be_cube_rerolled_after_enchant(self):
        item = from_shorthand("134X")
        item.affixes[0].enchanted = True
        c = craft(item, T)
        self.assertEqual((c.rating, c.to_roll), ("Good", 1))
        self.assertGreater(c.best, score(item, T))

    def test_unique_has_only_its_enchanted_line(self):
        target = SlotTarget(T.stats, "U")
        item = from_shorthand("134X", rarity="unique")
        item.name = "U"
        item.affixes[0].enchanted = True      # best stat: swapping it loses
        self.assertEqual(craft(item, target).rating, "Locked")
        item.affixes[0].enchanted = False
        item.affixes[2].enchanted = True      # priority 4 can become priority 2
        c = craft(item, target)
        self.assertEqual((c.rating, c.best), ("Good", 76))

    def test_verdicts(self):
        worn = {"helm": it("1234")}
        v = lambda s, **kw: evaluate(it(s, **kw), BUILD, worn).verdict
        self.assertEqual(v("1*2*XX"), "Equip")
        self.assertEqual(v("1*X3*X"), "Craft")
        self.assertEqual(v("12XX"), "Trash")          # best only ties equipped
        self.assertEqual(v("1XXX"), "Trash")
        self.assertEqual(v("X*XXX", rarity="unique"), "Keep")

    def test_craft_beats_keep_and_saved_build(self):
        other = Build("alt", {"helm": SlotTarget({"x1": 1, "x2": 2, "x3": 3, "p1": 4})})
        worn = {"helm": it("1234")}
        self.assertEqual(evaluate(it("1*X3*X"), BUILD, worn, [other]).verdict, "Craft")
        self.assertEqual(evaluate(it("1XXX"), BUILD, worn, [other]).verdict, "Keep")

    def test_two_rings_and_progress(self):
        b = Build("r", {"ring1": T, "ring2": T})
        worn = {"ring1": it("1*2*3*4*", slot="ring"), "ring2": it("1XXX", slot="ring")}
        self.assertEqual(evaluate(it("1234", slot="ring"), b, worn).slot, "ring2")
        self.assertEqual(gear_progress(b, worn), 70)

    def test_levelling(self):
        w = LevelItem("weapon", 100, 20)
        self.assertEqual(level_check(LevelItem("weapon", 120, 10), w), "Upgrade")
        a = LevelItem("armour", 100, 20)
        self.assertEqual(level_check(LevelItem("armour", 120, 10), a), "Your call")
        self.assertEqual(level_check(LevelItem("armour", 90, 10), a), "Not an upgrade")

    def test_levelling_dps_is_king(self):
        w = LevelItem("weapon", 100, 20)
        self.assertEqual(level_check(LevelItem("weapon", 90, 40, 2, 50), w), "Not an upgrade")
        self.assertEqual(level_check(LevelItem("weapon", 101), w), "Upgrade")

    def test_better_stats_beat_dps_at_endgame(self):
        worn, new = it("12XX"), it("1234")
        worn.dps, new.dps = 200, 100
        self.assertEqual(evaluate(new, BUILD, {"helm": worn}).verdict, "Equip")

    def test_example_build_loads(self):
        self.assertEqual(len(load_build("example_build.json").slots), 4)

    def test_interchangeable_stat_counts_in_full(self):
        b = load_build("dance_of_knives_starter.json")
        helm = b.slots["helm"]
        item = Item("helm", [Affix("Imbuement Skills")], "unique", "LEORIC'S CROWN")
        self.assertEqual(score(item, helm), 4)
        self.assertEqual(craft(item, helm).best, 44)

    def test_damage_per_second_breaks_ties(self):
        worn = {"helm": it("1234")}
        better, worse = it("1234"), it("1234")
        worn["helm"].dps, better.dps, worse.dps = 100, 110, 90
        self.assertEqual(evaluate(better, BUILD, worn).verdict, "Equip")
        self.assertNotEqual(evaluate(worse, BUILD, worn).verdict, "Equip")


class Hands(unittest.TestCase):
    def test_barbarian_one_hander_vs_both_one_handers(self):
        from gear_engine import Build, Item, SlotTarget, level_evaluate
        want = SlotTarget({"Strength": 1})
        build = Build("Barb", {f"weapon{n}": want for n in range(1, 5)})
        worn = {"weapon1": Item("weapon", name="BIG AXE", dps=90, kind="Two-Handed Axe"),
                "weapon2": Item("weapon", name="BIG MACE", dps=80, kind="Two-Handed Mace"),
                "weapon3": Item("weapon", name="GOOD SWORD", dps=40, kind="Sword"),
                "weapon4": Item("weapon", name="OLD AXE", dps=20, kind="Axe")}
        sword = Item("weapon", name="NEW SWORD", dps=30, kind="Sword")
        r = level_evaluate(sword, build, worn, "Strength")
        self.assertEqual((r.verdict, r.slot), ("Equip", "weapon4"))
        big = Item("weapon", name="NEW TWO-HANDER", dps=85, kind="Two-Handed Sword")
        self.assertEqual(level_evaluate(big, build, worn, "Strength").slot, "weapon2")
        totem = Item("weapon", name="TOTEM", dps=99, kind="Totem")
        self.assertFalse(any(hand_fits(totem, s, i) for s, i in worn.items()))

    def test_two_hander_never_in_empty_off_hand(self):
        from gear_engine import Item, hand_fits
        staff = Item("weapon", kind="Quarterstaff")
        self.assertEqual([hand_fits(staff, s) for s in ("weapon1", "weapon2")], [True, False])


if __name__ == "__main__":
    unittest.main()
