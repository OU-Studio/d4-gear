import tempfile
import unittest

import gear_app
import gear_library as library
from gear_live import Tracker


class FakePanel:
    def __init__(self):
        self.refreshed = 0

    def refresh(self):
        self.refreshed += 1


def plan(name, stat):
    data = library.blank(name)
    library.set_slot(data, "helm", [(stat, 1)])
    return data


class SwitchBuildTest(unittest.TestCase):
    def test_switching_build_updates_scoring_panel_and_rings(self):
        with tempfile.TemporaryDirectory() as folder:
            store = library.Library(folder)
            first = store.add(plan("First", "Maximum Life"))
            second = store.add(plan("Second", "Armor"), use=False)
            store.use(first)
            tracker = Tracker(store.active_build(), store.other_builds())
            app = gear_app.App(None, store, tracker)
            app.panel = FakePanel()
            redrawn = []
            app.on_reload.append(lambda: redrawn.append(True))

            store.use(second)
            app.reload()

            self.assertEqual(tracker.build.name, "Second")
            self.assertIn("Armor", tracker.build.slots["helm"].stats)
            self.assertEqual(app.panel.refreshed, 1)
            self.assertEqual(redrawn, [True])

    def test_levelling_button_switches_mode_and_redraws(self):
        with tempfile.TemporaryDirectory() as folder:
            store = library.Library(folder)
            store.use(store.add(plan("First", "Maximum Life")))
            tracker = Tracker(store.active_build(), store.other_builds())
            app = gear_app.App(None, store, tracker)
            app.panel = FakePanel()

            app.toggle_levelling()
            self.assertTrue(tracker.levelling)
            self.assertTrue(library.Library(folder).levelling)  # remembered
            self.assertEqual(app.panel.refreshed, 1)

            app.toggle_levelling()
            self.assertFalse(tracker.levelling)
            self.assertEqual(app.panel.refreshed, 2)

    def test_collapsed_cards_are_remembered_per_build(self):
        with tempfile.TemporaryDirectory() as folder:
            store = library.Library(folder)
            first = store.add(plan("First", "Maximum Life"))
            second = store.add(plan("Second", "Armor"), use=False)
            store.use(first)
            tracker = Tracker(store.active_build(), store.other_builds())
            app = gear_app.App(None, store, tracker)
            app.panel = FakePanel()

            app.fold_slot("helm")
            self.assertEqual(app.folded(), {"helm"})
            self.assertEqual(app.panel.refreshed, 1)
            store.use(second)
            self.assertEqual(app.folded(), set())
            store.use(first)
            self.assertEqual(library.Library(folder).folded(), {"helm"})  # after a restart

            app.fold_slot("helm")
            self.assertEqual(library.Library(folder).folded(), set())


if __name__ == "__main__":
    unittest.main()
