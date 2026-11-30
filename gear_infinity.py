"""Turn what the browser button copied from an InfinityBuilds build into a saved build.

The button (tools/browser_button_ib.js) copies the build the page was sent, plus the
names the page looks up itself (affixes, items, skills, glyphs, charms, paragon
squares). This makes the same plan gear_import.convert makes from Mobalytics, so the
rest of the app doesn't care where a build came from.
"""
import html
import re
from collections import deque
from html.parser import HTMLParser

import gear_paragon
from gear_paragon import SIZE

SITE = "infinitybuilds"
TEMPERED = re.compile(r"^affix-tempered-")
TWO_HANDED = re.compile(r"staff|polearm|two-handed|glaive|quarterstaff|bow|crossbow|"
                        r"scythe \(2h\)|2h", re.I)
DAMAGE_TYPES = {"0": "Physical", "1": "Fire", "2": "Lightning", "3": "Cold", "4": "Poison",
                "5": "Shadow"}

# Mercenary skill tree, by the node numbers the build saves: names only.
MERCENARIES = {
    "subo": ("Subo", {1: "Thrillseeker", 2: "Bargaining Chips", 3: "Incendiary Bolt",
                      4: "Ambusher", 5: "Share a Drink", 6: "Scorched Earth", 7: "Mastermind",
                      8: "Loaded Munitions", 9: "Opening Fire", 10: "Pin Cushion",
                      11: "Ready At Hand", 12: "Piercing Arrows", 13: "Trip Mines",
                      14: "Salvo", 15: "Explosive Charge", 16: "Snipe", 17: "Wire Trap",
                      18: "Molotov"}),
    "varyana": ("Varyana", {0: "Reprisal", 1: "Crushing Force", 2: "Rampage",
                            3: "Dismembering", 4: "Earth Breaker", 5: "Iron Grip",
                            6: "Annihilator", 7: "Ancient Harpoons", 8: "Taste of Flesh",
                            9: "No Escape", 10: "Bloodlust", 11: "Intimidated",
                            12: "Recklessness", 13: "Hysteria", 14: "Whirlwind", 15: "Cleave",
                            16: "Shockwave", 20: "Bloodthirst"}),
    "aldkin": ("Aldkin", {1: "Flame Surge", 2: "Haunt", 3: "Storm of Fire", 4: "Wave of Flame",
                          5: "Field of Languish", 6: "Chain of Souls", 7: "Terrify",
                          8: "Exhaustion", 9: "Paranoia", 10: "Condemned", 11: "Shared Pain",
                          12: "Amplified Suffering", 13: "Covered in Ash",
                          14: "Raging Violence", 15: "Ember's Gift", 16: "Eradication",
                          17: "Raging Havoc", 18: "Burning Chaos"}),
    "raheir": ("Raheir", {1: "Provoke", 2: "Ground Slam", 3: "Shield Charge", 4: "Crater",
                          5: "Raheir's Guard", 6: "Vanguard", 7: "Mocking Lure",
                          8: "Iron Wolf's Ward", 9: "Iron Wolf's Call", 10: "Sundering Shield",
                          11: "Shield Throw", 12: "Iron Wolf's Arrival",
                          13: "Consecrated Shield", 14: "Bastion", 15: "Iron Wolf's Virtue",
                          16: "Inspiration", 17: "Raheir's Aegis", 18: "Draw Fire"}),
}


def is_paste(data):
    return isinstance(data, dict) and data.get("site") == SITE


# ---------------------------------------------------------------- text

