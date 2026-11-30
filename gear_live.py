"""Live gear verdicts: hover an item in game and a verdict follows the mouse.

    python gear_live.py [--build FILE] [--log FILE] [--console]

Saved builds are kept in Documents\\Gheed's Gear.
Runs with no window of its own. F6 shows or hides the build panel (change the
key in config.json); the panel has the Quit button.
Only reads the D4ME text log and the screen. It never touches the game.
"""
import argparse
import copy
import hashlib
import json
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import gear_app
import gear_paths as paths
from version import NAME, VERSION
import gear_engine as engine
import gear_library as library
import gear_overlay as overlay
import gear_panel
import gear_parser as parser
import gear_skills

HERE = paths.APP
DEFAULT_LOG = paths.TTS_LOG
DEFAULT_BUILD = HERE / "dance_of_knives_starter.json"
LABEL_SLOTS = {"Head": "helm", "Torso": "chest", "Hands": "gloves", "Legs": "pants",
               "Feet": "boots", "Ranged": "ranged", "Neck": "amulet",
               "Main Hand": "weapon1", "Off-Hand": "weapon2",
               "Two-Handed Bludgeoning": "weapon3", "Two-Handed Slashing": "weapon4"}
QUIET = 0.05  # seconds with no new text: a tooltip arrives within about 0.01
ICON_DELAY = 0.15  # let the game finish drawing its tooltip before looking
ICON_TRIES = 3
SETTINGS = {"panel_key": "F6", "send_key": "F8",
            "icon_scale": 1.0, "hide_overlay_from_capture": True}
COLOURS = {"Equip": "#2e7d32", "Craft": "#b26a00", "Keep": "#1565c0",
           "Trash": "#8e2424", "Equipped": "#37474f"}


def same_item(a, b):
    """Same item, even if only one reading had temper lines removed by icons."""
    # Magic and white items share names ("Determined Dreamwhisper Totem"), so
    # item power, damage and armour must match too.
    return (a.name, a.slot, a.item_power, a.dps, a.armor) == \
        (b.name, b.slot, b.item_power, b.dps, b.armor) and \
        all((x.name, x.ga) == (y.name, y.ga) for x, y in zip(a.affixes, b.affixes))


def item_key(scan):
    """Fingerprint of one exact item: same name with other rolls differs."""
    parts = [scan.item.name, scan.item.slot, str(scan.item_power),
             str(scan.item.modifiable), *scan.stat_lines]
    return hashlib.sha1("\n".join(parts).encode("utf-8")).hexdigest()


class IconMemory:
    """Remembers what the icons said about each item, across restarts."""

    def __init__(self, path=None):
        self.path = Path(path) if path else None
        try:
            self.known = json.loads(self.path.read_text(encoding="utf-8"))
        except (AttributeError, OSError, ValueError):
            self.known = {}

    def apply(self, scan):
        flags = self.known.get(item_key(scan))
        if flags is None:
            return False
        scan.item.affixes = scan.item.affixes[:len(flags)]
        for affix, enchanted in zip(scan.item.affixes, flags):
            affix.enchanted = enchanted
        return True

    def learn(self, key, item):
        self.known[key] = [a.enchanted for a in item.affixes]
        if self.path:
            try:
                self.path.write_text(json.dumps(self.known), encoding="utf-8")
            except OSError:
                pass


def load_settings(path=None):
    """Defaults, then the copy that ships with the app, then the user's own
    (Documents\\Gheed's Gear\\config.json), which updates never overwrite."""
    shipped = paths.read_json(paths.resource("config.json"), {})
    if path is not None:
        return {**SETTINGS, **shipped, **paths.read_json(path, {})}
    mine = paths.data("config.json")
    if not mine.exists():
        paths.write_json(mine, {**SETTINGS, **shipped})
    return {**SETTINGS, **shipped, **paths.read_json(mine, {})}


