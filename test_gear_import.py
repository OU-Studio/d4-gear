import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import gear_engine as engine
import gear_import as importer
import gear_library as library
from gear_engine import Affix, Item
from gear_live import Tracker
from gear_panel import panel_model, shown_slots
from gear_parser import Scanned


def slot(slug, title, kind, stats):
    return {"gameSlotSlug": slug, "gameEntity": {
        "title": title, "type": kind,
        "modifiers": {"gearStats": [{"id": s, "isGreater": False} for s in stats.split()]}}}


def priority(slug, stats):
    return {"type": slug, "modifiers": [{"slug": s, "type": "gear"} for s in stats.split()]
            + [{"slug": "emerald", "type": "socket"}]}


# Shaped like the real page, trimmed to what is read.
STARTER = {"id": "8", "genericBuilder": {"slots": [
    slot("helm", "Leoric's Crown", "uniqueItems",
         "primary-core-stat attack-speed maximum-life ranks-to-poison-imbuement"),
    slot("gloves", "Aspect of Imitated Imbuement", "aspects",
         "vulnerable-damage-multiplier damage-over-time-multiplier "
         "poison-damage-multiplier ranks-to-dance-of-knives"),
    slot("dual-wield-weapon-1", "Aspect of Malice", "aspects",
         "dexterity weapon-damage-min damage-over-time-multiplier maximum-life"),
    slot("season-12-charm-1", "A charm", "charms", ""),
    {"gameSlotSlug": "season-15-power-slot-core", "gameEntity": None}]},
    "equipmentPriorityList": [priority(
        "gloves", "damage-over-time-multiplier ranks-to-dance-of-knives "
        "vulnerable-damage-multiplier poison-damage-multiplier")]}
ENDGAME = {"id": "9", "genericBuilder": {"slots": [
    slot("helm", "Cowl of the Nameless", "uniqueItems",
         "primary-core-stat ranks-to-imbuements-skills maximum-life cooldown-reduction"),
    slot("dual-wield-weapon-1", "Grief (1h Sword)", "uniqueItems",
         "weapon-damage deadly-strike-chance attack-speed damage-over-time-multiplier")]},
    "equipmentPriorityList": []}
DOCUMENT = {
    "data": {"name": "Dance of Knives", "buildVariants": {"values": [ENDGAME, STARTER]}},
    "content": [None, {"data": {"childrenVariants": [
        {"id": "9", "title": "Endgame"}, {"id": "8", "title": "⏫ Starter"}]}}],
    "tags": {"data": [{"groupSlug": "class", "name": "Rogue"},
                      {"groupSlug": "season", "name": "Season 15"}]}}
STATE = {"diablo4State": {"apollo": {"graphqlV2": {"queries": [{"state": {"data": [
    {"game": {"documents": {"userGeneratedDocumentBySlug": {"data": DOCUMENT}}}}]}}]}}}}
LINK = ("https://mobalytics.gg/diablo-4/builds/rogue-dance-of-knives"
        "?ws-ngf5-1=activeVariantId%2C9")
PAGE_LINK = LINK.split("?")[0]


def pasted(link=PAGE_LINK, document=DOCUMENT):
    """What the browser button copies for that build."""
    return json.dumps({"d4gear": 1, "button": importer.PARAGON_BUTTON, "link": link,
                       "document": document})


def imported():
    return importer.from_paste(pasted())


