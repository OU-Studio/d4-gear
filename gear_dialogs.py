"""The editing windows opened from the build panel."""
import copy
from concurrent.futures import ThreadPoolExecutor

import gear_engine as engine
import gear_import as importer
import gear_library as library
from gear_panel import BAD, BG, CARD, EDGE, GOLD, MUTED, SANS, SERIF, TEXT

ANY = "Legendary (any aspect)"
# Offered in the stat boxes on top of whatever your builds and scans contain.
COMMON = """Strength Dexterity Intelligence Willpower|All Damage Multiplier|All Skills|
Armor|Attack Speed|Cooldown Reduction|Critical Strike Chance|Critical Strike Damage Multiplier|
Damage Over Time Multiplier|Damage Reduction|Maximum Life|Movement Speed|
Resistance to All Elements|Resource Generation|Vulnerable Damage Multiplier|Weapon Damage"""
COMMON_STATS = [part.strip() for chunk in COMMON.replace("\n", "").split("|")
                for part in (chunk.split() if chunk.startswith("Strength") else [chunk])]


class Dialog:
    """A normal window in the panel's colours. Only one is open at a time."""

    def __init__(self, app, title):
        import tkinter as tk
        self.app, self.tk = app, tk
        if app.dialog:
            app.dialog.close()
        app.dialog = self
        self.s = app.panel.s
        self.win = tk.Toplevel(app.root, bg=BG, padx=self.px(18), pady=self.px(14))
        self.win.title(f"Gheed's Gear - {title}")
        self.win.attributes("-topmost", True)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.bind("<Escape>", lambda e: self.close())
        self._style_boxes()
        self.heading = self.label(self.win, title, GOLD, 19, family=SERIF)
        self.heading.pack(anchor="w", pady=(0, self.px(10)))

    def show(self):
        self.win.update_idletasks()
        x = (self.win.winfo_screenwidth() - self.win.winfo_reqwidth()) // 2
        y = (self.win.winfo_screenheight() - self.win.winfo_reqheight()) // 3
        self.win.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.win.lift()
        self.win.focus_force()

    def close(self):
        if self.app.dialog is self:
            self.app.dialog = None
        self.win.destroy()

    def px(self, value):
        return int(round(value * self.s))

    def font(self, size=13, bold=False, family=SANS):
        return (family, -max(1, self.px(size)), "bold" if bold else "normal")

    def label(self, parent, text="", colour=TEXT, size=13, bold=False, family=SANS, wrap=0):
        return self.tk.Label(parent, text=text, fg=colour, bg=BG, justify="left",
                             anchor="w", font=self.font(size, bold, family),
                             wraplength=self.px(wrap))

    def button(self, parent, text, action, colour=TEXT):
        return self.tk.Button(
            parent, text=text, command=action, fg=colour, bg=CARD, relief="flat",
            activeforeground=colour, activebackground=EDGE, font=self.font(13),
            highlightthickness=1, highlightbackground=EDGE, bd=0,
            padx=self.px(14), pady=self.px(5), cursor="hand2")

    def entry(self, parent, variable, width=28):
        return self.tk.Entry(
            parent, textvariable=variable, width=width, fg=TEXT, bg=CARD, relief="flat",
            insertbackground=TEXT, font=self.font(13), highlightthickness=1,
            highlightbackground=EDGE, highlightcolor=GOLD)

    def listbox(self, parent, width=28, height=10):
        return self.tk.Listbox(
            parent, width=width, height=height, fg=TEXT, bg=CARD, relief="flat",
            selectbackground=EDGE, selectforeground=GOLD, font=self.font(13),
            highlightthickness=1, highlightbackground=EDGE, activestyle="none",
            exportselection=False)

    def tick_box(self, parent, text, variable, radio_value=None):
        kind = self.tk.Checkbutton if radio_value is None else self.tk.Radiobutton
        extra = {} if radio_value is None else {"value": radio_value}
        return kind(parent, text=text, variable=variable, fg=TEXT, bg=BG, selectcolor=CARD,
                    activebackground=BG, activeforeground=GOLD, font=self.font(13),
                    anchor="w", highlightthickness=0, bd=0, **extra)

    def _style_boxes(self):
        from tkinter import ttk
        style = ttk.Style(self.win)
        style.theme_use("clam")
        style.configure("Gear.TCombobox", fieldbackground=CARD, background=CARD,
                        foreground=TEXT, arrowcolor=GOLD, bordercolor=EDGE,
                        lightcolor=EDGE, darkcolor=EDGE, insertcolor=TEXT,
                        arrowsize=self.px(14), padding=self.px(4))
        style.map("Gear.TCombobox", fieldbackground=[("readonly", CARD)],
                  foreground=[("readonly", TEXT)],
                  selectbackground=[("readonly", CARD)],
                  selectforeground=[("readonly", TEXT)])
        for option, value in (("background", CARD), ("foreground", TEXT),
                              ("selectBackground", EDGE), ("selectForeground", GOLD)):
            self.win.option_add(f"*TCombobox*Listbox.{option}", value)
        self.win.option_add("*TCombobox*Listbox.font", self.font(13))

    def combo(self, parent, values, width, readonly=False):
        from tkinter import ttk
        return ttk.Combobox(parent, values=values, width=width, style="Gear.TCombobox",
                            font=self.font(13), height=14,
                            state="readonly" if readonly else "normal")

    def ask(self, question):
        from tkinter import messagebox
        return messagebox.askyesno("Gheed's Gear", question, parent=self.win)


