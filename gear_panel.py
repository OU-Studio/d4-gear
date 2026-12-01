"""The build panel (F6): the gear we are looking for and how close each slot is.

The Gear tab is laid out like the game's character window: armour down the left,
jewellery and weapons down the right, extra weapons along the bottom, Gheed in the
middle. Each slot shows its item type's icon in the rarity the build wants; hovering
it shows the stats wanted, the aspect or unique, and how the worn item scores."""
import re
import string
import sys
from pathlib import Path

import gear_engine as engine
import gear_library as library
import gear_overlay as overlay
import gear_paragon
import gear_skills

COLUMNS = [("ARMOUR", ["helm", "chest", "gloves", "pants", "boots"]),
           ("JEWELLERY", ["amulet", "ring1", "ring2"]),
           ("WEAPONS", ["weapon1", "weapon2", "weapon3", "weapon4", "ranged"])]
BG, CARD, EDGE = "#1c1c1c", "#252220", "#3d3128"
GOLD, TEXT, MUTED = "#d4ad66", "#ece3d6", "#8c7f73"
GOOD, WARN, BAD, GA = "#78c47c", "#e0a443", "#c9605a", "#ffb866"
RARITY = {"unique": "#cf9f5f", "mythic": "#bd85ee", "legendary": "#f08a35",
          "rare": "#e8d455", "magic": "#8494ff", "common": TEXT}
RARITY_NAME = {"unique": "Unique", "mythic": "Mythic", "legendary": "Legendary"}
SERIF, SANS = "Palatino Linotype", "Segoe UI"
WIDTH, CARD_W, GAP, HEAD_H = 730, 300, 12, 174
TAB_Y = 140    # the Gear / Skills / Paragon / Notes / Talisman / Mercenaries / War Plans tabs
TILE, ROW, ROWS = 76, 98, 5   # a slot: its square, the step to the next, slots down a side
SIDE = 16                     # the slot columns' distance from the window's edges
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "assets"
# assets/slot-icons.png: 96px cells, a column per icon and a row per rarity, cut from Joe's
# painted item sheet (tools/art/item-sheet.png) by tools/make_slot_icons.py.
ICONS = ["helm", "chest", "gloves", "pants", "boots", "amulet", "ring", "sword", "dagger",
         "axe", "mace", "staff", "polearm", "scythe", "bow", "crossbow", "wand", "focus",
         "totem", "shield", "item"]
ICON_ROWS = ["none", "common", "magic", "rare", "legendary", "unique", "mythic"]
ICON_CELL = 96
ICON_WORDS = [("crossbow", "crossbow"), ("bow", "bow"), ("dagger", "dagger"),
              ("sword", "sword"), ("glaive", "polearm"), ("polearm", "polearm"),
              ("scythe", "scythe"), ("axe", "axe"), ("mace", "mace"), ("flail", "mace"),
              ("bludgeon", "mace"), ("slash", "sword"), ("quarterstaff", "staff"),
              ("staff", "staff"), ("wand", "wand"), ("focus", "focus"), ("totem", "totem"),
              ("shield", "shield")]
# A weapon slot's icon before anything is worn there, by class.
CLASS_WEAPONS = {"barbarian": ("axe", "sword", "mace", "sword"),
                 "rogue": ("dagger", "sword"), "sorcerer": ("wand", "focus"),
                 "sorceress": ("wand", "focus"), "necromancer": ("scythe", "focus"),
                 "druid": ("mace", "totem"), "spiritborn": ("polearm", "item"),
                 "paladin": ("sword", "shield")}
VIEWS = [("gear", "Gear", 58), ("skills", "Skills", 60), ("paragon", "Paragon", 70),
         ("notes", "Notes", 62), ("talisman", "Talisman", 76),
         ("mercenary", "Mercenaries", 100), ("warplans", "War Plans", 82)]
WHAT = {"notes": "notes", "talisman": "talisman", "mercenary": "mercenaries",
        "warplans": "War Plans"}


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
        card["ilvl"] = n.item_power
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


def slot_icon(slot, item=None, character=""):
    """Which item type picture a slot shows: what is worn there, else what the slot holds."""
    kind = engine.slot_type(slot)
    if kind in ("helm", "chest", "gloves", "pants", "boots", "amulet", "ring"):
        return kind
    if item and item.kind:
        low = item.kind.lower()
        for word, icon in ICON_WORDS:
            if word in low:
                return icon
    if slot == "ranged":
        return "bow"
    weapons = CLASS_WEAPONS.get((character or "").strip().lower(), ("sword", "focus"))
    index = {"weapon1": 0, "weapon2": 1, "weapon3": 2, "weapon4": 3}.get(slot, 0)
    return weapons[index] if index < len(weapons) else "item"


def wanted_rarity(target):
    """The rarity the build wants in a slot: what its icon is tinted."""
    if target is None:
        return "none"
    if target.unique:
        return "mythic" if target.rarity == "mythic" else "unique"
    return "legendary"


def slot_card(slot, target, item, core=None, character=""):
    """Everything one slot's card shows, with no drawing in it.
    core: the class's main stat, for levelling mode."""
    card = {"id": slot, "slot": library.slot_label(slot), "score": None,
            "name": "Not scanned yet", "name_colour": MUTED, "wants": "",
            "footer": "Hover it in game", "footer_colour": MUTED, "stats": [],
            "icon": slot_icon(slot, item, character), "want": wanted_rarity(target),
            "power": "", "wrong": False, "worn": item is not None}
    if target is not None:
        if target.unique:
            card["power"] = f"{RARITY_NAME[card['want']]}: {title_case(target.unique)}"
        elif target.aspect:
            card["power"] = f"Aspect: {target.aspect}"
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
        card["wrong"] = wrong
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


