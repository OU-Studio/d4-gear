import json
import unittest
from pathlib import Path

import gear_import as importer
import gear_infinity as infinity
import gear_skills

DATA = Path(__file__).parent / "test_data"


def load(name):
    return (DATA / name).read_text(encoding="utf-8")


class Leveling(unittest.TestCase):
    """A real copy of an InfinityBuilds Sorcerer levelling build (two versions)."""

    def setUp(self):
        self.plan, self.notes = importer.from_paste(load("ib_sorc_leveling.json"))

    def test_build(self):
        plan = self.plan
        self.assertEqual(self.notes, [])
        self.assertEqual((plan["name"], plan["class"], plan["season"]),
                         ("Static Field - Shockuna Leveling", "Sorcerer", "Season 15"))
        self.assertEqual(plan["source"], "https://infinitybuilds.gg/en/builds/DicOTHrplj")
        self.assertEqual([v["name"] for v in plan["versions"]], ["1-37", "38-70"])

    def test_gear(self):
        slots = self.plan["versions"][0]["slots"]
        self.assertEqual(slots["helm"], {
            "stats": {"Intelligence": 1, "Maximum Life": 2, "Armor": 3, "Mana Regeneration": 4},
            "unique": "", "aspect": "Aspect of Heavenly Strength"})
        # tempered affixes are left out; the staff isn't repeated in the off hand
        self.assertEqual(list(slots["boots"]["stats"])[0], "Movement Speed")
        self.assertIn("weapon1", slots)
        self.assertNotIn("weapon2", slots)
        self.assertEqual(self.plan["versions"][1]["slots"]["amulet"]["stats"]["All Skills"], 4)

    def test_skills(self):
        skills = self.plan["versions"][0]["skills"]
        self.assertEqual(skills["bar"], ["teleport", "hydra", "ice-armor", "flame-shield",
                                         "arc-lash", "blizzard"])
        plan = gear_skills.SkillPlan(skills)
        order = plan.order()
        self.assertEqual(order[0]["skill"], "Arc Lash")
        upgrade = next(o for o in order if o["pick"] == "Frigid Hydra")
        self.assertEqual(upgrade["skill"], "Hydra")
        self.assertEqual(len(skills["steps"]), 40)

    def test_mercenary_talisman_and_notes(self):
        version = self.plan["versions"][0]
        self.assertEqual(version["mercenary"]["primary"], "Subo")
        self.assertEqual(version["mercenary"]["tree"],
                         ["Molotov", "Scorched Earth", "Snipe", "Incendiary Bolt"])
        self.assertEqual((version["mercenary"]["reinforcement"],
                          version["mercenary"]["skill"], version["mercenary"]["opportunity"]),
                         ("Raheir", "Bastion", "Injured"))
        self.assertTrue(version["talisman"]["notes"].startswith("Just equip any Talismans"))
        titles = [s["title"] for s in version["sections"]]
        self.assertEqual(titles, ["Gear", "Skill Tree", "Paragon Board", "Talisman",
                                  "Mercenaries", "Class mechanic"])
        self.assertEqual(version["sections"][-1]["text"], "Teleport, Blizzard")
        overview = self.plan["guide"][0]
        self.assertEqual(overview["title"], "Build Overview")
        self.assertIn("It uses Static Field Blizzard to deal", overview["text"])
        self.assertIn("\n• ", overview["text"])
        self.assertEqual(self.plan["guide"][1]["text"],
                         "• Fastest Leveling Build\n• Very good AoE\n• Easy To Play")

    def test_no_paragon_while_levelling(self):
        self.assertEqual(self.plan["versions"][0]["paragon"], {})


class Barbarian(unittest.TestCase):
    def test_weapon_slots(self):
        plan, _ = importer.from_paste(load("ib_barb.json"))
        slots = plan["versions"][0]["slots"]
        self.assertEqual(slots["weapon3"]["aspect"], "Heavy Hitting Aspect")    # 2H mace
        self.assertEqual(slots["weapon4"]["aspect"], "Aspect of Channeling")    # 2H sword
        self.assertEqual(slots["weapon1"]["aspect"], "Crushing Aspect")
        self.assertEqual(slots["weapon2"]["aspect"], "Edgemaster's Aspect")
        self.assertEqual(plan["versions"][0]["sections"][-1]["text"],
                         "Weapon Expertise Two-Handed Sword")


