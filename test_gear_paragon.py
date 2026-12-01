import json
import tempfile
import unittest
from pathlib import Path

import gear_import as importer
import gear_library as library
import gear_panel
import gear_paragon as paragon

PASTE = Path(__file__).parent / "test_data" / "paragon_paste.json"


def joes_build():
    """A real button-3 paste of a Druid build: 5 boards, 104 points."""
    plan, notes = importer.from_paste(PASTE.read_text(encoding="utf-8"))
    return plan, notes


class HelpersTest(unittest.TestCase):
    def test_turn_goes_clockwise(self):
        self.assertEqual(paragon.turn(1, 1, 0), (1, 1))
        self.assertEqual(paragon.turn(1, 1, 90), (21, 1))
        self.assertEqual(paragon.turn(1, 1, 180), (21, 21))
        self.assertEqual(paragon.turn(1, 1, 270), (1, 21))
        self.assertEqual(paragon.turn(11, 1, 360), (11, 1))

    def test_ids_and_names(self):
        self.assertEqual(paragon.split_id("druid-howling-thunder-x3-y19"),
                         ("druid-howling-thunder", 3, 19))
        self.assertEqual(paragon.split_id("nonsense"), (None, 0, 0))
        self.assertEqual(paragon.board_name("druid-lust-for-carnage"), "Lust for Carnage")

    def test_stat_text(self):
        self.assertEqual(paragon.stat_text("1-5-total-armor"), "+1.5% Total Armor")
        self.assertEqual(paragon.stat_text("5-willpower-active"), "+5 Willpower")
        self.assertEqual(paragon.stat_text("5-damage"), "+5% Damage")

    def test_kind_and_symbol(self):
        self.assertEqual(paragon.kind("rare-active"), "rare")
        self.assertEqual(paragon.kind(""), "socket")
        self.assertEqual(paragon.kind("something-new"), "normal")
        self.assertEqual(paragon.symbol("5-willpower", "normal"), 16)
        self.assertEqual(paragon.symbol("5-damage-to-vulnerable", "normal"), 18)
        self.assertEqual(paragon.symbol("anything", "gate"), paragon.GATE_SYMBOL)
        self.assertIsNone(paragon.symbol("anything", "legendary"))

    def test_read_tip(self):
        tip = paragon.read_tip("Prime\n\nRare Node\n\n10% Damage\n\n4.0% Maximum Life\n\n"
                               "Bonus: Another 10% Damage if requirements are met:\n\n"
                               "197 / 190 Intelligence")
        self.assertEqual(tip["name"], "Prime")
        self.assertEqual(tip["kind"], "rare")
        self.assertEqual(tip["stats"], ["10% Damage", "4.0% Maximum Life"])
        self.assertEqual(tip["bonus"], "Another 10% Damage")
        self.assertEqual(tip["needs"], [(197, 190, "Intelligence")])
        self.assertIsNone(paragon.read_tip("Glyph Socket"))


class RealBuildTest(unittest.TestCase):
    def setUp(self):
        plan, self.notes = joes_build()
        self.plan = plan
        self.par = paragon.Paragon(plan["versions"][0]["paragon"], plan["paragon_page"])

    def test_import_reads_boards_path_and_tips(self):
        self.assertEqual(self.notes, [])
        self.assertEqual(len(self.par.boards), 5)
        self.assertEqual(len(self.par.nodes), 104)
        self.assertEqual([b["rotation"] for b in self.par.boards], [0, 90, 0, 180, 90])
        self.assertGreater(len(self.par.tips), 30)
        self.assertTrue(all(self.par.has_layout(b["board"]) for b in self.par.boards))

    def test_gates_and_start_come_free(self):
        free = self.par.lit - set(self.par.nodes)
        self.assertEqual(len(free), 9)
        self.assertEqual(sum(1 for s in free if self.par.kind_of(s) == "gate"), 8)

    def test_every_point_is_named_and_described(self):
        for square in self.par.nodes:
            self.assertNotIn("square x", self.par.name(square))
        heading, lines, bonus, met = self.par.describe(self.par.nodes[4])
        self.assertEqual(heading, "Prime")
        self.assertEqual(lines[0], "Rare node")
        self.assertTrue(bonus.startswith("Bonus: "))
        self.assertTrue(met)

    def test_points_add_up_board_by_board(self):
        self.assertEqual(sum(self.par.taken_on(i) for i in range(5)), 104)
        self.assertEqual(len(self.par.squares(0)), len(self.plan["paragon_page"]["boards"][
            self.par.boards[0]["board"]]))

    def test_levelling_rows(self):
        rows = gear_panel.paragon_rows(self.par, {1, 2})
        points = [r for r in rows if r[0] == "point"]
        self.assertEqual(len(points), 104)
        self.assertEqual(rows[0], ("board", "Starter Board"))
        self.assertEqual([p[2] for p in points[:4]], ["done", "done", "next", ""])
        self.assertEqual(sum(1 for r in rows if r[0] == "board"), 5)


class OldPasteTest(unittest.TestCase):
    def test_without_boards_says_so(self):
        data = json.loads(PASTE.read_text(encoding="utf-8"))
        data.pop("paragon")
        plan, notes = importer.from_paste(json.dumps(data))
        self.assertEqual(notes, [importer.PARAGON_MISSING])
        self.assertFalse(plan.get("paragon_page"))

    def test_old_button_says_so(self):
        data = json.loads(PASTE.read_text(encoding="utf-8"))
        data["button"] = 2
        data.pop("paragon")
        _, notes = importer.from_paste(json.dumps(data))
        self.assertIn(importer.OLD_PARAGON, notes)


class TicksTest(unittest.TestCase):
    def test_paragon_ticks_are_kept_apart_from_skill_ticks(self):
        with tempfile.TemporaryDirectory() as folder:
            store = library.Library(folder)
            store.use(store.add(joes_build()[0]))
            store.set_ticked({1, 2, 3}, "paragon")
            store.set_ticked({7}, "skills")
            again = library.Library(folder)
            self.assertEqual(again.ticked("paragon"), {1, 2, 3})
            self.assertEqual(again.ticked("skills"), {7})


class ButtonTest(unittest.TestCase):
    def test_button_is_built_from_its_parts(self):
        import sys
        sys.path.insert(0, str(Path(__file__).parent / "tools"))
        import make_button
        built = (Path(__file__).parent / "browser_button.js").read_text(encoding="utf-8")
        self.assertEqual(built.strip(), make_button.build())
        self.assertIn("button:4", built.replace(" ", ""))
        self.assertIn("GG_ib", built)  # the InfinityBuilds reader
        self.assertIn("GG_mx", built)  # the Maxroll reader
        self.assertIn("GG_d4b", built)  # the d4builds reader


if __name__ == "__main__":
    unittest.main()
