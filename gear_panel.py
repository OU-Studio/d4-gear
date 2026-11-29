"""The build panel (F6): the gear we are looking for and how close each slot is."""
import re
import string

import gear_engine as engine
import gear_library as library
import gear_overlay as overlay

COLUMNS = [("ARMOUR", ["helm", "chest", "gloves", "pants", "boots"]),
           ("JEWELLERY", ["amulet", "ring1", "ring2"]),
           ("WEAPONS", ["weapon1", "weapon2", "weapon3", "weapon4", "ranged"])]
BG, CARD, EDGE = "#0d0a09", "#181311", "#34281f"
GOLD, TEXT, MUTED = "#d4ad66", "#ece3d6", "#8c7f73"
GOOD, WARN, BAD, GA = "#78c47c", "#e0a443", "#c9605a", "#ffb866"
RARITY = {"unique": "#cf9f5f", "mythic": "#bd85ee", "legendary": "#f08a35",
          "rare": "#e8d455", "magic": "#8494ff", "common": TEXT}
SERIF, SANS = "Palatino Linotype", "Segoe UI"
CARD_W, CARD_H, GAP, HEAD_H, LABEL_H = 300, 192, 12, 174, 28
FOLDED_H = 36  # a collapsed card: slot name and score only
TAB_Y = 140    # the Gear / Notes / Talisman / Mercenaries tabs
VIEWS = [("gear", "Gear", 70), ("notes", "Notes", 76), ("talisman", "Talisman", 92),
         ("mercenary", "Mercenaries", 116)]
WHAT = {"notes": "notes", "talisman": "talisman", "mercenary": "mercenaries"}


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
    for slot in ("weapon3", "weapon4"):  # a Barbarian's two-handers
        if (plan.get("class") or "").casefold() != "barbarian" and slot not in used:
            standard.remove(slot)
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


def _text_rows(text):
    return [("text", line) if line.strip() else ("gap",) for line in (text or "").split("\n")]


def note_parts(plan):
    """The Notes tab's sections as (key, title, text): the version's own notes, the notes
    under each part of the version (Equipment, Skill Tree ...), then the guide's text
    sections (Build Overview, FAQ, Changelog ...)."""
    chosen = library.version(plan)
    parts = []
    if chosen.get("notes", "").strip():
        parts.append(("version", f"{chosen['name']} notes", chosen["notes"]))
    parts += [(f"part:{s['title']}", s["title"], s["text"]) for s in chosen.get("sections") or []]
    parts += [(f"guide:{s['title']}", s["title"], s["text"]) for s in plan.get("guide") or []]
    return parts


