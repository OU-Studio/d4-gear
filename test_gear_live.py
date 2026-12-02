import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path

import gear_engine as engine
from gear_engine import Affix, Item
from gear_parser import Scanned

from gear_live import (IconMemory, LogTail, Scanner, Tracker, forget_worn, item_key, latest,
                       start)
from gear_overlay import Hotkeys, Hover, tip_position
from gear_panel import panel_model

HELM = """Head
EQUIPPED
TEST CROWN
Legendary Helm
900 Item Power
10 Armor

+10 Dexterity [1 - 20]

Requires Level 70
Sell Value: 1 Gold
Durability: 100/100. Tempers: 3/3
Right mouse button
"""
BAG = HELM.replace("Head\nEQUIPPED\n", "").replace("TEST CROWN", "BAG CROWN").replace(
    "+10 Dexterity [1 - 20]", "+30 Dexterity\n\n+9.0% Attack Speed [4 - 10]%")


def log(text):
    return "".join(f"[2026-11-28 10:00:00.000] [speech] {x}\n" for x in text.splitlines())


class Live(unittest.TestCase):
    def test_worn_then_bag_item(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "log.txt"
            path.write_text(log(HELM), encoding="utf-8")
            tracker, tail = start("dance_of_knives_starter.json", path, mark=Path(d) / "c.json")
            self.assertIn("helm", tracker.worn)
            with open(path, "a", encoding="utf-8") as f:
                f.write(log(BAG))
            self.assertEqual(tail.poll(now=1.0), [])  # still arriving
            scans = tail.poll(now=2.0)
            self.assertEqual(len(scans), 1)
            verdict, title, lines = latest(tracker, scans)
            self.assertIn("Bag Crown", title)
            self.assertEqual(tracker.worn["helm"].name, "TEST CROWN")

    def test_charms_and_seals_never_count_as_worn(self):
        charms = (Path(__file__).parent / "test_data" / "charms_seals_log.txt").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "log.txt"
            path.write_text(charms, encoding="utf-8")
            tracker, tail = start("dance_of_knives_starter.json", path, mark=Path(d) / "c.json")
            self.assertEqual(tracker.worn, {})
            with open(path, "a", encoding="utf-8") as f:
                f.write(charms)
            self.assertEqual(tail.poll(now=5.0), [])  # nothing for the tooltip
            self.assertEqual(tracker.worn, {})

    def test_clear_worn_gear_stays_cleared_after_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path, mark = Path(d) / "log.txt", Path(d) / "c.json"
            path.write_text(log(HELM), encoding="utf-8")
            tracker, tail = start("dance_of_knives_starter.json", path, mark=mark)
            self.assertIn("helm", tracker.worn)
            forget_worn(tracker, tail, mark)
            self.assertEqual(tracker.worn, {})
            tracker, tail = start("dance_of_knives_starter.json", path, mark=mark)
            self.assertEqual(tracker.worn, {})  # the old character isn't learned back
            with open(path, "a", encoding="utf-8") as f:
                f.write(log(HELM.replace("TEST CROWN", "NEW CROWN")))
            tracker, tail = start("dance_of_knives_starter.json", path, mark=mark)
            self.assertEqual(tracker.worn["helm"].name, "NEW CROWN")  # hovered after
            path.write_text(log(BAG) + log(HELM), encoding="utf-8")  # a new log: from its top
            tracker, tail = start("dance_of_knives_starter.json", path, mark=mark)
            self.assertIn("helm", tracker.worn)


class Overlay(unittest.TestCase):
    def test_tooltip_follows_mouse_until_it_leaves_the_item(self):
        hover = Hover((90, 125))
        hover.show((1000, 500), "A")
        self.assertEqual(hover.at((1050, 560)), "A")
        self.assertIsNone(hover.at((1200, 560)))      # left the item
        self.assertIsNone(hover.at((1000, 500)))      # needs a fresh hover

    def test_tooltip_stays_on_screen(self):
        self.assertEqual(tip_position((100, 100), (200, 100), (3840, 2160), 26), (126, 126))
        self.assertEqual(tip_position((3800, 2100), (200, 100), (3840, 2160), 26), (3574, 1974))

    def test_hotkey_fires_once_per_press(self):
        down, hits = set(), []
        keys = Hotkeys({"F8": lambda: hits.append(1)}, is_down=down.__contains__)
        down.add(0x77)
        keys.poll()
        keys.poll()
        down.clear()
        keys.poll()
        down.add(0x77)
        keys.poll()
        self.assertEqual(len(hits), 2)
        with self.assertRaises(ValueError):
            Hotkeys({"A": lambda: None})

    def test_panel_shows_every_slot_and_its_state(self):
        tracker = Tracker(engine.load_build("dance_of_knives_starter.json"))
        cards = [c for _, col in panel_model(tracker.build, {}) for c in col]
        self.assertEqual(len(cards), 11)
        self.assertTrue(all(c["score"] is None for c in cards))
        worn = {"helm": Item("helm", [Affix("Dexterity", True, True)], "unique",
                             "LEORIC'S CROWN"),
                "ring1": Item("ring", [Affix("Dexterity")], "legendary", "OTHER")}
        columns = dict(panel_model(tracker.build, worn))
        helm, ring = columns["ARMOUR"][0], columns["JEWELLERY"][1]
        self.assertEqual((helm["stats"][0]["state"], helm["stats"][0]["enchanted"]),
                         ("ga", True))
        self.assertEqual((ring["footer"], ring["wants"]),
                         ("Replace this item", "Build wants Stone of Jordan"))


class CharacterWindow(unittest.TestCase):
    def build(self, slots):
        return engine.Build("b", {s: engine.SlotTarget({"Armor": 1}) for s in slots})

    def test_slots_go_round_the_figure(self):
        import gear_panel
        armour = ["helm", "chest", "gloves", "pants", "boots"]
        jewels = ["amulet", "ring1", "ring2"]
        barbarian = self.build(armour + jewels + ["weapon1", "weapon2", "weapon3", "weapon4"])
        placed = gear_panel.character_layout(panel_model(barbarian, {}))
        sides = {c["id"]: side for c, _, _, side in placed}
        self.assertEqual([s for s in sides if sides[s] == "left"], armour)
        self.assertEqual([s for s in sides if sides[s] == "right"],
                         jewels + ["weapon1", "weapon2"])
        self.assertEqual([s for s in sides if sides[s] == "bottom"], ["weapon3", "weapon4"])
        rogue = self.build(armour + jewels + ["weapon1", "weapon2", "ranged"])
        bottom = [c["id"] for c, _, _, side in gear_panel.character_layout(
            panel_model(rogue, {})) if side == "bottom"]
        self.assertEqual(bottom, ["ranged"])

    def test_icon_sheet_matches_the_icon_list(self):
        import gear_panel
        from PIL import Image
        with Image.open(gear_panel.ASSETS / "slot-icons.png") as sheet:
            self.assertEqual(sheet.size, (len(gear_panel.ICONS) * gear_panel.ICON_CELL,
                                          len(gear_panel.ICON_ROWS) * gear_panel.ICON_CELL))
        self.assertTrue((gear_panel.ASSETS / "gheed.png").exists())

    def test_icons_and_wanted_rarity(self):
        import gear_panel
        self.assertEqual(gear_panel.slot_icon("ring2"), "ring")
        self.assertEqual(gear_panel.slot_icon("weapon2", None, "Druid"), "totem")
        self.assertEqual(gear_panel.slot_icon("weapon3", None, "Barbarian"), "mace")
        worn = Item("weapon", [], "rare", "X", kind="Two-Handed Scythe")
        self.assertEqual(gear_panel.slot_icon("weapon1", worn, "Necromancer"), "scythe")
        self.assertEqual(gear_panel.slot_icon("ranged"), "bow")
        build = engine.Build("b", {
            "helm": engine.SlotTarget({"Armor": 1}, "Harlequin Crest", rarity="mythic"),
            "gloves": engine.SlotTarget({"Armor": 1}, aspect="Aspect of Malice"),
            "boots": engine.SlotTarget({"Armor": 1}, "Tibault's Will")})
        cards = {c["id"]: c for _, col in panel_model(build, {}, list(build.slots) + ["pants"])
                 for c in col}
        self.assertEqual({s: c["want"] for s, c in cards.items()},
                         {"helm": "mythic", "gloves": "legendary", "boots": "unique",
                          "pants": "none"})
        self.assertEqual(cards["gloves"]["power"], "Aspect: Aspect of Malice")
        self.assertEqual(cards["helm"]["power"], "Mythic: Harlequin Crest")


class FakeReader:
    calls = 0

    def read(self, item, picture, cursor_x):
        self.calls += 1
        item.affixes = [Affix("a", enchanted=True)]
        return True


class Now:
    """Runs submitted work immediately."""

    def submit(self, f, *args):
        done = Future()
        done.set_result(f(*args))
        return done


def scan(value="+10"):
    return Scanned(Item("helm", [Affix("a"), Affix("temper")], name="T"), False, False, 900,
                   stat_lines=(f"{value} a", "+1 temper"))


class Speed(unittest.TestCase):
    def test_same_name_different_rolls_have_different_keys(self):
        self.assertEqual(item_key(scan("+10")), item_key(scan("+10")))
        self.assertNotEqual(item_key(scan("+10")), item_key(scan("+11")))

    def test_new_item_is_read_once_then_instant_after_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path, reader, shown = Path(d) / "m.json", FakeReader(), []

            def scanner():
                tracker = Tracker(engine.load_build("dance_of_knives_starter.json"))
                return Scanner(tracker, IconMemory(path), reader, lambda: None,
                               lambda result, note, cursor: shown.append(note), Now())
            first = scanner()
            first.handle([scan()], (5, 5), 0.0)
            first.tick(0.2, (5, 5))
            first.tick(0.21, (5, 5))
            self.assertEqual(shown, ["", ""])
            again = scan()
            scanner().handle([again], (5, 5), 0.0)
            self.assertEqual((shown[-1], reader.calls), ("", 1))
            self.assertEqual(again.item.affixes, [Affix("a", enchanted=True)])

    def test_no_icons_found_shows_no_note(self):
        class Blind(FakeReader):
            def read(self, item, image, cursor_x=None):
                self.calls += 1
                return False
        reader, shown = Blind(), []
        tracker = Tracker(engine.load_build("dance_of_knives_starter.json"))
        s = Scanner(tracker, IconMemory(), reader, lambda: None,
                    lambda result, note, cursor: shown.append(note), Now())
        s.handle([scan()], (5, 5), 0.0)
        t = 0.2
        for _ in range(8):
            s.tick(t, (5, 5))
            t += 0.2
        self.assertTrue(reader.calls >= 1)
        self.assertIsNone(s.job)
        self.assertEqual(set(shown), {""})

    def test_nothing_is_remembered_if_the_mouse_left(self):
        reader = FakeReader()
        tracker = Tracker(engine.load_build("dance_of_knives_starter.json"))
        s = Scanner(tracker, IconMemory(), reader, lambda: None, lambda *a: None, Now())
        s.handle([scan()], (5, 5), 0.0)
        s.tick(0.2, (900, 900))
        self.assertEqual((reader.calls, s.memory.known), (0, {}))

    def test_white_starter_gear_fills_worn_slots(self):
        build = engine.Build("Druid", {
            "pants": engine.SlotTarget({"Armor": 1}),
            "weapon1": engine.SlotTarget({"Willpower": 1}),
            "weapon2": engine.SlotTarget({"Willpower": 1})})
        log_path = Path(__file__).parent / "test_data" / "starter_gear_log.txt"
        with tempfile.TemporaryDirectory() as d:
            tracker, _ = start(build, log_path, mark=Path(d) / "none.json")
        self.assertEqual({s: i.name for s, i in tracker.worn.items()},
                         {"gloves": "HIDE GLOVES", "pants": "HIDE PANTS", "boots": "HIDE BOOTS",
                          "weapon1": "CLUB", "weapon2": "TOTEM"})
        cards = {c["id"]: c for _, col in panel_model(build, tracker.worn) for c in col}
        self.assertEqual((cards["pants"]["name"], cards["pants"]["score"]), ("Hide Pants", 0.0))
        self.assertEqual(cards["pants"]["footer"], "Look for a better one")
        pants = next(s for s in parse_log(log_path) if s.item.name == "HIDE PANTS")
        verdict, title, lines = tracker.add(pants)
        self.assertEqual((verdict, title), ("Equipped", "Hide Pants  (common pants)"))
        self.assertEqual(tracker.summary[0], engine.WHITE)
        tracker.use(build, levelling=True, core="Willpower")
        tracker.add(pants)
        self.assertEqual(tracker.summary, ["Willpower 0", "ilvl 10", "Armour 19"])
        cards = {c["id"]: c for _, col in panel_model(build, tracker.worn, core="Willpower")
                 for c in col}
        self.assertEqual(cards["pants"]["ilvl"], 10)

    def test_horadric_pants_compare_with_worn_pants(self):
        build = engine.Build("Druid", {"pants": engine.SlotTarget({"Willpower": 1, "Armor": 2}),
                                       "weapon1": engine.SlotTarget({"Willpower": 1})})
        log_path = Path(__file__).parent / "test_data" / "horadric_pants_log.txt"
        with tempfile.TemporaryDirectory() as d:
            tracker, _ = start(build, log_path, mark=Path(d) / "none.json")
        self.assertEqual({s: i.name for s, i in tracker.worn.items()},
                         {"pants": "SHIFTER'S BONEWEAVE FAULDS"})
        bag = next(s for s in parse_log(log_path) if not s.equipped)
        tracker.use(build, levelling=True, core="Willpower")
        tracker.add(bag)
        self.assertEqual(tracker.summary[1:3], ["ilvl 850 (+0)", "Armour 1,594 (+0)"])

    def test_better_white_item_is_an_upgrade(self):
        build = engine.Build("Druid", {"pants": engine.SlotTarget({"Maximum Life": 1})})
        log_path = Path(__file__).parent / "test_data" / "starter_gear_log.txt"
        with tempfile.TemporaryDirectory() as d:
            tracker, _ = start(build, log_path, mark=Path(d) / "none.json")
        worn = next(s for s in parse_log(log_path) if s.item.name == "HIDE PANTS")
        for armor, power, verdict in ((40, 15, "Equip"), (12, 10, "Trash")):
            better = Scanned(Item("pants", [], "common", "LEATHER PANTS", armor=armor,
                                  item_power=power), False, False, power)
            tracker.use(build, levelling=False)
            self.assertEqual(tracker.add(better)[0], verdict)
            tracker.add(worn)  # still wearing the hide pants
            tracker.use(build, levelling=True, core="Willpower")
            self.assertEqual(tracker.add(better)[0], verdict)
            tracker.add(worn)
        tracker.use(build, levelling=False)
        better.item.armor = 40
        tracker.add(better)
        self.assertEqual(tracker.summary[0], "Matches 0.0% equipped with more armour")

    def test_totem_is_compared_with_the_off_hand(self):
        """A totem can only be held in the off hand: never compare it with the club."""
        build = engine.Build("Druid", {
            "weapon1": engine.SlotTarget({"Critical Strike Damage Multiplier": 1, "Willpower": 2,
                                          "Weapon Damage": 3, "Maximum Life": 4}),
            "weapon2": engine.SlotTarget({"Critical Strike Chance": 1, "Cooldown Reduction": 2,
                                          "Critical Strike Damage Multiplier": 3,
                                          "Maximum Life": 4})})
        scans = parse_log(Path(__file__).parent / "test_data" / "totem_compare_log.txt")
        white, vigorous, determined = scans
        self.assertEqual([s.equipped for s in scans], [False, True, False])
        self.assertEqual(vigorous.item.kind, "Totem")
        tracker = Tracker(build)
        tracker.worn["weapon1"] = Item("weapon", [Affix("Poison Damage Multiplier")], "magic",
                                       "VENOMOUS CLUB", dps=24, item_power=32, kind="Mace")
        tracker.add(vigorous)
        self.assertEqual(tracker.worn["weapon2"].name, "VIGOROUS DREAMWHISPER TOTEM")
        tracker.use(build, levelling=True, core="Willpower")
        verdict, _, lines = tracker.add(determined)
        self.assertEqual((verdict, lines), ("Your call", ["Willpower 10 (+10)", "ilvl 55 (+5)",
                                                          "DPS 25 (+0)", "Build stats 0 (-1)"]))
        self.assertEqual(tracker.add(white)[0], "Trash")
        tracker.use(build, levelling=False)
        self.assertIn("(vs weapon2)", tracker.add(determined)[2][0])

    def test_barbarian_four_weapons(self):
        """Joe's Barbarian, hovered in game: each weapon lands in its own slot,
        and a bag two-hander is compared with the worn one of its type."""
        want = engine.SlotTarget({"Strength": 1})
        build = engine.Build("Barb", {f"weapon{n}": want for n in range(1, 5)})
        log_path = Path(__file__).parent / "test_data" / "barbarian_weapons_log.txt"
        with tempfile.TemporaryDirectory() as d:
            tracker, _ = start(build, log_path, mark=Path(d) / "none.json")
        self.assertEqual({s: i.name for s, i in tracker.worn.items()},
                         {"weapon3": "CRUSHING BONEBREAKER", "weapon1": "RAMALADNI'S MAGNUM OPUS",
                          "weapon2": "EDGEMASTER'S SPINAMIKRA",
                          "weapon4": "SERRATED  CLEAVER OF CHANNELING"})
        axe = Item("weapon", [Affix("Strength")], "rare", "BAG AXE", dps=4500,
                   kind="Two-Handed Axe (Slashing)")
        tracker.use(build, levelling=True, core="Strength")
        self.assertEqual(engine.level_evaluate(axe, build, tracker.worn, "Strength").slot, "weapon4")
        tracker.use(build, levelling=False)
        self.assertIn("(vs weapon4)", tracker.add(Scanned(axe, False, False, 900))[2][0])

    def test_bag_item_with_worn_items_name_keeps_worn(self):
        build = engine.Build("Druid", {"weapon2": engine.SlotTarget({"Willpower": 1})})
        worn = Item("weapon", [Affix("Willpower")], "magic", "DETERMINED DREAMWHISPER TOTEM",
                    dps=25, item_power=55, kind="Totem")
        bag = Item("weapon", [Affix("Willpower")], "magic", "DETERMINED DREAMWHISPER TOTEM",
                   dps=22, item_power=43, kind="Totem")
        tracker = Tracker(build)
        tracker.add(Scanned(worn, True, False, 55, label="Off-Hand"))
        tracker.add(Scanned(bag, False, False, 43))
        self.assertIs(tracker.worn["weapon2"], worn)
        tracker.use(build, levelling=True, core="Willpower")
        tracker.add(Scanned(bag, False, False, 43))
        self.assertIs(tracker.worn["weapon2"], worn)
        twin = Item("weapon", [Affix("Willpower")], "magic", "DETERMINED DREAMWHISPER TOTEM",
                    dps=25, item_power=55, kind="Totem")  # an identical copy in the bag
        for levelling in (True, False):
            tracker.use(build, levelling=levelling, core="Willpower")
            tracker.add(Scanned(twin, False, False, 55))
            self.assertIs(tracker.worn["weapon2"], worn)


def parse_log(path):
    import gear_parser
    return gear_parser.parse(gear_parser.read_lines(path))


if __name__ == "__main__":
    unittest.main()