class _Text(HTMLParser):
    """The guide's HTML as plain lines: "# " starts a heading, "• " a bullet."""

    BLOCK = {"p", "div", "h1", "h2", "h3", "h4", "h5", "li", "ul", "ol", "blockquote", "tr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self.line, self.lists = [], "", []

    def _end(self):
        if self.line.strip():
            self.lines.append(self.line.rstrip())
        self.line = ""

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self._end()
        elif tag in ("ul", "ol"):
            self._end()
            self.lists.append([tag, 0])
        elif tag == "li":
            self._end()
            depth = max(0, len(self.lists) - 1)
            mark = "• "
            if self.lists and self.lists[-1][0] == "ol":
                self.lists[-1][1] += 1
                mark = f"{self.lists[-1][1]}. "
            self.line = "    " * depth + mark
        elif tag in self.BLOCK and self.lists:
            pass  # a paragraph inside a list item stays on the item's line
        elif tag in self.BLOCK:
            self._end()
            if tag in ("h1", "h2", "h3", "h4", "h5"):
                self.line = "# "

    def handle_endtag(self, tag):
        if tag in ("ul", "ol"):
            self._end()
            if self.lists:
                self.lists.pop()
            if not self.lists:
                self.lines.append("")
        elif tag == "li":
            self._end()
        elif tag in self.BLOCK and not self.lists:
            self._end()
            self.lines.append("")

    def handle_data(self, data):
        self.line += re.sub(r"\s+", " ", data) if self.line.strip() else data.lstrip()


def html_text(value):
    """HTML (or a list of strings) as the app's plain text."""
    if isinstance(value, list):
        return "\n".join("• " + html_text(v) for v in value if html_text(v))
    if isinstance(value, dict):
        value = value.get("html") or value.get("text") or value.get("content") or ""
    if not isinstance(value, str) or not value.strip():
        return ""
    if "<" not in value:
        return html.unescape(value).strip()
    parser = _Text()
    parser.feed(value)
    parser.close()
    parser._end()
    text = "\n".join(line.rstrip() for line in parser.lines)
    text = text.replace("# \n", "").replace("\u00a0", " ")
    text = re.sub(r"(^|[\s(/])@(?=\w)", r"\1", text)  # "@Blizzard": a skill or item named in the text
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def game_text(text):
    """Game text with its colour tags and number placeholders taken out."""
    text = re.sub(r"\{/?[a-z_]+(?::[^}]*)?\}", "", text or "")
    text = re.sub(r"\[([^\]|]*)\|[^\]]*\|\]", r"\1", text)
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"\n\s*Current [^\n]*:\s*$", "", text.strip())
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def slugify(text):
    text = (text or "").casefold().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def norm(ident):
    """item-2510-helm-... -> item-helm-... (the page looks names up without the number)."""
    return re.sub(r"^(item|aspect)-\d+-", r"\1-", ident or "")


# ---------------------------------------------------------------- gear

def slot_name(key, taken, kind="", barbarian=False):
    """The app's slot for the site's slot key. kind is the item type (Two-Handed Mace)."""
    key, kind = (key or "").casefold(), (kind or "").casefold()
    if key in ("helm", "chest", "gloves", "pants", "boots", "amulet", "ring1", "ring2"):
        return key
    if "ranged" in key or kind.endswith("bow"):
        return "ranged"
    if key.startswith("offhand"):
        return "weapon2"
    if key == "mainhand":
        return "weapon1"
    if barbarian and ("two" in key or "two-handed" in kind or kind == "polearm"
                      or key == "weapon"):
        bludgeon = "mace" in kind or "hammer" in kind or "bludg" in key
        first = "weapon3" if bludgeon else "weapon4"
        other = "weapon4" if bludgeon else "weapon3"
        return first if first not in taken else other if other not in taken else None
    if "weapon" in key or "hand" in key:
        return next((s for s in ("weapon1", "weapon2") if s not in taken), None)
    return None


def affix_name(label):
    return re.sub(r"^to\s+", "", (label or "").strip())


def read_gear(variant, names, title, notes, barbarian=False):
    slots, kinds = {}, {}
    affixes, items = names.get("affixes") or {}, names.get("items") or {}
    for raw in variant.get("gear") or []:
        if not isinstance(raw, dict):
            continue
        item = items.get(norm(raw.get("itemId"))) or ["", "", ""]
        kind = item[2] if len(item) > 2 else ""
        slot = slot_name(raw.get("slot"), slots, kind, barbarian)
        if not slot:
            notes.append(f"{title}: skipped unknown slot '{raw.get('slot')}'.")
            continue
        if slot == "weapon2" and slots.get("weapon1") and TWO_HANDED.search(kinds.get(
                "weapon1", "")) and raw.get("itemId") == kinds.get("weapon1-id"):
            continue  # the site repeats a two-hander in the off hand
        stats = []
        for a in raw.get("affixes") or []:
            ident = (a or {}).get("affixId") or ""
            if not ident or a.get("tempered") or TEMPERED.match(ident):
                continue
            name = affix_name(affixes.get(ident))
            if name and name not in stats:
                stats.append(name)
        stats = stats[:4]
        if not stats:
            notes.append(f"{title}: no stats listed for {slot}.")
            continue
        rarity = (raw.get("kind") or "").casefold()
        power = (raw.get("itemName") or "").strip()
        entry = {"stats": {n: p for p, n in enumerate(stats, 1)},
                 "unique": power if rarity in ("unique", "mythic") else ""}
        if rarity == "mythic":
            entry["rarity"] = "mythic"
        elif power and rarity not in ("unique",):
            entry["aspect"] = power
        slots[slot] = entry
        kinds[slot], kinds[slot + "-id"] = kind, raw.get("itemId")
    return slots


