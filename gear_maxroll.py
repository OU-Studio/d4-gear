"""Turn what the browser button copied from a Maxroll build guide into a saved build.

The button (tools/browser_button_mx.js) copies the planner build the guide page holds,
plus the names it uses from the game data file Maxroll's own tools load (items, affix
wording, skills, paragon squares, glyphs, mercenaries). This makes the same plan
gear_import.convert makes from Mobalytics, so the rest of the app doesn't care where a
build came from.
"""
import re
from collections import deque

from gear_infinity import _rotate, _square, game_text, mechanic_text, slugify
from gear_paragon import SIZE

SITE = "maxroll"
CLASSES = ["sorcerer", "druid", "barbarian", "rogue", "necromancer", "spiritborn",
           "paladin", "warlock"]  # the order of the game data's class filters
RESOURCE = {"barbarian": "Fury", "sorcerer": "Mana", "rogue": "Energy", "druid": "Spirit",
            "necromancer": "Essence", "spiritborn": "Vigor", "paladin": "Faith"}
ARMOUR = {"helm": "helm", "chestarmor": "chest", "gloves": "gloves", "legs": "pants",
          "boots": "boots", "amulet": "amulet"}
OFF_HAND = re.compile(r"shield|focus|totem|offhand", re.I)
RANGED = re.compile(r"bow|crossbow", re.I)
TWO_HANDED = re.compile(r"2h|polearm|staff|glaive|quarterstaff|scythe", re.I)
BLUDGEON = re.compile(r"mace|hammer|club|flail", re.I)
UNIQUE, MYTHIC = 2, 4  # the game data's magicType
SECTIONS = (("equipment", "Gear"), ("skills", "Skill Tree"), ("paragon", "Paragon Board"),
            ("talisman", "Talisman"), ("mercenary", "Mercenaries"),
            ("warPlans", "War Plans"))
RARITY = {0: "normal", 1: "magic", 2: "magic", 3: "rare", 4: "legendary"}


def is_paste(data):
    return isinstance(data, dict) and data.get("site") == SITE


# ---------------------------------------------------------------- text

def plain(template):
    """Game text with its tags, numbers and placeholders taken out:
    '+[{value}*100|1%|] Critical Strike Chance' -> 'Critical Strike Chance'."""
    text = re.sub(r"\|\d+([^:|;]*):([^;]*);", r"\2", template or "")  # |4Charge:Charges;
    text = re.sub(r"\{/?(?:c|u|b|i)(?:_[a-z]+)?\}", "", text)
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\{value\d?\}", "", text)
    text = re.sub(r"\s+", " ", text).strip(" +x")
    return re.sub(r"^to\s+", "", text).strip()


def _words(camel):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", camel)


def affix_name(entry, cls):
    """The stat's name as the game shows it on a tooltip, or "" for a unique's own power
    and anything without wording."""
    if not entry or len(entry) < 2:
        return ""
    key, parts = entry[0], entry[1] or []
    if not parts:
        return ""
    attr, template = (parts[0] + ["", ""])[:2]
    if not template or attr.startswith("Affix_Value"):
        return ""
    if "{value1}" in template:  # a skill tag the data file doesn't name: from the key
        found = re.search(r"Category_([A-Za-z]+)", key)
        template = template.replace("{value1}", _words(found.group(1)) if found else "")
    name = plain(template)
    if name == "Maximum Resource" and RESOURCE.get(cls):
        name = f"Maximum {RESOURCE[cls]}"
    return name


def rich_text(value):
    """Maxroll's formatted notes (the same editor as Mobalytics) as plain lines."""
    from gear_import import rich_text as text
    return text(value)


# ---------------------------------------------------------------- gear

