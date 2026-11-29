"""Diablo 4 gear scoring. Standard library only.

Try it:  python gear_engine.py "1*2*XX" "1234" "1*X3*X"
"""
import itertools
import json
import re
import sys
from dataclasses import dataclass, field

# Settings: tune these after in-game testing. GA = normal x 1.25.
NORMAL = {1: 40, 2: 28, 3: 8, 4: 4}
GA_MULTIPLIER = 1.25
GA_ON_UNWANTED = 2
ENCHANT_ONLY = {"unique", "mythic"}  # one enchant; no Cube add/remove/reroll
CRAFTABLE_RATINGS = {"Great", "Good", "Long shot"}
WHITE = "White item: replace it"  # Common starter gear: no affixes, can't be crafted


@dataclass
class Affix:
    name: str
    ga: bool = False
    enchanted: bool = False        # blue arrows: the only enchantable line


@dataclass
class Item:
    slot: str                      # "helm", "ring", "weapon" ...
    affixes: list = field(default_factory=list)
    rarity: str = "legendary"
    name: str = ""
    modifiable: bool = True        # False for "Unmodifiable" items
    dps: float = 0                 # weapons
    item_power: int = 0
    armor: float = 0               # the item's own armour (armour pieces)
    values: dict = field(default_factory=dict)  # stat name -> amount rolled
    kind: str = ""                 # item type as read, e.g. "Mace", "Totem"


@dataclass
class SlotTarget:
    stats: dict                    # affix name -> priority 1-4
    unique: str = ""               # required Unique/Mythic name, if any
    equivalents: dict = field(default_factory=dict)  # item stat -> wanted stat
    aspect: str = ""               # the legendary aspect the build puts here, if known
    rarity: str = ""               # "mythic" when the build's unique is a mythic

    def wanted(self, name):
        """The build's name for a stat (interchangeable stats count in full)."""
        names = {n.casefold(): n for n in self.stats}
        if name.casefold() in names:
            return names[name.casefold()]
        same = {a.casefold(): b for a, b in self.equivalents.items()}
        other = same.get(name.casefold(), name)
        return names.get(other.casefold(), name)

    def __post_init__(self):
        if not 1 <= len(self.stats) <= 4:
            raise ValueError("A slot needs 1 to 4 wanted stats")
        if any(p not in NORMAL for p in self.stats.values()):
            raise ValueError("Priority must be 1, 2, 3 or 4")


@dataclass
class Build:
    name: str
    slots: dict                    # "ring1" -> SlotTarget


@dataclass
class Craft:
    to_roll: int
    rating: str
    best: float                    # score if every missing stat lands, no new GA


@dataclass
class Fit:
    """A use for an item in a build or version that isn't the one in use."""
    build: str
    slot: str
    score: float
    craft: Craft
    worn: float                    # what the worn item scores under that build


@dataclass
class Result:
    verdict: str                   # Equip, Craft, Keep, Trash
    score: float
    craft: Craft
    slot: str = ""                 # slot it was compared against
    reason: str = ""
    also: list = field(default_factory=list)


