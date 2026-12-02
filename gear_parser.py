"""Turn a D4ME tts_log.txt into items.  Usage: python gear_parser.py tts_log.txt

GA rule (inferred from real logs, needs in-game confirmation): with Advanced
Tooltip Information on, a normal affix shows a [min - max] range and a Greater
Affix does not.
"""
import html
import re
import sys
from dataclasses import dataclass

from gear_engine import Affix, Item

LINE = re.compile(r"^\[[^\]]+\] \[(?:speech|braille)\] ?(.*)$")
# "Horadric Legendary Pants": Horadric items put "Horadric" before the rarity.
RARITY = re.compile(r"^(?:Horadric )?(Ancestral )?(Common|Magic|Rare|Legendary|Mythic Unique|Unique|Mythic) (.+)$")
AFFIX = re.compile(r"^[+x]?\[?[\d,.]+%?\s+(?:to )?(.+?)(\s+\+?\[[^\]]*\]%?(?:\[[x+]\])?)?$")
COMPARED = re.compile(r"\s+\([+-][\d,.]+%?\)$")
TEMPERS = re.compile(r"Tempers: (\d+)/(\d+)")
SLOTS = {"Helm": "helm", "Chest Armor": "chest", "Gloves": "gloves", "Pants": "pants",
         "Boots": "boots", "Amulet": "amulet", "Ring": "ring"}
KIND = re.compile(r"^[A-Z][A-Za-z'-]*(?: [A-Za-z'-]+){0,2}(?: \([A-Za-z]+\))?$")  # "Pants", "Chest Armor"
SKIPPED = re.compile(r"(?:^|\s)(?:Charm|Horadric Seal)$")  # "Set Charm", "Legendary Horadric Seal"
MAX_BASE_AFFIXES = 4  # later lines are treated as temper / transfigure / socket


@dataclass
class Scanned:
    item: Item
    equipped: bool
    ancestral: bool
    item_power: int
    max_tempers: int = 0
    label: str = ""                # equipped slot heading, e.g. "Off-Hand"
    stat_lines: tuple = ()         # every stat line with its values, as read
    kind: str = ""                 # e.g. "Dagger", "Bow", "Helm"
    bound: bool = False            # "Account Bound": can't be traded


LABELS = {"Head", "Torso", "Hands", "Legs", "Feet", "Ranged", "Neck", "Ring",
          "Main Hand", "Off-Hand"}


def clean(raw):
    """Text of one log line, or None if it isn't a log line."""
    m = LINE.match(raw.rstrip("\r\n"))
    return html.unescape(m.group(1)).strip() if m else None


def read_lines(path):
    out = []
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            text = clean(raw)
            if text is not None:
                out.append(text)
    return out


def _head(lines, i):
    """(ancestral, rarity, kind) if lines[i] is the line above "Item Power".
    White starter gear has no rarity line: the type follows the NAME."""
    head = RARITY.match(lines[i])
    if head:
        return head.groups()
    name = re.sub(r"^\[[^\]]+\]\.\s*", "", lines[i - 1]).strip()
    if KIND.match(lines[i]) and lines[i] != lines[i].upper() and \
            name != "EQUIPPED" and name == name.upper() and re.search("[A-Z]", name):
        return None, "Common", lines[i]
    return None


def _action(lines, start):
    """"Equip" for a bag item, "Unequip" for a worn one: the line after
    "Right mouse button" in the item's own tooltip. None if not read."""
    for j in range(start, min(len(lines) - 1, start + 60)):
        if re.match(r"^[\d,]+ Item Power", lines[j + 1]) and j > start:
            return None  # the next item began
        if lines[j] == "Right mouse button":
            return lines[j + 1] if lines[j + 1] in ("Equip", "Unequip") else None
    return None


def skipped(lines):
    """True if this text is a charm or Horadric Seal tooltip (no gear in it)."""
    return any(SKIPPED.search(lines[i]) and re.match(r"^[\d,]+ Item Power", lines[i + 1])
               for i in range(len(lines) - 1))