def slot_name(number, kind, taken, barbarian=False):
    """The app's slot for a Maxroll item: by its type, and the planner's slot number
    to tell the two rings and the two one-handers apart."""
    kind_key = (kind or "").casefold()
    if kind_key in ARMOUR:
        return ARMOUR[kind_key]
    if kind_key == "ring":
        first = "ring1" if str(number) != "17" else "ring2"
        other = "ring2" if first == "ring1" else "ring1"
        return first if first not in taken else other if other not in taken else None
    if kind_key in ("charm", "horadricseal"):
        return None
    if RANGED.search(kind or "") and not barbarian:
        return "ranged" if "ranged" not in taken else None
    if OFF_HAND.search(kind or ""):
        return "weapon2" if "weapon2" not in taken else None
    if barbarian and TWO_HANDED.search(kind or ""):
        first = "weapon3" if BLUDGEON.search(kind or "") else "weapon4"
        other = "weapon4" if first == "weapon3" else "weapon3"
        return first if first not in taken else other if other not in taken else None
    order = ("weapon2", "weapon1") if str(number) == "12" else ("weapon1", "weapon2")
    return next((s for s in order if s not in taken), None)


def read_gear(profile, build, names, cls, title, notes):
    items, info = build.get("items") or {}, names.get("items") or {}
    affixes, aspects = names.get("affixes") or {}, names.get("aspects") or {}
    slots = {}
    for number in sorted(profile.get("items") or {}, key=lambda n: int(n)):
        item = items.get(str(profile["items"][number])) or {}
        name, kind, magic = (info.get(item.get("id")) or ["", "", -1])[:3]
        slot = slot_name(number, kind, slots, cls == "barbarian")
        if not slot:
            continue
        stats = []
        for affix in item.get("explicits") or []:
            stat = affix_name(affixes.get(str((affix or {}).get("nid"))), cls)
            if stat and stat not in stats:
                stats.append(stat)
        stats = stats[:4]
        if not stats:
            notes.append(f"{title}: no stats listed for {slot}.")
            continue
        entry = {"stats": {n: p for p, n in enumerate(stats, 1)},
                 "unique": name if magic in (UNIQUE, MYTHIC) else ""}
        if magic == MYTHIC:
            entry["rarity"] = "mythic"
        elif magic not in (UNIQUE,):
            power = next((aspects[str(a.get("nid"))][1] for a in item.get("aspects") or []
                          if str((a or {}).get("nid")) in aspects), "")
            if power:
                entry["aspect"] = re.sub(r"\s+", " ", power).strip()
        slots[slot] = entry
    return slots


def read_talisman(profile, build, names, notes=""):
    items, info = build.get("items") or {}, names.get("items") or {}
    out, charms = [], 0
    for number in sorted(profile.get("items") or {}, key=lambda n: int(n)):
        item = items.get(str(profile["items"][number])) or {}
        name, kind = (info.get(item.get("id")) or ["", ""])[:2]
        if kind == "HoradricSeal":
            out.insert(0, {"slot": "Seal", "name": name, "colour": ""})
        elif kind == "Charm" and name and name != "Charm":  # "Charm": any charm will do
            charms += 1
            out.append({"slot": f"Charm {charms}", "name": name, "colour": ""})
    return {"items": out, "notes": notes}


# ---------------------------------------------------------------- skills

def read_skills(profile, names):
    table = names.get("skills") or {}
    steps_data = (profile.get("skillTree") or {}).get("steps") or []
    order = (steps_data[-1].get("data") or []) if steps_data else []
    steps, label = [], {}
    for ident in order:
        node = table.get(str(ident))
        if not node or not node[1]:
            continue
        kind, skill, mod = node[0], node[1], node[2]
        if kind == 0:
            step = {"slug": slugify(skill), "type": "basic"}
            label[step["slug"]] = skill
        elif mod:
            step = {"slug": slugify(skill) + "-" + slugify(mod), "type": "talent"}
            label[step["slug"]] = mod
        else:
            step = {"slug": slugify(skill), "type": "talent"}
            label[step["slug"]] = skill
        steps.append(step)
    bar = []
    for power in profile.get("skillBar") or []:
        name = (names.get("bar") or {}).get(power or "")
        if name:
            bar.append(slugify(name))
            label[slugify(name)] = name
    return {"steps": steps, "bar": bar, "names": label} if steps or bar else {}


