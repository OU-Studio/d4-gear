"""Turn what the browser button copied from a d4builds.gg build page into a saved build.

The button (tools/browser_button_d4b.js) copies the build the page holds plus the names
it uses from the game data the page itself loaded: the class skill tree, the nine War
Plan trees and their wording, and which gear names are uniques. This makes the same
plan gear_import.convert makes from Mobalytics. War Plans aren't imported: every build
shows the same ones (gear_warplans.py, made once with read_warplans from a d4builds page).

d4builds keeps a skill tree (and each War Plan) as a string with one character per
node, in base 36: the node with id N has its rank at position N - 1.
"""
import re
import urllib.parse

from gear_infinity import slugify

SITE = "d4builds"
SLOTS = {"helm": "helm", "chest armor": "chest", "gloves": "gloves", "pants": "pants",
         "boots": "boots", "amulet": "amulet", "ring 1": "ring1", "ring 2": "ring2",
         "weapon": "weapon1", "offhand": "weapon2", "dual-wield weapon 1": "weapon1",
         "dual-wield weapon 2": "weapon2", "bludgeoning weapon": "weapon3",
         "slashing weapon": "weapon4", "ranged weapon": "ranged"}
RESOURCE = {"barbarian": "Fury", "sorcerer": "Mana", "rogue": "Energy", "druid": "Spirit",
            "necromancer": "Essence", "spiritborn": "Vigor", "paladin": "Faith"}
# A weapon's type sits among its stats on d4builds ("Wand"): not a stat.
ITEM_TYPES = re.compile(r"^(two-handed )?(axe|sword|mace|dagger|wand|staff|bow|crossbow|"
                        r"scythe|polearm|glaive|quarterstaff|focus|totem|shield|flail)s?$",
                        re.I)
# The War Plans, in the order d4builds shows them, with the names the game uses.
WAR_PLANS = [("War Plan Tactics", "War Plan Tactics"), ("Whispers", "Whispers"),
             ("Nightmare Dungeons", "Nightmare Dungeons"), ("Helltides", "Helltides"),
             ("Undercity", "Undercity"), ("Boss Lairs", "Lair Bosses"),
             ("Infernal Hordes", "Infernal Hordes"), ("Pits", "Pits"),
             ("Tyrael's Boons", "Tyrael's Boons")]


def is_paste(data):
    return isinstance(data, dict) and data.get("site") == SITE


def rank(code, ident, base_one=True):
    """A node's rank from a d4builds tree string."""
    at = ident - 1 if base_one else ident
    if not isinstance(code, str) or not isinstance(ident, int) or not 0 <= at < len(code):
        return 0
    try:
        return int(code[at], 36)
    except ValueError:
        return 0


def markup(text):
    """d4builds' note markup as plain lines: ~Item~ links, **bold**, #[url][label]#."""
    if not isinstance(text, str):
        return ""
    text = re.sub(r"#\[[^\]]*\]\[([^\]]*)\]#", r"\1", text)
    text = re.sub(r"~([^~\n]+)~", r"\1", text)
    lines = []
    for line in text.replace("\r", "").split("\n"):
        whole = re.fullmatch(r"\s*\*\*(.+?)\*\*\s*", line)
        if whole:
            line = "# " + whole.group(1).strip()
        line = line.replace("**", "")
        if re.match(r"\s*- ", line):
            line = re.sub(r"^(\s*)- ", r"\1• ", line)
        lines.append(line.rstrip())
    return "\n".join(lines).strip()


# ---------------------------------------------------------------- gear

def stat_name(name, cls, core):
    name = re.sub(r"\s+", " ", (name or "")).strip()
    if not name or ITEM_TYPES.match(name):
        return ""
    if name == "Primary Core Stat":
        return core
    if name == "Maximum Resource" and RESOURCE.get(cls):
        return f"Maximum {RESOURCE[cls]}"
    name = re.sub(r"^Ranks To ", "Ranks to ", name)
    return re.sub(r" Multiplier$", "", name)


