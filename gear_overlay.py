"""Mouse tooltip, hotkeys and the Windows window tricks. Windows calls are no-ops elsewhere.

Nothing here sends input to the game: hotkeys are only *read*, and the tooltip
is a separate see-through window that clicks pass straight through.
"""
import re
import sys

WINDOWS = sys.platform == "win32"
CLEAR = "#010203"   # this colour is see-through on Windows
# The tooltip uses the build panel's colours (gear_panel imports this module, so
# they are repeated here rather than imported).
CARD, EDGE, SHADOW = "#252220", "#3d3128", "#000000"
GOLD, TEXT, MUTED = "#d4ad66", "#ece3d6", "#8c7f73"
GOOD, WARN, BAD = "#78c47c", "#e0a443", "#c9605a"
BADGES = {"Equip": ("EQUIP", GOOD), "Craft": ("CRAFT", WARN),
          "Keep": ("KEEP", "#8fb3d9"), "Trash": ("TRASH", BAD),
          "Equipped": ("WORN", "#b0a395"), "Your call": ("YOUR CALL", "#bd85ee"),
          # skill tree
          "Add": ("ADD", GOOD), "Learn": ("LEARN", GOOD), "Done": ("DONE", "#b0a395"),
          "Skip": ("SKIP", "#b08a6e"), "Refund": ("REFUND", BAD),
          "Skill": ("SKILL", GOLD)}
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
        """content = (verdict, score, [text lines]) or (..., subtitle)"""
        verdict, score, lines = content[:3]
        sub = content[3] if len(content) > 3 else ""
        text, colour = verdict_style(verdict)
        c, s = self.canvas, self.scale
        c.delete("all")
        if not WINDOWS:
            self.win.deiconify()
        from tkinter import font as tkfont

        def font(size, weight="normal"):
            return ("Segoe UI", -round(size * s), weight)

        def width_of(text, f):
            return tkfont.Font(root=self.win, font=f).measure(text)

        body, footer = tip_rows(lines)
        pad, gap = 16 * s, 20 * s
        head_f, score_f, sub_f = font(15, "bold"), font(19, "bold"), font(11.5)
        row_f, value_f = font(12.5), font(12.5, "bold")
        widths = [width_of(text, head_f) + gap + width_of("100%", score_f), width_of(sub, sub_f)]
        for row in body + footer:
            if row[0] == "pair":
                widths.append(width_of(row[1], row_f) + gap + width_of(row[2], value_f))
            elif row[0] == "price":
                widths.append(width_of("  " + row[1], value_f) + gap + width_of(row[2], font(11)))
            elif row[0] == "text":
                widths.append(min(width_of(row[1], row_f), 360 * s))
        inner = max(220 * s, min(max(widths), 360 * s))
        w = inner + 2 * pad
        left, right = pad + 3 * s, pad + 3 * s + inner  # 3: the coloured bar on the left
        w += 3 * s
        drawn = []

        def put(x, y, text, fill, f, anchor="nw", **more):
            item = c.create_text(x, y, text=text, fill=fill, font=f, anchor=anchor, **more)
            drawn.append(item)
            return c.bbox(item)

        y = 12 * s
        bottom = put(left, y, text, colour, head_f)[3]
        if score is not None:
            put(right, y - 3 * s, f"{score:.0f}%", colour, score_f, "ne")
        if sub:
            bottom = put(left, bottom + 2 * s, sub, MUTED, sub_f)[3]
        y = bottom + 8 * s
        if score is not None:  # the panel's score bar
            fill = left + inner * max(0, min(100, score)) / 100
            drawn.append(c.create_rectangle(left, y, right, y + 3 * s, fill="#3a2f27", width=0))
            drawn.append(c.create_rectangle(left, y, fill, y + 3 * s, fill=colour, width=0))
            y += 3 * s + 10 * s
        for row in body:
            if row[0] == "gap":
                y += 6 * s
                continue
            if row[0] == "pair":
                label, value, tint = row[1], row[2], row[3]
                put(left, y, label, MUTED if tint == "muted" else TEXT, row_f)
                bottom = put(right, y, value, {"good": GOOD, "bad": BAD}.get(tint, GOLD),
                             value_f, "ne")[3]
            else:
                bottom = put(left, y, row[1], TEXT, row_f, width=inner)[3]
            y = bottom + 3 * s
        if footer:
            y += 4 * s
            drawn.append(c.create_line(left, y, right, y, fill=EDGE, width=max(1, round(s))))
            y += 9 * s
            for row in footer:
                if row[0] == "price":
                    dot = 8 * s
                    top = y + 5 * s
                    drawn.append(c.create_oval(left, top, left + dot, top + dot, fill=GOLD, width=0))
                    bottom = put(left + dot + 6 * s, y, row[1], GOLD, value_f)[3]
                    if row[2]:
                        put(right, y + 1 * s, row[2], MUTED, font(11), "ne")
                else:
                    bottom = put(left, y, row[1], MUTED, row_f, width=inner)[3]
                y = bottom + 3 * s
        h = y + 9 * s
        shadow = c.create_rectangle(3 * s, 4 * s, w + 3 * s, h + 4 * s, fill=SHADOW, width=0,
                                    stipple="gray50" if not WINDOWS else "")
        back = c.create_rectangle(0, 0, w, h, fill=CARD, outline=mix(colour, "#1c1c1c", .45),
                                  width=max(1, round(s)))
        bar = c.create_rectangle(0, 0, 3 * s, h, fill=colour, width=0)
        for item in (bar, back, shadow):
            c.tag_lower(item)
        self.win.attributes("-topmost", True)
        self.shown = content