def read_mercenary(profile, names, notes=""):
    merc = profile.get("mercenary") or {}
    if not merc.get("id"):
        return {"primary": "", "reinforcement": "", "skill": "", "opportunity": "",
                "opportunity_skill": "", "tree": [], "notes": notes}
    hired = names.get("mercenaries") or {}
    table = names.get("merc") or {}
    tree = [table.get(f"{merc['id']}:{n}", "") for n in merc.get("tree") or []]
    support = merc.get("supportSkills") or []
    return {"primary": hired.get(merc["id"], ""),
            "reinforcement": hired.get(merc.get("support") or "", ""),
            "skill": table.get(support[0], "") if support else "",
            "opportunity": "", "opportunity_skill": "",
            "tree": [t for t in tree if t], "notes": notes}


# ---------------------------------------------------------------- paragon

def _amount(template, value):
    """(number as shown, is a percent) for a paragon stat."""
    if value is None:
        return None, False
    percent = "%" in (template or "")
    if "*100" in (template or ""):
        value *= 100
    return value, percent


def stat_line(template, value):
    amount, percent = _amount(template, value)
    if amount is None:
        return plain(template)
    number = f"{amount:.1f}".rstrip("0").rstrip(".")
    return f"+{number}{'%' if percent else ''} {plain(template)}"


def stat_slug(template, value):
    """5-strength, 7-5-damage-over-time: the stat word gear_paragon reads."""
    amount, _ = _amount(template, value)
    if amount is None:
        return slugify(plain(template))
    whole, part = f"{amount:.1f}".split(".")
    return f"{whole if part == '0' else whole + '-' + part}-{slugify(plain(template))}"


class _Boards:
    def __init__(self, cls, data):
        self.cls = cls
        self.boards = data.get("boards") or {}
        self.nodes = data.get("nodes") or {}
        self.thresholds = data.get("thresholds") or {}

    def slug(self, board):
        info = self.boards.get(board)
        return f"{self.cls}-{slugify(info[0] if info else board)}"

    def key(self, board, index):
        info = self.boards.get(board)
        return (info[2] if info else {}).get(str(index), "")

    def node(self, board, index):
        return self.nodes.get(self.key(board, index)) or ["", 0, [], [], "", 0, []]

    def kind(self, board, index):
        key = self.key(board, index)
        node = self.node(board, index)
        if key == "Generic_Gate":
            return "gate"
        if (len(node) > 5 and node[5]) or "Socket" in key:
            return "socket"
        return RARITY.get(node[1], "normal")

    def is_start(self, board, index):
        return self.key(board, index).startswith("StartNode")

    def threshold(self, node):
        """(attribute, formula) of the rare square's requirement for this class."""
        found = None
        for name in node[3] if len(node) > 3 else []:
            entry = self.thresholds.get(name)
            if not entry:
                continue
            allowed = entry[2] if len(entry) > 2 else []
            index = CLASSES.index(self.cls) if self.cls in CLASSES else -1
            if not allowed or (0 <= index < len(allowed) and allowed[index]):
                return entry[0], entry[1]
            found = found or (entry[0], entry[1])
        return found


def _xy(index):
    index = int(index)
    return index % SIZE, index // SIZE


def _side(x, y):
    """Which way a gate square faces on the board as shown: (dx, dy) in board places."""
    if y == 0:
        return 0, -1
    if y == SIZE - 1:
        return 0, 1
    if x == 0:
        return -1, 0
    if x == SIZE - 1:
        return 1, 0
    return None


def _entries(final, boards):
    """Board id -> where it is entered (x, y on the board as stored): the lit gate that
    faces a board placed before it, or the start square on the first board."""
    out, placed = {}, set()
    for board in final:
        bid, pos = board.get("id"), board.get("position") or {}
        here = (pos.get("x") or 0, pos.get("y") or 0)
        quarters = int(board.get("rotation") or 0) % 4
        lit = [int(i) for i in board.get("nodes") or {}]
        layout = (boards.boards.get(bid) or ["", 0, {}])[2]
        start = next((int(i) for i in layout if boards.is_start(bid, i)), None)
        if start is not None:
            out[bid] = _xy(start)
        else:
            gates = [i for i in lit if boards.kind(bid, i) == "gate"]
            for index in gates:
                x, y = _xy(index)
                side = _side(*_rotate(x, y, quarters))
                if side and (here[0] + side[0], here[1] + side[1]) in placed:
                    out[bid] = (x, y)
                    break
            else:
                if gates:
                    out[bid] = _xy(gates[0])
        placed.add(here)
    return out