def read_gear(version, names, cls, core, title, notes):
    uniques = names.get("uniques") or {}
    slots = {}
    for key, power in (version.get("gear") or {}).items():
        if not power:
            continue
        slot = SLOTS.get(key.casefold())
        if not slot:
            notes.append(f"{title}: skipped unknown slot '{key}'.")
            continue
        unique = uniques.get(power)
        stats = []
        for name in (version.get("newStats") or {}).get(key) or []:
            name = stat_name(name, cls, core)
            if name and name not in stats:
                stats.append(name)
        stats = stats[:4]
        if not stats:
            notes.append(f"{title}: no stats listed for {key}.")
            continue
        entry = {"stats": {n: p for p, n in enumerate(stats, 1)},
                 "unique": power if unique else ""}
        if unique and len(unique) > 1 and unique[1]:
            entry["rarity"] = "mythic"
        elif not unique:
            entry["aspect"] = power
        slots[slot] = entry
    return slots


# ---------------------------------------------------------------- skills

def _nodes(raw):
    """The copied tree as {id: (name, max rank, parent skill, is active skill, is major)}."""
    nodes = {}
    for entry in raw or []:
        if isinstance(entry, list) and len(entry) >= 6 and isinstance(entry[0], int):
            nodes[entry[0]] = (entry[1], entry[2], entry[3], bool(entry[4]), bool(entry[5]))
    return nodes


def read_skills(version, names):
    nodes = _nodes(names.get("tree"))
    code = version.get("skillTree") or ""
    by_label = {}
    for ident, (name, _, parent, _, _) in nodes.items():
        by_label.setdefault(f"{name} {parent}".strip(), ident)

    def step(ident, remove=False):
        name, _, parent, active, _ = nodes[ident]
        if parent:
            found = {"slug": f"{slugify(parent)}-{slugify(name)}", "type": "talent"}
        else:
            found = {"slug": slugify(name), "type": "basic" if active else "talent"}
        if remove:
            found["remove"] = True
        return found, name

    order, counted = [], {}
    for entry in version.get("levelingOrder") or []:
        if not isinstance(entry, str):
            continue
        remove = entry.startswith("-")
        ident = by_label.get(re.sub(r"^[-+]\s*", "", entry).strip())
        if ident is None:
            continue
        order.append((ident, remove))
        counted[ident] = counted.get(ident, 0) + (-1 if remove else 1)
    for ident in sorted(nodes):  # points the path leaves out come after it
        order += [(ident, False)] * max(0, rank(code, ident) - counted.get(ident, 0))
    steps, label = [], {}
    for ident, remove in order:
        found, name = step(ident, remove)
        steps.append(found)
        label[found["slug"]] = name
    bar = []
    for name in version.get("skills") or []:
        if isinstance(name, str) and name:
            bar.append(slugify(name))
            label.setdefault(slugify(name), name)
    return {"steps": steps, "bar": bar, "names": label} if steps or bar else {}


# ---------------------------------------------------------------- War Plans

def effect(name, level, text):
    """The pick's wording at its rank: {value1} filled in, the list after it as bullets."""
    lines, bullets, values = (list(text.get(name) or [[], [], []]) + [[], [], []])[:3]
    value = ""
    if values:
        value = str(values[min(max(level, 1), len(values)) - 1])
    out = []
    for line in lines or []:
        line = str(line).replace("{value1}", value)
        line = re.sub(r"\{(\d+(?:\.\d+)?)\}", r"\1", line)
        out.append(re.sub(r"\s+([.,])", r"\1", re.sub(r"\s+", " ", line)).strip())
    out += [f"• {b}" for b in bullets or []]
    return "\n".join(x for x in out if x)