class Endgame(unittest.TestCase):
    """A real copy of an endgame build: uniques, mythics, talisman and five paragon boards."""

    def setUp(self):
        self.plan, self.notes = importer.from_paste(load("ib_sorc_endgame.json"))
        self.version = self.plan["versions"][1]

    def test_gear_and_talisman(self):
        self.assertEqual(self.notes, [])
        slots = self.version["slots"]
        self.assertEqual(slots["helm"]["unique"], "Vision of the Firestorm")
        self.assertEqual(slots["helm"]["rarity"], "mythic")
        self.assertEqual(slots["ring2"]["unique"], "Drognan's Anguish")
        items = self.version["talisman"]["items"]
        self.assertEqual(items[0], {"slot": "Seal", "name": "Seal of the Diamond Mind",
                                    "colour": ""})
        self.assertEqual(len(items), 7)

    def test_paragon(self):
        import gear_paragon
        par = self.version["paragon"]
        self.assertEqual([(b["board"], b["row"], b["column"], b["rotation"])
                          for b in par["boards"]],
                         [("sorcerer-start", 0, 0, 0), ("sorcerer-frigid-fate", -1, 0, 0),
                          ("sorcerer-enchantment-master", -1, 1, 90),
                          ("sorcerer-fundamental-release", -2, 0, 90),
                          ("sorcerer-burning-instinct", -1, 2, 90)])
        drawn = gear_paragon.Paragon(par, self.plan["paragon_page"])
        for index, board in enumerate(par["boards"]):
            self.assertTrue(drawn.has_layout(board["board"]))
            squares = drawn.squares(index)
            self.assertGreater(len(squares), 70)
        # each board's path starts next to the gate it hangs on (checks the turn direction)
        for board in par["boards"][1:]:
            first = next(n for n in par["nodes"] if n.startswith(board["board"] + "-x"))
            _, x, y = gear_paragon.split_id(first)
            column, row = gear_paragon.turn(x, y, board["rotation"])
            self.assertTrue(column in (2, 20) or row in (2, 20), (board, first))
        self.assertTrue(all(drawn.kind_of(k) in ("rare", "legendary") for k in par["keys"]))
        self.assertEqual(drawn.describe(par["keys"][0], "", "rare")[1][0], "Rare node")


class Text(unittest.TestCase):
    def test_html(self):
        self.assertEqual(infinity.html_text(
            "<h2>Intro</h2><p>One <strong>two</strong></p><ul><li><p>a</p></li><li>b</li></ul>"
            "<ol><li>x</li></ol>"), "# Intro\n\nOne two\n\n• a\n• b\n\n1. x")
        self.assertEqual(infinity.html_text(["Fast", "Safe"]), "• Fast\n• Safe")

    def test_game_text(self):
        self.assertEqual(infinity.game_text(
            "{c_important}Pyromancy{/c} deals {c_number}10%{/c} more.\r\n\r\nCurrent Bonus:"),
            "Pyromancy deals 10% more.")


