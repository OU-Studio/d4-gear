"""Mouse tooltip, hotkeys and the Windows window tricks. Windows calls are no-ops elsewhere.

Nothing here sends input to the game: hotkeys are only *read*, and the tooltip
is a separate see-through window that clicks pass straight through.
"""
import sys

WINDOWS = sys.platform == "win32"
CLEAR = "#010203"   # this colour is see-through on Windows
BADGES = {"Equip": ("EQUIP", "#2e7d32"), "Craft": ("CRAFT", "#b26a00"),
          "Keep": ("KEEP", "#1565c0"), "Trash": ("TRASH", "#8e2424"),
          "Equipped": ("WORN", "#37474f"), "Your call": ("YOUR CALL", "#5e4fa2"),
          # skill tree
          "Add": ("ADD", "#2e7d32"), "Learn": ("LEARN", "#2e7d32"), "Done": ("DONE", "#37474f"),
          "Skip": ("SKIP", "#6d4c41"), "Refund": ("REFUND", "#8e2424"),
          "Skill": ("SKILL", "#37474f")}
KEY_CODES = {f"F{n}": 0x6F + n for n in range(1, 13)}


def user32():
    import ctypes
    return ctypes.windll.user32


def make_dpi_aware():
    """Real pixels for the mouse, the screenshot and the windows on a 4K screen."""
    if WINDOWS:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


def cursor_position():
    if not WINDOWS:
        return None
    import ctypes
    from ctypes import wintypes
    point = wintypes.POINT()
    user32().GetCursorPos(ctypes.byref(point))
    return point.x, point.y


def mouse_down():
    """True while the left mouse button is held (read only, like the hotkeys)."""
    return WINDOWS and bool(user32().GetAsyncKeyState(0x01) & 0x8000)


def style_window(window, click_through, hide_from_capture):
    """Never take focus from the game; optionally let clicks pass through."""
    if not WINDOWS:
        return
    window.update_idletasks()
    hwnd = user32().GetParent(window.winfo_id())
    style = user32().GetWindowLongW(hwnd, -20)
    style |= 0x08000000 | 0x00000080                  # no activate, tool window
    if click_through:
        style |= 0x00080000 | 0x00000020              # layered, transparent
    user32().SetWindowLongW(hwnd, -20, style)
    if hide_from_capture:  # so our own boxes never cover what the reader sees
        user32().SetWindowDisplayAffinity(hwnd, 0x11)


def foreground_window():
    return user32().GetForegroundWindow() if WINDOWS else None


def give_focus(window, game):
    """Hand the keyboard straight back to the game after showing a window."""
    if game:
        window.update_idletasks()
        user32().SetForegroundWindow(game)


def already_running():
    """True if another copy is open (two would draw two tooltips)."""
    if not WINDOWS:
        return False
    import ctypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW(None, False, "D4GearHelper")
    return ctypes.get_last_error() == 183


class Hotkeys:
    """Call poll() often; runs the action once per key press."""

    def __init__(self, actions, is_down=None):
        bad = [k for k in actions if k.upper() not in KEY_CODES]
        if bad:
            raise ValueError("Hotkeys must be F1 to F12, not: " + ", ".join(bad))
        self.actions = {KEY_CODES[k.upper()]: f for k, f in actions.items()}
        self.is_down = is_down or (lambda code: WINDOWS and
                                   bool(user32().GetAsyncKeyState(code) & 0x8000))
        self.held = set()

    def poll(self):
        for code, action in self.actions.items():
            if self.is_down(code):
                if code not in self.held:
                    self.held.add(code)
                    action()
            else:
                self.held.discard(code)


class Hover:
    """The verdict for the item under the mouse, until the mouse leaves it.

    The log says when a hover starts but not when it ends, so it ends when the
    mouse moves more than one inventory cell from where it began.
    """

    def __init__(self, reach=(90, 125)):
        self.reach = reach
        self.anchor = self.content = None

    def show(self, anchor, content):
        self.anchor, self.content = anchor, content

    def at(self, cursor):
        """What to draw with the mouse here, or None."""
        if not (self.anchor and cursor):
            return None
        if any(abs(c - a) > r for c, a, r in zip(cursor, self.anchor, self.reach)):
            self.anchor = self.content = None
            return None
        return self.content


def tip_position(cursor, size, screen, offset):
    """Below and right of the mouse, flipping to stay on screen."""
    out = []
    for c, length, limit in zip(cursor, size, screen):
        start = c + offset
        if start + length > limit:
            start = c - offset - length
        out.append(max(0, start))
    return tuple(out)


