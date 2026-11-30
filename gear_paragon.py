"""The build's paragon boards, for the panel's Paragon tab.

The browser button copies, for each version, Mobalytics' paragon data:
    {"boards": [{"x", "y", "rotation", "board", "glyph", "glyphLevel"}],
     "nodes": ["druid-howling-thunder-x3-y19", ...],      # the path, in buying order
     "priority": [{"slug", "type": "rare-node" | "legendary-node"}]}
and, once for the page, every square Mobalytics draws ([id, stat icon, frame, lit]) and
the tooltip of each rare, legendary and glyph square.

Coordinates: a board's x is its ROW (negative is up) and y its column. A square's
x is its column and y its row, counting down, 1 to 21, before the board is turned.
Gates and the start square come free, so they're lit without being in the path.
"""
import re

SIZE = 21
CELL = 64  # px of one cell in assets/paragon-icons.png

# Symbol cells of assets/paragon-icons.png, by words in Mobalytics' icon file name.
# The first match wins, so specific words come before "damage".
SYMBOLS = [("starting-node", 21), ("glyph", 23), ("dodge", 0), ("attack-speed", 1),
           ("resistance", 2), ("armor", 3), ("maximum-life", 4), ("spirit", 5),
           ("fury", 5), ("essence", 5), ("mana", 5), ("energy", 5), ("faith", 5),
           ("vigor", 5), ("healing", 6), ("fortified", 7), ("werebear", 8),
           ("nature", 9), ("storm", 10), ("werewolf", 11), ("impairment", 17),
           ("vulnerable", 18), ("crowd-controlled", 19), ("critical", 20),
           ("dexterity", 13), ("intelligence", 14), ("strength", 15), ("willpower", 16),
           ("damage", 12)]
GATE_SYMBOL = 22
FRAMES = {"normal": 24, "magic": 25, "rare": 26, "legendary": 27, "gate": 28, "socket": 29}
FLAT = {"strength", "dexterity", "intelligence", "willpower", "maximum-spirit"}
SMALL = {"of", "the", "and", "to", "in", "while", "all", "for", "a"}


def title(slug):
    words = slug.split("-")
    return " ".join(w if i and w in SMALL else w.capitalize() for i, w in enumerate(words))


def split_id(square):
    """druid-howling-thunder-x3-y19 -> ("druid-howling-thunder", 3, 19)"""
    m = re.match(r"^(.*)-x(\d+)-y(\d+)$", square or "")
    return (m.group(1), int(m.group(2)), int(m.group(3))) if m else (None, 0, 0)


def board_name(slug):
    """druid-howling-thunder -> Howling Thunder (the class word goes)."""
    return title(re.sub(r"^[a-z]+-", "", slug or ""))


def turn(x, y, rotation):
    """Where a square shows once its board is turned (clockwise, in degrees)."""
    r = (rotation or 0) % 360
    if r == 90:
        return SIZE + 1 - y, x
    if r == 180:
        return SIZE + 1 - x, SIZE + 1 - y
    if r == 270:
        return y, SIZE + 1 - x
    return x, y


def kind(frame):
    """A square's type from its frame file name: normal, magic, rare, legendary, gate
    or socket (a glyph socket has no frame of its own)."""
    frame = re.sub(r"-active$", "", frame or "")
    return frame if frame in FRAMES else "socket" if not frame else "normal"


def symbol(stat, square_kind):
    if square_kind == "gate":
        return GATE_SYMBOL
    if square_kind == "legendary":
        return None
    stat = stat or ""
    return next((cell for word, cell in SYMBOLS if word in stat), None)


def stat_text(stat):
    """1-5-total-armor -> +1.5% Total Armor, 5-willpower -> +5 Willpower."""
    stat = re.sub(r"-active$", "", stat or "")
    m = re.match(r"^(\d+)-(\d+)-(.+)$", stat)
    if m:
        return f"+{m.group(1)}.{m.group(2)}% {title(m.group(3))}"
    m = re.match(r"^(\d+)-(.+?)(-\d+)?$", stat)
    if m:
        unit = "" if m.group(2) in FLAT else "%"
        return f"+{m.group(1)}{unit} {title(m.group(2))}"
    return title(stat)


def read_tip(text):
    """A Mobalytics paragon tooltip as {"name", "kind", "stats", "bonus", "needs"}.
    needs: [(have, need, attribute)], have being what the copied version reaches."""
    parts = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    if len(parts) < 2:
        return None
    name, what = parts[0], parts[1].lower()
    tip = {"name": name, "kind": "legendary" if "legendary" in what else
           "rare" if "rare" in what else what, "stats": [], "bonus": "", "needs": []}
    rest = parts[2:]
    for i, part in enumerate(rest):
        if part.startswith("Bonus:"):
            tip["bonus"] = re.sub(r"\s*if requirements are met:?$", "",
                                  part[len("Bonus:"):]).strip()
            for line in "\n".join(rest[i + 1:]).splitlines():
                m = re.match(r"^\s*(\d+)\s*/\s*(\d+)\s+(.+)$", line)
                if m:
                    tip["needs"].append((int(m.group(1)), int(m.group(2)), m.group(3).strip()))
            break
        tip["stats"].append(re.sub(r"\[x\]", "", part))
    return tip


