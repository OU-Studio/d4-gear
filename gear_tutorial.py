"""The short tutorial shown the first time the app runs (and from Setup any time after).

The words live in PAGES so they are easy to change without touching the window. Each page
is a title and a list of lines; a line starting with "•" is drawn as a bullet.
"""
import gear_paths as paths
from gear_dialogs import Dialog
from gear_panel import BG, EDGE, GOLD, MUTED, SERIF, TEXT

SEEN = "tutorial.json"   # in the data folder: {"done": true} once finished or skipped

PAGES = [
    ("Welcome to Gheed's Gear", [
        "Hover items in Diablo IV and a tooltip follows your mouse saying Equip, Craft, Keep "
        "or Trash for your build, and why.",
        "The build panel ({key}) shows every slot you're hunting for and how close your gear "
        "is to perfect.",
        "The app only reads the text the game speaks for its screen reader. It never touches "
        "the game's memory or presses anything for you.",
        "This takes about a minute. You can skip it and open it again from Setup.",
    ]),
    ("1.  Game settings", [
        "Change these once in Diablo IV:",
        "•  Options → Accessibility: Use Screen Reader ON and 3rd Party Screen Reader ON. "
        "The voice goes quiet once the screen reader file is in place.",
        "•  Options → Graphics: Display Mode Windowed (the app can't draw over Fullscreen), "
        "HDR off, Font Scale Small or Medium.",
        "•  Language: English.",
        "After this tutorial, Setup checks the screen reader file and lets you test it by "
        "hovering any item.",
    ]),
    ("2.  Import your build", [
        "Builds come from Mobalytics, InfinityBuilds, Maxroll or d4builds with a button in your browser's "
        "bookmarks bar.",
        "•  Press {key} for the panel, then Import build.",
        "•  Once only: Get the browser button and drag it onto your bookmarks bar.",
        "•  Open the build on Mobalytics, InfinityBuilds, Maxroll or d4builds and click Gheed's Gear in your "
        "bookmarks. "
        "It copies the build.",
        "•  Back in the app, Paste from browser, check it, and save.",
        "Every version of the guide comes with it (Starter, Midgame, Endgame...). The tabs on "
        "the panel switch between them; the highlighted one is what items are scored against.",
    ]),
    ("3.  Show it what you're wearing", [
        "The app learns your worn gear by reading it, so open your character window and hover "
        "each item you have on, once.",
        "•  Only items whose tooltip says Unequip count as worn. Items in your bag "
        "are compared against them.",
        "•  Swapped something? Hover the new piece once and the panel updates.",
        "•  New character? Clear worn gear on the panel's Gear tab, then hover their gear.",
    ]),
    ("4.  The panel", [
        "•  Levelling mode (top right): while levelling, gear is judged on main stat, item "
        "power and damage or armour instead of the build's exact stats. Turn it off once "
        "you're on the build's gear.",
        "•  The Gear tab is laid out like your character window. Each slot shows its item "
        "type in the rarity the build wants: orange legendary, gold unique, purple mythic.",
        "•  Hover a slot to see the stats, aspect or unique the build wants and how your "
        "worn item scores. Click it to change what it should have.",
        "•  Notes, Talisman and Mercenaries show those parts of the guide.",
        "•  Drag the panel's top to move it. {key} hides it.",
    ]),
    ("You're set", [
        "Setup (button on the panel) checks the screen reader file and shows a tick once you "
        "hover an item in game.",
        "You can open this tutorial again any time from Setup.",
        "Good hunting.",
    ]),
]


def seen():
    return bool(paths.read_json(paths.data(SEEN), {}).get("done"))


def mark_seen():
    paths.write_json(paths.data(SEEN), {"done": True})


def page_lines(page, key="F6"):
    """The page's title and lines with the panel key filled in."""
    title, lines = PAGES[page]
    return title, [line.replace("{key}", key) for line in lines]


class TutorialDialog(Dialog):
    """A few pages with Back / Next. Skip or finishing marks it seen."""

    def __init__(self, app, then=None):
        super().__init__(app, "Getting started")
        tk, px = self.tk, self.px
        self.then = then            # run after it closes (first run: open Setup)
        self.page = 0
        self.key = getattr(app.panel, "key", "F6")
        self.heading.pack_forget()
        self.count = self.label(self.win, "", MUTED, 11, True)
        self.count.pack(anchor="w")
        self.title = self.label(self.win, "", GOLD, 19, family=SERIF)
        self.title.pack(anchor="w", pady=(px(2), px(8)))
        self.body = tk.Frame(self.win, bg=BG, width=px(600), height=px(280))
        self.body.pack(fill="both")
        self.body.pack_propagate(False)
        tk.Frame(self.win, bg=EDGE, height=1).pack(fill="x", pady=(px(10), px(10)))
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x")
        self.skip_button = self.button(bar, "Skip tutorial", self.finish, MUTED)
        self.skip_button.pack(side="left")
        self.next_button = self.button(bar, "Next", self.next, GOLD)
        self.next_button.pack(side="right")
        self.back_button = self.button(bar, "Back", self.back)
        self.back_button.pack(side="right", padx=px(8))
        self.win.protocol("WM_DELETE_WINDOW", self.finish)
        self.win.bind("<Escape>", lambda e: self.finish())
        self.win.bind("<Right>", lambda e: self.next())
        self.win.bind("<Left>", lambda e: self.back())
        self.draw()
        self.show()

    def draw(self):
        px = self.px
        title, lines = page_lines(self.page, self.key)
        last = self.page == len(PAGES) - 1
        self.count.configure(text=f"{self.page + 1} OF {len(PAGES)}")
        self.title.configure(text=title)
        for child in self.body.winfo_children():
            child.destroy()
        for line in lines:
            bullet = line.startswith("•")
            words = line.lstrip("• ").strip() if bullet else line
            row = self.tk.Frame(self.body, bg=BG)
            row.pack(anchor="w", fill="x", pady=(0, px(6)))
            if bullet:
                self.label(row, "•", GOLD, 13, True).pack(side="left", anchor="n",
                                                          padx=(px(4), px(8)))
            self.label(row, words, TEXT, 13, wrap=570 if bullet else 600).pack(
                side="left", anchor="w")
        self.back_button.configure(state="disabled" if self.page == 0 else "normal")
        self.next_button.configure(text="Open Setup" if last and self.then else
                                   "Done" if last else "Next")
        if last:
            self.skip_button.pack_forget()
        elif not self.skip_button.winfo_ismapped():
            self.skip_button.pack(side="left")

    def next(self):
        if self.page == len(PAGES) - 1:
            return self.finish()
        self.page += 1
        self.draw()

    def back(self):
        if self.page:
            self.page -= 1
            self.draw()

    def finish(self):
        mark_seen()
        then, self.then = self.then, None
        self.close()
        if then:
            self.app.root.after(50, then)