def read_warplans(version, names):
    """Each War Plan the version spends points in, in d4builds' order:
    [{"name", "points", "picks": [{"name", "rank", "max", "text"}]}]. Picks come in the
    guide's levelling order where it gives one, else in the tree's order."""
    codes = version.get("warplans") or {}
    orders = version.get("warplanLevelingOrder") or {}
    trees, text = names.get("warplans") or {}, names.get("text") or {}
    plans = []
    for key, title in WAR_PLANS:
        code = codes.get(key)
        if not code:
            continue
        nodes = _nodes(trees.get(key))
        taken = {i: rank(code, i) for i in sorted(nodes) if rank(code, i)}
        if not taken:
            continue
        first = {}
        for entry in orders.get(key) or []:
            if isinstance(entry, str):
                name = re.sub(r"^[-+]\s*", "", entry).strip()
                first.setdefault(name, len(first))
        ordered = sorted(taken, key=lambda i: (first.get(nodes[i][0], len(first)), i))
        picks = [{"name": nodes[i][0], "rank": taken[i], "max": nodes[i][1],
                  "text": effect(nodes[i][0], taken[i], text)} for i in ordered]
        plans.append({"name": title, "points": sum(taken.values()), "picks": picks})
    return plans


# ---------------------------------------------------------------- talisman, mercenary

def read_talisman(version):
    items = []
    seal = version.get("seal") or {}
    if isinstance(seal, dict) and any(seal.get("value") or []):
        items.append({"slot": "Seal", "name": " · ".join(s for s in seal["value"] if s),
                      "colour": ""})
    for n, charm in enumerate(version.get("charms") or [], 1):
        if charm:
            items.append({"slot": f"Charm {n}", "name": charm, "colour": ""})
    return {"items": items, "notes": ""}


def read_mercenary(version, names):
    hired = version.get("mercenary2") or ""
    code = version.get("mercenarySkillTree2") or ""
    tree = sorted((e for e in names.get("mercenary") or []
                   if isinstance(e, list) and len(e) >= 3 and e[0] == hired),
                  key=lambda e: e[1])
    picks = [e[2] for e in tree if rank(code, e[1], base_one=False)]
    return {"primary": hired, "reinforcement": version.get("reinforcement2") or "",
            "skill": version.get("mercenarySkill2") or "",
            "opportunity": version.get("mercenaryOpportunity2") or "",
            "opportunity_skill": "", "tree": picks, "notes": ""}


# ---------------------------------------------------------------- the plan

def convert(data):
    """(plan, notes) from what the button copied on a d4builds build page."""
    from gear_import import CORE_STAT, ImportFailed, starting_version
    build = data.get("build") or {}
    names = data.get("names") or {}
    if not build.get("class"):
        raise ImportFailed("No build in what was copied.")
    notes = []
    cls = build["class"].casefold()
    core = CORE_STAT.get(cls, "Core Stat")
    if cls not in CORE_STAT:
        notes.append("Unknown class: check the main stat in each slot.")
    variants = [v for v in build.get("variants") or [] if isinstance(v, dict)]
    everything = [(build, build.get("variantName") or "Main")] + \
        [(v, v.get("name") or "") for v in variants]
    versions = []
    for number, (raw, title) in enumerate(everything):
        title = re.sub(r"\s+", " ", title).strip() or f"Version {number + 1}"
        ident = str(raw.get("index", number))
        slots = read_gear(raw, names, cls, core, title, notes)
        skills = read_skills(raw, names)
        if not (slots or skills):
            continue
        versions.append({"id": ident, "name": title, "slots": slots, "skills": skills,
                         "notes": markup(raw.get("notes")) if number else "",
                         "sections": [], "talisman": read_talisman(raw),
                         "mercenary": read_mercenary(raw, names)})
    if not versions:
        raise ImportFailed("That build has no gear filled in.")
    link = data.get("link") or ""
    plan = {"name": re.sub(r"\s+", " ", build.get("name") or "Imported build").strip(),
            "source": link.split("?")[0].split("#")[0], "class": cls.title(),
            "season": f"Season {build['season']}" if build.get("season") else "",
            "active": starting_version(versions), "versions": versions}
    shared = markup(build.get("notes"))
    plan["guide"] = [{"title": "Build Notes", "text": shared}] if shared else []
    wanted = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("var")
    if wanted and any(v["id"] == wanted[0] for v in versions):
        plan["active"] = wanted[0]
    return plan, notes