class SlotDialog(Dialog):
    """Which item and which stats one slot of the version in use should have."""

    def __init__(self, app, slot):
        plan = app.library.plan
        chosen = library.version(plan)
        super().__init__(app, f"{library.slot_label(slot)}  ·  {chosen['name']}")
        tk, px = self.tk, self.px
        self.slot = slot
        target = chosen["slots"].get(slot, {"stats": {}, "unique": ""})
        stats, uniques = app.known()
        self.uniques = sorted(uniques.get(engine.slot_type(slot), set()))
        self.item = target.get("unique", "")
        body = tk.Frame(self.win, bg=BG)
        body.pack()

        left = tk.Frame(body, bg=BG)
        left.pack(side="left", anchor="n", padx=(0, px(22)))
        self.label(left, "ITEM  (type to search, or name a unique)", MUTED, 11, True).pack(anchor="w")
        self.search = tk.StringVar(self.win)
        self.entry(left, self.search).pack(fill="x", pady=px(5))
        self.items = self.listbox(left, 28, 8)
        self.items.pack(fill="x")
        self.picked = self.label(left, "", GOLD, 13, True, wrap=250)
        self.picked.pack(anchor="w", pady=(px(7), 0))
        self.items.bind("<<ListboxSelect>>", self._pick)
        self.search.trace_add("write", lambda *a: self._list())

        right = tk.Frame(body, bg=BG)
        right.pack(side="left", anchor="n")
        self.label(right, "STATS WANTED", MUTED, 11, True).grid(row=0, column=0, sticky="w")
        self.label(right, "PRIORITY", MUTED, 11, True).grid(row=0, column=1, sticky="w",
                                                            padx=(px(8), 0))
        ordered = sorted(target["stats"].items(), key=lambda x: x[1])
        self.rows = []
        for index in range(4):
            name, priority = ordered[index] if index < len(ordered) else ("", index + 1)
            box = self.combo(right, sorted(stats), 31)
            box.set(name)
            box.configure(postcommand=lambda b=box, every=sorted(stats): self._filter(b, every))
            box.grid(row=index + 1, column=0, pady=px(4))
            rank = self.combo(right, ["1", "2", "3", "4"], 3, True)
            rank.set(str(priority))
            rank.grid(row=index + 1, column=1, padx=(px(8), 0))
            self.rows.append((box, rank))
        self.label(right, "1 must have  ·  2 very useful  ·  3 great  ·  4 nice to have\n"
                          "Stats can share a number. Leave a box empty to skip it.",
                   MUTED, 11).grid(row=5, column=0, columnspan=2, sticky="w", pady=(px(8), 0))

        self.everywhere = tk.BooleanVar(self.win, False)
        if len(plan["versions"]) > 1:
            self.tick_box(self.win, "Use this for every version of the build",
                          self.everywhere).pack(anchor="w", pady=(px(12), 0))
        self.error = self.label(self.win, "", BAD, 12, wrap=560)
        self.error.pack(anchor="w", pady=(px(6), 0))
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", pady=(px(6), 0))
        self.button(bar, "Clear slot", self.clear, BAD).pack(side="left")
        self.button(bar, "Save", self.save, GOLD).pack(side="right")
        self.button(bar, "Cancel", self.close).pack(side="right", padx=px(8))
        self._list()
        self.show()

    def _list(self):
        typed = self.search.get().strip()
        found = [u for u in self.uniques if typed.casefold() in u.casefold()]
        self.choices = [""] + found
        if typed and not any(engine.same_name(typed, u) for u in found):
            self.choices.append(typed)
        self.items.delete(0, "end")
        for name in self.choices:
            known = name in self.uniques
            self.items.insert("end", ANY if not name else name if known else f'Use "{name}"')
        self.picked.configure(text=f"Selected: {self.item or ANY}")

    def _pick(self, _event=None):
        row = self.items.curselection()
        if row:
            self.item = self.choices[row[0]]
            self.picked.configure(text=f"Selected: {self.item or ANY}")

    def _filter(self, box, every):
        typed = box.get().strip().casefold()
        found = [s for s in every if typed in s.casefold()]
        exact = any(s.casefold() == typed for s in every)
        box.configure(values=every if exact or not found else found)

    def _write(self, stats, unique):
        plan = copy.deepcopy(self.app.library.plan)
        try:
            library.set_slot(plan, self.slot, stats, unique, self.everywhere.get())
        except ValueError as error:
            self.error.configure(text=str(error))
            return
        self.app.library.replace(self.app.library.current, plan)
        self.close()
        self.app.reload()

    def save(self):
        stats = [(box.get(), rank.get()) for box, rank in self.rows]
        if not any(name.strip() for name, _ in stats):
            self.error.configure(text="Add at least one stat, or use Clear slot.")
            return
        self._write(stats, self.item)

    def clear(self):
        self._write([], "")


