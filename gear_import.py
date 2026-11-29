"""Read a Mobalytics build page into a saved build with all its versions.

    python gear_import.py LINK_OR_SAVED_PAGE.html
"""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

import gear_library as library

MARKER = "window.__PRELOADED_STATE__="
SLOTS = {"helm": "helm", "chest-armor": "chest", "gloves": "gloves", "pants": "pants",
         "boots": "boots", "amulet": "amulet", "ring-1": "ring1", "ring-2": "ring2",
         "ranged-weapon": "ranged", "dual-wield-weapon-1": "weapon1",
         "dual-wield-weapon-2": "weapon2", "weapon": "weapon1", "offhand": "weapon2"}
NOT_GEAR = re.compile(r"charm|seal|talisman|chaos|power|perk")
CORE_STAT = {"barbarian": "Strength", "paladin": "Strength", "rogue": "Dexterity",
             "spiritborn": "Dexterity", "necromancer": "Intelligence",
             "sorcerer": "Intelligence", "druid": "Willpower", "warlock": "Willpower"}
STAT_NAMES = {"skill-rank-all": "All Skills", "ranks-to-all-skills": "All Skills",
              "ranks-to-imbuements-skills": "Imbuement Skills",
              "weapon-damage-min": "Weapon Damage"}


BUTTON_PAGE = "browser_button.html"


class ImportFailed(Exception):
    """The message is written to be shown to the user."""


def check_link(link):
    """(address to fetch, version id named in the link or '')."""
    link = link.strip()
    if "://" not in link:
        link = "https://" + link
    url = urllib.parse.urlsplit(link)
    if url.scheme != "https" or url.hostname not in ("mobalytics.gg", "www.mobalytics.gg") \
            or not url.path.startswith("/diablo-4/"):
        raise ImportFailed("That isn't a Mobalytics Diablo 4 build link.")
    if url.path.rstrip("/").endswith("/planner/builds"):
        raise ImportFailed("That is the blank planner. Open a saved or published build "
                           "and copy its link.")
    wanted = re.search(r"activeVariantId,([\w-]+)", urllib.parse.unquote(url.query))
    return urllib.parse.urlunsplit(url), wanted.group(1) if wanted else ""