# ---------------------------------------------------------------- skills

def read_skills(variant, names, snapshot_bar=None):
    table = {str(k): v for k, v in (names.get("skills") or {}).items()}
    actives = {}
    for ident, node in table.items():
        if node and len(node) > 2 and node[1] == "activeSkill" and node[2]:
            actives[node[2]] = ident

    def step_of(ident):
        node = table.get(ident)
        if not node or not node[0]:
            return None
        name, kind, power = node[0], node[1], node[2] if len(node) > 2 else ""
        if kind == "activeSkill":
            return {"slug": slugify(name), "type": "basic"}, name
        parent = actives.get(power) if kind == "activeSkillUpgrade" else None
        if parent and parent != ident:
            return {"slug": slugify(table[parent][0]) + "-" + slugify(name),
                    "type": "talent"}, name
        return {"slug": slugify(name), "type": "talent"}, name

    skills = variant.get("skills") or {}
    ranks = {str(k).split("-")[-1]: v for k, v in (skills.get("skills") or {}).items()
             if isinstance(v, int)}
    path = [str(p).split("-")[-1] for p in skills.get("levelingPath") or []]
    order = list(path)
    counted = {}
    for ident in path:
        counted[ident] = counted.get(ident, 0) + 1
    for ident, rank in ranks.items():  # points the path leaves out come after it
        order += [ident] * max(0, rank - counted.get(ident, 0))
    steps, label = [], {}
    for ident in order:
        found = step_of(ident)
        if found:
            steps.append(found[0])
            label[found[0]["slug"]] = found[1]
    bar = []
    for icon in variant.get("skillIcons") or snapshot_bar or []:
        icon = (icon or "").casefold()
        for power, ident in actives.items():
            if power.casefold() == icon or power.casefold().endswith("_" + icon) \
                    or slugify(table[ident][0]) == icon.replace("_", "-"):
                slug = slugify(table[ident][0])
                bar.append(slug)
                label[slug] = table[ident][0]
                break
    return {"steps": steps, "bar": bar, "names": label} if steps or bar else {}


# ---------------------------------------------------------------- talisman, mercenary

def read_talisman(variant, names):
    tal = variant.get("talisman") or {}
    items = []
    seal = tal.get("seal")
    if seal:
        item = (names.get("items") or {}).get(seal) or [seal]
        items.append({"slot": "Seal", "name": item[0], "colour": ""})
    for n, charm in enumerate(tal.get("charms") or [], 1):
        if charm:
            items.append({"slot": f"Charm {n}",
                          "name": (names.get("charms") or {}).get(charm) or charm,
                          "colour": ""})
    return {"items": items, "notes": html_text(tal.get("notes"))}


def read_mercenary(variant, fallback_notes=""):
    merc = variant.get("mercenary") or {}
    hired = (merc.get("hired") or "").casefold()
    name, tree = MERCENARIES.get(hired, (hired.title(), {}))
    picks = [tree.get(int(n), "") for n in merc.get("hiredNodes") or []
             if isinstance(n, int) or str(n).isdigit()]
    reinforcement = (merc.get("reinforcement") or "").casefold()
    trigger = merc.get("reinforcementTrigger") or ""
    return {"primary": name, "reinforcement": MERCENARIES.get(
                reinforcement, (reinforcement.title(), {}))[0],
            "skill": merc.get("reinforcementSkill") or "",
            "opportunity": trigger,
            "opportunity_skill": merc.get("reinforcementTriggerSkill") or "",
            "tree": [p for p in picks if p],
            "notes": html_text(merc.get("notes")) or fallback_notes}