def _walk(lit, start):
    """Squares (x, y) of one board in buying order: out from start, nearest first."""
    pos = set(lit)
    seen, queue, out = set(), deque(), []
    x, y = start or (10, SIZE - 1)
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
        out.append(p)
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            q = (p[0] + dx, p[1] + dy)
            if q in pos and q not in seen:
                queue.append(q)
    return out


def read_paragon(profile, boards, glyph_names):
    steps = [s for s in (profile.get("paragon") or {}).get("steps") or []
             if isinstance(s, dict) and (s.get("data") or {}).get("boards")]
    if not steps:
        return {}
    final = [b for b in steps[-1]["data"]["boards"] if isinstance(b, dict) and b.get("id")]
    lit_total = sum(len(b.get("nodes") or {}) for b in final)
    if lit_total <= 1:
        return {}  # nothing past the start square: paragon isn't used yet
    out_boards = []
    for board in final:
        pos = board.get("position") or {}
        out_boards.append({"board": boards.slug(board["id"]), "row": pos.get("y") or 0,
                           "column": pos.get("x") or 0,
                           "rotation": (int(board.get("rotation") or 0) % 4) * 90,
                           "glyph": slugify(glyph_names.get(board.get("glyph") or "", "")),
                           "glyph_level": board.get("glyphLevel")})
    entries = _entries(final, boards)
    done, nodes, keys = set(), [], []
    for step in steps:  # each step adds squares: earlier steps are bought first
        for board in step["data"]["boards"]:
            if not isinstance(board, dict) or not board.get("id"):
                continue
            bid = board["id"]
            new = [_xy(i) for i in board.get("nodes") or {} if (bid, int(i)) not in done]
            for x, y in _walk(new, entries.get(bid)):
                index = y * SIZE + x
                done.add((bid, index))
                kind = boards.kind(bid, index)
                if kind == "gate" or boards.is_start(bid, index):
                    continue
                square = _square(boards.slug(bid), x, y)
                nodes.append(square)
                if kind in ("rare", "legendary"):
                    keys.append(square)
    return {"boards": out_boards, "nodes": nodes, "keys": keys}


def _need(formula, index):
    try:
        return int(eval(formula, {"__builtins__": {}},  # numbers and one name only
                        {"ParagonBoardEquipIndex": index}))
    except Exception:
        return 0


def paragon_page(boards, profile):
    """Every square of the boards the build uses, and the rare and legendary hover
    cards, shaped like gear_paragon.read_page."""
    layouts, tips = {}, {}
    steps = [s for s in (profile or {}).get("paragon", {}).get("steps") or []
             if isinstance(s, dict) and (s.get("data") or {}).get("boards")]
    final = steps[-1]["data"]["boards"] if steps else []
    position = {b.get("id"): n for n, b in enumerate(final) if isinstance(b, dict)}
    have = {}
    for board in final:
        for index in board.get("nodes") or {}:
            for template, value in boards.node(board["id"], index)[2] or []:
                if value is not None and "*100" not in (template or ""):
                    name = plain(template)
                    have[name] = have.get(name, 0) + value
    for bid, info in boards.boards.items():
        slug = boards.slug(bid)
        for index in info[2]:
            x, y = _xy(index)
            node = boards.node(bid, index)
            kind = boards.kind(bid, index)
            stats = node[2] or []
            if boards.is_start(bid, index):
                stat = "starting-node"
            elif kind in ("normal", "magic") and stats:
                stat = stat_slug(*stats[0])
            else:
                stat = ""
            layouts.setdefault(slug, []).append([x + 1, y + 1, stat, kind])
            square = _square(slug, x, y)
            if kind == "legendary":
                tips[square] = {"name": node[0], "kind": "legendary",
                                "stats": [game_text(node[4])], "bonus": "", "needs": []}
            elif kind == "rare":
                bonus = node[6] if len(node) > 6 and node[6] else [0]
                needs = []
                threshold = boards.threshold(node)
                if threshold:
                    label = plain(threshold[0])
                    needs.append((int(have.get(label, 0)),
                                  _need(threshold[1], position.get(bid, 0)), label))
                tips[square] = {"name": node[0], "kind": "rare",
                                "stats": [stat_line(*s) for s in stats],
                                "bonus": ", ".join(stat_line(*stats[i]) for i in bonus
                                                   if i < len(stats)) if needs else "",
                                "needs": needs}
    for squares in layouts.values():
        squares.sort(key=lambda s: (s[1], s[0]))
    return {"boards": layouts, "tips": tips, "lit": []}


