"""The build panel (F6): the gear we are looking for and how close each slot is."""
import string

import gear_engine as engine
import gear_library as library
import gear_overlay as overlay

COLUMNS = [("ARMOUR", ["helm", "chest", "gloves", "pants", "boots"]),
           ("JEWELLERY", ["amulet", "ring1", "ring2"]),
           ("WEAPONS", ["weapon1", "weapon2", "ranged"])]
BG, CARD, EDGE = "#0d0a09", "#181311", "#34281f"
GOLD, TEXT, MUTED = "#d4ad66", "#ece3d6", "#8c7f73"
GOOD, WARN, BAD, GA = "#78c47c", "#e0a443", "#c9605a", "#ffb866"
RARITY = {"unique": "#cf9f5f", "mythic": "#bd85ee", "legendary": "#f08a35",
          "rare": "#e8d455", "magic": "#8494ff", "common": TEXT}
SERIF, SANS = "Palatino Linotype", "Segoe UI"
CARD_W, CARD_H, GAP, HEAD_H, LABEL_H = 300, 192, 12, 142, 28
FOLDED_H = 36  # a collapsed card: slot name and score only


def title_case(name):
    """LEORIC'S CROWN -> Leoric's Crown, STONE OF JORDAN -> Stone of Jordan."""
    words = string.capwords(name).split(" ")
    return " ".join(w.lower() if i and w.lower() in {"of", "the", "a", "an", "and"} else w
                    for i, w in enumerate(words))


def percent_colour(value):
    return GOOD if value >= 80 else WARN if value >= 50 else BAD


def level_card(card, target, item, core):
    """Levelling mode: item power instead of a percentage, no crafting."""
    if item:
        n = engine.level_numbers(item, core)
        card["power"] = n.item_power
        card["name"] = title_case(item.name)
        card["name_colour"] = RARITY.get(item.rarity, TEXT)
        parts = [f"{core} {n.core:,.0f}"]
        if n.kind != "jewellery":
            parts.append(f"{'DPS' if n.kind == 'weapon' else 'Armour'} {n.main:,.0f}")
        card["footer"], card["footer_colour"] = "   ·   ".join(parts), TEXT
    names = {target.wanted(a.name) for a in item.affixes} if item and target else set()
    card["stats"] = [{"priority": p, "name": n, "enchanted": False,
                      "state": "yes" if n in names else "no"}
                     for n, p in sorted(target.stats.items(), key=lambda x: x[1])] \
        if target else []
    return card


def slot_card(slot, target, item, core=None):
    """Everything one slot's card shows, with no drawing in it.
    core: the class's main stat, for levelling mode."""
    card = {"id": slot, "slot": library.slot_label(slot), "score": None,
            "name": "Not scanned yet", "name_colour": MUTED, "wants": "",
            "footer": "Hover it in game", "footer_colour": MUTED, "stats": []}
    if target is None:
        card["name"] = title_case(item.name) if item else "Nothing set for this slot"
        card["footer"] = "Click to add stats"
        return card
    if core:
        return level_card(card, target, item, core)
    wrong = False
    have, enchanted = {}, set()
    if item:
        craft = engine.craft(item, target)
        wrong = craft.rating == "Not for this slot"
        card["score"] = engine.score(item, target)
        card["name"] = title_case(item.name)
        card["name_colour"] = RARITY.get(item.rarity, TEXT)
        if not wrong:
            for affix in item.affixes:
                name = target.wanted(affix.name)
                have[name] = have.get(name, False) or affix.ga
                if affix.enchanted:
                    enchanted.add(name)
        if wrong:
            card["footer"], card["footer_colour"] = "Replace this item", BAD
        elif craft.rating in ("Perfect", "Complete"):
            card["footer"], card["footer_colour"] = craft.rating, GOOD
        elif craft.rating in engine.CRAFTABLE_RATINGS:
            card["footer"] = f"Craft: {craft.rating}, up to {craft.best:.0f}%"
            card["footer_colour"] = WARN
        elif craft.rating == "Locked":
            card["footer"] = "No craft possible"
        else:
            card["footer"], card["footer_colour"] = "Look for a better one", BAD
    if target.unique and (not item or wrong):
        card["wants"] = f"Build wants {target.unique}"
    elif wrong:
        card["wants"] = "Build wants a legendary here"
    card["stats"] = [
        {"priority": p, "name": n, "enchanted": n in enchanted,
         "state": "ga" if have.get(n) else "yes" if n in have else "no"}
        for n, p in sorted(target.stats.items(), key=lambda x: x[1])]
    return card