class Tooltip:
    """Full-screen see-through window with one small box that follows the mouse."""

    def __init__(self, root, hover, hide_from_capture=True):
        import tkinter as tk
        self.hover = hover
        self.shown = self.where = None
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.screen = root.winfo_screenwidth(), root.winfo_screenheight()
        self.win.geometry(f"{self.screen[0]}x{self.screen[1]}+0+0")
        self.win.attributes("-topmost", True)
        if WINDOWS:
            self.win.attributes("-transparentcolor", CLEAR)
        self.canvas = tk.Canvas(self.win, bg=CLEAR, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.scale = root.winfo_fpixels("1i") / 96
        style_window(self.win, True, hide_from_capture)
        if not WINDOWS:  # no see-through windows elsewhere: stay hidden until used
            self.win.withdraw()

    def update(self, cursor):
        content = self.hover.at(cursor)
        if content is None:
            if self.shown is not None:
                self.canvas.delete("all")
                self.shown = None
                if not WINDOWS:
                    self.win.withdraw()
            return
        if content is not self.shown:
            self._draw(content)
        x0, y0, x1, y1 = self.canvas.bbox("all")
        x, y = tip_position(cursor, (x1 - x0, y1 - y0), self.screen, int(26 * self.scale))
        self.canvas.move("all", x - x0, y - y0)

    def _draw(self, content):
        """content = (verdict, score, [text lines])"""
        verdict, score, lines = content
        text, colour = BADGES.get(verdict, (verdict.upper(), "#37474f"))
        if verdict not in BADGES and verdict.split(" ")[0] in BADGES:  # e.g. "Add 14"
            colour = BADGES[verdict.split(" ")[0]][1]
        c, s = self.canvas, self.scale
        c.delete("all")
        if not WINDOWS:
            self.win.deiconify()
        head = c.create_text(10 * s, 6 * s, anchor="nw", fill="white",
                             font=("Segoe UI", 13, "bold"), text=text if score is None else f"{text}  {score:.0f}%")
        top = c.bbox(head)[3] + 6 * s
        body = c.create_text(10 * s, top + 5 * s, anchor="nw", fill="#eeeeee",
                             font=("Consolas", 9), text="\n".join(lines))
        right = max(c.bbox(head)[2], c.bbox(body)[2]) + 10 * s
        bottom = c.bbox(body)[3] + 8 * s
        back = c.create_rectangle(0, 0, right, bottom, fill="#111111", outline=colour,
                                  width=2 * s)
        band = c.create_rectangle(0, 0, right, top, fill=colour, outline=colour)
        c.tag_lower(band)
        c.tag_lower(back)
        self.win.attributes("-topmost", True)
        self.shown = content


TREE_COLOURS = {"add": "#5ad65a", "done": "#8a8a8a", "refund": "#ff4d4d", "next": "#ffc94d"}


class TreeOverlay:
    """Rings and numbers drawn over the skill tree. Clicks pass through, and it is
    always hidden from screenshots, so it never confuses the tree finder."""

    def __init__(self, root):
        import tkinter as tk
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        width, height = root.winfo_screenwidth(), root.winfo_screenheight()
        self.win.geometry(f"{width}x{height}+0+0")
        self.win.attributes("-topmost", True)
        if WINDOWS:
            self.win.attributes("-transparentcolor", CLEAR)
        self.canvas = tk.Canvas(self.win, bg=CLEAR, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.scale = root.winfo_fpixels("1i") / 96
        self.width = width
        self.drawn = None
        style_window(self.win, True, True)
        self.win.withdraw()

    def clear(self):
        if self.drawn is not None:
            self.canvas.delete("all")
            self.win.withdraw()
            self.drawn = None

    def draw(self, spots, hint=""):
        """spots: [(x, y, radius, text, style)]"""
        key = (tuple((round(x), round(y), round(r), t, s) for x, y, r, t, s in spots), hint)
        if key == self.drawn:
            return
        c, s = self.canvas, self.scale
        c.delete("all")
        for x, y, r, text, style in spots:
            colour = TREE_COLOURS.get(style, "#ffffff")
            width = (5 if style == "next" else 2 if style == "done" else 4) * s
            c.create_oval(x - r, y - r, x + r, y + r, outline=colour, width=width)
            size = max(11, min(22, r * 0.38 / s))
            label = c.create_text(x + r * 0.72, y - r * 0.72, text=text, fill="#111111",
                                  font=("Segoe UI", -round(size * s), "bold"))
            x0, y0, x1, y1 = c.bbox(label)
            pad = 4 * s
            back = c.create_rectangle(x0 - pad, y0 - pad / 2, x1 + pad, y1 + pad / 2,
                                      fill=colour, outline="#111111")
            c.tag_lower(back, label)
        if hint:
            text = c.create_text(self.width / 2, 150 * s, text=hint, fill="#eeeeee",
                                 font=("Segoe UI", -round(15 * s)), width=900 * s)
            x0, y0, x1, y1 = c.bbox(text)
            back = c.create_rectangle(x0 - 12 * s, y0 - 8 * s, x1 + 12 * s, y1 + 8 * s,
                                      fill="#111111", outline=TREE_COLOURS["next"])
            c.tag_lower(back, text)
        if self.drawn is None:
            self.win.deiconify()
            style_window(self.win, True, True)
        self.drawn = key