def mechanic_text(variant):
    """The class mechanic the build picks (enchantments, boons ...), as a line."""
    mech = variant.get("mechanic") or {}
    picks = []
    for key in sorted(mech):
        if key == "type":
            continue
        for value in mech[key] if isinstance(mech[key], list) else [mech[key]]:
            if isinstance(value, str) and value:
                value = re.sub(r"WeaponExpertise_2H", "WeaponExpertise_Two-Handed ", value)
                value = re.sub(r"WeaponExpertise_1H", "WeaponExpertise_", value)
                words = re.sub(r"\.pow$", "", value).split("_")
                words = [w for w in words if w.casefold() not in (
                    "sorcerer", "enchantment", "active", "passive", "barbarian", "druid",
                    "necromancer", "rogue", "spiritborn", "paladin", "warlock")]
                text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", " ".join(words)).strip()
                if text and text not in picks:
                    picks.append(text)
    return ", ".join(picks)


# ---------------------------------------------------------------- paragon

def _square(slug, x, y):
    return f"{slug}-x{x + 1}-y{y + 1}"


def _index_xy(index):
    index = int(index)
    return index % SIZE, index // SIZE


def _rotate(x, y, quarters):
    """0-based board position turned clockwise by quarter turns."""
    for _ in range(quarters % 4):
        x, y = SIZE - 1 - y, x
    return x, y


def stat_value(value, template):
    if "*100" in (template or "") or (abs(value) < 1 and "%" in (template or "")):
        return value * 100, True
    return value, "%" in (template or "")


def stat_label(ident, stats):
    label, template = (stats.get(ident) or ["", ""])[:2]
    if label:
        return label
    base, _, part = ident.partition(":")
    if base == "Damage_Type_Percent_Bonus" and part in DAMAGE_TYPES:
        return f"{DAMAGE_TYPES[part]} Damage"
    if template:
        return re.sub(r"\[[^\]]*\]", "", template).strip(" +")
    words = [w for w in base.split("_") if w not in ("Percent", "Bonus", "Core")]
    return " ".join(words) or ident


def stat_line(ident, value, stats):
    template = (stats.get(ident) or ["", ""])[1] if stats.get(ident) else ""
    amount, percent = stat_value(value, template)
    number = f"{amount:.1f}".rstrip("0").rstrip(".")
    return f"+{number}{'%' if percent else ''} {stat_label(ident, stats)}"


def stat_slug(ident, value, stats):
    """A Mobalytics-style stat word for the square (gear_paragon reads its icon and text
    from it): 5-willpower, 1-5-total-armor."""
    template = (stats.get(ident) or ["", ""])[1] if stats.get(ident) else ""
    amount, _ = stat_value(value, template)
    whole, part = f"{amount:.1f}".split(".")
    number = whole if part == "0" else f"{whole}-{part}"
    return f"{number}-{slugify(stat_label(ident, stats))}"


class _Boards:
    def __init__(self, cls, data):
        self.cls = cls
        self.boards = data.get("boards") or {}
        self.nodes = data.get("nodes") or {}
        self.stats = data.get("stats") or {}
        self.on_board = {}
        for ident, node in self.nodes.items():
            board = ident.rsplit("::", 1)[0]
            self.on_board.setdefault(board, {})[ident] = node

    def slug(self, board):
        info = self.boards.get(board)
        name = info[0] if info else board.rsplit("-", 1)[-1]
        return f"{self.cls}-{name}"

    def entry(self):
        for board, info in self.boards.items():
            if len(info) > 2 and info[2] and board in self.on_board:
                return board
        return next((b for b in self.on_board if b.endswith("-00")), None)

    def is_start(self, ident, node):
        return ident.rsplit("::", 1)[0] == self.entry() and (
            "start" in (node[4] or "").casefold() or (node[0], node[1]) == (10, 20))


def _place(slots, start):
    """Board -> (row, column, quarter turns), from the gates each board hangs on."""
    placed = {start: (0, 0, 0)}
    for slot in slots:
        if not isinstance(slot, dict) or not slot.get("boardId"):
            continue
        parent_gate = slot.get("parentGateId") or ""
        parent = parent_gate.rsplit("::", 1)[0]
        if parent not in placed or "::" not in parent_gate:
            continue
        row, column, _ = placed[parent]
        x, y = _index_xy(parent_gate.rsplit("::", 1)[1])  # already as the board shows
        step = (-1, 0) if y == 0 else (1, 0) if y == SIZE - 1 else \
            (0, -1) if x == 0 else (0, 1) if x == SIZE - 1 else (0, 0)
        placed[slot["boardId"]] = (row + step[0], column + step[1],
                                   int(slot.get("rotation") or 0) % 4)
    return placed