class ImportDialog(Dialog):
    """Get a build with the browser button, check what was found, save it."""

    BUILDS = "https://mobalytics.gg/diablo-4/builds"
    INFINITY = "https://infinitybuilds.gg/en/builds"
    MAXROLL = "https://maxroll.gg/d4/build-guides"
    D4BUILDS = "https://d4builds.gg/"

    def __init__(self, app):
        super().__init__(app, "Import a build")
        tk, px = self.tk, self.px
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.found = None
        steps = (("1", "Once only: get the Gheed's Gear button and drag it onto your browser's "
                       "bookmarks bar.", "Get the browser button", self.setup),
                 ("2", "Open the build on Mobalytics, InfinityBuilds, Maxroll or d4builds and click Gheed's Gear "
                       "in your bookmarks bar. It copies the build.",
                  ("Open Mobalytics", "Open InfinityBuilds", "Open Maxroll", "Open d4builds"),
                  (self.mobalytics, self.infinity, self.maxroll, self.d4builds)),
                 ("3", "Come back here and paste it in.", "Paste from browser", self.paste))
        for number, text, action, command in steps:
            row = tk.Frame(self.win, bg=BG)
            row.pack(fill="x", pady=(0, px(10)))
            step = self.label(row, number, GOLD, 18, True)
            step.configure(width=2, anchor="n")
            step.pack(side="left", anchor="n", padx=(0, px(6)))
            words = tk.Frame(row, bg=BG)
            words.pack(side="left", fill="x", expand=True)
            self.label(words, text, TEXT, 13, wrap=500).pack(anchor="w")
            buttons = tk.Frame(words, bg=BG)
            buttons.pack(anchor="w", pady=(px(4), 0))
            actions = action if isinstance(action, tuple) else (action,)
            commands = command if isinstance(command, tuple) else (command,)
            for n, (text, run) in enumerate(zip(actions, commands)):
                button = self.button(buttons, text, run, GOLD if number == "3" else TEXT)
                button.pack(side="left", padx=(0 if n == 0 else px(8), 0))
        self.go = button
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x")
        self.button(bar, "Cancel", self.close).pack(side="right")
        self.message = self.label(self.win, "", MUTED, 12, wrap=540)
        self.message.pack(anchor="w", pady=px(4))
        self.result = tk.Frame(self.win, bg=BG)
        self.result.pack(fill="x")
        self.show()
        if importer.is_paste(self._clipboard()):  # the button was already used
            self.paste()

    def _clipboard(self):
        try:
            return self.win.clipboard_get().strip()
        except self.tk.TclError:
            return ""

    def paste(self):
        self._start(importer.from_paste, self._clipboard())

    def mobalytics(self):
        import webbrowser
        webbrowser.open(self.BUILDS)

    def infinity(self):
        import webbrowser
        webbrowser.open(self.INFINITY)

    def maxroll(self):
        import webbrowser
        webbrowser.open(self.MAXROLL)

    def d4builds(self):
        import webbrowser
        webbrowser.open(self.D4BUILDS)

    def setup(self):
        import webbrowser
        import gear_paths
        here = gear_paths.APP
        page = importer.button_page((here / "browser_button.js").read_text(encoding="utf-8").strip(),
                                    self.app.library.folder / importer.BUTTON_PAGE)
        webbrowser.open(page.as_uri())
        self.message.configure(fg=MUTED, text="Opened a page in your browser: drag the "
                               "Gheed's Gear button from it onto your bookmarks bar.")

    def _start(self, work, value):
        self.go.configure(state="disabled")
        self.message.configure(text="Reading the build…", fg=MUTED)
        for child in self.result.winfo_children():
            child.destroy()
        self._wait(self.pool.submit(work, value))

    def _wait(self, future):
        if not self.win.winfo_exists():
            return
        if not future.done():
            self.win.after(100, self._wait, future)
            return
        self.go.configure(state="normal")
        error = future.exception()
        if error:
            known = isinstance(error, importer.ImportFailed)
            text = str(error) if known else f"Import failed: {error!r}"
            self.message.configure(fg=BAD, text=text)
            return
        self._preview(*future.result())

    def _preview(self, plan, notes):
        tk, px = self.tk, self.px
        self.found = plan
        self.message.configure(text="", fg=MUTED)
        frame = self.result
        self.label(frame, plan["name"], GOLD, 15, True, wrap=540).pack(anchor="w")
        about = "  ·  ".join(x for x in (plan["class"], plan["season"]) if x)
        if about:
            self.label(frame, about, MUTED, 12).pack(anchor="w")
        self.label(frame, "Which version are you on now?", TEXT, 13, True).pack(
            anchor="w", pady=(px(10), px(2)))
        self.on = tk.StringVar(self.win, plan["active"])
        for v in plan["versions"]:
            self.tick_box(frame, f"{v['name']}   ({len(v['slots'])} slots)", self.on,
                          v["id"]).pack(anchor="w")
        if notes:
            more = f"\n+ {len(notes) - 6} more" if len(notes) > 6 else ""
            self.label(frame, "\n".join(notes[:6]) + more, BAD, 11, wrap=540).pack(
                anchor="w", pady=(px(8), 0))
        self.old = self.app.library.from_source(plan["source"])
        self.replace = tk.BooleanVar(self.win, False)
        if self.old:
            self.tick_box(frame, "Replace my saved copy of this build (my edits to it are lost)",
                          self.replace).pack(anchor="w", pady=(px(8), 0))
        self.button(frame, "Save and use", self.save, GOLD).pack(anchor="e", pady=(px(10), 0))

    def save(self):
        self.found["active"] = self.on.get()
        store = self.app.library
        if self.old and self.replace.get():
            store.replace(self.old, self.found)
            store.use(self.old)
        else:
            store.add(self.found)
        self.close()
        self.app.reload()