class Import(unittest.TestCase):
    def test_versions_stats_and_uniques(self):
        plan, notes = imported()
        self.assertEqual([v["name"] for v in plan["versions"]], ["Endgame", "Starter"])
        self.assertEqual((plan["active"], plan["class"]), ("8", "Rogue"))
        self.assertNotIn("?", plan["source"])
        end, start = plan["versions"]
        self.assertEqual(list(start["slots"]), ["helm", "gloves", "weapon1"])
        self.assertEqual(start["slots"]["helm"], {
            "stats": {"Dexterity": 1, "Attack Speed": 2, "Maximum Life": 3,
                      "Poison Imbuement": 4}, "unique": "Leoric's Crown"})
        # The author's priority list orders the stats.
        self.assertEqual(list(start["slots"]["gloves"]["stats"])[:2],
                         ["Damage Over Time Multiplier", "Dance of Knives"])
        self.assertEqual(start["slots"]["weapon1"]["stats"]["Weapon Damage"], 2)
        self.assertEqual(end["slots"]["weapon1"]["unique"], "Grief")
        self.assertEqual(notes, [])

    def test_aspects_are_kept_and_kept_through_edits(self):
        plan = imported()[0]
        start = plan["versions"][1]
        self.assertEqual(start["slots"]["gloves"]["aspect"], "Aspect of Imitated Imbuement")
        self.assertNotIn("aspect", start["slots"]["helm"])  # a unique, not an aspect
        plan["active"] = start["id"]
        library.set_slot(plan, "gloves", [("Armor", 1)])
        self.assertEqual(start["slots"]["gloves"]["aspect"], "Aspect of Imitated Imbuement")
        build = library.to_build(start, "x")
        self.assertEqual(build.slots["gloves"].aspect, "Aspect of Imitated Imbuement")

    def test_version_in_the_link_is_selected(self):
        self.assertEqual(importer.from_paste(pasted(LINK))[0]["active"], "9")

    def test_paste_from_browser_button(self):
        text = json.dumps({"d4gear": 1, "link": LINK, "document": DOCUMENT})
        self.assertTrue(importer.is_paste(text))
        plan, _ = importer.from_paste(text)
        self.assertEqual((plan["active"], len(plan["versions"])), ("9", 2))
        with self.assertRaises(importer.ImportFailed):
            importer.from_paste("hello")

    def test_button_script_is_shipped(self):
        script = Path("browser_button.js").read_text(encoding="utf-8")
        self.assertIn('d4gear:1', script)
        with tempfile.TemporaryDirectory() as d:
            page = importer.button_page(script, Path(d) / "b.html").read_text()
            self.assertIn('href="javascript:', page)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_button_finds_a_build_whose_slug_was_renamed(self):
        # The author renamed the page, so the build's own slug no longer
        # matches the address; the page state still keys it by the address.
        doc = dict(DOCUMENT, slugifiedName="old-name")
        state = {"q": [{"queryKey": ["ngf-banner"], "state": {}},
                       {"queryKey": ["page", "builds", "new-name", []],
                        "state": {"data": [{"doc": doc}]}}]}
        stub = """
        const said = [];
        global.location = {origin: 'https://mobalytics.gg', href: 'https://mobalytics.gg/diablo-4/builds/new-name',
                           pathname: '/diablo-4/builds/new-name'};
        global.window = {__PRELOADED_STATE__: PAGE_STATE};
        global.alert = m => said.push(m);
        global.fetch = async () => ({text: async () => ''});
        global.document = {body: {appendChild() {}}, execCommand: () => true,
                           createElement: () => ({select() {}, remove() {}, style: {}})};
        """.replace("PAGE_STATE", json.dumps(state))
        script = Path("browser_button.js").read_text(encoding="utf-8").strip()
        run = stub + "Promise.resolve(" + script + ").then(() => setTimeout(() => console.log(said.join('|')), 0));"
        out = subprocess.run(["node", "-e", run], capture_output=True, text=True, timeout=30)
        self.assertIn("build copied", out.stdout, out.stderr)

    def test_a_link_or_an_empty_paste_is_turned_away(self):
        for text in (LINK, "", json.dumps({"d4gear": 1, "link": LINK, "document": {}})):
            with self.assertRaises(importer.ImportFailed):
                importer.from_paste(text)

    def test_the_app_never_downloads_build_pages(self):
        for gone in ("from_link", "check_link", "fetch", "from_page", "from_file"):
            self.assertFalse(hasattr(importer, gone), gone)