# ---------------------------------------------------------------- the build

def guide_sections(build):
    sections = []
    notes = build.get("globalNotes") or {}
    for key, heading in (("intro", "Overview"), ("summary", "Summary")):
        text = rich_text(notes.get(key))
        if text:
            sections.append({"title": heading, "text": text})
    for key in notes:
        if key not in ("intro", "summary"):
            text = rich_text(notes[key])
            if text:
                sections.append({"title": _words(key).title(), "text": text})
    for key, entries in (build.get("noteLists") or {}).items():
        parts = []
        for entry in entries or []:
            text = rich_text((entry or {}).get("text"))
            title = ((entry or {}).get("title") or "").strip()
            if text or title:
                parts.append((f"# {title}\n" if title else "") + text)
        if parts:
            sections.append({"title": "FAQ" if key.casefold() == "faq" else
                             _words(key).title(), "text": "\n\n".join(parts).strip()})
    return sections


def convert(data):
    """(plan, notes) from what the button copied on a Maxroll guide."""
    from gear_import import CORE_STAT, ImportFailed, starting_version
    build = data.get("build") or {}
    names = data.get("names") or {}
    profiles = build.get("profiles") or []
    if not profiles:
        raise ImportFailed("No build in what was copied.")
    notes = []
    cls = (build.get("class") or "").casefold()
    if cls not in CORE_STAT:
        notes.append("Unknown class: check the main stat in each slot.")
    boards = _Boards(cls, data.get("paragon") or {})
    glyphs = names.get("glyphs") or {}
    versions, shown = [], []
    for number, profile in enumerate(profiles):
        if not isinstance(profile, dict) or profile.get("hidden"):
            continue
        title = (profile.get("name") or "").strip() or f"Version {number + 1}"
        slots = read_gear(profile, build, names, cls, title, notes)
        skills = read_skills(profile, names)
        if not (slots or skills):
            continue
        widget = profile.get("widgetNotes") or {}
        sections = []
        for key, heading in SECTIONS:
            text = rich_text(widget.get(key))
            if text:
                sections.append({"title": heading, "text": text})
        mechanic = mechanic_text({"mechanic": {"technique": profile.get("technique") or ""}})
        if mechanic:
            sections.append({"title": "Class mechanic", "text": mechanic})
        versions.append({"id": str(number), "name": title, "slots": slots,
                         "skills": skills, "notes": "", "sections": sections,
                         "talisman": read_talisman(profile, build, names,
                                                   rich_text(widget.get("talisman"))),
                         "mercenary": read_mercenary(profile, names,
                                                     rich_text(widget.get("mercenary"))),
                         "paragon": read_paragon(profile, boards, glyphs)})
        shown.append(profile)
    if not versions:
        raise ImportFailed("That build has no gear filled in.")
    plan = {"name": (build.get("name") or "Imported build").strip(),
            "source": (data.get("link") or "").split("?")[0].split("#")[0],
            "class": cls.title(),
            "season": f"Season {build['season']}" if build.get("season") else "",
            "active": starting_version(versions),
            "versions": versions, "guide": guide_sections(build)}
    with_paragon = [p for p in shown if read_paragon(p, boards, glyphs)]
    if boards.nodes and with_paragon:
        busiest = max(with_paragon, key=lambda p: sum(
            len(b.get("nodes") or {}) for b in
            (p["paragon"]["steps"][-1]["data"]["boards"])))
        plan["paragon_page"] = paragon_page(boards, busiest)
    return plan, notes