def panel_model(build, worn, show=None, core=None, character=""):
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
        columns.append((label, [slot_card(s, build.slots.get(s), worn.get(s), core, character)
                                for s in slots if s in show]))
    return [c for c in columns if c[1]]


def character_layout(columns, width=WIDTH):
    """Where each slot goes: [(card, x, y, side)], side "left", "right" or "bottom".
    Armour runs down the left; jewellery then the main and off hand down the right;
    any other weapons (a Barbarian's two-handers, a Rogue's ranged) along the bottom."""
    groups = dict(columns)
    left = groups.get("ARMOUR", [])
    right = groups.get("JEWELLERY", [])
    weapons = groups.get("WEAPONS", [])
    side = [c for c in weapons if c["id"] in ("weapon1", "weapon2")]
    right = right + side[:max(0, ROWS - len(right))]
    bottom = [c for c in weapons if c not in right]
    top = HEAD_H + 10
    placed = [(c, SIDE, top + i * ROW, "left") for i, c in enumerate(left)]
    placed += [(c, width - SIDE - TILE, top + i * ROW, "right") for i, c in enumerate(right)]
    if bottom:
        step = TILE + 30
        x = (width - (len(bottom) * step - 30)) / 2
        y = top + max(ROWS, len(left), len(right)) * ROW
        placed += [(c, x + i * step, y, "bottom") for i, c in enumerate(bottom)]
    return placed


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


def warplan_rows(chosen, shut=()):
    """The War Plans tab: for each War Plan the version spends points in, a header that
    opens and closes it ("fold"), then each pick in the guide's order ("wpick", number,
    name, rank, max rank) with its effect under it ("effect", line).
    shut: the War Plans closed (all open to start with)."""
    plans = chosen.get("warplans") or []
    if not plans:
        return [("muted", "The guide doesn't pick War Plans for this version.")]
    rows = []
    for war in plans:
        key = f"wp:{war['name']}"
        points = war["points"]
        rows.append(("fold", f"{war['name']}  ·  {points} point{'s' * (points != 1)}", key,
                     key not in shut))
        if key in shut:
            continue
        for n, pick in enumerate(war["picks"], 1):
            rows.append(("wpick", n, pick["name"], pick["rank"], pick["max"]))
            rows += [("effect", line) for line in (pick.get("text") or "").split("\n")
                     if line.strip()]
        rows.append(("gap",))
    return rows


def sheet(plan, view, opened=None, shut=()):
    """What the Notes, Talisman, Mercenaries and War Plans tabs show, as rows to draw:
    ("head", text), ("row", label, value, colour), ("text", line), ("muted", text), ("gap",),
    ("fold", title, key, open): a Notes section's header, clicked to open or close it.
    A "text" line starting "# " is a heading. War Plans: see warplan_rows.
    opened: keys of the open Notes sections (None: just the first).
    shut: the closed War Plans."""
    chosen = library.version(plan)
    if view == "warplans" and view not in chosen:
        if "d4builds.gg" in (plan.get("source") or ""):
            return [("muted", "This build was imported before Gheed's Gear kept War Plans."),
                    ("gap",),
                    ("text", "To see them: Import build > Get the browser button, drag the new "
                             "button onto your bookmarks bar (replacing the old one), open this "
                             "build on d4builds, click the button, then Paste from browser and "
                             "tick Replace my saved copy.")]
        return [("muted", "War Plans come with builds imported from d4builds.gg."), ("gap",),
                ("text", "Open the build on d4builds, click the Gheed's Gear button in your "
                         "bookmarks bar, then Import build > Paste from browser.")]
    if view not in chosen:  # saved before the import kept these
        if plan.get("source"):
            return [("muted", f"This build was imported before Gheed's Gear kept the guide's "
                              f"{WHAT[view]}."), ("gap",),
                    ("text", "To see them: Import build > Get the browser button, drag the new "
                             "button onto your bookmarks bar (replacing the old one), open this "
                             "build on Mobalytics, InfinityBuilds, Maxroll or d4builds, click the button, then "
                             "Paste "
                             "from browser "
                             "and tick Replace my saved copy.")]
        return [("muted", f"Import a build from Mobalytics, InfinityBuilds, Maxroll or d4builds to see its "
                          f"{WHAT[view]} here.")]
    if view == "warplans":
        rows = warplan_rows(chosen, shut)
        while rows and rows[-1] == ("gap",):
            rows.pop()
        return rows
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
        main = [("row", label, value, TEXT) for label, value in (
            ("MAIN", merc["primary"]), ("SKILLS", "  ·  ".join(merc["tree"]))) if value]
        extra = [("row", label, value, TEXT) for label, value in (
            ("REINFORCEMENT", merc["reinforcement"]), ("ITS SKILL", merc["skill"]),
            ("OPPORTUNITY", opportunity)) if value]
        rows += main + ([("gap",)] if main and extra else []) + extra or \
            [("muted", "The guide doesn't pick mercenaries for this version.")]
        if merc["notes"].strip():
            rows += [("gap",), ("head", "THE GUIDE'S NOTES")] + _text_rows(merc["notes"])
    while rows and rows[-1] == ("gap",):
        rows.pop()
    return rows