def para(*parts):
    return {"type": "paragraph", "children": [
        {"type": "static-data-widget", "label": p[1:]} if p.startswith("@")
        else {"type": "text", "text": p} for p in parts]}


def rich(*blocks):
    return {"value": {"root": {"type": "root", "children": list(blocks)}}}


# Made-up text, shaped like the page's sections.
NOTES_DOC = {
    "data": {"name": "Test build", "buildVariants": {"values": [{
        "id": "1", "genericBuilder": {"slots": [
            slot("helm", "Some Aspect", "aspects", "maximum-life"),
            {"gameSlotSlug": "season-12-charm-2", "gameEntity": {
                "slug": "charm-b", "title": "Charm B", "type": "charms", "color": "#60D34F"}},
            {"gameSlotSlug": "season-12-charm-1", "gameEntity": {
                "slug": "charm-a", "title": "Charm A", "type": "charms", "color": "bad"}},
            {"gameSlotSlug": "season-12-seal", "gameEntity": {
                "slug": "new-seal", "title": "Seal", "type": "seals"}}]},
        "mercenary": {"primaryMercenary": {"slug": "raheir-the-shieldbearer"},
                      "reinforcementMercenary": {"slug": "varyana-the-berserker-crone"},
                      "skill": {"slug": "bloodthirst"},
                      "opportunity": {"opportunity": None, "skill": None},
                      "skillTree": [{"actionType": "ACTIVATE", "skill": {"slug": "ready-at-hand"}},
                                    {"actionType": "DEACTIVATE", "skill": {"slug": "gone"}}]}}]}},
    "content": [
        {"id": "v", "data": {"childrenVariants": [{
            "id": "1", "title": "Main", "childrenIds": ["t", "m"],
            "description": rich({"type": "heading", "tag": "h4", "children": [
                {"type": "text", "text": "Starter"}]}, para("Play it ", "@Some Skill", "."))}]}},
        {"id": "t", "data": {"title": "Talisman", "theme": "talisman",
                             "simplifiedContent": rich(para("Use ", "@Charm A"))}},
        {"id": "t2", "data": {"title": "Talisman", "theme": "talisman",
                              "simplifiedContent": rich(para("Not this version"))}},
        {"id": "m", "__typename": "Diablo4DocumentUgWidgetMercenaryV1",
         "data": {"title": "Mercenaries", "descriptionMercenary": {"value": None}}},
        {"id": "root", "data": {"childrenIds": ["s", "o", "v"]}},
        {"id": "s", "__typename": "NgfDocumentCmWidgetStrengthsAndWeaknessesV1", "data": {
            "title": "Strengths and Weaknesses",
            "strengths": rich({"type": "list", "listType": "bullet", "children": [
                {"type": "listitem", "children": [{"type": "text", "text": "Tanky"}]}]}),
            "weaknesses": {"value": None}}},
        {"id": "faq", "__typename": "NgfDocumentCmWidgetRichTextSimplifiedV2",
         "data": {"title": "FAQ", "simplifiedContent": rich(para("Ask away"))}},
        {"id": "o", "__typename": "NgfDocumentCmWidgetRichTextSimplifiedV2",
         "data": {"title": "Build Overview", "simplifiedContent": rich(
            para("Line one"), {"type": "list", "listType": "bullet", "children": [
                {"type": "listitem", "children": [{"type": "text", "text": "a"},
                                                  {"type": "linebreak"},
                                                  {"type": "text", "text": "b"}]}]},
            {"type": "list", "listType": "number", "children": [
                {"type": "listitem", "children": [{"type": "text", "text": "first"}]}]})}}]}


