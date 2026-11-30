"""Joins the saved builds to the scanner and the panel's editing windows."""
import gear_dialogs as dialogs
import gear_library as library


class App:
    def __init__(self, root, store, tracker, seen_stats=(), seen_uniques=None):
        self.root, self.library, self.tracker = root, store, tracker
        self.seen_stats, self.seen_uniques = set(seen_stats), seen_uniques or {}
        self.panel = None
        self.dialog = None
        self.last_item = None       # name of the last item read, for the setup test
        import gear_gheed
        self.gheed = gear_gheed.Gheed(store.folder)

    def known(self):
        """Everything the editor can offer: stats, and uniques per slot type."""
        stats, uniques = self.library.known()
        stats |= self.seen_stats | set(dialogs.COMMON_STATS)
        for kind, names in self.seen_uniques.items():
            have = uniques.setdefault(kind, set())
            lower = {n.casefold() for n in have}
            have |= {n for n in names if n.casefold() not in lower}
        return stats, uniques

    def reload(self):
        """Score against the build and version now chosen."""
        self.tracker.use(self.library.active_build(), self.library.other_builds(),
                         self.library.levelling, self.library.core_stat())
        if self.panel:
            self.panel.refresh()

    def toggle_levelling(self):
        self.library.set_levelling(not self.library.levelling)
        self.reload()

    # Called by the panel ---------------------------------------------------
    def toggle_skill_order(self):
        """The Skills tab's Levelling order button."""
        self.library.set_skill_order(not self.library.skill_order)
        if self.panel:
            self.panel.skill_order_changed()

    def tick_skill(self, point):
        """A levelling-order line was clicked: grey it out, or bring it back."""
        self.library.set_ticked(self.library.ticked() ^ {point})
        if self.panel:
            self.panel.refresh()

    def toggle_paragon_order(self):
        """The Paragon tab's Levelling order button."""
        self.library.set_paragon_order(not self.library.paragon_order)
        if self.panel:
            self.panel.paragon_order_changed()

    def tick_paragon(self, point):
        self.library.set_ticked(self.library.ticked("paragon") ^ {point}, "paragon")
        if self.panel:
            self.panel.refresh()

    def untick_paragon(self):
        self.library.set_ticked(set(), "paragon")
        if self.panel:
            self.panel.refresh()

    def untick_skills(self):
        self.library.set_ticked(set())
        if self.panel:
            self.panel.refresh()

    def folded(self):
        return self.library.folded()

    def fold_slot(self, slot):
        """The card's - / + button: collapse it to its title and score, or open it."""
        self.library.set_folded(slot, slot not in self.library.folded())
        if self.panel:
            self.panel.refresh()

    forget_worn = None  # set by the live app: clears worn gear and remembers it

    def clear_worn(self):
        """The Gear tab's Clear worn gear button: for a new character."""
        from tkinter import messagebox
        parent = self.panel.win if self.panel else self.root
        if not messagebox.askyesno(
                "Gheed's Gear",
                "Clear worn gear for a new character?\n\n"
                "Every slot goes back to \"Not scanned yet\", in every build. "
                "Hover your new character's gear to fill them in again.\n\n"
                "Your builds and settings are kept.", parent=parent):
            return
        if self.forget_worn:
            self.forget_worn()
        else:
            self.tracker.clear_worn()
        if self.panel:
            self.panel.refresh()

    def edit_slot(self, slot):
        dialogs.SlotDialog(self, slot)

    def import_build(self):
        dialogs.ImportDialog(self)

    def builds(self):
        dialogs.BuildsDialog(self)

    def use_version(self, ident):
        if self.dialog:
            self.dialog.close()
        self.library.plan["active"] = ident
        self.library.save()
        self.reload()

    def add_version(self):
        library.add_version(self.library.plan, "New version")
        self.library.save()
        self.reload()
        dialogs.VersionDialog(self, "New version")

    def edit_version(self):
        dialogs.VersionDialog(self)

    def gheed_settings(self):
        if self.gheed.unlocked:
            dialogs.GheedDialog(self)

    def send_to_gheed(self, scan, key):
        """F8 on a hovered item (only once trading is unlocked in Setup)."""
        if not self.gheed.unlocked:
            return
        if not self.gheed.ready:
            dialogs.GheedDialog(self)
            self.dialog.message.configure(
                text="Add your key first: Get a key opens the website (Account, Make a key).")
            return
        dialogs.SendDialog(self, scan, key)

    def setup_help(self):
        dialogs.SetupDialog(self)

    def tutorial(self, then=None):
        import gear_tutorial
        gear_tutorial.TutorialDialog(self, then)

    def offer_update(self, update):
        dialogs.UpdateDialog(self, update)

    def close_dialog(self):
        if self.dialog:
            self.dialog.close()