class Tracker:
    """Remembers what is worn and turns scanned items into results."""

    def __init__(self, build, others=()):
        self.worn = {}
        self.last_score = 0.0
        self.summary = []
        self.use(build, others)

    levelling = False
    core = ""

    def use(self, build, others=(), levelling=None, core=None):
        """Switch build, version or mode. What is worn stays remembered."""
        self.build, self.others = build, list(others)
        if levelling is not None:
            self.levelling = levelling
        self.core = core or engine.guess_core(build, self.worn.values())

    def _level(self, scan, title):
        """Levelling mode: no percentages, no crafting, no other versions."""
        item = scan.item
        self.last_score = None
        if scan.equipped:
            slot = self._slot_for(scan)
            if not slot:
                self.summary = ["Not a slot in this build"]
                return "Equipped", title, list(self.summary)
            self._wear(scan, slot)
            n = engine.level_numbers(item, self.core)
            self.summary = [f"{self.core} {n.core:,.0f}", f"ilvl {n.item_power}"]
            if n.kind != "jewellery":
                self.summary.append(f"{'DPS' if n.kind == 'weapon' else 'Armour'} {n.main:,.0f}")
            return "Equipped", title, list(self.summary)
        r = engine.level_evaluate(item, self.build, self.worn, self.core)
        self.summary = list(r.lines)
        return r.verdict, title, list(r.lines)

    def _wear(self, scan, slot):
        """Only a worn item ("Unequip") read in a slot changes that slot. If the
        game gave no slot heading, the same item can't also be in another slot."""
        if not LABEL_SLOTS.get(scan.label):
            for other in [s for s, i in self.worn.items() if s != slot and same_item(i, scan.item)]:
                del self.worn[other]
        self.worn[slot] = scan.item

    def _slot_for(self, scan):
        slot = LABEL_SLOTS.get(scan.label)
        if slot:
            return slot
        every = dict.fromkeys(s for b in (self.build, *self.others) for s in b.slots)
        options = [s for s in every if engine.slot_type(s) == scan.item.slot]
        options.sort(key=lambda s: (not engine.hand_fits(scan.item, s, self.worn.get(s)),
                                    s not in self.build.slots))
        for s in options:  # already known there
            if s in self.worn and same_item(self.worn[s], scan.item):
                return s
        for s in options:
            if s not in self.worn:
                return s
        # Both ring slots full and a new ring: assume it replaced the weaker one.
        mine = [s for s in options if s in self.build.slots]
        return min(mine, key=lambda s: engine.score(self.worn[s], self.build.slots[s]),
                   default=None)

    def add(self, scan):
        """Returns (verdict, title, detail lines) for one scanned item."""
        item = scan.item
        title = f"{gear_panel.title_case(item.name)}  ({item.rarity} {item.slot})"
        self.last_score = 0.0
        self.summary = []  # short text for the mouse tooltip
        if self.levelling:
            return self._level(scan, title)
        if scan.equipped:
            slot = self._slot_for(scan)
            if not slot:
                self.summary = ["Not a slot in this build"]
                return "Equipped", title, list(self.summary)
            self._wear(scan, slot)
            slot = next(s for s, i in engine.arrange(self.build, self.worn).items()
                        if i is item)
            if slot not in self.build.slots:
                self.summary = ["Slot not set in this version"]
                return "Equipped", title, list(self.summary)
            c = engine.craft(item, self.build.slots[slot])
            self.last_score = engine.score(item, self.build.slots[slot])
            lines = [f"{self.last_score}% of perfect",
                     craft_text(c)]
            self.summary = [short_craft(c)]
        else:
            # A bag item never changes what is worn: two items can be identical,
            # and after a swap the new worn piece is hovered once.
            r = engine.evaluate(item, self.build, self.worn, self.others)
            self.last_score = r.score
            lines = [f"{r.score}% of perfect" + (f"  (vs {r.slot})" if r.slot else ""),
                     r.reason]
            if r.verdict != "Craft":  # the reason already says it
                lines.append(craft_text(r.craft))
            placed = engine.arrange(self.build, self.worn)
            missing = [s for s in self.build.slots
                       if engine.slot_type(s) == item.slot and s not in placed]
            if missing:
                lines.append("Hover your worn gear first: " + ", ".join(missing) + " unknown")
            worn = placed.get(r.slot)
            if item.dps and worn and worn.dps:
                lines.append(f"Damage per second {item.dps:,.0f} ({item.dps - worn.dps:+,.0f})")
            slot = r.slot
            later = [also_text(f) for f in r.also]
            if len(later) > 4:
                later = later[:4] + [f"+ {len(later) - 4} more"]
            lines += later
            if r.verdict == "Keep" and r.also:
                self.summary = []  # the lines below say what it is kept for
            elif r.verdict == "Craft":
                self.summary = [f"Craft: {r.craft.rating}, up to {r.craft.best:.0f}%"]
            elif r.verdict == "Trash":
                self.summary = [short_craft(r.craft)]
            else:
                self.summary = [r.reason]
            if worn:
                self.summary.append(
                    f"Worn: {engine.score(worn, self.build.slots[slot]):.0f}%")
            if item.dps and worn and worn.dps:
                self.summary.append(f"DPS {item.dps - worn.dps:+,.0f}")
            if missing:
                self.summary.append("Hover worn gear first")
            self.summary = later + self.summary
        target = self.build.slots.get(slot)
        if target:
            have = {target.wanted(a.name): a.ga for a in item.affixes}
            lines.append("")
            lines += [f"{p}  {'GA ' if have.get(n) else 'yes' if n in have else '-- '}  {n}"
                      for n, p in sorted(target.stats.items(), key=lambda x: x[1])]
            if target.unique and item.name.casefold() != target.unique.casefold():
                self.summary.append(f"Slot wants: {target.unique}")
            self.summary += lines[lines.index("") + 1:]
            if target.unique:
                lines.append(f"Slot wants: {target.unique}")
        return ("Equipped" if scan.equipped else r.verdict), title, lines

    def clear_worn(self):
        """A new character: forget every worn item, in every build and version."""
        self.worn.clear()
        self.last_score, self.summary = 0.0, []

    def progress(self):
        return engine.gear_progress(self.build, self.worn)

    def average_power(self):
        powers = [i.item_power for i in self.worn.values() if i.item_power]
        return sum(powers) / len(powers) if powers else 0