class BuildsDialog(Dialog):
    """Switch between saved builds, and make, copy, rename or delete them."""

    def __init__(self, app):
        super().__init__(app, "Saved builds")
        tk, px = self.tk, self.px
        self.list = self.listbox(self.win, 58, 8)
        self.list.pack(fill="x")
        self.list.bind("<<ListboxSelect>>", self._pick)
        self.list.bind("<Double-Button-1>", lambda e: self.use())
        row = tk.Frame(self.win, bg=BG)
        row.pack(fill="x", pady=px(10))
        self.name = tk.StringVar(self.win)
        self.entry(row, self.name, 40).pack(side="left", fill="x", expand=True)
        self.button(row, "Rename", self.rename).pack(side="left", padx=(px(8), 0))
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x")
        self.button(bar, "Use this build", self.use, GOLD).pack(side="left")
        self.button(bar, "New blank", self.new).pack(side="left", padx=(px(8), 0))
        self.button(bar, "Copy", self.duplicate).pack(side="left", padx=(px(8), 0))
        self.button(bar, "Delete", self.delete, BAD).pack(side="left", padx=(px(8), 0))
        self.button(bar, "Close", self.close).pack(side="right")
        self.error = self.label(self.win, "", BAD, 12)
        self.error.pack(anchor="w", pady=(px(6), 0))
        self.selected = app.library.current
        self._list()
        self.show()

    def _list(self):
        store = self.app.library
        self.keys = list(store.plans)
        self.list.delete(0, "end")
        for key in self.keys:
            mark = "●" if key == store.current else "   "
            self.list.insert("end", f"{mark}  {store.plans[key]['name']}")
        self.list.selection_set(self.keys.index(self.selected))
        self.name.set(store.plans[self.selected]["name"])

    def _pick(self, _event=None):
        row = self.list.curselection()
        if row:
            self.selected = self.keys[row[0]]
            self.name.set(self.app.library.plans[self.selected]["name"])

    def _changed(self):
        self.error.configure(text="")
        self._list()
        self.app.reload()

    def use(self):
        self.app.library.use(self.selected)
        self._changed()

    def new(self):
        self.selected = self.app.library.add(library.blank())
        self._changed()

    def duplicate(self):
        plan = copy.deepcopy(self.app.library.plans[self.selected])
        plan["source"] = ""
        self.selected = self.app.library.add(plan)
        self._changed()

    def rename(self):
        name = self.name.get().strip()
        if name:
            plan = copy.deepcopy(self.app.library.plans[self.selected])
            plan["name"] = name
            self.app.library.replace(self.selected, plan)
            self._changed()

    def delete(self):
        store = self.app.library
        if len(store.plans) < 2:
            self.error.configure(text="Keep at least one build.")
        elif self.ask(f"Delete “{store.plans[self.selected]['name']}”? This can't be undone."):
            store.delete(self.selected)
            self.selected = store.current
            self._changed()


