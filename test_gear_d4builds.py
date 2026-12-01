import json
import unittest
from pathlib import Path

import gear_d4builds as d4builds
import gear_import as importer
import gear_skills
from gear_panel import sheet, warplan_rows

DATA = Path(__file__).parent / "test_data"


def load(name):
    return (DATA / name).read_text(encoding="utf-8")


class Sorcerer(unittest.TestCase):
    """A real copy of d4builds' Ball Lightning Sorcerer (Endgame, plus a Starter variant)."""

    def setUp(self):
        self.plan, self.notes = importer.from_paste(load("d4b_sorc_endgame.json"))
        self.endgame = self.plan["versions"][0]

    def test_build(self):
        plan = self.plan
        self.assertEqual(self.notes, [])
        self.assertEqual((plan["name"], plan["class"], plan["season"]),
                         ("Ball Lightning Sorc (S16)", "Sorcerer", "Season 16"))
        self.assertEqual(plan["source"],
                         "https://d4builds.gg/builds/ball-lightning-sorcerer-endgame/")
        self.assertEqual([(v["id"], v["name"]) for v in plan["versions"]],
                         [("0", "Endgame (P230)"), ("1", "Starter (P200)")])
        self.assertEqual(plan["active"], "0")  # the link's ?var=0

    def test_gear(self):
        slots = self.endgame["slots"]
        self.assertEqual(slots["helm"], {"unique": "Crown of Lucion", "stats": {
            "Maximum Life": 1, "Maximum Mana": 2, "Cooldown Reduction": 3}})
        self.assertEqual(slots["weapon1"]["aspect"], "Aspect of Splintering Energy")
        # the weapon type ("Wand") is not a stat; "Multiplier" is d4builds' own word
        self.assertEqual(list(slots["weapon1"]["stats"]), [
            "Intelligence", "Maximum Life", "Life On Hit", "Critical Strike Damage"])
        self.assertEqual(slots["weapon2"]["unique"], "Strike of Stormhorn")
        self.assertEqual(len(slots), 10)

    def test_skills(self):
        skills = gear_skills.SkillPlan(self.endgame["skills"])
        self.assertEqual(self.endgame["skills"]["bar"], [
            "unstable-currents", "flame-shield", "ice-armor", "hydra", "teleport",
            "ball-lightning"])
        self.assertEqual(len(skills.steps), 83)
        self.assertEqual(skills.want["ball-lightning"], 15)
        self.assertEqual(skills.want["ball-lightning-orbital"], 1)
        self.assertEqual(skills.name("ball-lightning-orbital"), "Orbital")

    def test_war_plans(self):
        plans = self.endgame["warplans"]
        self.assertEqual([(p["name"], p["points"]) for p in plans], [
            ("War Plan Tactics", 12), ("Whispers", 7), ("Nightmare Dungeons", 7),
            ("Helltides", 7), ("Undercity", 7), ("Lair Bosses", 7), ("Infernal Hordes", 7),
            ("Pits", 7), ("Tyrael's Boons", 132)])
        whispers = plans[1]["picks"]
        self.assertEqual([p["name"] for p in whispers], [  # the guide's levelling order
            "Tree of Plenty", "Fortune or Famine", "Wisdom of Whispers", "Chaotic Favor",
            "Resplendent Favor", "Grim Retribution", "Colossal Foe"])
        tactics = plans[0]["picks"]
        self.assertEqual(tactics[0], {
            "name": "Helltide", "rank": 3, "max": 3,
            "text": "Increases the chance that Helltide activity nodes can appear by 600%."})
        hellmouth = plans[3]["picks"][0]["text"].split("\n")
        self.assertEqual(hellmouth[0], "When a Hellwyrm emerges, it unleashes one of the "
                                       "following:")
        self.assertTrue(hellmouth[1].startswith("• A Chaos Rift"))
        boons = {p["name"]: p for p in plans[-1]["picks"]}
        self.assertEqual(boons["Lessons in Victory"]["rank"], 25)
        self.assertIn("100%", boons["Lessons in Victory"]["text"])
        self.assertEqual(sum(len(p["picks"]) for p in self.plan["versions"][1]["warplans"]) > 0,
                         True)

    def test_talisman_mercenary_and_notes(self):
        items = self.endgame["talisman"]["items"]
        self.assertEqual(items[0]["slot"], "Seal")
        self.assertEqual(items[1], {"slot": "Charm 1", "name": "Linta of Wild Lightning",
                                    "colour": ""})
        merc = self.endgame["mercenary"]
        self.assertEqual((merc["primary"], merc["reinforcement"], merc["skill"],
                          merc["opportunity"]),
                         ("Subo, The Drunken Archer", "Aldkin, The Cursed Child",
                          "Field of Languish", "Skill Cast"))
        self.assertEqual(merc["tree"], ["Seeker", "Molotov", "Share a Drink", "Pin Cushion"])
        guide = self.plan["guide"][0]
        self.assertEqual(guide["title"], "Build Notes")
        self.assertIn("# Intro", guide["text"])
        self.assertNotIn("~", guide["text"])
        self.assertIn("use this Sorc Leveling Build!", guide["text"])  # #[url][label]#

    def test_war_plans_tab(self):
        rows = sheet(self.plan, "warplans")
        self.assertEqual(rows[0], ("fold", "War Plan Tactics  ·  12 points", "wp:War Plan Tactics",
                                   True))
        self.assertEqual(rows[1], ("wpick", 1, "Helltide", 3, 3))
        self.assertEqual(rows[2][0], "effect")
        self.assertEqual(sum(1 for r in rows if r[0] == "fold"), 9)
        shut = warplan_rows(self.endgame, {"wp:War Plan Tactics"})
        self.assertEqual(shut[1][0], "fold")  # closed: straight on to Whispers


class Text(unittest.TestCase):
    def test_markup(self):
        self.assertEqual(d4builds.markup("**Intro**\n~Ball Lightning~ is **very** good\n- a"),
                         "# Intro\nBall Lightning is very good\n• a")
        self.assertEqual(d4builds.markup("see #[https://x.y/][this build]#!"),
                         "see this build!")

    def test_rank(self):
        self.assertEqual(d4builds.rank("01p3", 3), 25)
        self.assertEqual(d4builds.rank("01p3", 9), 0)
        self.assertEqual(d4builds.rank("1010", 2, base_one=False), 1)

    def test_war_plans_only_from_d4builds(self):
        plan = {"name": "x", "source": "https://mobalytics.gg/x", "active": "a",
                "versions": [{"id": "a", "name": "A", "slots": {}}]}
        self.assertIn("d4builds", sheet(plan, "warplans")[0][1])
        plan["versions"][0]["warplans"] = []
        self.assertIn("doesn't pick", sheet(plan, "warplans")[0][1])

    def test_not_a_d4builds_paste(self):
        self.assertFalse(d4builds.is_paste({"site": "maxroll"}))
        with self.assertRaises(importer.ImportFailed):
            importer.from_paste(json.dumps({"d4gear": 1, "site": "d4builds", "build": {}}))


if __name__ == "__main__":
    unittest.main()
