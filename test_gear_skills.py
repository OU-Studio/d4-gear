import tempfile
import unittest

import gear_import as importer
import gear_library as library
from gear_panel import skill_rows
from gear_skills import SkillPlan

STEPS = (["dance-of-knives", "dance-of-knives-slow-and-movement-speed", "dark-shroud",
          "exploit", "shadow-clone", "shadow-clone-resolve", "exploit"] +
         ["dance-of-knives"] * 14 + ["dance-of-knives-star-shards"])
BASIC = ("dance-of-knives", "dark-shroud", "shadow-clone")
VALUE = {"skillTree": {"skills": [
    {"actionType": "ACTIVATE", "skill": {"slug": s, "type": {
        "id": "basic" if s in BASIC else "talent"}}}
    for s in STEPS]},
    "assignedSkills": {"skills": [{"position": 1, "skill": {
        "slug": "dance-of-knives", "name": "Dance of Knives"}}]}}


class Skills(unittest.TestCase):
    def setUp(self):
        self.data = importer.read_skills(VALUE)
        self.plan = SkillPlan(self.data)

    def test_groups_put_modifiers_under_their_skill_in_first_bought_order(self):
        groups = [(g["name"], g["kind"], g["points"], g["picks"]) for g in self.plan.groups()]
        self.assertEqual(groups, [
            ("Dance of Knives", "skill", 15, ["Slow and Movement Speed", "Star Shards"]),
            ("Dark Shroud", "skill", 1, []),
            ("Exploit", "passive", 2, []),
            ("Shadow Clone", "skill", 1, ["Resolve"])])

    def test_levelling_order_lists_every_point(self):
        order = self.plan.order()
        self.assertEqual(len(order), len(STEPS))
        first = order[0]
        self.assertEqual((first["n"], first["skill"], first["pick"], first["count"]),
                         (1, "Dance of Knives", "", "1 / 15"))
        self.assertEqual((order[1]["skill"], order[1]["pick"], order[1]["kind"]),
                         ("Dance of Knives", "Slow and Movement Speed", "modifier"))
        self.assertEqual(order[2]["count"], "")          # one point only: no count
        self.assertEqual(order[6]["count"], "2 / 2")     # second Exploit
        self.assertEqual(order[-2]["count"], "15 / 15")

    def test_refunds(self):
        plan = SkillPlan({"steps": [{"slug": "a", "type": "basic"},
                                    {"slug": "b", "type": "basic"},
                                    {"slug": "b", "type": "basic", "remove": True}]})
        self.assertEqual([g["name"] for g in plan.groups()], ["A"])
        self.assertTrue(plan.order()[2]["remove"])

    def test_tab_rows(self):
        normal = skill_rows(self.data)
        self.assertEqual(normal[1], ("skill", 15, "Dance of Knives", "skill"))
        self.assertEqual(normal[2], ("pick", "Slow and Movement Speed"))
        levelling = skill_rows(self.data, True, {1, 2})
        states = [r[2] for r in levelling if r[0] == "step"][:4]
        self.assertEqual(states, ["done", "done", "next", ""])
        self.assertIn("Next: point 3 of 22", levelling[0][1])
        self.assertEqual(skill_rows({})[0][0], "muted")

    def test_ticks_are_saved_per_build_and_version(self):
        with tempfile.TemporaryDirectory() as folder:
            store = library.Library(folder)
            store.add({"name": "One", "slots": {}})
            store.set_ticked({1, 2, 5})
            store.set_skill_order(True)
            again = library.Library(folder)
            self.assertEqual(again.ticked(), {1, 2, 5})
            self.assertTrue(again.skill_order)
            again.plan["active"] = "another"
            self.assertEqual(again.ticked(), set())


if __name__ == "__main__":
    unittest.main()