def _entry(slot):
    """Where a board is entered, on the board as stored (before its turn). The site gives
    the gate as the board shows once turned, and turns clockwise (checked against real
    builds: the path always starts next to this gate)."""
    gate = (slot or {}).get("selfGateId") or ""
    if "::" not in gate:
        return None
    x, y = _index_xy(gate.rsplit("::", 1)[1])
    quarters = int(slot.get("rotation") or 0) % 4
    return _rotate(x, y, (4 - quarters) % 4)


def _path(active, boards, order, entries):
    """The lit squares in a sensible buying order: board by board in the order they are
    attached, walking out from where each board is entered."""
    lit = {i for i in active if i in boards.nodes}
    out = []
    for board in order:
        pos = {(boards.nodes[i][0], boards.nodes[i][1]): i for i in lit
               if i.rsplit("::", 1)[0] == board}
        if not pos:
            continue
        seen, queue = set(), deque()
        x, y = entries.get(board) or (10, SIZE - 1)
        queue.extend(q for q in ((x, y), (x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1))
                     if q in pos)
        while len(seen) < len(pos):
            if not queue:  # a part not joined to the rest: carry on from it
                queue.append(min((p for p in pos if p not in seen),
                                 key=lambda p: abs(p[0] - x) + abs(p[1] - y)))
            p = queue.popleft()
            if p in seen:
                continue
            seen.add(p)
            out.append(pos[p])
            for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
                q = (p[0] + dx, p[1] + dy)
                if q in pos and q not in seen:
                    queue.append(q)
    return out


def read_paragon(variant, boards):
    p = variant.get("paragon") or {}
    active = [str(a) for a in p.get("activeNodes") or []]
    start = boards.entry()
    if not start or not (len(active) > 1 or p.get("slots")):
        return {}  # nothing past the start square: paragon isn't used yet
    placed = _place(p.get("slots") or [], start)
    order = [start] + [s["boardId"] for s in p.get("slots") or []
                       if isinstance(s, dict) and s.get("boardId") in placed]
    glyph_of = {}
    for socket, glyph in (p.get("glyphs") or {}).items():
        glyph_of[socket.rsplit("::", 1)[0]] = glyph
    out_boards = []
    for board in order:
        row, column, quarters = placed[board]
        out_boards.append({"board": boards.slug(board), "row": row, "column": column,
                           "rotation": quarters * 90,
                           "glyph": slugify(boards.glyph_names.get(glyph_of.get(board), "")),
                           "glyph_level": None})
    nodes, keys = [], []
    entries = {s["boardId"]: _entry(s) for s in p.get("slots") or []
               if isinstance(s, dict) and s.get("boardId") and _entry(s)}
    for ident in _path(active, boards, order, entries):
        node = boards.nodes[ident]
        if node[2] == "gate" or boards.is_start(ident, node):
            continue
        square = _square(boards.slug(ident.rsplit("::", 1)[0]), node[0], node[1])
        nodes.append(square)
        if node[2] in ("rare", "legendary"):  # no key list on the site: its picked ones
            keys.append(square)
    return {"boards": out_boards, "nodes": nodes, "keys": keys}


def paragon_page(boards, variant):
    """Every square of the boards the build uses, and the rare and legendary hover
    cards, shaped like gear_paragon.read_page."""
    layouts, tips = {}, {}
    p = (variant or {}).get("paragon") or {}
    active = {str(a) for a in p.get("activeNodes") or []}
    have = {}
    for ident in active:
        for stat, value in (boards.nodes.get(ident) or [None] * 6)[5] or []:
            have[stat] = have.get(stat, 0) + value
    position = {b: n for n, b in enumerate([boards.entry()] + [
        s.get("boardId") for s in p.get("slots") or [] if isinstance(s, dict)])}
    for ident, node in boards.nodes.items():
        x, y, kind, rarity, label, bonuses = node[:6]
        board = ident.rsplit("::", 1)[0]
        slug = boards.slug(board)
        kind = kind if kind in ("gate", "socket", "rare", "legendary", "magic") else "normal"
        if boards.is_start(ident, node):
            stat = "starting-node"
        elif bonuses:
            stat = stat_slug(bonuses[0][0], bonuses[0][1], boards.stats)
        else:
            stat = ""
        layouts.setdefault(slug, []).append([x + 1, y + 1, stat, kind])
        square = _square(slug, x, y)
        if kind == "legendary":
            tips[square] = {"name": label, "kind": "legendary",
                            "stats": [game_text(node[8] if len(node) > 8 else "")],
                            "bonus": "", "needs": []}
        elif kind == "rare":
            lines = [stat_line(s, v, boards.stats) for s, v in bonuses]
            extra = [stat_line(bonuses[i][0], bonuses[i][1], boards.stats)
                     for i in (node[6] or []) if i < len(bonuses)]
            needs = []
            threshold = node[7] if len(node) > 7 else None
            if threshold:
                stat, value, per_board, progress = threshold
                need = int(value + per_board * position.get(board, 0))
                got = int(sum(have.get(s, 0) for s in progress or [stat]))
                needs.append((got, need, stat_label(stat, boards.stats)))
            tips[square] = {"name": label, "kind": "rare", "stats": lines,
                            "bonus": ", ".join(extra), "needs": needs}
    for squares in layouts.values():
        squares.sort(key=lambda s: (s[1], s[0]))
    return {"boards": layouts, "tips": tips, "lit": []}