class VersionDialog(Dialog):
    """Rename, reorder or delete the version in use."""

    def __init__(self, app, title="Edit version"):
        super().__init__(app, title)
        tk, px = self.tk, self.px
        current = library.version(app.library.plan)
        self.ident = current["id"]
        self.label(self.win, "Name", MUTED, 11, True).pack(anchor="w")
        self.name = tk.StringVar(self.win, current["name"])
        box = self.entry(self.win, self.name, 44)
        box.pack(fill="x", pady=px(5))
        box.bind("<Return>", lambda e: self.save())
        row = tk.Frame(self.win, bg=BG)
        row.pack(fill="x", pady=px(6))
        self.button(row, "◀ Move left", lambda: self.move(-1)).pack(side="left")
        self.button(row, "Move right ▶", lambda: self.move(1)).pack(side="left", padx=px(8))
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", pady=(px(6), 0))
        self.button(bar, "Delete version", self.delete, BAD).pack(side="left")
        self.button(bar, "Save", self.save, GOLD).pack(side="right")
        self.button(bar, "Cancel", self.close).pack(side="right", padx=px(8))
        self.error = self.label(self.win, "", BAD, 12)
        self.error.pack(anchor="w", pady=(px(6), 0))
        self.show()
        box.focus_set()
        box.select_range(0, "end")

    def _change(self, edit):
        plan = copy.deepcopy(self.app.library.plan)
        try:
            edit(plan)
        except ValueError as error:
            self.error.configure(text=str(error))
            return False
        self.app.library.replace(self.app.library.current, plan)
        self.app.reload()
        return True

    def save(self):
        name = self.name.get().strip()
        if name and self._change(lambda p: library.version(p, self.ident).update(name=name)):
            self.close()

    def move(self, step):
        self._change(lambda p: library.move_version(p, self.ident, step))

    def delete(self):
        if len(self.app.library.plan["versions"]) < 2:
            self.error.configure(text="A build needs at least one version.")
        elif self.ask("Delete this version? This can't be undone.") and \
                self._change(lambda p: library.remove_version(p, self.ident)):
            self.close()


class GheedDialog(Dialog):
    """Gheed's Gear settings: the API key from the website, and which game you trade in."""

    def __init__(self, app):
        import gear_gheed
        super().__init__(app, "Gheed's Gear")
        tk, px = self.tk, self.px
        g = app.gheed
        self.label(self.win, "Prices from the Gheed's Gear trade site show on item tooltips. "
                             "With a key, F8 on a hovered item lists it there.", TEXT, 13,
                   wrap=560).pack(anchor="w")
        self.label(self.win, "API KEY", MUTED, 11, True).pack(anchor="w", pady=(px(12), 0))
        self.key = tk.StringVar(self.win, g.settings["key"])
        row = tk.Frame(self.win, bg=BG)
        row.pack(fill="x", pady=px(5))
        self.entry(row, self.key, 52).pack(side="left", fill="x", expand=True)
        self.button(row, "Get a key", lambda: self._open(g.settings["site"] + "/account")).pack(
            side="left", padx=(px(8), 0))
        self.label(self.win, "WHERE YOU TRADE", MUTED, 11, True).pack(anchor="w", pady=(px(12), 0))
        row = tk.Frame(self.win, bg=BG)
        row.pack(fill="x", pady=px(5))
        self.region = self.combo(row, list(gear_gheed.REGIONS.values()), 12, True)
        self.region.set(gear_gheed.REGIONS.get(g.settings["region"], "Europe"))
        self.region.pack(side="left")
        self.season = self.combo(row, ["Season", "Eternal"], 9, True)
        self.season.set("Season" if g.settings["season"] else "Eternal")
        self.season.pack(side="left", padx=px(8))
        self.mode = self.combo(row, ["Softcore", "Hardcore"], 10, True)
        self.mode.set("Hardcore" if g.settings["hardcore"] else "Softcore")
        self.mode.pack(side="left")
        self.prices = tk.BooleanVar(self.win, g.settings["prices"])
        self.tick_box(self.win, "Show prices on item tooltips", self.prices).pack(
            anchor="w", pady=(px(10), 0))
        self.message = self.label(self.win, "", MUTED, 12, wrap=560)
        self.message.pack(anchor="w", pady=(px(8), 0))
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", pady=(px(8), 0))
        self.button(bar, "Save", self.save, GOLD).pack(side="right")
        self.button(bar, "Cancel", self.close).pack(side="right", padx=px(8))
        self.button(bar, "Save and test key", lambda: self.save(test=True)).pack(side="left")
        self.show()

    def _open(self, url):
        import webbrowser
        webbrowser.open(url)

    def save(self, test=False):
        import gear_gheed
        regions = {v: k for k, v in gear_gheed.REGIONS.items()}
        self.app.gheed.save(key=self.key.get().strip(), region=regions[self.region.get()],
                            season=self.season.get() == "Season",
                            hardcore=self.mode.get() == "Hardcore", prices=self.prices.get())
        if not test:
            return self.close()
        if not self.app.gheed.ready:
            self.message.configure(text="Paste a key first (Get a key opens the website).", fg=BAD)
            return
        self.message.configure(text="Checking…", fg=MUTED)
        self._wait(self.app.gheed.check_key())

    def _wait(self, future):
        if not self.win.winfo_exists():
            return
        if not future.done():
            self.win.after(100, self._wait, future)
        elif future.exception():
            self.message.configure(text=str(future.exception()), fg=BAD)
        else:
            self.message.configure(text=f"Key works: signed in as {future.result()['battletag']}.",
                                   fg=GOLD)