def item_line(scan):
    """The tooltip's small line under the verdict, e.g. "Ring · Legendary · ilvl 800"."""
    if scan is None:
        return ""
    item = scan.item
    kind = item.kind or item.slot.title()
    rarity = ("Ancestral " if scan.ancestral else "") + item.rarity.title()
    return f"{kind}  ·  {rarity}" + (f"  ·  ilvl {scan.item_power}" if scan.item_power else "")


def short_craft(c):
    if c.rating == "Locked":
        return "No craft possible"
    if c.rating in ("Great", "Good", "Long shot"):
        return f"Craft: {c.rating}, up to {c.best:.0f}%"
    return c.rating


def also_text(fit):
    """One line saying what the item is good for in another version or build."""
    if fit.craft.rating in ("Complete", "Perfect") or fit.score > fit.worn:
        text = f"{fit.score:.0f}%"
        if fit.craft.rating in engine.CRAFTABLE_RATINGS:
            text += f", craft to {fit.craft.best:.0f}%"
    else:
        text = f"craft {fit.craft.rating}, up to {fit.craft.best:.0f}%"
    return f"\u2605 {fit.build}: {text}"


def craft_text(c):
    if c.rating == "Locked":
        return "No craft: nothing that can still change would improve it"
    if c.rating in ("Perfect", "Complete", "Not for this slot", "Not for this build", engine.WHITE):
        return c.rating
    return f"Craft: {c.rating} ({c.to_roll} to roll, best {c.best}%)"


class LogTail:
    """Reads new text from the log and hands back whole tooltips."""

    def __init__(self, path):
        self.path = Path(path)
        self.pos = 0
        self.buffer = []
        self.last = 0.0
        self.cursor = None  # where the mouse was when the current tooltip began
        self.text = []      # the last whole block of text read

    def read(self):
        try:
            size = os.path.getsize(self.path)
            if size < self.pos:  # log was cleared
                self.pos, self.buffer = 0, []
            with open(self.path, "rb") as f:
                f.seek(self.pos)
                data = f.read()
        except OSError:
            return []
        data = data[:data.rfind(b"\n") + 1]  # whole lines only
        self.pos += len(data)
        lines = [parser.clean(x) for x in data.decode("utf-8-sig", "replace").split("\n")]
        return [x for x in lines if x is not None]

    def poll(self, now=None):
        now = time.monotonic() if now is None else now
        new = self.read()
        if new:
            if not self.buffer:
                self.cursor = overlay.cursor_position()
            self.buffer += new
            self.last = now
        if not self.buffer or now - self.last < QUIET:
            return []
        found = parser.parse(self.buffer)
        self.text, self.buffer = self.buffer, []
        return found


CLEARED = "worn-cleared.json"  # where in the log the worn gear was last cleared
HEAD = 256  # bytes from the start of the log, to tell the same log from a new one