def fetch(link):
    request = urllib.request.Request(link, headers={
        "User-Agent": "GheedsGear/1.0 (personal build import)", "Accept": "text/html"})
    try:
        with urllib.request.urlopen(request, timeout=25) as page:
            return page.read(8_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        raise ImportFailed(f"Mobalytics won't let the app download pages (error {error.code}). "
                           "Use the browser button instead.") from None
    except OSError as error:
        raise ImportFailed(f"Could not reach Mobalytics: {error}") from None


def _document(node):
    if isinstance(node, dict):
        found = node.get("userGeneratedDocumentBySlug")
        if isinstance(found, dict) and isinstance(found.get("data"), dict):
            return found["data"]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = _document(child)
            if found:
                return found
    return None


def read_page(html):
    start = html.find(MARKER)
    if start < 0:
        raise ImportFailed("No build data on that page.")
    try:
        state, _ = json.JSONDecoder().raw_decode(html, start + len(MARKER))
    except ValueError:
        raise ImportFailed("The build data on that page couldn't be read.") from None
    document = _document(state)
    if not document or not (document.get("data") or {}).get("buildVariants"):
        raise ImportFailed("No build found on that page. Check the link opens a build.")
    return document


def stat_name(slug, core):
    if slug == "primary-core-stat":
        return core
    if slug in STAT_NAMES:
        return STAT_NAMES[slug]
    words = slug.removeprefix("ranks-to-").split("-")
    return " ".join(w if i and w in ("of", "to", "on", "per", "the") else w.capitalize()
                    for i, w in enumerate(words))


def _tag(document, group):
    for tag in (document.get("tags") or {}).get("data") or []:
        if tag.get("groupSlug") == group:
            return tag.get("name", "")
    return ""


def _version_titles(document):
    """Version id -> the tab name shown on the page, in tab order."""
    titles = {}
    for block in document.get("content") or []:
        data = (block or {}).get("data")
        for child in (data.get("childrenVariants") if isinstance(data, dict) else None) or []:
            titles[str(child.get("id"))] = child.get("title") or ""
    return titles


def _slot_name(slug, taken):
    if slug in SLOTS:
        return SLOTS[slug]
    if "weapon" in slug:  # e.g. a Barbarian's two-handers
        return next((f"weapon{n}" for n in range(1, 5) if f"weapon{n}" not in taken), None)
    return None


def read_skills(value):
    """The skill points in the order the guide buys them, and the skill bar."""
    steps = []
    for entry in (value.get("skillTree") or {}).get("skills") or []:
        skill = (entry or {}).get("skill") or {}
        if skill.get("slug"):
            step = {"slug": skill["slug"], "type": (skill.get("type") or {}).get("id", "")}
            if (entry.get("actionType") or "ACTIVATE") != "ACTIVATE":
                step["remove"] = True
            steps.append(step)
    bar, names = [], {}
    chosen = [s for s in (value.get("assignedSkills") or {}).get("skills") or []
              if s and s.get("skill")]
    for entry in sorted(chosen, key=lambda s: s.get("position") or 0):
        slug = entry["skill"].get("slug")
        if slug:
            bar.append(slug)
            if entry["skill"].get("name"):
                names[slug] = entry["skill"]["name"]
    return {"steps": steps, "bar": bar, "names": names} if steps or bar else {}


def convert(document, link=""):
    """The page's data as a plan dictionary, plus notes about anything odd."""
    notes = []
    character = _tag(document, "class")
    core = CORE_STAT.get(character.casefold(), "Core Stat")
    if core == "Core Stat":
        notes.append("Unknown class: check the main stat in each slot.")
    titles = _version_titles(document)
    versions = []
    values = document["data"]["buildVariants"].get("values") or []
    for number, value in enumerate(values, 1):
        ident = str(value.get("id"))
        title = re.sub(r"^[^\w(]+", "", titles.get(ident, "")).strip() or \
            (f"Version {number}" if len(values) > 1 else "Main")
        order = {}
        for entry in value.get("equipmentPriorityList") or []:
            order[entry.get("type")] = [m["slug"] for m in entry.get("modifiers") or []
                                        if m and m.get("type") == "gear" and m.get("slug")]
        slots = {}
        for raw in (value.get("genericBuilder") or {}).get("slots") or []:
            slug = raw.get("gameSlotSlug") or ""
            if NOT_GEAR.search(slug):
                continue
            slot = _slot_name(slug, slots)
            if not slot:
                notes.append(f"{title}: skipped unknown slot '{slug}'.")
                continue
            entity = raw.get("gameEntity") or {}
            on_item = [g["id"] for g in (entity.get("modifiers") or {}).get("gearStats") or []
                       if g and g.get("id")]
            ranked = order.get(slug) or []
            if on_item:  # the item's stats, ranked by the author's priority list
                stats = sorted(on_item, key=lambda s: ranked.index(s) if s in ranked
                               else len(ranked))
            else:
                stats = ranked
            names = list(dict.fromkeys(stat_name(s, core) for s in stats))[:4]
            if not names:
                notes.append(f"{title}: no stats listed for {library.slot_label(slot)}.")
                continue
            unique = ""
            if "unique" in (entity.get("type") or "").lower():
                unique = re.sub(r"\s*\([^)]*\)\s*$", "", entity.get("title") or "")
            slots[slot] = {"stats": {n: p for p, n in enumerate(names, 1)}, "unique": unique}
        skills = read_skills(value)
        if slots or skills:
            versions.append({"id": ident, "name": title, "slots": slots, "skills": skills})
    if not versions:
        raise ImportFailed("That build has no gear filled in.")
    name = (document["data"].get("name") or "Imported build").strip()
    plan = {"name": name, "source": link.split("?")[0], "class": character,
            "season": _tag(document, "season"), "active": starting_version(versions),
            "versions": versions}
    return plan, notes


def starting_version(versions):
    """The earliest-sounding version, until the user says which they are on."""
    for word in ("level", "start", "early"):
        for version in versions:
            if word in version["name"].casefold():
                return version["id"]
    return versions[0]["id"]


def from_page(html, link="", wanted=""):
    plan, notes = convert(read_page(html), link)
    if any(v["id"] == wanted for v in plan["versions"]):
        plan["active"] = wanted
    return plan, notes


def from_paste(text):
    """What the browser button copied (see browser_button.js)."""
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, dict) or data.get("d4gear") != 1:
        raise ImportFailed("Nothing from the browser button is copied yet. Open the build "
                           "on Mobalytics and click the Gheed's Gear button in your bookmarks bar.")
    link = data.get("link", "")
    wanted = re.search(r"activeVariantId,([\w-]+)", urllib.parse.unquote(link))
    document = data.get("document") or {}
    if not (document.get("data") or {}).get("buildVariants"):
        raise ImportFailed("No build in what was copied.")
    plan, notes = convert(document, link)
    if wanted and any(v["id"] == wanted.group(1) for v in plan["versions"]):
        plan["active"] = wanted.group(1)
    return plan, notes


def is_paste(text):
    return bool(re.match(r'\s*\{\s*"d4gear"\s*:\s*1\b', text))


def button_page(script, path):
    """A page with the button to drag to the bookmarks bar."""
    import html
    href = html.escape("javascript:" + script, quote=True)
    path.write_text(f"""<!DOCTYPE html><meta charset="utf-8"><title>Gheed's Gear browser button</title>
<body style="background:#0d0a09;color:#ece3d6;font:16px Segoe UI,sans-serif;padding:40px;max-width:640px">
<h1 style="color:#d4ad66;font-family:Palatino Linotype,serif;font-weight:normal">Gheed's Gear browser button</h1>
<p>1. Show your bookmarks bar: <b>Ctrl+Shift+B</b>.</p>
<p>2. Drag this button onto the bookmarks bar:</p>
<p><a href="{href}" style="display:inline-block;padding:10px 18px;background:#d4ad66;color:#0d0a09;
border-radius:4px;text-decoration:none;font-weight:bold">Gheed's Gear</a></p>
<p>3. Open any Mobalytics Diablo 4 build, click <b>Gheed's Gear</b> in the bookmarks bar, then
click <b>Paste from browser</b> in the app.</p>
<p style="color:#8c7f73">It only copies the build's gear list from the page you are looking at.
If it says no build was found, press F5 on the build page and click it again.</p>
""", encoding="utf-8")
    return path


def from_link(link):
    address, wanted = check_link(link)
    return from_page(fetch(address), address, wanted)


def from_file(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        html = f.read()
    saved = re.search(r"<!-- saved from url=\(\d+\)(\S+) -->", html[:2000])
    return from_page(html, saved.group(1) if saved else "")


if __name__ == "__main__":
    source = sys.argv[1]
    result, problems = from_file(source) if source.lower().endswith((".html", ".htm")) \
        else from_link(source)
    print(json.dumps(result, indent=2), *problems, sep="\n")