def verdict_style(verdict):
    """(heading, colour) for a verdict; "Add 14" takes Add's colour."""
    text, colour = BADGES.get(verdict, (verdict.upper(), "#b0a395"))
    if verdict not in BADGES and verdict.split(" ")[0] in BADGES:
        colour = BADGES[verdict.split(" ")[0]][1]
    return text, colour


PAIR = re.compile(r"^(Worn|Craft: [A-Za-z ]+|[A-Z][A-Za-z ]+)(?::|,)? (up to \d+%|[+-]?[\d,.]+%?)$")


def tip_rows(lines):
    """Splits tooltip lines into body rows and footer rows (Gheed price lines).

    Body: ("pair", label, value, tint) for "Worn: 52%", "DPS +1,240",
    "Craft: Good, up to 80%"; ("text", line); ("gap",). Footer: ("price", text, hint)
    or ("note", line). tint is "good" / "bad" for a signed change, "muted" for Worn."""
    body, footer = [], []
    for line in lines:
        if line.startswith("Gheed: "):
            price, _, hint = line[len("Gheed: "):].partition("   ")
            footer.append(("price", price.strip(), hint.strip()))
            continue
        if line.startswith("Account Bound"):
            footer.append(("note", line))
            continue
        if not line.strip():
            if body and body[-1] != ("gap",):
                body.append(("gap",))
            continue
        m = PAIR.match(line)
        if m and len(m.group(1)) <= 28:
            label, value = m.group(1), m.group(2)
            tint = ("good" if value.startswith("+") else "bad" if value.startswith("-")
                    else "muted" if label == "Worn" else "")
            body.append(("pair", label, value, tint))
        else:
            body.append(("text", line))
    while body and body[-1] == ("gap",):
        body.pop()
    return body, footer


def mix(colour, other, amount):
    """colour blended into other: amount 1 is all colour."""
    a = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(p * amount + q * (1 - amount)):02x}" for p, q in zip(a, b))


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
            text = c.create_text(self.width / 2, 150 * s, text=hint, fill=TEXT,
                                 font=("Segoe UI", -round(15 * s)), width=900 * s)
            x0, y0, x1, y1 = c.bbox(text)
            back = c.create_rectangle(x0 - 12 * s, y0 - 8 * s, x1 + 12 * s, y1 + 8 * s,
                                      fill=CARD, outline=mix(TREE_COLOURS["next"], "#1c1c1c", .6))
            c.tag_lower(back, text)
        if self.drawn is None:
            self.win.deiconify()
            style_window(self.win, True, True)
        self.drawn = key