def sheet(plan, view, opened=None):
    """What the Notes, Talisman and Mercenaries tabs show, as rows to draw:
    ("head", text), ("row", label, value, colour), ("text", line), ("muted", text), ("gap",),
    ("fold", title, key, open): a Notes section's header, clicked to open or close it.
    A "text" line starting "# " is a heading.
    opened: keys of the open Notes sections (None: just the first)."""
    chosen = library.version(plan)
    if view not in chosen:  # saved before the import kept these
        if plan.get("source"):
            return [("muted", f"This build was imported before Gheed's Gear kept the guide's "
                              f"{WHAT[view]}."), ("gap",),
                    ("text", "To see them: Import build > Get the browser button, drag the new "
                             "button onto your bookmarks bar (replacing the old one), open this "
                             "build on Mobalytics, click the button, then Paste from browser "
                             "and tick Replace my saved copy.")]
        return [("muted", f"Import a build from Mobalytics to see its {WHAT[view]} here.")]
    rows = []
    if view == "notes":
        parts = note_parts(plan)
        if not parts:
            return [("muted", "The guide has no notes.")]
        opened = {parts[0][0]} if opened is None else opened
        for key, title, text in parts:
            rows.append(("fold", title, key, key in opened))
            if key in opened:
                rows += _text_rows(text) + [("gap",)]
    elif view == "talisman":
        talisman = chosen["talisman"]
        rows.append(("head", "SEAL AND CHARMS"))
        rows += [("row", item["slot"].upper(), item["name"], item["colour"] or TEXT)
                 for item in talisman["items"]] or \
            [("muted", "The guide doesn't list a talisman for this version.")]
        if talisman["notes"].strip():
            rows += [("gap",), ("head", "THE GUIDE'S NOTES")] + _text_rows(talisman["notes"])
    else:
        merc = chosen["mercenary"]
        rows.append(("head", "MERCENARIES"))
        opportunity = " · ".join(x for x in (merc.get("opportunity"),
                                             merc.get("opportunity_skill")) if x)
        rows += [("row", label, value, TEXT) for label, value in (
            ("MAIN", merc["primary"]), ("REINFORCEMENT", merc["reinforcement"]),
            ("ITS SKILL", merc["skill"]), ("OPPORTUNITY", opportunity)) if value] or \
            [("muted", "The guide doesn't pick mercenaries for this version.")]
        if merc["tree"]:
            rows += [("gap",), ("head", "SKILL PICKS, IN ORDER"),
                     ("text", "   ·   ".join(merc["tree"]))]
        if merc["notes"].strip():
            rows += [("gap",), ("head", "THE GUIDE'S NOTES")] + _text_rows(merc["notes"])
    while rows and rows[-1] == ("gap",):
        rows.pop()
    return rows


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
        self.view = "gear"          # which tab: gear, notes, talisman or mercenary
        self.scroll = 0             # lines scrolled down on the text tabs
        self.more = 0               # how far the text tab can still scroll
        self.showing = None         # (build, version) the text tab was scrolled on
        self.opened = None          # open Notes sections (None: just the first)
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.canvas = tk.Canvas(self.win, bg=BG, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<Motion>", self._hover)
        self.win.bind("<MouseWheel>", self._wheel)  # the window's, so any part of it scrolls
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

    def _wheel(self, event):
        if self.view != "gear":
            self._scroll_by(-3 if event.delta > 0 else 3)

    def _scroll_by(self, step):
        scroll = max(0, min(self.scroll + step, self.scroll + self.more))
        if scroll != self.scroll:
            self.scroll = scroll
            self.refresh()

    def show_view(self, view):
        self.view, self.scroll = view, 0
        self.refresh()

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
            self._button(buttons, 16, 104, "Import build", self.app.import_build, GOLD)
            self._button(buttons + 110, 16, 104, "My builds", self.app.builds)
            self._tabs(90)
        self._button(buttons, 50, 104, "Hide", self.toggle)
        self._button(buttons + 110, 50, 104, "Quit app", self.quit_app, BAD)
        if not level:
            self._bar(GAP + 4, 128, self.width - 2 * GAP - 8, total)
        if self.app:
            x = GAP + 4
            for view, label, w in VIEWS:
                on = view == self.view
                self._button(x, TAB_Y, w, label, lambda v=view: self.show_view(v),
                             BG if on else MUTED, GOLD if on else CARD, GOLD if on else EDGE)
                x += w + 6
            if self.view == "gear":
                self._button(right - 4 - 150, TAB_Y, 150, "Clear worn gear",
                             self.app.clear_worn, MUTED)
            if self.view != "gear":
                plan = self.app.library.plan
                showing = (plan.get("name"), plan.get("active"))
                if self.showing and showing != self.showing:
                    self.scroll = 0  # another build or version: back to the top
                self.showing = showing
                self._sheet(sheet(plan, self.view, self.opened))
                return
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

    def _wrap(self, text, font, width):
        """Split text into lines that fit width (in unscaled pixels)."""
        measure = self.font.Font(root=self.win, font=font).measure
        indent = text[:len(text) - len(text.lstrip())]
        bullet = re.match(r"(•|\d+\.) ", text.lstrip())
        hang = indent + (" " * (len(bullet.group(0)) + 1) if bullet else "")  # under a bullet
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}" if line else indent + word
            if line and measure(trial) > width * self.s:
                lines.append(line)
                trial = hang + word
            line = trial
        return lines + [line] if line else lines

    def _sheet(self, rows):
        """A text tab: rows from sheet(), wrapped, scrolled with the mouse wheel."""
        top, left = HEAD_H + 6, GAP
        w, h = self.width - 2 * GAP, self.height - HEAD_H - 6 - GAP
        self._box(left, top, w, h, CARD, EDGE)
        lines = []  # (height, draw)
        text_w = w - 48
        for row in rows:
            kind = row[0]
            if kind == "gap":
                lines.append((10, None))
            elif kind == "fold":
                lines.append((38, lambda x, y, r=row: self._fold_bar(x, y, w - 48, *r[1:])))
            elif kind == "head":
                lines.append((30, lambda x, y, t=row[1]: self._text(x, y + 8, t, GOLD, 11, True)))
            elif kind == "row":
                font = self._font(14)
                for n, part in enumerate(self._wrap(row[2], font, text_w - 150)):
                    lines.append((24, lambda x, y, p=part, r=row, label=not n:
                                  self._row(x, y, r[1] if label else "", p, r[3])))
            else:
                heading = kind == "text" and row[1].startswith("# ")
                body = row[1][2:] if heading else row[1]
                size, colour = (15, TEXT) if heading else (13, MUTED if kind == "muted" else TEXT)
                height = 26 if heading else 21
                for part in self._wrap(body, self._font(size, heading), text_w):
                    lines.append((height, lambda x, y, p=part, s=size, c=colour, b=heading:
                                  self._text(x, y, p, c, s, b)))
        room = h - 36
        # Lines that still don't fit once scrolled to here.
        fits = lambda start: sum(1 for _ in self._fit(lines[start:], room))
        last = max(0, next((i for i in range(len(lines)) if i + fits(i) >= len(lines)),
                           len(lines)))
        self.scroll = min(self.scroll, last)
        self.more = last - self.scroll
        y = top + 24
        for height, draw in self._fit(lines[self.scroll:], room):
            if draw:
                draw(left + 24, y)
            y += height
        if self.scroll or self.more:  # buttons too, as the wheel needs the panel focused
            right, bottom = left + w - 12, top + h - 36
            self._button(right - 34, bottom, 34, "▼", lambda: self._scroll_by(8),
                         GOLD if self.more else EDGE)
            self._button(right - 74, bottom, 34, "▲", lambda: self._scroll_by(-8),
                         GOLD if self.scroll else EDGE)

    def _fold_bar(self, x, y, w, title, key, is_open):
        """A Notes section header: click to open or close it."""
        self._box(x - 8, y - 6, w + 16, 30, "#241c17" if is_open else BG, EDGE)
        self._text(x + 4, y + 9, ("▾  " if is_open else "▸  ") + title.upper(), GOLD, 12, True,
                   width=w - 20)
        self.hits.append((x - 8, y - 6, x + w + 8, y + 24, lambda: self._fold_note(key)))

    def _fold_note(self, key):
        if self.opened is None:  # first click: start from what is shown
            parts = note_parts(self.app.library.plan)
            self.opened = {parts[0][0]} if parts else set()
        self.opened ^= {key}
        self.refresh()

    def _row(self, x, y, label, value, colour):
        if label:
            self._text(x, y, label, MUTED, 11, True)
        self._text(x + 150, y, value, colour, 14)

    @staticmethod
    def _fit(lines, room):
        used = 0
        for line in lines:
            used += line[0]
            if used > room:
                return
            yield line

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