def skill_rows(skills, order=False, ticked=()):
    """What the Skills tab shows, as rows for Panel._sheet.
    Normal: ("skill", points, name, kind, free) for each skill or passive in the order the
    guide first buys it (free: its no-point modifiers such as Human), each followed by
    ("pick", name, kind) for its upgrades, the Major one first.
    order (levelling): ("bar", text) then ("step", point, state) for every point, where
    point is a dict from SkillPlan.order() and state is "done", "next" or "".
    ticked: the points (numbered from 1) already clicked off."""
    plan = gear_skills.SkillPlan(skills)
    if not plan.steps:
        return [("muted", "This version has no skill points."), ("gap",),
                ("text", "Import the build again (Import build > Paste from browser) to add "
                         "the guide's skill tree.")]
    if not order:
        rows = [("bar", f"{len(plan.order())} skill points, in the order the guide takes them")]
        for group in plan.groups():
            rows.append(("skill", group["points"], group["name"], group["kind"],
                         group["free"]))
            rows += [("pick", name, kind) for name, kind in group["picks"]]
        return rows
    points = plan.order()
    ticked = set(ticked)
    upcoming = next((p["n"] for p in points if p["n"] not in ticked), None)
    text = f"Next: point {upcoming} of {len(points)}" if upcoming else "All points spent"
    rows = [("bar", text + "   ·   click a line once you have spent it")]
    rows += [("step", p, "done" if p["n"] in ticked else "next" if p["n"] == upcoming else "")
             for p in points]
    return rows