# ---------------------------------------------------------------- the build

def convert(data):
    """(plan, notes) from what the button copied on an InfinityBuilds page."""
    from gear_import import CORE_STAT, ImportFailed, starting_version
    build = data.get("build") or {}
    names = data.get("names") or {}
    if not build.get("variants"):
        raise ImportFailed("No build in what was copied.")
    notes = []
    cls = (build.get("classId") or "").casefold()
    character = cls.title()
    if cls not in CORE_STAT:
        notes.append("Unknown class: check the main stat in each slot.")
    boards = _Boards(cls, data.get("paragon") or {})
    boards.glyph_names = names.get("glyphs") or {}
    guides = build.get("guides") or {}
    versions = []
    for number, variant in enumerate(build["variants"], 1):
        if not isinstance(variant, dict):
            continue
        ident = str(variant.get("id") or number)
        title = (variant.get("name") or "").strip() or (
            f"Version {number}" if len(build["variants"]) > 1 else "Main")
        slots = read_gear(variant, names, title, notes, cls == "barbarian")
        skills = read_skills(variant, names)
        if not (slots or skills):
            continue
        guide = guides.get(ident) or {}
        sections = []
        for heading, text in (("Gear", guide.get("notes")),
                              (guide.get("skillRotationTitle") or "Skill Rotation",
                               guide.get("skillRotation")),
                              ("Skill Tree", guide.get("skillTree")),
                              ("Paragon Board", guide.get("paragon"))):
            text = html_text(text)
            if text:
                sections.append({"title": heading, "text": text})
        talisman = read_talisman(variant, names)
        mercenary = read_mercenary(variant, html_text(build.get("mercenaryNotes")))
        for heading, text in (("Talisman", talisman["notes"]),
                              ("Mercenaries", mercenary["notes"]),
                              ("Class mechanic", mechanic_text(variant))):
            if text:
                sections.append({"title": heading, "text": text})
        versions.append({"id": ident, "name": title, "slots": slots, "skills": skills,
                         "notes": html_text(guide.get("guide")), "sections": sections,
                         "talisman": talisman, "mercenary": mercenary,
                         "paragon": read_paragon(variant, boards)})
    if not versions:
        raise ImportFailed("That build has no gear filled in.")
    plan = {"name": (build.get("title") or "Imported build").strip(),
            "source": (data.get("link") or "").split("?")[0].split("#")[0],
            "class": character, "season": f"Season {build['season']}"
            if build.get("season") else "", "active": starting_version(versions),
            "versions": versions}
    sections = []
    for heading, key in (("Build Overview", "description"), ("Overview", "overview"),
                         ("Strengths", "strengths"), ("Weaknesses", "weaknesses"),
                         ("How it plays", "howItPlays"), ("How it works", "howItWorks"),
                         ("Changelog", "changelog")):
        text = html_text(build.get(key))
        if text:
            sections.append({"title": heading, "text": text})
    plan["guide"] = sections
    with_paragon = [v for v in build["variants"] if isinstance(v, dict)
                    and ((v.get("paragon") or {}).get("slots")
                         or len((v.get("paragon") or {}).get("activeNodes") or []) > 1)]
    if boards.nodes:
        busiest = max(with_paragon or build["variants"], key=lambda v: len(
            ((v or {}).get("paragon") or {}).get("activeNodes") or []))
        plan["paragon_page"] = paragon_page(boards, busiest)
    elif with_paragon:
        notes.append("The paragon squares weren't copied, so the Paragon tab only has the "
                     "path. Click the button on the build again and paste again.")
    return plan, notes