class Extras(unittest.TestCase):
    def test_notes_talisman_and_mercenaries(self):
        plan, _ = importer.convert(NOTES_DOC)
        main = plan["versions"][0]
        self.assertEqual(main["notes"], "# Starter\nPlay it Some Skill.")
        self.assertEqual(main["sections"], [{"title": "Talisman", "text": "Use Charm A"}])
        self.assertEqual(plan["guide"], [
            {"title": "Strengths", "text": "• Tanky"},
            {"title": "Build Overview", "text": "Line one\n\n• a\nb\n\n1. first"},
            {"title": "FAQ", "text": "Ask away"}])
        self.assertEqual(main["talisman"], {"notes": "Use Charm A", "items": [
            {"slot": "Charm 1", "name": "Charm A", "colour": ""},
            {"slot": "Charm 2", "name": "Charm B", "colour": "#60D34F"}]})
        merc = main["mercenary"]
        self.assertEqual((merc["primary"], merc["reinforcement"], merc["skill"]),
                         ("Raheir the Shieldbearer", "Varyana the Berserker Crone",
                          "Bloodthirst"))
        self.assertEqual((merc["tree"], merc["opportunity"], merc["notes"]),
                         (["Ready at Hand"], "", ""))

    def test_tabs_show_the_sections(self):
        from gear_panel import sheet
        plan, _ = importer.convert(NOTES_DOC, "https://mobalytics.gg/diablo-4/builds/x")
        notes = sheet(plan, "notes")
        # Sections fold; only the first is open to start with.
        self.assertEqual([r[1] for r in notes if r[0] == "fold"],
                         ["Main notes", "Talisman", "Strengths", "Build Overview", "FAQ"])
        self.assertIn(("text", "# Starter"), notes)
        self.assertNotIn(("text", "Ask away"), notes)
        opened = sheet(plan, "notes", {"guide:FAQ"})
        self.assertIn(("text", "Ask away"), opened)
        self.assertNotIn(("text", "# Starter"), opened)
        self.assertIn(("row", "CHARM 2", "Charm B", "#60D34F"), sheet(plan, "talisman"))
        merc = sheet(plan, "mercenary")
        self.assertIn(("row", "MAIN", "Raheir the Shieldbearer", "#ece3d6"), merc)
        self.assertNotIn(("gap",), merc[-1:])
        labels = [r[1] if r[0] == "row" else r[0] for r in merc]
        self.assertLess(labels.index("MAIN"), labels.index("SKILLS"))
        self.assertLess(labels.index("SKILLS"), labels.index("gap"))
        self.assertLess(labels.index("gap"), labels.index("REINFORCEMENT"))
        del plan["versions"][0]["talisman"]
        self.assertIn("imported before", sheet(plan, "talisman")[0][1])
        plan["source"] = ""
        self.assertIn("Import a build", sheet(plan, "talisman")[0][1])

    def test_old_button_says_to_update(self):
        plan, notes = importer.from_paste(json.dumps({"d4gear": 1, "document": NOTES_DOC}))
        self.assertEqual(notes[0], importer.OLD_BUTTON)
        self.assertNotIn("talisman", plan["versions"][0])
        self.assertNotIn("guide", plan)
        plan, notes = importer.from_paste(json.dumps({"d4gear": 1, "button": 2,
                                                      "document": NOTES_DOC}))
        self.assertNotIn(importer.OLD_BUTTON, notes)
        self.assertEqual(plan["versions"][0]["notes"][:9], "# Starter")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_button_copies_the_sections(self):
        doc = dict(NOTES_DOC, slugifiedName="test")
        state = {"q": [{"queryKey": ["page", "test"], "state": {"data": [{"doc": doc}]}}]}
        stub = """
        global.location = {origin: 'https://mobalytics.gg', href: 'https://mobalytics.gg/diablo-4/builds/test',
                           pathname: '/diablo-4/builds/test'};
        global.window = {__PRELOADED_STATE__: PAGE_STATE};
        global.alert = () => {};
        let copied = '';
        global.document = {body: {appendChild() {}}, execCommand: () => true,
                           createElement: () => ({select() { copied = this.value }, remove() {}, style: {}})};
        """.replace("PAGE_STATE", json.dumps(state))
        script = Path("browser_button.js").read_text(encoding="utf-8").strip()
        run = stub + "Promise.resolve(" + script + ").then(() => setTimeout(() => console.log(copied), 0));"
        out = subprocess.run(["node", "-e", run], capture_output=True, text=True, timeout=30)
        pasted = json.loads(out.stdout)
        self.assertNotIn("t2", [b["id"] for b in pasted["document"]["content"]])
        plan, _ = importer.from_paste(out.stdout)
        self.assertEqual(plan["versions"][0]["talisman"]["notes"], "Use Charm A")
        self.assertEqual(plan["versions"][0]["mercenary"]["primary"], "Raheir the Shieldbearer")
        self.assertEqual([g["title"] for g in plan["guide"]],
                         ["Strengths", "Build Overview", "FAQ"])