def paragon_rows(par, ticked=()):
    """The Paragon tab's levelling list: ("board", name) where the path moves to another
    board, and ("point", square, state, number) for each point, state being "done",
    "next" or ""."""
    ticked = set(ticked)
    upcoming = next((n for n in range(1, len(par.nodes) + 1) if n not in ticked), None)
    rows, board = [], None
    for n, square in enumerate(par.nodes, 1):
        slug = gear_paragon.split_id(square)[0]
        if slug != board:
            board = slug
            rows.append(("board", gear_paragon.board_name(slug)))
        rows.append(("point", square, "done" if n in ticked else "next" if n == upcoming else "",
                     n))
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
        self.tiles = []             # the Gear tab's slots: (x0, y0, x1, y1, card, side)
        self.tip = None             # the slot whose details are showing
        self.images = {}            # pictures, scaled to the panel: key -> PhotoImage
        self.art = None             # (slot icon sheet, Gheed) as PIL images, or False
        self.view = "gear"          # which tab: gear, notes, talisman or mercenary
        self.scroll = 0             # lines scrolled down on the text tabs
        self.more = 0               # how far the text tab can still scroll
        self.showing = None         # (build, version) the text tab was scrolled on
        self.opened = None          # open Notes sections (None: just the first)
        self.shut = set()           # closed War Plans (all open to start with)
        self.par_art = None         # the paragon icon sheet, or False
        self.par_board = 0          # which paragon board is shown
        self.par_squares = []       # the paragon squares drawn: (x, y, size, id, stat, kind)
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.canvas = tk.Canvas(self.win, bg=BG, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<Motion>", self._hover)
        self.canvas.bind("<Leave>", lambda _: self._show_tip(None))
        self.win.bind("<MouseWheel>", self._wheel)  # the window's, so any part of it scrolls
        self._layout()
        # Left visible to screenshots, unlike the mouse tooltip.
        overlay.style_window(self.win, False, False)
        self.win.withdraw()

    def _slots(self):
        if self.app:
            return shown_slots(self.app.library.plan)
        return list(self.tracker.build.slots)

    def _character(self):
        return (self.app.library.plan.get("class") or "") if self.app else ""

    def _layout(self):
        """Size the window to what it has to show, keeping where it was put."""
        columns = panel_model(self.tracker.build, self.tracker.worn, self._slots())
        bottom = max([y for _, _, y, _ in character_layout(columns)] + [HEAD_H + 10])
        size = (WIDTH, max(bottom + ROW, HEAD_H + 10 + ROWS * ROW) + GAP)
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
        x, y = event.x / self.s, event.y / self.s
        if self.view == "paragon":
            self._par_hover(x, y)
            return
        tile = next((t for t in self.tiles if t[0] <= x <= t[2] and t[1] <= y <= t[3]), None)
        self._show_tip(tile)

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

    def skill_order_changed(self):
        """Into levelling order: scroll so the next point is near the top."""
        self.scroll = 0
        if self.app.library.skill_order:
            rows = skill_rows(library.version(self.app.library.plan).get("skills"), True,
                              self.app.library.ticked())
            self.scroll = max(0, next((i for i, r in enumerate(rows)
                                       if r[0] == "step" and r[2] == "next"), 0) - 3)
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
    tag = None  # set while drawing the hover details, so they can be taken off alone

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
        if self.tag:
            more.setdefault("tags", self.tag)
        return self.canvas.create_text(x * self.s, y * self.s, text=text, fill=colour,
                                       font=font, anchor=anchor, **more)

    def _box(self, x, y, w, h, fill, outline="", **more):
        s = self.s
        if self.tag:
            more.setdefault("tags", self.tag)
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
        room = self.width - 2 * GAP - 8 - 150 - 6 - 40 - 110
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
        on = self.tracker.levelling
        self._button(self.width - GAP - 4 - 150, y, 150,
                     "Levelling mode: ON" if on else "Levelling mode: off",
                     self.app.toggle_levelling, BG if on else MUTED,
                     "#78c47c" if on else CARD, "#78c47c" if on else EDGE)

    def refresh(self):
        if not self.visible:
            return
        self._layout()
        self.canvas.delete("all")
        self.hits, self.tiles, self.tip = [], [], None
        build, worn = self.tracker.build, self.tracker.worn
        level = self.tracker.levelling
        core = self.tracker.core if level else None
        total = self.tracker.progress()
        right = self.width - GAP - 4
        buttons = right - 3 * 96 - 12  # two rows of three buttons, top right
        self._box(1, 1, self.width - 2, self.height - 2, "", EDGE)
        self._text(GAP + 4, 30, build.name, GOLD, 21, True, SERIF, width=buttons - GAP - 16)
        have = sum(1 for s in build.slots if s in (worn if level else engine.arrange(build, worn)))
        note = self.status() or (f"{have} of {len(build.slots)} worn items scanned   "
                                 f"•   {self.key} to hide")
        self._text(GAP + 4, 59, note, MUTED, 12, width=buttons - GAP - 16)
        row = [("Hide", self.toggle, TEXT), ("Quit app", self.quit_app, BAD)]
        if self.app:
            self._button(buttons, 16, 96, "Import build", self.app.import_build, GOLD)
            self._button(buttons + 102, 16, 96, "My builds", self.app.builds)
            self._button(buttons + 204, 16, 96, "Setup", self.app.setup_help, MUTED)
            if self.app.gheed.unlocked:
                row.insert(0, ("Gheed's Gear", self.app.gheed_settings, GOLD))
            self._tabs(90)
        x = right - len(row) * 102 + 6
        for label, action, colour in row:
            self._button(x, 50, 96, label, action, colour)
            x += 102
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
                self._button(right - 140, TAB_Y, 140, "Clear worn gear",
                             self.app.clear_worn, MUTED)
            if self.view == "paragon":
                on = self.app.library.paragon_order
                self._button(right - 140, TAB_Y, 140,
                             "Levelling order: ON" if on else "Levelling order",
                             self.app.toggle_paragon_order, BG if on else MUTED,
                             GOOD if on else CARD, GOOD if on else EDGE)
                self._paragon_tab()
                return
            if self.view == "skills":
                on = self.app.library.skill_order
                self._button(right - 140, TAB_Y, 140,
                             "Levelling order: ON" if on else "Levelling order",
                             self.app.toggle_skill_order, BG if on else MUTED,
                             GOOD if on else CARD, GOOD if on else EDGE)
            if self.view == "skills":
                library_ = self.app.library
                showing = (library_.plan.get("name"), library_.plan.get("active"))
                if self.showing and showing != self.showing:
                    self.scroll = 0
                self.showing = showing
                self._sheet(skill_rows(library.version(library_.plan).get("skills"),
                                       library_.skill_order, library_.ticked()))
                return
            if self.view != "gear":
                plan = self.app.library.plan
                showing = (plan.get("name"), plan.get("active"))
                if self.showing and showing != self.showing:
                    self.scroll = 0  # another build or version: back to the top
                self.showing = showing
                self._sheet(sheet(plan, self.view, self.opened, self.shut))
                return
        self._figure(level, total)
        columns = panel_model(build, worn, self._slots(), core, self._character())
        for card, x, y, side in character_layout(columns, self.width):
            self._slot(x, y, card)
            self.tiles.append((x, y, x + TILE, y + TILE, card, side))
            if self.app:
                self.hits.append((x, y, x + TILE, y + TILE,
                                  lambda s=card["id"]: self.app.edit_slot(s)))

    # The character window ---------------------------------------------------
    def _load_art(self):
        """The slot icon sheet and Gheed, or False if they can't be shown."""
        if self.art is None:
            try:
                from PIL import Image, ImageTk  # noqa: F401 (ImageTk: checked here, used below)
                self.art = (Image.open(ASSETS / "slot-icons.png").convert("RGBA"),
                            Image.open(ASSETS / "gheed.png").convert("RGBA"))
            except Exception:  # pictures are a nicety: the panel works without them
                self.art = False
        return self.art

    def _picture(self, key, crop, size):
        """A PhotoImage of part of the art, scaled to size (unscaled pixels)."""
        art = self._load_art()
        if not art:
            return None
        w, h = max(1, round(size[0] * self.s)), max(1, round(size[1] * self.s))
        if (key, w, h) not in self.images:
            from PIL import Image, ImageTk
            image = crop(art).resize((w, h), Image.LANCZOS)
            self.images[(key, w, h)] = ImageTk.PhotoImage(image, master=self.win)
        return self.images[(key, w, h)]

    def _image(self, x, y, picture, anchor="nw"):
        if picture is not None:
            self.canvas.create_image(x * self.s, y * self.s, image=picture, anchor=anchor)

    def _figure(self, level, total):
        """Gheed in the middle, under the build's score."""
        middle = self.width / 2
        top = HEAD_H + 10
        if level:
            power = self.tracker.average_power()
            self._text(middle, top + 22, f"{power:.0f}" if power else "–", GOLD, 34, True,
                       SERIF, anchor="center")
            self._text(middle, top + 50, "average ilvl", MUTED, 11, anchor="center")
        else:
            self._text(middle, top + 22, f"{total:.0f}%", percent_colour(total), 34, True,
                       SERIF, anchor="center")
            self._text(middle, top + 50, "of perfect gear", MUTED, 11, anchor="center")
        art = self._load_art()
        h = ROWS * ROW - 76
        w = h * art[1].width / art[1].height if art else 0
        self._image(middle - w / 2, top + 70, self._picture("gheed", lambda a: a[1], (w, h)))

    def _slot(self, x, y, card):
        """One slot: the item type in the wanted rarity, and its score underneath."""
        colour = RARITY.get(card["want"], EDGE)
        self._box(x, y, TILE, TILE, _mix(colour, BG, .28), _mix(colour, BG, .9), width=2)
        column, row = ICONS.index(card["icon"]), ICON_ROWS.index(card["want"])
        cell = ICON_CELL
        picture = self._picture(("icon", card["icon"], card["want"]),
                                lambda a: a[0].crop((column * cell, row * cell,
                                                     (column + 1) * cell, (row + 1) * cell)),
                                (TILE - 4, TILE - 4))
        if picture is None:
            self._text(x + TILE / 2, y + TILE / 2, card["slot"], colour, 11, True,
                       anchor="center", width=TILE - 8)
        self._image(x + 2, y + 2, picture)
        if card["wrong"]:  # something else is worn where the build wants another item
            self._box(x + TILE - 18, y + 4, 14, 14, BAD)
            self._text(x + TILE - 11, y + 11, "!", BG, 11, True, anchor="center")
        if card.get("ilvl"):
            label, tint = f"{card['ilvl']} ilvl", GOLD
        elif card["score"] is not None:
            label, tint = f"{card['score']:.0f}%", percent_colour(card["score"])
        else:
            label, tint = ("–" if card["want"] != "none" else ""), MUTED
        self._text(x + TILE / 2, y + TILE + 11, label, tint, 13, True, anchor="center")

    def _show_tip(self, tile):
        """The hovered slot's details, drawn beside it over the middle of the panel."""
        slot = tile[4]["id"] if tile else None
        if slot == self.tip:
            return
        self.tip = slot
        self.canvas.delete("tip")
        if not tile:
            return
        x0, y0, x1, y1, card, side = tile
        height = self._card_height(card)
        if side == "left":
            x, y = x1 + 10, y0
        elif side == "right":
            x, y = x0 - 10 - CARD_W, y0
        else:
            x, y = (x0 + x1) / 2 - CARD_W / 2, y0 - 10 - height
        x = max(GAP, min(x, self.width - GAP - CARD_W))
        y = max(HEAD_H + 6, min(y, self.height - GAP - height))
        self.tag = "tip"
        try:
            self._card(x, y, card, height)
        finally:
            self.tag = None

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
            elif kind == "bar":
                lines.append((32, lambda x, y, r=row: self._skill_bar(x, y, w - 48, r[1])))
            elif kind == "skill":
                lines.append((40, lambda x, y, r=row: self._skill_head(x, y, w - 48, *r[1:])))
            elif kind == "pick":
                lines.append((22, lambda x, y, r=row: self._skill_pick(x, y, w - 48, *r[1:])))
            elif kind == "step":
                lines.append((26, lambda x, y, r=row: self._skill_step(x, y, w - 48, *r[1:])))
            elif kind == "wpick":
                lines.append((26, lambda x, y, r=row: self._war_pick(x, y, w - 48, *r[1:])))
            elif kind == "effect":
                for part in self._wrap(row[1], self._font(12), text_w - 34):
                    lines.append((19, lambda x, y, p=part: self._text(x + 34, y - 2, p, MUTED,
                                                                      12)))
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
        if key.startswith("wp:"):  # a War Plan
            self.shut ^= {key}
            self.refresh()
            return
        if self.opened is None:  # first click: start from what is shown
            parts = note_parts(self.app.library.plan)
            self.opened = {parts[0][0]} if parts else set()
        self.opened ^= {key}
        self.refresh()

    # The Paragon tab --------------------------------------------------------
    def paragon_order_changed(self):
        """Into levelling order: show the board of the next point, scrolled to it."""
        self.scroll, self.par_more = 0, 0
        if self.app.library.paragon_order:
            par = self._paragon()
            if par:
                rows = paragon_rows(par, self.app.library.ticked("paragon"))
                at = next((i for i, r in enumerate(rows) if r[0] == "point" and r[2] == "next"),
                          None)
                if at is not None:
                    self.scroll = max(0, at - 3)
                    self.par_board = par.board_of(rows[at][1])
        self.refresh()

    def _paragon(self):
        plan = self.app.library.plan
        chosen = library.version(plan).get("paragon")
        return gear_paragon.Paragon(chosen, plan.get("paragon_page")) if chosen else None

    def _par_load(self):
        if self.par_art is None:
            try:
                from PIL import Image, ImageTk  # noqa: F401
                self.par_art = Image.open(ASSETS / "paragon-icons.png").convert("RGBA")
            except Exception:  # pictures are a nicety: squares are drawn plain without them
                self.par_art = False
        return self.par_art

    def _par_icon(self, square_kind, sym, level, size):
        """A square's picture: its frame with its symbol inside, at full strength ("lit"),
        or dimmed ("dim" for squares off the path, "half" for points not ticked yet)."""
        art = self._par_load()
        if not art:
            return None
        px = max(4, round(size * self.s))
        key = ("par", square_kind, sym, level, px)
        if key not in self.images:
            from PIL import Image, ImageEnhance, ImageTk
            cell = gear_paragon.CELL

            def crop(i):
                r, c = divmod(i, 8)
                return art.crop((c * cell, r * cell, (c + 1) * cell, (r + 1) * cell))
            picture = crop(gear_paragon.FRAMES.get(square_kind, 24)).copy()
            if sym is not None:
                inner = round(cell * (0.78 if square_kind == "gate" else 0.6))
                mark = crop(sym).resize((inner, inner), Image.LANCZOS)
                picture.alpha_composite(mark, ((cell - inner) // 2, (cell - inner) // 2))
            if level != "lit":
                rgb, alpha = picture.convert("RGB"), picture.getchannel("A")
                rgb = ImageEnhance.Brightness(rgb).enhance(0.3 if level == "dim" else 0.6)
                if level == "dim":
                    rgb = ImageEnhance.Color(rgb).enhance(0.3)
                picture = rgb.convert("RGBA")
                picture.putalpha(alpha)
            picture = picture.resize((px, px), Image.LANCZOS)
            self.images[key] = ImageTk.PhotoImage(picture, master=self.win)
        return self.images[key]

    def _paragon_tab(self):
        lib = self.app.library
        par = self._paragon()
        showing = (lib.plan.get("name"), lib.plan.get("active"))
        if self.showing != showing:
            self.scroll, self.par_board = 0, 0
        self.showing = showing
        if not par or not par.boards:
            plan = lib.plan
            infinity = re.search(r"infinitybuilds|maxroll", plan.get("source") or "")
            self._sheet([("muted", "This version of the guide has no paragon boards.")]
                        if infinity else
                        [("muted", "This version has no paragon boards yet."), ("gap",),
                         ("text", "Import the build again with the new browser button: Import "
                                  "build > Get the browser button, drag it onto your bookmarks "
                                  "bar (replacing the old one), click it on the Mobalytics build, "
                                  "then Paste from browser and tick Replace my saved copy.")]
                        if plan.get("source") else
                        [("muted", "Import a build from Mobalytics, InfinityBuilds, Maxroll or d4builds to see "
                                   "its paragon here.")])
            return
        self.par_board = min(self.par_board, len(par.boards) - 1)
        top, left = HEAD_H + 6, GAP
        w, h = self.width - 2 * GAP, self.height - HEAD_H - 6 - GAP
        self._box(left, top, w, h, CARD, EDGE)
        cs = min(20, (h - 16) / gear_paragon.SIZE)
        bx, by = left + 8, top + 8
        side = cs * gear_paragon.SIZE
        self._box(bx, by, side, side, "#151312", EDGE)
        order = lib.paragon_order
        ticked = lib.ticked("paragon") if order else set()
        upcoming = next((n for n in range(1, len(par.nodes) + 1) if n not in ticked), None) \
            if order else None
        self.par_squares = []
        for column, row, square, stat, square_kind, lit in par.squares(self.par_board):
            x, y = bx + (column - 1) * cs, by + (row - 1) * cs
            point = par.point.get(square)
            level = "dim" if not lit else \
                "half" if order and point and point not in ticked else "lit"
            picture = self._par_icon(square_kind, gear_paragon.symbol(stat, square_kind),
                                     level, cs)
            if picture is None:
                colour = {"rare": "#e8d455", "legendary": "#f08a35", "magic": "#7c7cff",
                          "gate": MUTED}.get(square_kind, GOLD)
                self._box(x + 3, y + 3, cs - 6, cs - 6, colour if lit else "#2e2a26")
            else:
                self._image(x, y, picture)
            if order and point and point == upcoming:
                self.canvas.create_oval(x * self.s, y * self.s, (x + cs) * self.s,
                                        (y + cs) * self.s, outline=GOOD, width=2 * self.s)
            self.par_squares.append((x, y, cs, square, stat, square_kind))
            if order and point:
                self.hits.append((x, y, x + cs, y + cs,
                                  lambda q=square, p=point: self._par_tick(q, p)))
        if not par.has_layout(par.boards[self.par_board]["board"]):
            self._text(bx + side / 2, by + side - 14, "Only the path: paste again with the "
                       "Paragon section open for the whole board", MUTED, 11, anchor="center",
                       width=side - 10)
        rx = bx + side + 12
        rw = left + w - 8 - rx
        y = self._par_map(par, rx, top + 8, rw)
        if order:
            self._par_points(par, rx, y + 8, rw, top + h - 8, ticked, upcoming)
        else:
            self._par_boards(par, rx, y + 8, rw, top + h - 8)

    def _par_map(self, par, x, y, w):
        """All the boards, small, where the guide puts them; click one to show it."""
        rows = [b["row"] for b in par.boards]
        cols = [b["column"] for b in par.boards]
        r0, c0 = min(rows), min(cols)
        nr, nc = max(rows) - r0 + 1, max(cols) - c0 + 1
        size = gear_paragon.SIZE
        cell = min(w / (nc * size), 120 / (nr * size))
        for index, board in enumerate(par.boards):
            ox = x + (board["column"] - c0) * size * cell
            oy = y + (board["row"] - r0) * size * cell
            for column, row, square, stat, square_kind, lit in par.squares(index):
                colour = ("#f08a35" if square_kind == "legendary" else "#e8d455"
                          if square_kind == "rare" else GOLD) if lit else "#34302b"
                self._box(ox + (column - 1) * cell, oy + (row - 1) * cell,
                          max(cell - .3, .8), max(cell - .3, .8), colour)
            edge = GOLD if index == self.par_board else EDGE
            self._box(ox, oy, size * cell, size * cell, "", edge)
            self.hits.append((ox, oy, ox + size * cell, oy + size * cell,
                              lambda i=index: self._par_show(i)))
        return y + nr * size * cell

    def _par_show(self, index):
        self.par_board = index
        self.refresh()

    def _par_boards(self, par, x, y, w, bottom):
        """The boards in order, then the guide's key nodes on the one shown."""
        for index, board in enumerate(par.boards):
            if y + 32 > bottom:
                return
            on = index == self.par_board
            if on:
                self._box(x - 4, y - 2, w + 8, 32, "#2c2618", GOLD)
            self._text(x + 10, y + 8, str(index + 1), GOLD, 12, True, anchor="e")
            self._text(x + 16, y + 8, gear_paragon.board_name(board["board"]), TEXT, 12, True,
                       width=w - 20)
            turned = f"turned {board['rotation']}°" if board["rotation"] else "not turned"
            glyph = (f"{gear_paragon.title(board['glyph'])} {board['glyph_level'] or ''}".strip()
                     if board["glyph"] else "no glyph")
            self._text(x + 16, y + 22, f"{par.taken_on(index)} pts · {turned} · {glyph}",
                       MUTED, 10, width=w - 20)
            self.hits.append((x - 4, y - 2, x + w + 4, y + 30, lambda i=index: self._par_show(i)))
            y += 34
        slug = par.boards[self.par_board]["board"]
        keys = [k for k in par.keys if gear_paragon.split_id(k)[0] == slug]
        y += 6
        if y + 20 > bottom:
            return
        self._text(x, y + 6, "KEY NODES", GOLD, 10, True)
        y += 18
        if not keys:
            self._text(x, y + 6, "None picked on this board", MUTED, 11)
        for key in keys:
            heading, lines, bonus, met = par.describe(key, "", par.kind_of(key))
            need = 30 if bonus else 22
            if y + need > bottom:
                return
            colour = "#f08a35" if par.kind_of(key) == "legendary" else "#e8d455"
            self._text(x, y + 6, heading, colour, 12, True, width=w)
            detail = ", ".join(lines[1:]) if par.kind_of(key) != "legendary" else lines[0]
            self._text(x, y + 20, detail, MUTED, 10, width=w)
            if bonus:
                self._text(x, y + 33, ("Bonus met" if met else "Bonus not met yet"),
                           GOOD if met else MUTED, 10, width=w)
                y += 13
            y += 30

    def _par_points(self, par, x, y, w, bottom, ticked, upcoming):
        """Levelling order: every point, with a heading where the path moves board."""
        text = f"Next: {upcoming} of {len(par.nodes)}" if upcoming else "All points spent"
        self._text(x, y + 8, text, MUTED, 11, width=w - (70 if ticked else 0))
        if ticked:
            self._button(x + w - 64, y - 5, 64, "Untick all", self.app.untick_paragon, MUTED)
        y += 24
        rows = paragon_rows(par, ticked)
        room = int((bottom - y - 30) // 22)
        last = max(0, len(rows) - room)
        self.scroll = min(self.scroll, last)
        self.more = last - self.scroll
        for kind, *rest in rows[self.scroll:self.scroll + room]:
            if kind == "board":
                self._text(x, y + 11, rest[0].upper(), GOLD, 10, True, width=w)
            else:
                square, state, n = rest
                if state == "next":
                    self._box(x - 4, y, w + 8, 22, "#2c2618", GOLD)
                dim = "#5a524b"
                self._text(x + 24, y + 11, str(n), dim if state == "done" else
                           GOLD if state else MUTED, 11, True, anchor="e")
                if state == "done":
                    self._text(x + 28, y + 11, "✓", dim, 10, True)
                kind_ = par.kind_of(square)
                colour = dim if state == "done" else {"rare": "#e8d455", "legendary": "#f08a35"
                                                      }.get(kind_, TEXT)
                self._text(x + 42, y + 11, par.name(square), colour, 11, kind_ != "normal",
                           width=w - 44)
                self.hits.append((x - 4, y, x + w + 4, y + 22,
                                  lambda q=square, p=n: self._par_tick(q, p)))
            y += 22
        if self.scroll or self.more:
            self._button(x + w - 34, bottom - 26, 34, "▼", lambda: self._scroll_by(8),
                         GOLD if self.more else EDGE)
            self._button(x + w - 74, bottom - 26, 34, "▲", lambda: self._scroll_by(-8),
                         GOLD if self.scroll else EDGE)

    def _par_tick(self, square, point):
        par = self._paragon()
        if par:
            self.par_board = par.board_of(square)
        self.app.tick_paragon(point)

    def _par_hover(self, x, y):
        """The card for the paragon square under the mouse."""
        hit = next((q for q in self.par_squares
                    if q[0] <= x <= q[0] + q[2] and q[1] <= y <= q[1] + q[2]), None)
        key = hit[3] if hit else None
        if key == self.tip:
            return
        self.tip = key
        self.canvas.delete("tip")
        if not hit:
            return
        par = self._paragon()
        if not par:
            return
        sx, sy, cs, square, stat, square_kind = hit
        heading, lines, bonus, met = par.describe(square, stat, square_kind)
        point = par.point.get(square)
        extra = [f"Point {point} of {len(par.nodes)}"] if point else \
            (["Free"] if square in par.lit else [])
        font = self._font(11)
        wrapped = [part for line in lines for part in self._wrap(line, font, 236)]
        bonus_lines = self._wrap(bonus, font, 236) if bonus else []
        height = 30 + 16 * (len(wrapped) + len(bonus_lines) + len(extra))
        cw = 256
        cx = sx + cs + 8 if sx + cs + 8 + cw < self.width - GAP else sx - 8 - cw
        cy = max(HEAD_H + 6, min(sy - 6, self.height - GAP - height))
        self.tag = "tip"
        try:
            colour = {"rare": "#e8d455", "legendary": "#f08a35", "magic": "#9aa4ff"}.get(
                square_kind, GOLD)
            self._box(cx - 2, cy - 2, cw + 4, height + 4, "#000000")
            self._box(cx, cy, cw, height, CARD, _mix(colour, BG, .7))
            self._text(cx + 10, cy + 15, heading, colour, 13, True, width=cw - 20)
            line_y = cy + 33
            for i, line in enumerate(wrapped):
                first = i == 0 and line in ("Rare node", "Legendary node", "Magic node", "Node")
                self._text(cx + 10, line_y, line, MUTED if first else TEXT, 11)
                line_y += 16
            for line in bonus_lines:
                self._text(cx + 10, line_y, line, GOOD if met else MUTED, 11)
                line_y += 16
            for line in extra:
                self._text(cx + 10, line_y, line, MUTED, 10)
                line_y += 16
        finally:
            self.tag = None

    # The Skills tab ---------------------------------------------------------
    def _skill_bar(self, x, y, w, text):
        self._text(x, y + 2, text, MUTED, 12, width=w - 110)
        if self.app.library.skill_order and self.app.library.ticked():
            self._button(x + w - 100, y - 11, 100, "Untick all", self.app.untick_skills, MUTED)

    def _skill_head(self, x, y, w, points, name, kind, free=()):
        """A skill: its points in a ring, then its name and any free modifier (Human ...)."""
        r, cx, cy = 15, x + 15, y + 12
        colour = GOLD if kind == "skill" else MUTED
        self.canvas.create_oval((cx - r) * self.s, (cy - r) * self.s, (cx + r) * self.s,
                                (cy + r) * self.s, outline=colour, width=max(1, 2 * self.s),
                                dash=() if kind == "skill" else (3, 2))
        self._text(cx, cy, str(points), GOLD if kind == "skill" else TEXT, 13, True,
                   anchor="center")
        self._text(x + 42, cy, name, TEXT, 14, True, width=w - 140)
        if kind != "skill":
            self._text(x + w, cy, kind.upper(), MUTED, 10, True, anchor="e")
        elif free:
            self._text(x + w, cy, " · ".join(free).upper() + "  (free)", MUTED, 10, True,
                       anchor="e")

    def _skill_pick(self, x, y, w, name, kind="upgrade"):
        """An upgrade, under its skill: ◆ the Major Upgrade, ◇ a Minor one."""
        mark = {"major": "◆", "minor": "◇"}.get(kind, "↳")
        self._text(x + 30, y - 4, mark, GOLD if kind == "major" else MUTED, 12)
        self._text(x + 50, y - 4, name, TEXT, 13, kind == "major", width=w - 140)
        if kind in ("major", "minor"):
            self._text(x + w, y - 4, f"{kind.upper()} UPGRADE", MUTED, 10, True, anchor="e")

    def _skill_step(self, x, y, w, point, state):
        """One point in levelling order. Click to tick it off (or back on)."""
        top, h = y - 12, 24
        if state == "next":
            self._box(x - 8, top, w + 16, h, "#2c2618", GOLD)
        done = state == "done"
        dim = "#5a524b"
        self._text(x + 22, y, str(point["n"]), dim if done else GOLD if state else MUTED,
                   12, True, anchor="e")
        if done:
            self._text(x + 30, y, "✓", dim, 12, True)
        name = ("Refund " if point["remove"] else "") + point["skill"]
        colour = dim if done else BAD if point["remove"] else TEXT
        font = self._font(13, True)
        self._text(x + 46, y, name, colour, 13, True, width=w - 140)
        if point["pick"]:
            used = self.font.Font(root=self.win, font=font).measure(name) / self.s
            self._text(x + 46 + used + 4, y, "·  " + point["pick"], dim if done else MUTED, 13,
                       width=max(20, w - 140 - used - 4))
        tag = point["count"] or {"major": "major upgrade", "minor": "minor upgrade",
                                 "upgrade": "upgrade"}.get(point["kind"], "")
        self._text(x + w, y, tag, dim if done else MUTED, 11, anchor="e")
        self.hits.append((x - 8, top, x + w + 8, top + h,
                          lambda n=point["n"]: self.app.tick_skill(n)))

    # The War Plans tab -----------------------------------------------------
    def _war_pick(self, x, y, w, number, name, rank, most):
        """A War Plan pick: its place in the guide's order, its name, and its rank."""
        self._text(x + 22, y, str(number), GOLD, 12, True, anchor="e")
        self._text(x + 34, y, name, TEXT, 14, True, width=w - 110)
        if most:
            self._text(x + w, y, f"{rank}/{most}", GOLD if rank >= most else MUTED, 12, True,
                       anchor="e")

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

    @staticmethod
    def _card_height(card):
        extra = (18 if card["power"] else 0) + (18 if card["wants"] else 0)
        return 92 + extra + 21 * len(card["stats"]) + 14

    def _card(self, x, y, card, height):
        """A slot's details: what is worn, what the build wants and how close it is."""
        colour = RARITY.get(card["want"], EDGE)
        self._box(x - 2, y - 2, CARD_W + 4, height + 4, "#000000")
        self._box(x, y, CARD_W, height, CARD, _mix(colour, BG, .75), width=2)
        score = card["score"]
        self._box(x, y, 3, height, MUTED if score is None else percent_colour(score))
        self._text(x + 14, y + 18, card["slot"].upper(), GOLD, 12, True)
        top = "" if score is None else f"{score:.0f}%"
        if card.get("ilvl"):
            top = f"{card['ilvl']} ilvl"
        self._text(x + CARD_W - 12, y + 18, top, GOLD if card.get("ilvl") else
                   MUTED if score is None else percent_colour(score), 17, True, anchor="e")
        line = y + 41
        if card["power"]:  # the unique, mythic or aspect the build puts here
            self._text(x + 14, line, card["power"], colour, 12, True, width=CARD_W - 26)
            line += 18
        self._text(x + 14, line, ("Worn: " if card["worn"] else "") + card["name"],
                   card["name_colour"], 13, width=CARD_W - 26)
        line += 18
        if card["wants"]:
            self._text(x + 14, line, card["wants"], BAD, 11, width=CARD_W - 26)
            line += 18
        if not card.get("ilvl"):
            self._bar(x + 14, line + 2, CARD_W - 28, score or 0)
        for index, stat in enumerate(card["stats"]):
            row = line + 24 + index * 21
            mark, tint = {"ga": ("★ GA", GA), "yes": ("✓", GOOD),
                          "no": ("–", MUTED)}[stat["state"]]
            self._box(x + 14, row - 8, 16, 16, "#241c17", EDGE)
            self._text(x + 22, row, str(stat["priority"]), GOLD, 11, True, anchor="center")
            name = stat["name"] + ("  ↻" if stat["enchanted"] else "")
            self._text(x + 39, row, name, MUTED if stat["state"] == "no" else TEXT, 12,
                       width=CARD_W - 92)
            self._text(x + CARD_W - 12, row, mark, tint, 12, True, anchor="e")
        self._text(x + 14, y + height - 14, card["footer"], card["footer_colour"], 11, True,
                   width=CARD_W - 26)


def _mix(colour, other, amount):
    """colour blended into other: amount 1 is all colour."""
    a = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(p * amount + q * (1 - amount)):02x}" for p, q in zip(a, b))