class SendDialog(Dialog):
    """List the hovered item on Gheed's Gear, after checking the price."""

    def __init__(self, app, scan, key):
        import gear_gheed
        title = gear_panel_title(scan)
        super().__init__(app, "Send to Gheed")
        tk, px = self.tk, self.px
        self.scan, self.g = scan, app.gheed
        g = self.g
        self.label(self.win, title, GOLD, 15, True, wrap=520).pack(anchor="w")
        stats = ", ".join(("★ " if a.ga else "") + a.name for a in scan.item.affixes)
        self.label(self.win, f"{scan.item_power} item power · {stats}", MUTED, 12,
                   wrap=520).pack(anchor="w", pady=(px(2), px(10)))
        realm = ("Season" if g.settings["season"] else "Eternal") + \
            (" Hardcore" if g.settings["hardcore"] else "") + " · " + \
            gear_gheed.REGIONS.get(g.settings["region"], "")
        self.label(self.win, f"PRICE IN GOLD  ({realm})", MUTED, 11, True).pack(anchor="w")
        guess = g.suggested(key)
        self.price = tk.StringVar(self.win, gear_gheed.gold(guess) if guess else "")
        box = self.entry(self.win, self.price, 20)
        box.pack(anchor="w", pady=px(5))
        box.bind("<Return>", lambda e: self.send())
        box.focus_set()
        hint = f"Gheed suggests about {gear_gheed.gold(guess)}." if guess else \
            "No price to go on yet: set your own (e.g. 2.5b, 750m)."
        self.label(self.win, hint, MUTED, 11).pack(anchor="w")
        self.label(self.win, "NOTE (optional)", MUTED, 11, True).pack(anchor="w", pady=(px(10), 0))
        self.note = tk.StringVar(self.win)
        self.entry(self.win, self.note, 44).pack(anchor="w", pady=px(5))
        self.message = self.label(self.win, "", MUTED, 12, wrap=520)
        self.message.pack(anchor="w", pady=(px(4), 0))
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", pady=(px(8), 0))
        self.go = self.button(bar, "Send to Gheed", self.send, GOLD)
        self.go.pack(side="right")
        self.button(bar, "Cancel", self.close).pack(side="right", padx=px(8))
        self.show()
        box.select_range(0, "end")

    def send(self):
        import gear_gheed
        price = gear_gheed.parse_gold(self.price.get())
        if not price:
            self.message.configure(text="Type a price, like 2.5b or 750m.", fg=BAD)
            return
        self.go.configure(state="disabled")
        self.message.configure(text="Sending…", fg=MUTED)
        try:
            future = self.g.send(self.scan, price, self.note.get().strip())
        except RuntimeError as error:
            self.message.configure(text=str(error), fg=BAD)
            return
        self._wait(future)

    def _wait(self, future):
        import webbrowser
        if not self.win.winfo_exists():
            return
        if not future.done():
            self.win.after(100, self._wait, future)
            return
        self.go.configure(state="normal")
        if future.exception():
            self.message.configure(text=str(future.exception()), fg=BAD)
            return
        made = future.result()
        url = self.g.listing_url(made["id"])
        self.message.configure(text=f"Listed! {url}", fg=GOLD)
        self.go.configure(text="Open listing", command=lambda: (webbrowser.open(url), self.close()))


def gear_panel_title(scan):
    from gear_panel import title_case
    return f"{title_case(scan.item.name)}  ({scan.item.rarity} {scan.kind or scan.item.slot})"


