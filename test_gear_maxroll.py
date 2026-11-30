import unittest
from pathlib import Path

import gear_import as importer
import gear_maxroll as maxroll
import gear_paragon
import gear_skills

DATA = Path(__file__).parent / "test_data"


def load(name):
    return (DATA / name).read_text(encoding="utf-8")


class Barbarian(unittest.TestCase):
    """A real copy of Maxroll's Whirlwind Barbarian guide (five versions, two hidden)."""

    def setUp(self):
        self.plan, self.notes = importer.from_paste(load("mx_barb.json"))
        self.endgame = self.plan["versions"][2]

    def test_build(self):
        plan = self.plan
        self.assertEqual(self.notes, [])
        self.assertEqual((plan["name"], plan["class"], plan["season"]),
                         ("Whirlwind Barbarian Endgame", "Barbarian", "Season 16"))
        self.assertEqual(plan["source"],
                         "https://maxroll.gg/d4/build-guides/whirlwind-barbarian-guide")
        # the guide's hidden planner tabs (old paragon steps) are left out
        self.assertEqual([v["name"] for v in plan["versions"]],
                         ["Starter", "Midgame", "Endgame", "Push", "Speedfarm"])
        self.assertEqual(plan["active"], "0")

    def test_gear(self):
        slots = self.endgame["slots"]
        self.assertEqual(slots["helm"], {
            "stats": {"Cooldown Reduction": 1, "Maximum Fury": 2, "Strength": 3,
                      "Maximum Life": 4},
            "unique": "Tuskhelm of Joritz the Mighty"})
        self.assertEqual(slots["chest"]["aspect"], "Aspect of Heavenly Strength")
        self.assertEqual(slots["gloves"]["stats"]["Whirlwind"], 4)  # +2 to Whirlwind
        # two-handers by type: the mace bludgeons, the sword slashes
        self.assertEqual(slots["weapon3"]["aspect"], "Aspect of Channeling")
        self.assertEqual(slots["weapon4"]["unique"], "The Grandfather")
        self.assertEqual(slots["weapon1"]["unique"], "Ramaladni's Magnum Opus")
        self.assertEqual(slots["weapon2"]["aspect"], "Heavy Hitting Aspect")
        self.assertEqual(set(slots), {"helm", "chest", "gloves", "pants", "boots", "amulet",
                                      "ring1", "ring2", "weapon1", "weapon2", "weapon3",
                                      "weapon4"})

    def test_skills(self):
        skills = self.endgame["skills"]
        self.assertEqual(skills["bar"], ["iron-skin", "whirlwind", "rallying-cry",
                                         "challenging-shout", "war-cry",
                                         "wrath-of-the-berserker"])
        self.assertEqual(len(skills["steps"]), 83)
        plan = gear_skills.SkillPlan(skills)
        order = plan.order()
        self.assertEqual(order[0]["skill"], "Wrath of the Berserker")
        pick = next(o for o in order if o["pick"] == "Mighty Roar")
        self.assertEqual(pick["skill"], "War Cry")

    def test_talisman_mercenary_and_notes(self):
        items = self.endgame["talisman"]["items"]
        self.assertEqual(items[0], {"slot": "Seal", "name": "Seal of the Diamond Mind",
                                    "colour": ""})
        self.assertEqual(len(items), 7)
        merc = self.endgame["mercenary"]
        self.assertEqual((merc["primary"], merc["reinforcement"]), ("Raheir", "Aldkin"))
        self.assertEqual(merc["tree"], ["Ground Slam", "Raheir's Aegis", "Bastion",
                                        "Inspiration"])
        self.assertTrue(merc["notes"].startswith("# Hired: Raheir"))
        titles = [s["title"] for s in self.endgame["sections"]]
        self.assertEqual(titles, ["Gear", "Skill Tree", "Paragon Board", "Mercenaries",
                                  "War Plans", "Class mechanic"])
        gear = self.endgame["sections"][0]["text"]
        self.assertIn("Gohr's Devastating Grips is the core", gear)  # a named item in text
        self.assertEqual([s["title"] for s in self.plan["guide"]],
                         ["Overview", "Summary", "Changelog"])
        self.assertTrue(self.plan["guide"][0]["text"].startswith("Whirlwind, the best"))

    def test_paragon(self):
        par = self.endgame["paragon"]
        self.assertEqual([(b["board"], b["row"], b["column"], b["rotation"], b["glyph"])
                          for b in par["boards"]],
                         [("barbarian-start", 0, 0, 0, "challenger"),
                          ("barbarian-warbringer", -1, 0, 0, "wrath"),
                          ("barbarian-force-of-nature", -2, 0, 270, "marshal"),
                          ("barbarian-carnage", -1, -1, 0, "twister"),
                          ("barbarian-flawless-technique", -1, 1, 180, "exploit")])
        drawn = gear_paragon.Paragon(par, self.plan["paragon_page"])
        for index, board in enumerate(par["boards"]):
            self.assertTrue(drawn.has_layout(board["board"]))
            self.assertGreater(len(drawn.squares(index)), 70)
        # the path starts next to the start square
        self.assertEqual(par["nodes"][0], "barbarian-start-x11-y14")
        # each later board's path starts next to the gate it hangs on (checks the turn):
        # below it for the boards above, beside it for the boards to the left and right
        sides = {"barbarian-warbringer": "bottom", "barbarian-force-of-nature": "bottom",
                 "barbarian-carnage": "right", "barbarian-flawless-technique": "left"}
        for board in par["boards"][1:]:
            first = next(n for n in par["nodes"] if n.startswith(board["board"] + "-x"))
            _, x, y = gear_paragon.split_id(first)
            column, row = gear_paragon.turn(x, y, board["rotation"])
            edge = {"bottom": row, "right": column, "left": 22 - column}[sides[board["board"]]]
            self.assertGreaterEqual(edge, 20, (board, first, column, row))
        self.assertTrue(all(drawn.kind_of(k) in ("rare", "legendary") for k in par["keys"]))
        self.assertIn("barbarian-start-x11-y15", drawn.lit)  # the start square

    def test_paragon_cards(self):
        page = self.plan["paragon_page"]
        start = {(x, y): (stat, kind) for x, y, stat, kind in page["boards"]["barbarian-start"]}
        self.assertEqual(start[(11, 15)], ("starting-node", "normal"))
        self.assertEqual(start[(12, 2)], ("5-strength", "normal"))
        self.assertEqual(start[(11, 1)][1], "gate")
        rare = page["tips"]["barbarian-start-x12-y5"]
        self.assertEqual((rare["name"], rare["stats"]),
                         ("Iron Strength", ["+15% Damage to Elites", "+10 Strength"]))
        self.assertEqual(rare["bonus"], "+15% Damage to Elites")
        self.assertEqual(rare["needs"][0][1:], (190, "Willpower"))
        legend = next(t for t in page["tips"].values() if t["kind"] == "legendary")
        self.assertNotIn("{c_", legend["stats"][0])