def parse(lines):
    items = []
    for i in range(1, len(lines) - 1):
        power = re.match(r"^([\d,]+) Item Power", lines[i + 1])
        head = _head(lines, i) if power else None
        if not head:
            continue
        ancestral, rarity, kind = head
        if SKIPPED.search(lines[i]):
            continue  # charms and seals: not gear the app rates
        name = re.sub(r"^\[[^\]]+\]\.\s*", "", lines[i - 1]).strip()
        affixes, tempers, started, blank, open_block = [], 0, False, False, True
        dps, modifiable, armor, values, bound = 0.0, True, 0.0, {}, False
        stat_lines = []
        for line in lines[i + 2:]:
            line = COMPARED.sub("", line)  # comparison on: "+4 Willpower [1 - 10] (+4)"
            if line.startswith("Properties lost when equipped"):
                open_block = False  # the rest is the worn item's, not this one's
            d = re.match(r"^([\d,.]+) Damage Per Second", line)
            if d:
                dps = float(d.group(1).replace(",", ""))
            own = re.match(r"^([\d,]+) Armor\b", line)
            if own and not armor and not started:
                armor = float(own.group(1).replace(",", ""))
            if "Account Bound" in line:
                bound = True
            if line == "Unmodifiable":
                modifiable = False
            if line.startswith(("Requires Level", "Sell Value")) or RARITY.match(line):
                open_block = False
            t = TEMPERS.search(line)
            if t:
                tempers = int(t.group(2))
            if line.startswith(("Sell Value", "Durability", "Tempers")):
                if t or line.startswith("Durability"):
                    break
                continue
            if not open_block:
                if line == "Right mouse button":
                    break
                continue
            if not line:
                blank = True
                continue
            if "Damage per Hit" in line or "Attacks per Second" in line:
                blank = False
                continue
            if started and not blank:
                open_block = False
                continue
            m = AFFIX.match(line) if blank else None
            if m:
                started = True
                stat = m.group(1).strip()
                stat_lines.append(line)
                amount = re.match(r"^[+x]?([\d,]*\.?\d+)", line)
                if amount:
                    values[stat] = values.get(stat, 0) + float(amount.group(1).replace(",", ""))
                if len(affixes) < MAX_BASE_AFFIXES:
                    affixes.append(Affix(stat, ga=m.group(2) is None))
            blank = False
        slot = SLOTS.get(kind) or ("ranged" if kind.lower().endswith("bow") else "weapon")
        # The worn heading alone isn't enough: trust what right click would do.
        action = _action(lines, i + 2)
        headed = i >= 2 and lines[i - 2] == "EQUIPPED"
        equipped = action == "Unequip" or (headed and action is None)
        label = next((x for x in reversed(lines[max(0, i - 5):max(0, i - 2)]) if x in LABELS), "")
        power_value = int(power.group(1).replace(",", ""))
        items.append(Scanned(Item(slot, affixes, "mythic" if "Mythic" in rarity else rarity.lower(),
                                  name, modifiable, dps, power_value, armor, values, kind),
                             equipped, bool(ancestral),
                             int(power.group(1).replace(",", "")), tempers,
                             label if equipped and headed else "", tuple(stat_lines), kind, bound))
    return items


def unique_items(items):
    """Hovering twice logs twice: keep the latest reading of each item."""
    seen = {}
    for s in items:
        key = (s.item.name, s.item.slot, s.item_power, tuple((a.name, a.ga) for a in s.item.affixes))
        seen[key] = s
    return list(seen.values())


if __name__ == "__main__":
    for s in unique_items(parse(read_lines(sys.argv[1]))):
        stats = ", ".join(a.name + ("*" if a.ga else "") for a in s.item.affixes)
        extra = (f" | {s.item.dps:,.0f} DPS" if s.item.dps else "") + ("" if s.item.modifiable else " | unmodifiable")
        print(f"{'EQUIPPED ' if s.equipped else 'bag      '}{s.item.rarity:9} {s.item.slot:7} "
              f"{s.item.name} | {stats} | tempers {s.max_tempers}{extra}")
