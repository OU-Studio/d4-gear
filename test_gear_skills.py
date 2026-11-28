import unittest

import gear_import as importer
import gear_parser as parser
from gear_skills import SkillHelper, read_tooltip

LOG = "test_data/skill_tree_log.txt"
STEPS = (["dance-of-knives", "dance-of-knives-slow-and-movement-speed", "dark-shroud",
          "shadow-clone", "shadow-clone-resolve"] + ["dance-of-knives"] * 14 +
         ["dance-of-knives-star-shards"])
VALUE = {"skillTree": {"skills": [
    {"actionType": "ACTIVATE", "skill": {"slug": s, "type": {
        "id": "basic" if s in ("dance-of-knives", "dark-shroud", "shadow-clone") else "talent"}}}
    for s in STEPS]},
    "assignedSkills": {"skills": [{"position": 1, "skill": {
        "slug": "dance-of-knives", "name": "Dance of Knives"}}]}}


def blocks():
    """The log split the way the app sees it: one block per hover."""
    out, block, last = [], [], None
    with open(LOG, encoding="utf-8") as f:
        for raw in f:
            text = parser.clean(raw)
            if text is None:
                continue
            stamp = raw[1:24]
            if last and stamp[:19] != last[:19] and block:
                out.append(block)
                block = []
            block.append(text)
            last = stamp
    return out + [block]


class Skills(unittest.TestCase):
    def setUp(self):
        self.helper = SkillHelper()
        self.helper.use(importer.read_skills(VALUE))
        self.said = [self.helper.advise(b) for b in blocks()]

    def test_reads_each_kind_of_tooltip(self):
        twisting = read_tooltip(blocks()[0])
        self.assertEqual((twisting.name, twisting.rank, twisting.bought), ("Twisting Blades", 1, 0))
        dance = read_tooltip(blocks()[3])
        self.assertEqual((dance.rank, dance.from_items, dance.bought), (19, 4, 15))

    def test_advice(self):
        verdicts = [s[0] for s in self.said if s]
        # Twisting Blades (not in build, 1 bought), Resolve and Twisted Twin (not learned),
        # Dance of Knives 15/15, its two modifiers learned, then Shadow Clone's Resolve.
        self.assertEqual(verdicts[:6], ["Skip", "Skip", "Skip", "Done", "Done", "Done"])
        # Rank 1 on Twisting Blades comes from items, so nothing was bought.
        self.assertIn("Rank 1 = 0 bought + 1 from items", self.said[0][1])
        resolve = [s for s in self.said if s and "Build takes this (Shadow Clone)" in s[1]]
        self.assertEqual(len(resolve), 4)

    def test_points_spent_ignores_paragon(self):
        self.assertEqual(self.helper.spent, 83)

    def test_levelling_order(self):
        helper = SkillHelper()
        helper.use(importer.read_skills(VALUE))
        helper.spent = 5
        verdict, lines = helper.advise(blocks()[3])
        self.assertEqual(verdict, "Done")
        self.assertIn("Next point (6 of 20): Dance of Knives", lines)
        self.assertTrue(any(x.startswith("This one at point 6, 7") for x in lines))


if __name__ == "__main__":
    unittest.main()