class Paragon(unittest.TestCase):
    """Made-up boards in the site's shape: a start board and one board above it."""

    def paste(self):
        start, up = "paragon-board::paragon-sorc-00", "paragon-board::paragon-sorc-02"
        nodes = {
            f"{start}::430": [10, 20, "normal", "normal", "Start", [], [], None, ""],
            f"{start}::409": [10, 19, "normal", "normal", "Generic Normal Int",
                              [["Intelligence_Core", 5]], [], None, ""],
            f"{start}::388": [10, 18, "rare", "rare", "Resilience",
                              [["Resistance_All_Bonus_Percent", 0.03],
                               ["Hitpoints_Max_Percent_Bonus", 0.04]], [0],
                              ["Intelligence_Total", 180, 75, ["Intelligence_Core"]], ""],
            f"{start}::10": [10, 0, "gate", "magic", "Gate", [], [], None, ""],
            f"{up}::430": [10, 20, "gate", "magic", "Gate", [], [], None, ""],
            f"{up}::409": [10, 19, "magic", "magic", "Generic Magic",
                           [["Armor_Percent", 0.015]], [], None, ""],
            f"{up}::320": [5, 15, "legendary", "legendary", "Searing Heat", [], [], None,
                           "{c_important}Pyromancy{/c} hits harder.\r\n\r\nCurrent Bonus:"],
        }
        variant = {"id": "v1", "name": "Endgame", "gear": [], "skillIcons": [],
                   "skills": {"skills": {}, "levelingPath": []},
                   "paragon": {"slots": [{"boardId": up, "rotation": 1,
                                          "selfGateId": f"{up}::430",
                                          "parentGateId": f"{start}::10"}],
                               "glyphs": {f"{up}::136": "glyph::rare-001"},
                               "activeNodes": [f"{start}::430", f"{start}::409",
                                               f"{start}::388", f"{start}::10",
                                               f"{up}::409", f"{up}::320"]}}
        gear = {"slot": "helm", "kind": "custom_legendary", "itemName": "Aspect X",
                "itemId": "item-1-helm", "affixes": [{"affixId": "a-int"}]}
        variant["gear"] = [gear]
        return {"d4gear": 1, "button": 4, "site": "infinitybuilds", "link": "https://x",
                "build": {"title": "T", "classId": "sorcerer", "variants": [variant]},
                "names": {"affixes": {"a-int": "Intelligence"}, "items": {},
                          "glyphs": {"glyph::rare-001": "Enchanter"}},
                "paragon": {"boards": {start: ["start", "Start", 1],
                                       up: ["searing-heat", "Searing Heat", 0]},
                            "nodes": nodes,
                            "stats": {"Intelligence_Core": ["Intelligence", "[{VALUE}|~|] Intelligence"],
                                      "Intelligence_Total": ["Intelligence", ""],
                                      "Resistance_All_Bonus_Percent": [
                                          "Resistance to All Elements",
                                          "+[{VALUE}*100|1%|] Resistance to All Elements"],
                                      "Hitpoints_Max_Percent_Bonus": [
                                          "Maximum Life", "+[{VALUE}*100|1%|] Maximum Life"],
                                      "Armor_Percent": ["Total Armor",
                                                        "+[{VALUE}*100|1%|] Total Armor"]}}}

    def test_boards_and_path(self):
        plan, _ = importer.from_paste(json.dumps(self.paste()))
        par = plan["versions"][0]["paragon"]
        self.assertEqual(par["boards"], [
            {"board": "sorcerer-start", "row": 0, "column": 0, "rotation": 0, "glyph": "",
             "glyph_level": None},
            {"board": "sorcerer-searing-heat", "row": -1, "column": 0, "rotation": 90,
             "glyph": "enchanter", "glyph_level": None}])
        # gates and the start square come free; the rest in order, board by board
        self.assertEqual(par["nodes"], ["sorcerer-start-x11-y20", "sorcerer-start-x11-y19",
                                        "sorcerer-searing-heat-x11-y20",
                                        "sorcerer-searing-heat-x6-y16"])

    def test_squares_and_cards(self):
        import gear_paragon
        plan, _ = importer.from_paste(json.dumps(self.paste()))
        page = plan["paragon_page"]
        start = {(x, y): (stat, kind) for x, y, stat, kind in page["boards"]["sorcerer-start"]}
        self.assertEqual(start[(11, 21)], ("starting-node", "normal"))
        self.assertEqual(start[(11, 20)], ("5-intelligence", "normal"))
        self.assertEqual(start[(11, 1)][1], "gate")
        up = {(x, y): (stat, kind) for x, y, stat, kind in page["boards"]["sorcerer-searing-heat"]}
        self.assertEqual(up[(11, 20)], ("1-5-total-armor", "magic"))
        rare = page["tips"]["sorcerer-start-x11-y19"]
        self.assertEqual(rare["stats"], ["+3% Resistance to All Elements", "+4% Maximum Life"])
        self.assertEqual(rare["bonus"], "+3% Resistance to All Elements")
        self.assertEqual(rare["needs"], [(5, 180, "Intelligence")])
        legend = page["tips"]["sorcerer-searing-heat-x6-y16"]
        self.assertEqual(legend["stats"], ["Pyromancy hits harder."])
        par = gear_paragon.Paragon(plan["versions"][0]["paragon"], page)
        self.assertIn("sorcerer-start-x11-y21", par.lit)  # the start square
        self.assertEqual(par.describe("sorcerer-searing-heat-x11-y20", "1-5-total-armor",
                                      "magic")[0], "+1.5% Total Armor")
        self.assertEqual(par.name("sorcerer-start-x11-y19"), "Resilience")


if __name__ == "__main__":
    unittest.main()