def read_page(copied):
    """The button's page-wide paragon part as {"boards": {board: [[x, y, stat, kind]]},
    "tips": {square: tip}, "lit": [square, ...]}. Empty when the boards weren't on screen."""
    copied = copied or {}
    boards, lit = {}, []
    for entry in copied.get("squares") or []:
        if not isinstance(entry, list) or len(entry) < 4:
            continue
        board, x, y = split_id(entry[0])
        if not board:
            continue
        boards.setdefault(board, []).append([x, y, re.sub(r"-active$", "", entry[1] or ""),
                                             kind(entry[2])])
        if entry[3]:
            lit.append(entry[0])
    tips = {}
    for square, text in (copied.get("tips") or {}).items():
        tip = read_tip(text) if isinstance(text, str) else None
        if tip and tip["kind"] in ("rare", "legendary"):
            tips[square] = tip
    return {"boards": boards, "tips": tips, "lit": lit} if boards else {}


def read_version(value):
    """One version's paragon from what the button copied, or {}."""
    p = (value or {}).get("paragon") or {}
    nodes = [n for n in p.get("nodes") or [] if isinstance(n, str)]
    boards = [{"board": b.get("board"), "row": b.get("x") or 0, "column": b.get("y") or 0,
               "rotation": b.get("rotation") or 0, "glyph": b.get("glyph") or "",
               "glyph_level": b.get("glyphLevel")}
              for b in p.get("boards") or [] if isinstance(b, dict) and b.get("board")]
    keys = [k.get("slug") for k in p.get("priority") or [] if isinstance(k, dict) and k.get("slug")]
    return {"boards": boards, "nodes": nodes, "keys": keys} if nodes or boards else {}


class Paragon:
    """A version's paragon with the page's board layouts, ready to draw."""

    def __init__(self, version, page):
        version, page = version or {}, page or {}
        self.boards = version.get("boards") or []
        self.nodes = version.get("nodes") or []
        self.keys = version.get("keys") or []
        self.layouts = page.get("boards") or {}
        self.tips = page.get("tips") or {}
        self.point = {square: n for n, square in enumerate(self.nodes, 1)}
        self.lit = set(self.nodes) | self._free()

    def _free(self):
        """Gates on the path that face another of the build's boards once turned, and the
        start square: both come without a point. (Mobalytics lights the gates as if no board
        were turned, so its own lit flags are not used for gates.)"""
        placed = {(b["row"], b["column"]) for b in self.boards}
        taken = {split_id(s) for s in self.nodes}
        free = set()
        for board in self.boards:
            slug = board["board"]
            for x, y, stat, square_kind in self.layouts.get(slug, []):
                square = f"{slug}-x{x}-y{y}"
                if "starting-node" in stat:
                    free.add(square)
                if square_kind != "gate":
                    continue
                column, row = turn(x, y, board["rotation"])
                step = (-1, 0) if row <= 1 else (1, 0) if row >= SIZE else \
                    (0, -1) if column <= 1 else (0, 1) if column >= SIZE else None
                near = any((slug, x + dx, y + dy) in taken
                           for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if near and step and (board["row"] + step[0], board["column"] + step[1]) in placed:
                    free.add(square)
        return free

    def has_layout(self, slug):
        return bool(self.layouts.get(slug))

    def squares(self, index):
        """[(column, row, square id, stat, kind, lit)] of one board, turned as the guide
        sets it. Without the page's layout, only the path's own squares."""
        board = self.boards[index]
        slug = board["board"]
        layout = self.layouts.get(slug) or [
            [x, y, "", "normal"] for b, x, y in map(split_id, self.nodes) if b == slug]
        out = []
        for x, y, stat, square_kind in layout:
            square = f"{slug}-x{x}-y{y}"
            column, row = turn(x, y, board["rotation"])
            out.append((column, row, square, stat, square_kind, square in self.lit))
        return out

    def taken_on(self, index):
        slug = self.boards[index]["board"]
        return sum(1 for s in self.nodes if split_id(s)[0] == slug)

    def board_of(self, square):
        slug = split_id(square)[0]
        return next((i for i, b in enumerate(self.boards) if b["board"] == slug), 0)

    def describe(self, square, stat="", square_kind="normal"):
        """(heading, lines, bonus line or "", met or None) for a square's hover card."""
        tip = self.tips.get(square)
        if tip:
            if tip["kind"] == "legendary":
                return tip["name"], ["Legendary node"] + tip["stats"], "", None
            needs = tip["needs"]
            met = all(have >= need for have, need, _ in needs) if needs else None
            want = ", ".join(f"{need} {what}" for _, need, what in needs)
            return tip["name"], ["Rare node"] + tip["stats"], \
                (f"Bonus: {tip['bonus']}" + (f" (needs {want})" if want else "")), met
        if square_kind == "legendary":
            return board_name(split_id(square)[0]), ["Legendary node"], "", None
        if square_kind == "gate":
            return "Gate", ["Leads to the next board"], "", None
        if square_kind == "socket":
            return "Glyph socket", [], "", None
        if "starting-node" in stat:
            return "Start", ["Where the paragon begins"], "", None
        label = {"magic": "Magic node", "rare": "Rare node"}.get(square_kind, "Node")
        return stat_text(stat) if stat else "Node", [label], "", None

    def name(self, square):
        """Short words for a point in the levelling list."""
        tip = self.tips.get(square)
        if tip:
            return tip["name"]
        board, x, y = split_id(square)
        for sx, sy, stat, square_kind in self.layouts.get(board, []):
            if (sx, sy) == (x, y):
                if square_kind == "legendary":
                    return "Legendary node"
                return stat_text(stat) if stat else "Node"
        return f"square x{x} y{y}"

    def kind_of(self, square):
        board, x, y = split_id(square)
        for sx, sy, _, square_kind in self.layouts.get(board, []):
            if (sx, sy) == (x, y):
                return square_kind
        return "normal"