def load_build(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    same = data.get("equivalents", {})
    return Build(data["name"], {k: SlotTarget(**v, equivalents=same)
                                for k, v in data["slots"].items()})


OFF_HAND = {"Totem", "Focus", "Shield"}  # can only be held in the off hand
TWO_HANDED = {"Polearm", "Staff", "Glaive", "Quarterstaff"}  # and every "Two-Handed ..."


# A Barbarian's two-handers: the game names the damage type, e.g.
# "Two-Handed Mace (Bludgeoning)", and each type has its own slot.
BARBARIAN_SLOTS = {"two bludgeoning": "weapon3", "two slashing": "weapon4"}


def hand(item):
    """"off", "one", "two", or for a Barbarian "two bludgeoning" / "two
    slashing": which weapons an item can stand in for."""
    kind = item.kind
    if kind in OFF_HAND:
        return "off"
    base = re.sub(r"\s*\(.*\)$", "", kind)
    if not (base.startswith("Two-Handed") or base in TWO_HANDED):
        return "one"
    typed = re.search(r"\((Bludgeoning|Slashing)\)$", kind)
    return f"two {typed.group(1).lower()}" if typed else "two"


def hand_fits(item, slot, worn=None):
    """A weapon is only compared with a worn weapon held the same way: a totem
    with the off hand, a one-hander with one-handers (both of a Barbarian's,
    say), a two-hander with two-handers. Rings and other slots always fit."""
    if slot_type(slot) != "weapon":
        return True
    mine = hand(item)
    if worn is not None and worn.kind and item.kind:
        return hand(worn) == mine
    if mine in BARBARIAN_SLOTS:
        return slot == BARBARIAN_SLOTS[mine]
    if slot in BARBARIAN_SLOTS.values():
        return False  # only a Barbarian's typed two-hander goes there
    if mine == "off":
        return slot == "weapon2"
    return not (mine == "two" and slot == "weapon2")  # a staff never goes in the off hand


def slot_type(slot):
    return slot.rstrip("0123456789")


def points(priority, ga):
    return NORMAL[priority] * (GA_MULTIPLIER if ga else 1)


def _matched(item, target):
    """Wanted affixes present on the item: name -> is GA."""
    found = {}
    for a in item.affixes:
        name = target.wanted(a.name)
        if name in target.stats:
            found[name] = found.get(name, False) or a.ga
    return found


def same_name(a, b):
    plain = lambda text: text.replace("\u2019", "'").strip().casefold()
    return plain(a) == plain(b)


def _wrong_unique(item, target):
    if item.rarity in ENCHANT_ONLY:
        return not same_name(item.name, target.unique)
    return bool(target.unique)


def _percent(raw, target):
    # 100% = every wanted stat as a GA. With priorities 1,2,3,4 the total is 100.
    # Tied priorities (e.g. 1,1,3,4) are rescaled so perfect is still 100.
    perfect = sum(points(p, True) for p in target.stats.values())
    return round(min(100.0, raw * 100 / perfect), 1)


def score(item, target):
    if _wrong_unique(item, target):
        return 0.0
    found = _matched(item, target)
    raw = sum(points(target.stats[n], ga) for n, ga in found.items())
    raw += GA_ON_UNWANTED * sum(1 for a in item.affixes if a.ga and target.wanted(a.name) not in target.stats)
    return _percent(raw, target)


def arrange(build, worn):
    """Which build slot each worn ring or weapon counts as.

    Versions don't agree on which ring or hand holds what, so the worn pair is
    laid over the build's slots whichever way scores highest.
    """
    placed = dict(worn)
    for kind in {slot_type(s) for s in worn}:
        held = [s for s in worn if slot_type(s) == kind]
        spots = list(dict.fromkeys(
            [s for s in build.slots if slot_type(s) == kind] + held))
        if len(spots) < 2:
            continue
        def total(order):
            return (sum(score(worn[h], build.slots[s]) for h, s in zip(held, order)
                        if s in build.slots),
                    sum(h == s for h, s in zip(held, order)))  # ties: leave alone
        orders = list(itertools.permutations(spots, len(held)))
        best = max([o for o in orders if all(hand_fits(worn[h], s) for h, s in zip(held, o))]
                   or orders, key=total)
        for s in held:
            del placed[s]
        placed.update({s: worn[h] for h, s in zip(held, best)})
    return placed


def _swapped(item, index, name):
    """The item after enchanting one line into another stat (never a GA)."""
    affixes = list(item.affixes)
    affixes[index] = Affix(name)
    return Item(item.slot, affixes, item.rarity, item.name, item.modifiable, item.dps,
                kind=item.kind)


def craft(item, target):
    now = score(item, target)
    if _wrong_unique(item, target):
        return Craft(0, "Not for this slot", now)
    found = _matched(item, target)
    to_roll = len(target.stats) - len(found)
    if to_roll == 0:
        return Craft(0, "Perfect" if now == 100 else "Complete", now)
    if item.rarity == "common":
        return Craft(to_roll, WHITE, now)
    if not item.modifiable:
        return Craft(to_roll, "Locked", now)
    missing = [n for n in target.stats if n not in found]
    enchanted = [i for i, a in enumerate(item.affixes) if a.enchanted]
    if enchanted and item.rarity in ENCHANT_ONLY:
        # No Cube here: only the enchanted line can change. Worth it only if it gains.
        best = max(score(_swapped(item, enchanted[0], n), target) for n in missing)
        if best <= now:
            return Craft(to_roll, "Locked", now)
        lost = target.wanted(item.affixes[enchanted[0]].name) in target.stats
        return Craft(1, "Good" if lost else "Great", best)
    if item.rarity in ENCHANT_ONLY:
        # Only one stat can ever change: add the most valuable missing one.
        gain = max(points(target.stats[n], False) for n in missing)
        have = sum(points(target.stats[n], ga) for n, ga in found.items())
        return Craft(1, "Great", max(now, _percent(have + gain, target)))
    # Enchant used on a stat we want: it can't be used for a missing one, so it
    # is down to the Cube (Chaotic/Focused reroll or add/remove) and rated lower.
    wrong_pick = any(a.enchanted and target.wanted(a.name) in target.stats for a in item.affixes)
    raw = sum(points(p, found.get(n, False)) for n, p in target.stats.items())
    best = _percent(raw, target)
    key_ga = any(ga and target.stats[n] <= 2 for n, ga in found.items())
    if to_roll == 1:
        rating = "Great"
    elif to_roll == 2:
        rating = "Good"
    elif to_roll == 3:
        rating = "Long shot" if key_ga else "Skip"
    else:
        rating = "Forget it"
    if wrong_pick:
        rating = {"Great": "Good", "Good": "Long shot", "Long shot": "Skip"}.get(rating, rating)
    return Craft(to_roll, rating, best)


def other_uses(item, equipped, other_builds):
    """Builds where this item (as is, or crafted) would beat what is worn now."""
    found = []
    for build in other_builds:
        worn_now = arrange(build, equipped)
        fits = []
        for slot, target in build.slots.items():
            if slot_type(slot) != slot_type(item.slot) or \
                    not hand_fits(item, slot, worn_now.get(slot)):
                continue
            c, mine = craft(item, target), score(item, target)
            worn = score(worn_now[slot], target) if slot in worn_now else 0.0
            ready = c.rating in ("Complete", "Perfect") and mine > worn
            if ready or (c.rating in CRAFTABLE_RATINGS and c.best > worn):
                fits.append(Fit(build.name, slot, mine, c, worn))
        if fits:
            found.append(max(fits, key=lambda f: f.craft.best - f.worn))
    return found


def evaluate(item, active, equipped, other_builds=()):
    """Verdict order: Equip, Craft, Keep, Trash."""
    result = _verdict(item, active, equipped)
    result.also = other_uses(item, equipped, other_builds)
    if result.verdict == "Trash":
        if item.rarity in ENCHANT_ONLY and any(a.ga for a in item.affixes):
            result.verdict, result.reason = "Keep", "GA Unique/Mythic"
        elif result.also:
            result.verdict = "Keep"
            result.reason = "Save for " + ", ".join(f.build for f in result.also)
    return result


def _verdict(item, active, equipped):
    equipped = arrange(active, equipped)
    options = []
    for slot, target in active.slots.items():
        worn = equipped.get(slot)
        if slot_type(slot) != slot_type(item.slot) or not hand_fits(item, slot, worn):
            continue
        worn_score = score(worn, target) if worn else 0.0
        mine = score(item, target)
        # Same stat score: more damage per second wins (weapons).
        tie = bool(worn and mine == worn_score and not _wrong_unique(item, target))
        dps_win = tie and item.dps > worn.dps
        # White starter gear scores 0%: more armour wins (armour pieces).
        armor_win = tie and not dps_win and worn.rarity == "common" and item.armor > worn.armor
        options.append((slot, mine, craft(item, target), worn_score, dps_win or armor_win,
                        "armour" if armor_win else "damage per second"))

    # Two rings / two weapons: pick the slot where the gain is biggest.
    upgrades = [o for o in options if o[1] > o[3] or o[4]]
    if upgrades:
        s, now, c, worn, dps_win, more = max(upgrades, key=lambda o: o[1] - o[3])
        why = (f"Matches {worn}% equipped with more {more}" if dps_win
               else f"{now}% beats {worn}% equipped")
        return Result("Equip", now, c, s, why)
    crafts = [o for o in options if o[2].rating in CRAFTABLE_RATINGS and o[2].best > o[3]]
    if crafts:
        s, now, c, worn, _, _ = max(crafts, key=lambda o: o[2].best - o[3])
        return Result("Craft", now, c, s,
                      f"{c.rating}: {c.to_roll} to roll, best {c.best}% vs {worn}% equipped")

    s, now, c = "", 0.0, Craft(0, "Not for this build", 0.0)
    if options:
        s, now, c, _, _, _ = max(options, key=lambda o: o[1])
    return Result("Trash", now, c, s, "No upgrade, craft or saved-build use")


def gear_progress(active, equipped):
    """Overall closeness to perfect. Slots weigh equally; empty slot = 0."""
    if not active.slots:
        return 0.0
    equipped = arrange(active, equipped)
    total = sum(score(equipped[s], t) if s in equipped else 0 for s, t in active.slots.items())
    return round(total / len(active.slots), 1)


@dataclass
class LevelItem:
    kind: str                      # "weapon", "jewellery" or "armour"
    main: float                    # weapon: damage per second, armour: armour, jewellery: item power
    core: float = 0                # total useful core stat
    priority_stats: int = 0
    item_power: int = 0


def level_check(new, worn):
    diffs = [getattr(new, k) - getattr(worn, k)
             for k in ("main", "core", "priority_stats", "item_power")]
    # Levelling weapons: damage per second alone decides, unless it is a tie.
    if new.kind == "weapon" and new.main != worn.main:
        return "Upgrade" if new.main > worn.main else "Not an upgrade"
    if all(d <= 0 for d in diffs):
        return "Not an upgrade"
    if all(d >= 0 for d in diffs):
        return "Upgrade"
    if new.kind in ("weapon", "jewellery") and new.main > worn.main:
        return "Upgrade"
    return "Your call"


CORE_STATS = ("Strength", "Dexterity", "Intelligence", "Willpower")
LEVEL_VERDICTS = {"Upgrade": "Equip", "Not an upgrade": "Trash", "Your call": "Your call"}


def level_kind(slot):
    kind = slot_type(slot)
    if kind in ("weapon", "ranged"):
        return "weapon"
    return "jewellery" if kind in ("amulet", "ring") else "armour"


def core_amount(item, core):
    """Main stat on the item. All Stats counts in full."""
    return item.values.get(core, 0) + item.values.get("All Stats", 0)


def level_numbers(item, core, target=None):
    kind = level_kind(item.slot)
    main = {"weapon": item.dps, "armour": item.armor}.get(kind, item.item_power)
    wanted = 0
    if target and not _wrong_unique(item, target):
        wanted = len(_matched(item, target))
    return LevelItem(kind, main, core_amount(item, core), wanted, item.item_power)


@dataclass
class LevelResult:
    verdict: str                   # Equip, Your call, Trash, Keep
    slot: str
    lines: list


def level_evaluate(item, build, equipped, core):
    """Levelling: core stat, item power, damage or armour, then build stats.
    No crafting. Weapons are decided by damage per second."""
    kind = slot_type(item.slot)
    slots = [s for s in build.slots if slot_type(s) == kind] or \
        [s for s in equipped if slot_type(s) == kind] or [item.slot]
    slots = [s for s in slots if hand_fits(item, s, equipped.get(s))] or slots
    tries = []
    for slot in slots:
        worn = equipped.get(slot)
        if not worn:
            tries.append(("Upgrade", slot, None))
            continue
        target = build.slots.get(slot)
        tries.append((level_check(level_numbers(item, core, target),
                                  level_numbers(worn, core, target)), slot, worn))
    rank = {"Upgrade": 0, "Your call": 1, "Not an upgrade": 2}
    # Two slots it could go in (two rings, a Barbarian's two one-handers):
    # an empty one first, then the weaker worn item.
    check, slot, worn = min(tries, key=lambda t: (
        rank[t[0]], -1 if t[2] is None else level_numbers(t[2], core).main))
    mine = level_numbers(item, core, build.slots.get(slot))
    lines = []
    if worn is None:
        lines.append("Nothing worn there known: hover your worn gear")
    else:
        theirs = level_numbers(worn, core, build.slots.get(slot))
        label = {"weapon": "DPS", "armour": "Armour", "jewellery": None}[mine.kind]
        rows = [(core, mine.core, theirs.core), ("ilvl", mine.item_power, theirs.item_power)]
        if label:
            rows.append((label, mine.main, theirs.main))
        if build.slots.get(slot):
            rows.append(("Build stats", mine.priority_stats, theirs.priority_stats))
        lines += [f"{name} {new:,.0f} ({new - old:+,.0f})" for name, new, old in rows]
    verdict = LEVEL_VERDICTS[check]
    target = build.slots.get(slot)
    if verdict != "Equip" and target and target.unique and \
            item.rarity in ENCHANT_ONLY and same_name(item.name, target.unique):
        verdict = "Keep"
        lines.insert(0, "The build's unique for this slot")
    return LevelResult(verdict, slot, lines)


def guess_core(build, worn=()):
    """The class's main stat: the core stat the build asks for most."""
    counts = {c: 0 for c in CORE_STATS}
    for target in build.slots.values():
        for name in target.stats:
            if name in counts:
                counts[name] += 1
    best = max(counts, key=counts.get)
    if counts[best]:
        return best
    for item in worn:
        for c in CORE_STATS:
            counts[c] += item.values.get(c, 0)
    best = max(counts, key=counts.get)
    return best if counts[best] else "Dexterity"


def from_shorthand(text, slot="helm", rarity="legendary"):
    """'1*2*XX' -> item with GA priority 1 and 2 plus two unwanted stats."""
    tokens = re.findall(r"([1-4X])(\*?)", text.upper())
    if len(tokens) != 4 or "".join(a + b for a, b in tokens) != text.upper():
        raise ValueError(f"Bad item shorthand: {text}")
    affixes = [Affix(f"x{i}" if t == "X" else f"p{t}", g == "*")
               for i, (t, g) in enumerate(tokens)]
    return Item(slot, affixes, rarity)


DEMO_TARGET = SlotTarget({"p1": 1, "p2": 2, "p3": 3, "p4": 4})

if __name__ == "__main__":
    for text in sys.argv[1:] or ["1*2*3*4*", "1*2*XX", "1234", "1*XXX"]:
        item = from_shorthand(text)
        c = craft(item, DEMO_TARGET)
        print(f"{text:10} now {score(item, DEMO_TARGET):>5}%  best {c.best:>5}%  {c.rating}")