class Saved(unittest.TestCase):
    def test_library_round_trip_and_editing(self):
        with tempfile.TemporaryDirectory() as d:
            store = library.Library(d)
            store.seed("dance_of_knives_starter.json")
            plan = imported()[0]
            key = store.add(plan)
            self.assertEqual(list(store.plans), [key])  # untouched example removed
            library.set_slot(store.plan, "boots", [("Armor", "1"), ("", "2")], "",
                             everywhere=True)
            library.add_version(store.plan, "Mine")
            library.set_slot(store.plan, "boots", [("Movement Speed", 1)])
            store.save()
            again = library.Library(d)
            self.assertEqual([v["name"] for v in again.plan["versions"]],
                             ["Endgame", "Starter", "Mine"])
            self.assertEqual(again.active_build().slots["boots"].stats, {"Movement Speed": 1})
            self.assertEqual(again.plan["versions"][0]["slots"]["boots"]["stats"], {"Armor": 1})
            self.assertEqual([b.name for b in again.other_builds()], ["Endgame", "Starter"])
            with self.assertRaises(ValueError):
                library.set_slot(again.plan, "boots", [("Armor", 1), ("armor", 2)])
            with self.assertRaises(ValueError):
                again.delete(key)

    def test_edited_example_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            store = library.Library(d)
            store.seed("dance_of_knives_starter.json")
            store.save()
            store.add(imported()[0])
            self.assertEqual(len(store.plans), 2)


class OtherVersions(unittest.TestCase):
    def setUp(self):
        plan = imported()[0]
        starter = library.to_build(library.version(plan, "8"), "x")
        endgame = library.to_build(library.version(plan, "9"), "Endgame")
        self.tracker = Tracker(starter, [endgame])
        self.leoric = Item("helm", [Affix("Dexterity"), Affix("Attack Speed"),
                                    Affix("Maximum Life")], "unique", "LEORIC'S CROWN")
        self.tracker.worn["helm"] = self.leoric

    def test_later_unique_is_kept_and_flagged(self):
        cowl = Item("helm", [Affix("Dexterity"), Affix("Poison Imbuement")], "unique",
                    "COWL OF THE NAMELESS")
        verdict, _, _ = self.tracker.add(Scanned(cowl, False, True, 900))
        self.assertEqual(verdict, "Keep")
        # Imbuement Skills and Poison Imbuement count as each other.
        self.assertTrue(self.tracker.summary[0].startswith("★ Endgame: "),
                        self.tracker.summary)
        self.assertGreater(self.tracker.last_score, -1)

    def test_no_alert_when_it_would_not_beat_what_is_worn(self):
        junk = Item("helm", [Affix("Thorns")], "unique", "SOMETHING ELSE")
        verdict, _, _ = self.tracker.add(Scanned(junk, False, True, 900))
        self.assertEqual(verdict, "Trash")
        self.assertFalse(any("★" in x for x in self.tracker.summary))

    def test_switching_version_keeps_worn_gear(self):
        self.tracker.use(self.tracker.others[0], [self.tracker.build])
        self.assertIs(self.tracker.worn["helm"], self.leoric)
        self.assertEqual(self.tracker.progress(), 0)

    def test_rings_count_whichever_way_round_the_version_lists_them(self):
        stats = {"stats": {"Dexterity": 1}, "unique": ""}
        build = engine.Build("b", {
            "ring1": engine.SlotTarget(**stats),
            "ring2": engine.SlotTarget({"All Skills": 1}, "Stone of Jordan")})
        jordan = Item("ring", [Affix("All Skills")], "unique", "STONE OF JORDAN")
        plain = Item("ring", [Affix("Dexterity")], "legendary", "PLAIN")
        worn = {"ring1": jordan, "ring2": plain}
        self.assertEqual(engine.arrange(build, worn), {"ring2": jordan, "ring1": plain})
        self.assertEqual(engine.gear_progress(build, worn), 80)
        self.assertIs(worn["ring1"], jordan)  # what is really worn is untouched

    def test_panel_offers_unset_slots(self):
        plan = imported()[0]
        columns = dict(panel_model(self.tracker.build, {}, shown_slots(plan)))
        self.assertEqual(sum(map(len, columns.values())), 11)
        self.assertEqual(columns["ARMOUR"][1]["footer"], "Click to add stats")