def _log_head(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha1(f.read(HEAD)).hexdigest()
    except OSError:
        return ""


def cleared_from(log_path, mark=None):
    """Where to start learning worn gear: after the last clear, if it was this log."""
    mark = Path(mark) if mark else paths.data(CLEARED)
    saved = paths.read_json(mark, {}) if mark.exists() else {}
    pos = saved.get("pos", 0)
    try:
        size = os.path.getsize(log_path)
    except OSError:
        return 0
    if not pos or size < pos or saved.get("head") != _log_head(log_path):
        return 0  # nothing cleared, or the log was emptied and started again
    return pos


def forget_worn(tracker, tail, mark=None):
    """Clear worn gear now, and remember it so a restart doesn't learn it back."""
    tracker.clear_worn()
    tail.read()  # skip to the end: older hovers are the old character
    tail.buffer = []
    paths.write_json(Path(mark) if mark else paths.data(CLEARED),
                     {"pos": tail.pos, "head": _log_head(tail.path)})


def start(build, log_path, memory=None, others=(), mark=None):
    if not isinstance(build, engine.Build):
        build = engine.load_build(build)
    tracker = Tracker(build, others)
    tail = LogTail(log_path)
    tail.pos = cleared_from(log_path, mark)
    for scan in parser.parse(tail.read()):  # learn worn gear from earlier hovers
        if memory:
            memory.apply(scan)
        tracker.add(scan)
    return tracker, tail


def hovered(scans):
    """The bag item if there is one, otherwise the last worn item."""
    return ([s for s in scans if not s.equipped] or scans)[-1]


def latest(tracker, scans, memory=None):
    """Apply all scans; return the result for the hovered item."""
    main = hovered(scans)
    for s in scans:
        if memory and s is not main:
            memory.apply(s)
    for s in scans:
        if s is not main:
            tracker.add(s)
    return tracker.add(main)  # last, so tracker.last_score belongs to it


class Scanner:
    """Shows a hovered item at once if it has been seen before. A new item is
    shown from its text, then corrected once its icons have been read."""

    def __init__(self, tracker, memory, reader, grab, show, pool, reach=(90, 125)):
        self.tracker, self.memory, self.reader = tracker, memory, reader
        self.grab, self.show, self.pool, self.reach = grab, show, pool, reach
        self.job = None

    def handle(self, scans, cursor, now):
        main = hovered(scans)
        self.current = main
        key = item_key(main)
        known = self.memory.apply(main)
        result = latest(self.tracker, scans, self.memory)
        self.job = None
        if known:
            self.show(result, "", cursor)
        elif not self.reader:
            self.show(result, "Icons off: temper or enchant may be wrong", cursor)
        else:
            self.job = {"scan": main, "key": key, "cursor": cursor,
                        "due": now + ICON_DELAY, "tries": 0, "future": None}
            self.show(result, "", cursor)  # quiet: icons only change the tooltip once found

    def tick(self, now, cursor):
        job = self.job
        if not job:
            return
        if job["future"] is None:
            if now < job["due"]:
                return
            start_at = job["cursor"]
            if start_at and cursor and any(
                    abs(c - s) > r for c, s, r in zip(cursor, start_at, self.reach)):
                self.job = None  # mouse moved on: this picture would be another item
                return
            try:
                picture = self.grab()
            except Exception as error:  # keep running on text alone
                print("Screen capture failed:", error)
                return self._finish(False)
            job["item"] = copy.deepcopy(job["scan"].item)
            job["future"] = self.pool.submit(
                self.reader.read, job["item"], picture, start_at[0] if start_at else None)
        elif job["future"].done():
            future, job["future"] = job["future"], None
            if not future.exception() and future.result():
                job["scan"].item.affixes = job["item"].affixes
                self.memory.learn(job["key"], job["item"])
                return self._finish(True)
            job["tries"] += 1
            job["due"] = now + ICON_DELAY
            if job["tries"] >= ICON_TRIES:
                self._finish(False)

    def _finish(self, read):
        job, self.job = self.job, None
        # No note either way: an item without enchant or temper icons is normal,
        # and its text alone already gives the right result.
        self.show(self.tracker.add(job["scan"]), "", job["cursor"])


class TreeWatcher:
    """While the skill tree is open, keeps finding it on screen (a few times a
    second) so its skills can be marked, and places skills as they are hovered."""

    EVERY = 0.25        # seconds between looks
    GIVE_UP = 6         # failed looks in a row before deciding the tree was closed

    def __init__(self, treemap, grab, pool):
        self.map, self.grab, self.pool = treemap, grab, pool
        self.open = self.fresh = False
        self.transform = None
        self.job = None
        self.misses = 0
        self.last = 0.0
        self.pending = None
        self.spots = {}
        self.jump = None
        self.after_drag = False

    def opened(self, fresh):
        """fresh: the tree has just been opened, so a picture now is clean."""
        self.open = True
        self.fresh = self.fresh or fresh
        self.misses = 0

    def closed(self):
        self.open = self.fresh = False
        self.transform = None
        self.pending = None

    def place(self, key, cursor, now, skill=False):
        if key and cursor:
            self.pending = (key, cursor, now, skill)

    def tick(self, now, dragging=False):
        """True when the tree's position on screen may have changed.
        dragging: the left mouse button is held, so the tree may be moving."""
        if dragging and self.open:
            self.dragging = True
            if self.transform is not None:
                self.transform = None  # hide the rings rather than leave them behind
                return True
            return False
        if getattr(self, "dragging", False):
            self.dragging = False
            self.last = 0.0            # look again as soon as it is let go
            self.drag_end = now
            self.after_drag = True
        if self.job and self.job[1].done():
            started, future = self.job
            self.job = None
            found, picture, spots = (None, None, None) if future.exception() \
                else future.result()
            if not self.open:
                return False
            if started < getattr(self, "drag_end", 0):
                return False           # taken while it was still moving
            if found is None:
                self.transform = None  # hide the rings at once if the tree went away
                self.misses += 1
                if self.misses >= self.GIVE_UP:
                    self.closed()
                return True
            self.misses = 0
            spots = self._steady(spots or {})
            if spots is None:
                return False           # a sudden jump: wait for the next look to agree
            self.transform, self.spots = found, spots
            if self.pending and self.pending[2] <= started:
                key, cursor, _, skill = self.pending
                self.pending = None
                self.map.learn(key, cursor, found, picture, skill)
            elif self.pending and now - self.pending[2] > 3:
                self.pending = None
            return True
        if self.open and not self.job and now - self.last >= self.EVERY:
            self.last = now
            start = self.fresh and self.map.image is None
            self.job = (now, self.pool.submit(self._look, start))
        return False

    def _steady(self, spots):
        """Keep rings still unless the tree really moved, and ignore a single odd look."""
        old = self.spots if self.transform is not None else {}
        shared = [k for k in spots if k in old]
        if shared:
            moved = float(np.median([np.hypot(spots[k][0] - old[k][0], spots[k][1] - old[k][1])
                                     for k in shared]))
            radius = float(np.median([spots[k][2] for k in shared]))
            if moved > radius * 1.5 and not self.after_drag:
                if self.jump is None or any(
                        np.hypot(spots[k][0] - self.jump[k][0], spots[k][1] - self.jump[k][1])
                        > radius * 0.3 for k in shared if k in self.jump):
                    self.jump = spots
                    return None
        self.jump = None
        self.after_drag = False
        kept = {}
        for key, (x, y, r) in spots.items():
            if key in old and np.hypot(x - old[key][0], y - old[key][1]) < max(3, r * 0.12) \
                    and abs(r - old[key][2]) < r * 0.03:
                kept[key] = old[key]   # tiny wobble: leave it where it was
            else:
                kept[key] = (x, y, r)
        return kept

    def _look(self, start):
        picture = self.grab()
        found = self.map.locate(picture, start=start)
        spots = self.map.on_screen(found, picture) if found is not None else None
        return found, picture, spots


def tree_spots(spots, marks, skills=()):
    """[(x, y, radius, text, style)] for the build's skills that have been placed.
    spots: {node: (x, y, radius)} on screen."""
    out = []
    for key, (x, y, radius) in spots.items():
        if key in marks:
            text, style = marks[key]
            out.append((x, y, radius * (1 if key in skills else 0.75), text, style))
    return out


def run_console(tracker, tail):
    print(f"{tracker.build.name}\nGear {tracker.progress()}% of perfect. Hover items. Ctrl+C quits.")
    while True:
        scans = tail.poll()
        if scans:
            verdict, title, lines = latest(tracker, scans)
            print(f"\n=== {verdict.upper()} === {title}\n" + "\n".join(lines))
            print(f"Gear {tracker.progress()}% of perfect")
        time.sleep(0.1)


def seen_in_log(path):
    """Stat and unique names from past hovers, to offer in the editor."""
    try:
        scans = parser.parse(parser.read_lines(path))
    except OSError:
        return set(), {}
    stats, uniques = set(), {}
    for s in scans:
        if len(s.item.affixes) <= parser.MAX_BASE_AFFIXES:
            stats.update(a.name for a in s.item.affixes)
        if s.item.rarity in engine.ENCHANT_ONLY:
            uniques.setdefault(s.item.slot, set()).add(gear_panel.title_case(s.item.name))
    return stats, uniques


def run_app(tracker, tail, settings, memory, store=None):
    import tkinter as tk
    overlay.make_dpi_aware()  # sharp text, and true pixels for screen reading
    try:
        import gear_icons
        reader = gear_icons.IconReader(settings["icon_scale"])
        reader.templates = gear_icons.load_templates(reader.scale or 1.0)
    except ImportError:
        reader = None
    root = tk.Tk()
    root.withdraw()  # no main window: just the tooltip and the F6 panel
    try:  # Gheed's coin on every window and in the taskbar
        import gear_paths
        root.iconbitmap(default=str(gear_paths.resource("assets/gheeds-gear.ico")))
    except Exception:
        pass
    cell = settings["icon_scale"] or 1
    hover = overlay.Hover((int(90 * cell), int(125 * cell)))
    tip = overlay.Tooltip(root, hover, settings["hide_overlay_from_capture"])

    def status():
        if not tail.path.exists():
            return f"Log not found: {tail.path}"
        return "" if reader else "Icons off: screen reading libraries missing"

    app = gear_app.App(root, store, tracker, *seen_in_log(tail.path)) if store else None
    panel = gear_panel.Panel(root, tracker, settings["panel_key"].upper(),
                             root.destroy, status, app)
    if app:
        app.panel = panel
        app.forget_worn = lambda: forget_worn(tracker, tail)
    hotkeys = overlay.Hotkeys({settings["panel_key"]: panel.toggle,
                               settings["send_key"]: lambda: send_hovered()})

    shown = {}  # the item the tooltip is about, so a price that arrives later can be added

    def show(result, note, cursor):
        scan = getattr(scanner, "current", None)
        key = item_key(scan) if scan else None
        shown.update(result=result, note=note, cursor=cursor, scan=scan, key=key,
                     score=tracker.last_score, summary=list(tracker.summary))
        draw_item()
        panel.refresh()

    def draw_item():
        short = ([shown["note"]] if shown["note"] else []) + shown["summary"]
        scan, gheed = shown["scan"], app.gheed if app else None
        shown["waiting"] = False
        if gheed and gheed.unlocked and scan and not scan.equipped:
            line = gheed.price_line(shown["key"], scan)
            shown["waiting"] = line == "Gheed: checking price…"
            if line:
                send = f"   {settings['send_key']}: send to Gheed" if not scan.bound else ""
                short = [line + send] + short
        hover.show(shown["cursor"], (shown["result"][0], shown["score"], short, item_line(scan)))

    def send_hovered():
        if app and app.gheed.unlocked and shown.get("scan") and hover.content is not None and not shown["scan"].equipped:
            app.send_to_gheed(shown["scan"], shown["key"])

    skills = gear_skills.SkillHelper()
    tree_overlay = overlay.TreeOverlay(root) if reader else None
    watcher = None
    if app:
        app.skills = skills
        skills.use(store.active_skills())
        if reader:
            watcher = TreeWatcher(app.tree_map(), gear_icons.grab_screen,
                                  ThreadPoolExecutor(max_workers=1))
            app.watcher = watcher

    def draw_tree():
        if not (watcher and watcher.open and watcher.transform is not None):
            return tree_overlay and tree_overlay.clear()
        marks = skills.marks()
        hint = ""
        missing = skills.unplaced(watcher.map.nodes)
        if missing:
            hint = (f"Hover each once so they can be marked ({len(missing)} left): " +
                    ", ".join(missing[:5]) + ("…" if len(missing) > 5 else ""))
        tree_overlay.draw(tree_spots(watcher.spots, marks,
                                     skills.plan.bases if skills.plan else ()), hint)
        tip.win.lift()  # the mouse tooltip stays on top of the rings

    if app:
        app.on_reload.append(draw_tree)  # a new build or version: new rings at once

    scanner = Scanner(tracker, memory, reader,
                      gear_icons.grab_screen if reader else None, show,
                      ThreadPoolExecutor(max_workers=2), hover.reach)

    def tick():
        try:
            hotkeys.poll()
            scans = tail.poll()
            cursor = overlay.cursor_position()
            if scans:
                scanner.handle(scans, tail.cursor, time.monotonic())
                if app:
                    app.last_item = gear_panel.title_case(scans[-1].item.name)
            elif tail.text and parser.skipped(tail.text):
                shown.clear()
                hover.show(None, None)  # charm or seal: no tooltip
            elif tail.text:
                advice = skills.advise(tail.text)
                if advice:
                    shown.clear()
                    hover.show(tail.cursor, (advice[0], None, advice[1]))
                if watcher:
                    if skills.opened:
                        watcher.opened(fresh=not advice)
                        skills.opened = False
                    if advice:
                        watcher.place(skills.last_key, tail.cursor, time.monotonic(),
                                      getattr(skills, "last_kind", "") == "skill")
                    if skills.tab == "Paragon":
                        watcher.closed()
                    draw_tree()
            tail.text = []
            if watcher and watcher.tick(time.monotonic(), overlay.mouse_down()):
                draw_tree()
            scanner.tick(time.monotonic(), cursor)
            if shown.get("waiting") and hover.content is not None:
                future = app.gheed.prices.get(shown["key"])
                if future is None or future.done():
                    draw_item()  # the price came back while the item is still hovered
            tip.update(cursor)
        except Exception:  # one bad tooltip must not stop the scanner
            traceback.print_exc()
        root.after(20, tick)

    panel.toggle()  # shows it started, and how to hide it
    if app:
        start_extras(root, app)
    tick()
    root.mainloop()


def start_extras(root, app):
    """First run: the tutorial and the setup steps. Every run: a quiet check for a newer version."""
    import gear_update
    import gear_tutorial
    if not paths.read_json(paths.data("setup.json"), {}).get("done"):
        if gear_tutorial.seen():
            root.after(600, app.setup_help)
        else:           # a new install: the tutorial first, then Setup
            root.after(600, lambda: app.tutorial(then=app.setup_help))
    if not gear_update.can_update():
        return
    found = ThreadPoolExecutor(max_workers=1).submit(gear_update.check)

    def offer():
        if not found.done():
            return root.after(500, offer)
        if not found.exception() and found.result():
            if app.dialog:          # let the setup steps finish first
                return root.after(2000, offer)
            app.offer_update(found.result())
    root.after(1500, offer)


def report(message):
    """Tell the user something when there is no console to print to."""
    print(message)
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showinfo(NAME, message)
        root.destroy()
    except Exception:
        pass


def main():
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--build")
    args.add_argument("--log", default=DEFAULT_LOG)
    args.add_argument("--console", action="store_true")
    a = args.parse_args()
    if not a.console and overlay.already_running():
        return report(f"{NAME} is already running. Press F6 to see it.")
    paths.move_old_data()      # Documents\D4Gear became Documents\Gheed's Gear in 1.0.5
    settings = load_settings()
    old, memory_file = HERE / "icon_memory.json", paths.data("icon_memory.json")
    if old.exists() and not memory_file.exists():   # from before settings moved to Documents
        memory_file.write_bytes(old.read_bytes())
    memory = IconMemory(memory_file)
    store = None
    if a.build:  # one file, view only
        tracker, tail = start(a.build, a.log, memory)
    else:
        store = library.Library()
        store.seed(DEFAULT_BUILD)
        for problem in store.broken:
            print("Skipped a saved build:", problem)
        Tracker.levelling, Tracker.core = store.levelling, store.core_stat()
        tracker, tail = start(store.active_build(), a.log, memory, store.other_builds())
    if a.console:
        run_console(tracker, tail)
    else:
        run_app(tracker, tail, settings, memory, store)


if __name__ == "__main__":
    if sys.stdout is None:  # started without a console: keep errors in a file
        sys.stdout = sys.stderr = open(paths.data("app.log"), "w", encoding="utf-8",
                                       buffering=1)
    try:
        main()
    except Exception as error:
        traceback.print_exc()
        report(f"{NAME} could not start:\n{error}")