def diablo_folder():
    """The Diablo IV folder the installer recorded, if any (Windows only)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\GheedsGear") as key:
            return winreg.QueryValueEx(key, "DiabloPath")[0]
    except (ImportError, OSError):
        return ""


def run_elevated(program, arguments):
    """Runs a program with administrator rights (Windows asks first). False if refused."""
    try:
        import ctypes
        result = ctypes.windll.shell32.ShellExecuteW(None, "runas", program, arguments, None, 0)
        return result > 32
    except (AttributeError, OSError):
        return False


class SetupDialog(Dialog):
    """First run (and the Setup button): the screen reader file, game settings, a live test."""

    def __init__(self, app):
        import gear_paths
        super().__init__(app, "Set up")
        tk, px = self.tk, self.px
        self.gear_paths = gear_paths
        self.step(1, "The screen reader file")
        self.dll = self.label(self.win, "", TEXT, 13, wrap=600)
        self.dll.pack(anchor="w")
        row = tk.Frame(self.win, bg=BG)
        row.pack(anchor="w", pady=(px(6), 0))
        self.button(row, "Install or repair it", self.repair).pack(side="left")
        self.label(self.win, "This file sits in your Diablo IV folder and passes on the text the game "
                             "reads out for its screen reader option. That's how items are read: the "
                             "app never reads the game's memory or presses anything for you.",
                   MUTED, 11, wrap=600).pack(anchor="w", pady=(px(6), 0))
        self.step(2, "Settings in Diablo IV")
        for line in ("Options → Accessibility: turn on Use Screen Reader and 3rd Party Screen Reader. "
                     "The voice goes quiet once the file is in place.",
                     "Options → Graphics: Display Mode Windowed (the app can't draw over Fullscreen), "
                     "HDR off, Font Scale Small or Medium.",
                     "Language: English."):
            self.label(self.win, "•  " + line, TEXT, 13, wrap=600).pack(anchor="w", pady=(0, px(3)))
        self.step(3, "Test it")
        self.label(self.win, "Start Diablo IV, open your inventory and hover any item.", TEXT, 13,
                   wrap=600).pack(anchor="w")
        self.test = self.label(self.win, "", MUTED, 13, True, wrap=600)
        self.test.pack(anchor="w", pady=(px(4), 0))
        self.help = self.label(self.win, "", MUTED, 11, wrap=600)
        self.help.pack(anchor="w")
        self.step(4, "Keys")
        self.keys = self.label(self.win, "", TEXT, 13, wrap=600)
        self.keys.pack(anchor="w")
        self.label(self.win, "TESTER CODE", MUTED, 11, True).pack(anchor="w", pady=(self.px(14), 0))
        row = tk.Frame(self.win, bg=BG)
        row.pack(anchor="w", pady=(px(4), 0))
        self.code = tk.StringVar(self.win)
        self.code_box = self.entry(row, self.code, 20)
        self.code_box.pack(side="left")
        self.code_box.bind("<Return>", lambda e: self.unlock())
        self.code_button = self.button(row, "", self.unlock)
        self.code_button.pack(side="left", padx=(px(8), 0))
        self.code_note = self.label(self.win, "", MUTED, 11, wrap=600)
        self.code_note.pack(anchor="w", pady=(px(4), 0))
        self.show_code()
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", pady=(px(14), 0))
        self.button(bar, "Done", self.done, GOLD).pack(side="right")
        self.button(bar, "Remind me next time", self.close).pack(side="right", padx=px(8))
        self.button(bar, "Show the tutorial",
                    lambda: self.app.tutorial(then=self.app.setup_help)).pack(side="left")
        self.started = __import__("time").time()
        self.refresh()
        self.show()

    def step(self, number, title):
        self.label(self.win, f"{number}.  {title.upper()}", GOLD, 12, True).pack(
            anchor="w", pady=(self.px(14), self.px(4)))

    def refresh(self):
        import time
        if not self.win.winfo_exists():
            return
        folder = diablo_folder()
        if folder and (__import__("pathlib").Path(folder) / "SAAPI64.dll").exists():
            self.dll.configure(text=f"Installed in {folder}", fg=GOLD)
        elif folder:
            self.dll.configure(text=f"Not found in {folder}. Use Install or repair.", fg=BAD)
        else:
            self.dll.configure(text="The installer hasn't put it in place yet. Use Install or repair.",
                               fg=BAD)
        seen = getattr(self.app, "last_item", None)
        log = self.gear_paths.TTS_LOG
        if seen:
            self.test.configure(text=f"✓ Working: just read “{seen}”.", fg=GOLD)
            self.help.configure(text="")
        else:
            self.test.configure(text="Waiting for an item…", fg=MUTED)
            age = time.time() - log.stat().st_mtime if log.exists() else None
            if age is None:
                hint = "Nothing has come from the game yet. Check the two Accessibility settings above, " \
                       "then restart Diablo IV."
            elif age < 120:
                hint = "Text is arriving from the game: now hover an item in your inventory."
            else:
                hint = ("Nothing new from the game lately. If the settings are right and items still "
                        "aren't read, try running Diablo IV as administrator once.")
            self.help.configure(text=hint)
        self.win.after(1000, self.refresh)

    def repair(self):
        import gear_paths
        script = gear_paths.resource("screen-reader") / "install-dll.ps1"
        dll = gear_paths.resource("screen-reader") / "SAAPI64.dll"
        if not script.exists() or not dll.exists():
            self.dll.configure(text="Use the installer to set this up (the file comes with it).", fg=BAD)
            return
        folder = diablo_folder()
        args = f'-NoProfile -ExecutionPolicy Bypass -File "{script}" -DllPath "{dll}"'
        if folder:
            args += f' -D4Path "{folder}"'
        if not run_elevated("powershell.exe", args):
            self.dll.configure(text="Windows didn't allow it. Try again and choose Yes.", fg=BAD)

    def show_code(self, note=""):
        on = self.app.gheed.unlocked
        keys = "F6 shows or hides the build panel."
        if on:
            keys += "   F8 on a hovered item sends it to Gheed's Gear."
        self.keys.configure(text=keys)
        self.code_box.configure(state="disabled" if on else "normal")
        self.code_button.configure(text="Lock" if on else "Unlock",
                                   command=self.lock if on else self.unlock)
        self.code_note.configure(
            text=note or ("Trading is on: prices on tooltips, F8 and the Gheed's Gear button."
                          if on else "Only needed for testing. Leave it empty to just track builds."),
            fg=GOLD if on else MUTED)

    def unlock(self):
        if self.app.gheed.unlock(self.code.get()):
            self.code.set("")
            self.show_code()
        else:
            self.code_note.configure(text="That code isn't right.", fg=BAD)
        self.app.panel.refresh()

    def lock(self):
        self.app.gheed.lock()
        self.show_code()
        self.app.panel.refresh()

    def done(self):
        self.gear_paths.write_json(self.gear_paths.data("setup.json"), {"done": True})
        self.close()


class UpdateDialog(Dialog):
    """A newer version is out: update now, later, or skip it."""

    def __init__(self, app, update):
        import version
        super().__init__(app, "Update available")
        tk, px = self.tk, self.px
        self.update = update
        self.label(self.win, f"Gheed's Gear {update['version']} is out. You have {version.VERSION}.",
                   TEXT, 14, True).pack(anchor="w")
        notes = update["notes"].strip()
        if notes:
            self.label(self.win, notes[:700] + ("…" if len(notes) > 700 else ""), MUTED, 12,
                       wrap=560).pack(anchor="w", pady=(px(8), 0))
        self.label(self.win, "Your builds and settings are kept.", MUTED, 11).pack(
            anchor="w", pady=(px(8), 0))
        self.message = self.label(self.win, "", MUTED, 12, wrap=560)
        self.message.pack(anchor="w", pady=(px(6), 0))
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", pady=(px(10), 0))
        self.go = self.button(bar, "Update now", self.start, GOLD)
        self.go.pack(side="right")
        self.button(bar, "Later", self.close).pack(side="right", padx=px(8))
        self.button(bar, "Skip this version", self.skip).pack(side="left")
        self.show()

    def skip(self):
        import gear_update
        gear_update.skip(self.update)
        self.close()

    def start(self):
        import threading
        import gear_update
        self.go.configure(state="disabled")
        self.state = {"done": 0, "total": 0, "file": None, "error": None}

        def work():
            try:
                self.state["file"] = gear_update.download(
                    self.update, lambda d, t: self.state.update(done=d, total=t))
            except Exception as error:   # shown to the user below
                self.state["error"] = str(error)
        threading.Thread(target=work, daemon=True).start()
        self._wait()

    def _wait(self):
        import gear_update
        if not self.win.winfo_exists():
            return
        s = self.state
        if s["error"]:
            self.message.configure(text=f"Couldn't download it: {s['error']}", fg=BAD)
            self.go.configure(state="normal")
        elif s["file"]:
            self.message.configure(text="Installing… the app will reopen in a moment.", fg=GOLD)
            gear_update.install(s["file"])
            self.win.after(400, self.app.panel.quit_app)
        else:
            share = f" {s['done'] * 100 // s['total']}%" if s["total"] else ""
            self.message.configure(text=f"Downloading…{share}", fg=MUTED)
            self.win.after(150, self._wait)