class Levelling(unittest.TestCase):
    def test_parser_reads_levelling_numbers(self):
        import gear_parser as parser
        scans = parser.parse(parser.read_lines("test_data/inventory_log.txt"))
        pants = next(s.item for s in scans if s.item.name == "SCOUT EMBRACE")
        self.assertEqual((pants.armor, pants.item_power), (2004, 900))
        self.assertEqual(pants.values["Maximum Life"], 1395)
        self.assertEqual(pants.values["Armor"], 2022)

    def test_core_stat_first_and_weapons_by_dps(self):
        build = engine.Build("b", {"helm": engine.SlotTarget({"Dexterity": 1}),
                                   "weapon1": engine.SlotTarget({"Dexterity": 1})})
        worn = {"helm": Item("helm", [], "rare", "OLD", item_power=500, armor=900,
                             values={"Dexterity": 40}),
                "weapon1": Item("weapon", [], "rare", "W", dps=1000, item_power=500)}
        better = Item("helm", [Affix("Dexterity")], "rare", "N", item_power=520, armor=950,
                      values={"Dexterity": 30, "All Stats": 15})
        self.assertEqual(engine.level_evaluate(better, build, worn, "Dexterity").verdict, "Equip")
        worse = Item("helm", [], "magic", "N", item_power=480, armor=800, values={})
        self.assertEqual(engine.level_evaluate(worse, build, worn, "Dexterity").verdict, "Trash")
        mixed = Item("helm", [], "rare", "N", item_power=560, armor=1200, values={"Dexterity": 10})
        self.assertEqual(engine.level_evaluate(mixed, build, worn, "Dexterity").verdict,
                         "Your call")
        dagger = Item("weapon", [], "magic", "D", dps=1100, item_power=400)
        self.assertEqual(engine.level_evaluate(dagger, build, worn, "Dexterity").verdict, "Equip")

    def test_tracker_mode_has_no_percentages(self):
        tracker = Tracker(engine.load_build("dance_of_knives_starter.json"))
        tracker.use(tracker.build, levelling=True, core="Dexterity")
        verdict, _, lines = tracker.add(Scanned(
            Item("helm", [], "rare", "X", item_power=600, values={"Dexterity": 20}),
            False, False, 600))
        self.assertIsNone(tracker.last_score)
        self.assertIn(verdict, ("Equip", "Your call", "Trash"))
        self.assertFalse(any("%" in x for x in lines))
        self.assertEqual(engine.guess_core(tracker.build), "Dexterity")


if __name__ == "__main__":
    unittest.main()