class Rogue(unittest.TestCase):
    def test_slots(self):
        plan, notes = importer.from_paste(load("mx_rogue.json"))
        self.assertEqual(notes, [])
        slots = plan["versions"][2]["slots"]
        self.assertIn("ranged", slots)  # the crossbow
        self.assertEqual(slots["weapon1"]["unique"], "Condemnation")
        self.assertEqual(slots["weapon1"]["stats"]["Core Skills"], 1)  # +2 to Core Skills
        self.assertEqual(plan["versions"][2]["mercenary"]["primary"], "Subo")
        aspects = [s.get("aspect", "") for v in plan["versions"] for s in v["slots"].values()]
        self.assertNotIn("  ", "".join(aspects))


class Levelling(unittest.TestCase):
    def test_levelling_guide(self):
        plan, notes = importer.from_paste(load("mx_sorc_leveling.json"))
        self.assertEqual([v["name"] for v in plan["versions"]], ["Leveling 1-70", "Starter"])
        self.assertEqual(plan["active"], "0")
        version = plan["versions"][0]
        self.assertEqual(version["slots"]["helm"]["stats"]["Mana Regeneration"], 4)
        self.assertNotIn("weapon2", version["slots"])  # a staff
        steps = version["skills"]["steps"]
        self.assertEqual([s["slug"] for s in steps[:4]],
                         ["teleport", "ice-armor", "inferno", "inferno-overpower"])
        # "Charm" placeholders (any charm) aren't listed
        names = [i["name"] for i in version["talisman"]["items"]]
        self.assertNotIn("Charm", names)


class Text(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(maxroll.plain("+[{value}*100|1%|] Critical Strike Chance"),
                         "Critical Strike Chance")
        self.assertEqual(maxroll.plain("+{value2} to {c_important}Whirlwind{/c}"), "Whirlwind")
        self.assertEqual(maxroll.plain("+[{value}||] Maximum Evade |4Charge:Charges;"),
                         "Maximum Evade Charges")

    def test_affix_names(self):
        self.assertEqual(maxroll.affix_name(
            ["S04_Resource_Max_AllClasses",
             [["Resource_All_Primary_Max_Bonus", "+[{value2}||] Maximum Resource"]]],
            "sorcerer"), "Maximum Mana")
        self.assertEqual(maxroll.affix_name(
            ["Talisman_Charm_SkillRankBonus_Barb_Category_DualWield",
             [["Skill_Rank_Skill_Tag_Bonus", "+[{value2}|0|] to {value1} Skills"]]],
            "barbarian"), "Dual Wield Skills")
        self.assertEqual(maxroll.affix_name(["Helm_Unique_Barb_100", [["Affix_Value_1", ""]]],
                                            "barbarian"), "")

    def test_not_a_maxroll_paste(self):
        self.assertFalse(maxroll.is_paste({"site": "infinitybuilds"}))


if __name__ == "__main__":
    unittest.main()