def shown_slots(plan):
    """Every slot the editor should offer for a saved build."""
    used = [s for v in plan["versions"] for s in v["slots"]]
    standard = [s for _, slots in COLUMNS for s in slots]
    if plan.get("class") not in ("", "Rogue", None) and "ranged" not in used:
        standard.remove("ranged")
    return list(dict.fromkeys(standard + used))


def panel_model(build, worn, show=None, core=None):
    """Columns of cards. Slots the layout doesn't know go in the last column.

    show: slots to include even if the build has nothing set for them.
    """
    show = list(build.slots) if show is None else show
    if not core:
        worn = engine.arrange(build, worn)
    known = [s for _, slots in COLUMNS for s in slots]
    columns = []
    for index, (label, slots) in enumerate(COLUMNS):
        if index == len(COLUMNS) - 1:
            slots = slots + [s for s in show if s not in known]
        columns.append((label, [slot_card(s, build.slots.get(s), worn.get(s), core)
                                for s in slots if s in show]))
    return [c for c in columns if c[1]]


class Panel:
    """app (gear_app.App) adds version tabs and editing; without it, view only."""

    def __init__(self, root, tracker, key, quit_app, status=lambda: "", app=None):
        import tkinter as tk
        from tkinter import font
        self.tracker, self.key, self.quit_app, self.status = tracker, key, quit_app, status
        self.root, self.app = root, app
        self.visible = False
        self.font = font
        self.s = 1.0
        self.size = None
        self.hits = []              # clickable areas: (x0, y0, x1, y1, action)
        self.held = None
        self.folded = set()         # collapsed cards when there is no app to remember them
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.canvas = tk.Canvas(self.win, bg=BG, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<Motion>", self._hover)
        self._layout()
        # Left visible to screenshots, unlike the mouse tooltip.
        overlay.style_window(self.win, False, False)
        self.win.withdraw()

    def _slots(self):
        if self.app:
            return shown_slots(self.app.library.plan)
        return list(self.tracker.build.slots)

    def _folded(self):
        return self.app.folded() if self.app else self.folded

    def _fold(self, slot):
        if self.app:
            self.app.fold_slot(slot)
            return
        self.folded ^= {slot}
        self.refresh()

    def _layout(self):
        """Size the window to what it has to show, keeping where it was put."""
        columns = panel_model(self.tracker.build, self.tracker.worn, self._slots())
        folded = self._folded()
        tallest = max(sum((FOLDED_H if c["id"] in folded else CARD_H) + GAP for c in cards)
                      for _, cards in columns)
        size = (max(3, len(columns)) * (CARD_W + GAP) + GAP,
                HEAD_H + LABEL_H + tallest + GAP)
        if size == self.size:
            return
        first, self.size = self.size is None, size
        self.width, self.height = size
        screen = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        # Follow Windows' text size, but never grow past the screen.
        self.s = min(self.root.winfo_fpixels("1i") / 96, (screen[0] - 40) / self.width,
                     (screen[1] - 90) / self.height)
        w, h = int(self.width * self.s), int(self.height * self.s)
        place = f"+20+{max(0, (screen[1] - h) // 2)}" if first else ""
        self.win.geometry(f"{w}x{h}{place}")
        self.canvas.configure(width=w, height=h)

    def _at(self, x, y):
        for x0, y0, x1, y1, action in reversed(self.hits):
            if x0 <= x / self.s <= x1 and y0 <= y / self.s <= y1:
                return action
        return None

    def _press(self, event):
        action = self._at(event.x, event.y)
        self.held = None
        if action:
            action()
        elif event.y < HEAD_H * self.s:
            self.held = (event.x, event.y)

    def _hover(self, event):
        self.canvas.configure(cursor="hand2" if self._at(event.x, event.y) else "")

    def _drag(self, event):
        if self.held:
            x = self.win.winfo_x() + event.x - self.held[0]
            y = self.win.winfo_y() + event.y - self.held[1]
            self.win.geometry(f"+{x}+{y}")

    def toggle(self):
        self.visible = not self.visible
        if not self.visible:
            if self.app:
                self.app.close_dialog()
            self.win.withdraw()
            return
        game = overlay.foreground_window()
        self.refresh()
        self.win.deiconify()
        self.win.attributes("-topmost", True)
        overlay.give_focus(self.win, game)

    # Drawing -------------------------------------------------------------
    def _font(self, size, bold=False, family=SANS):
        return (family, -max(1, round(size * self.s)), "bold" if bold else "normal")

    def _text(self, x, y, text, colour=TEXT, size=13, bold=False, family=SANS,
              anchor="w", width=None, **more):
        font = self._font(size, bold, family)
        if width:  # shorten with an ellipsis rather than spill out of the card
            measure = self.font.Font(root=self.win, font=font).measure
            if measure(text) > width * self.s:
                while text and measure(text + "…") > width * self.s:
                    text = text[:-1]
                text = text.rstrip() + "…"
        return self.canvas.create_text(x * self.s, y * self.s, text=text, fill=colour,
                                       font=font, anchor=anchor, **more)

    def _box(self, x, y, w, h, fill, outline="", **more):
        s = self.s
        return self.canvas.create_rectangle(x * s, y * s, (x + w) * s, (y + h) * s,
                                            fill=fill, outline=outline, **more)

    def _bar(self, x, y, w, value):
        self._box(x, y, w, 4, "#2a211c")
        if value:
            self._box(x, y, w * min(value, 100) / 100, 4, percent_colour(value))

    def _button(self, x, y, w, label, action, colour=TEXT, fill=CARD, edge=EDGE):
        self._box(x, y, w, 26, fill, edge)
        self._text(x + w / 2, y + 13, label, colour, 12, anchor="center", width=w - 8)
        self.hits.append((x, y, x + w, y + 26, action))

    def _tabs(self, y):
        """One tab per version; the highlighted one is what items are scored against."""
        plan = self.app.library.plan
        measure = self.font.Font(root=self.win, font=self._font(12, True)).measure
        widths = [min(180, measure(v["name"]) / self.s + 28) for v in plan["versions"]]
        room = self.width - 2 * GAP - 8 - 200 - 160 - 136 - 86
        shrink = min(1.0, (room - 6 * len(widths)) / sum(widths))
        x = GAP + 4
        for v, w in zip(plan["versions"], widths):
            w *= shrink
            on = v["id"] == plan["active"]
            self._button(x, y, w, v["name"], lambda i=v["id"]: self.app.use_version(i),
                         BG if on else TEXT, GOLD if on else CARD, GOLD if on else EDGE)
            x += w + 6
        self._button(x, y, 34, "+", self.app.add_version, GOLD)
        self._button(x + 40, y, 104, "Edit version", self.app.edit_version, MUTED)
        if self.app.gheed.unlocked:
            self._button(self.width - GAP - 150 - 136 - 86, y, 80, "Setup", self.app.setup_help, MUTED)
            self._button(self.width - GAP - 150 - 136, y, 130, "Gheed's Gear",
                         self.app.gheed_settings, GOLD)
        else:
            self._button(self.width - GAP - 150 - 86, y, 80, "Setup", self.app.setup_help, MUTED)
        on = self.tracker.levelling
        self._button(self.width - GAP - 150, y, 150,
                     "Levelling mode: ON" if on else "Levelling mode: off",
                     self.app.toggle_levelling, BG if on else MUTED,
                     "#78c47c" if on else CARD, "#78c47c" if on else EDGE)

    def refresh(self):
        if not self.visible:
            return
        self._layout()
        self.canvas.delete("all")
        self.hits = []
        build, worn = self.tracker.build, self.tracker.worn
        level = self.tracker.levelling
        core = self.tracker.core if level else None
        total = self.tracker.progress()
        right = self.width - GAP
        buttons = right - 214
        self._box(1, 1, self.width - 2, self.height - 2, "", EDGE)
        self._text(GAP + 4, 30, build.name, GOLD, 21, True, SERIF, width=buttons - 150)
        have = sum(1 for s in build.slots if s in (worn if level else engine.arrange(build, worn)))
        note = self.status() or (f"{have} of {len(build.slots)} worn items scanned   "
                                 f"•   {self.key} to hide   •   drag here to move")
        self._text(GAP + 4, 59, note, MUTED, 12, width=buttons - 150)
        if level:
            power = self.tracker.average_power()
            self._text(buttons - 14, 36, f"{power:.0f}" if power else "–", GOLD, 38, True,
                       SERIF, anchor="e")
            self._text(buttons - 14, 64, "average ilvl", MUTED, 11, anchor="e")
        else:
            self._text(buttons - 14, 36, f"{total:.0f}%", percent_colour(total), 38, True,
                       SERIF, anchor="e")
            self._text(buttons - 14, 64, "of perfect gear", MUTED, 11, anchor="e")
        if self.app:
            self._button(buttons, 16, 104, "Import link", self.app.import_build, GOLD)
            self._button(buttons + 110, 16, 104, "My builds", self.app.builds)
            self._tabs(90)
        self._button(buttons, 50, 104, "Hide", self.toggle)
        self._button(buttons + 110, 50, 104, "Quit app", self.quit_app, BAD)
        if not level:
            self._bar(GAP + 4, 128, self.width - 2 * GAP - 8, total)
        columns = panel_model(build, worn, self._slots(), core)
        folded = self._folded()
        for column, (label, cards) in enumerate(columns):
            x = GAP + column * (CARD_W + GAP)
            self._text(x + 2, HEAD_H + 12, label, MUTED, 11, True)
            y = HEAD_H + LABEL_H
            for card in cards:
                card["folded"] = card["id"] in folded
                height = FOLDED_H if card["folded"] else CARD_H
                self._card(x, y, card, height)
                if self.app:
                    self.hits.append((x, y, x + CARD_W, y + height,
                                      lambda s=card["id"]: self.app.edit_slot(s)))
                # After the card's own area, so it wins the click.
                self.hits.append((x + CARD_W - 34, y + 4, x + CARD_W - 4, y + 32,
                                  lambda s=card["id"]: self._fold(s)))
                y += height + GAP

    def _card(self, x, y, card, height=CARD_H):
        self._box(x, y, CARD_W, height, CARD, EDGE)
        score = card["score"]
        self._box(x, y, 3, height, MUTED if score is None else percent_colour(score))
        self._text(x + 14, y + 18, card["slot"].upper(), GOLD, 12, True)
        top = "" if score is None else f"{score:.0f}%"  # "–" is the collapse button
        if card.get("power"):
            top = f"{card['power']} ilvl"
        self._text(x + CARD_W - 40, y + 18, top, GOLD if card.get("power") else
                   MUTED if score is None else percent_colour(score), 17, True, anchor="e")
        # Collapse / open button, top right.
        self._box(x + CARD_W - 30, y + 8, 20, 20, "#241c17", EDGE)
        self._text(x + CARD_W - 20, y + 18, "+" if card.get("folded") else "–", GOLD, 14,
                   True, anchor="center")
        if card.get("folded"):
            return
        self._text(x + 14, y + 41, card["name"], card["name_colour"], 13, width=CARD_W - 26)
        if card["wants"]:
            self._text(x + 14, y + 59, card["wants"], BAD, 11, width=CARD_W - 26)
        if not card.get("power"):
            self._bar(x + 14, y + 71, CARD_W - 28, score or 0)
        for index, stat in enumerate(card["stats"]):
            line = y + 92 + index * 21
            mark, colour = {"ga": ("★ GA", GA), "yes": ("✓", GOOD),
                            "no": ("–", MUTED)}[stat["state"]]
            self._box(x + 14, line - 8, 16, 16, "#241c17", EDGE)
            self._text(x + 22, line, str(stat["priority"]), GOLD, 11, True, anchor="center")
            name = stat["name"] + ("  ↻" if stat["enchanted"] else "")
            self._text(x + 39, line, name, MUTED if stat["state"] == "no" else TEXT, 12,
                       width=CARD_W - 92)
            self._text(x + CARD_W - 12, line, mark, colour, 12, True, anchor="e")
        self._text(x + 14, y + CARD_H - 13, card["footer"], card["footer_colour"], 11, True,
                   width=CARD_W - 26)
