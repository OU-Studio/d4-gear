"""Saved builds. Each is one file holding every version (Starter, Endgame ...).

They live in Documents\\Gheed's Gear, so unpacking a newer copy of the app over the
old one never touches them.

A plan: {"name", "source", "class", "season", "active": version id,
         "versions": [{"id", "name", "slots": {slot: {"stats": {name: priority},
                                                      "unique": ""}}}]}
"""
import copy
import json
import re
import uuid
from pathlib import Path

import gear_engine as engine
import gear_paths

DEFAULT_FOLDER = gear_paths.DATA
# Treated as the same stat, either way round.
SAME_STATS = {"Imbuement Skills": "Poison Imbuement",
              "Poison Imbuement": "Imbuement Skills"}
SLOT_LABELS = {"helm": "Helm", "chest": "Chest", "gloves": "Gloves", "pants": "Pants",
               "boots": "Boots", "amulet": "Amulet", "ring1": "Ring 1", "ring2": "Ring 2",
               "weapon1": "Main hand", "weapon2": "Off hand", "ranged": "Ranged",
               "weapon3": "Two-handed bludgeoning", "weapon4": "Two-handed slashing"}


def slot_label(slot):
    return SLOT_LABELS.get(slot, slot.title())


def new_id():
    return uuid.uuid4().hex[:8]


def blank(name="New build"):
    version = {"id": new_id(), "name": "Starter", "slots": {}}
    return {"name": name, "source": "", "class": "", "season": "",
            "active": version["id"], "versions": [version]}


def tidy(data):
    """Accept the older one-version file as well, and reject broken ones."""
    if "versions" not in data:
        version = {"id": new_id(), "name": "Starter", "slots": data["slots"]}
        data = {**blank(data.get("name", "Build")), "versions": [version],
                "active": version["id"]}
    if not data["versions"]:
        raise ValueError("A build needs at least one version")
    for version in data["versions"]:
        for target in version["slots"].values():
            engine.SlotTarget(**target)  # raises if invalid
    if not any(v["id"] == data.get("active") for v in data["versions"]):
        data["active"] = data["versions"][0]["id"]
    return data


def version(plan, ident=None):
    ident = ident or plan["active"]
    return next(v for v in plan["versions"] if v["id"] == ident)


def to_build(chosen, name):
    return engine.Build(name, {
        slot: engine.SlotTarget(dict(t["stats"]), t.get("unique", ""), SAME_STATS,
                                t.get("aspect", ""), t.get("rarity", ""))
        for slot, t in chosen["slots"].items()})


def add_version(plan, name):
    """A copy of the version in use, which then becomes the one in use."""
    made = copy.deepcopy(version(plan))
    made.update(id=new_id(), name=name)
    plan["versions"].append(made)
    plan["active"] = made["id"]
    return made


def remove_version(plan, ident):
    if len(plan["versions"]) < 2:
        raise ValueError("A build needs at least one version")
    plan["versions"] = [v for v in plan["versions"] if v["id"] != ident]
    if plan["active"] == ident:
        plan["active"] = plan["versions"][0]["id"]


def move_version(plan, ident, step):
    items = plan["versions"]
    at = items.index(version(plan, ident))
    to = max(0, min(len(items) - 1, at + step))
    items.insert(to, items.pop(at))


def set_slot(plan, slot, stats, unique="", everywhere=False):
    """stats: [(name, priority)]. No stats removes the slot."""
    chosen = {}
    for name, priority in stats:
        name = name.strip()
        if name:
            if name.casefold() in (n.casefold() for n in chosen):
                raise ValueError(f"{name} is listed twice")
            chosen[name] = int(priority)
    if unique and not chosen:
        raise ValueError("Add at least one stat for this unique")
    if chosen:
        engine.SlotTarget(chosen, unique)
    for v in plan["versions"] if everywhere else [version(plan)]:
        if chosen:
            old = v["slots"].get(slot) or {}
            made = {"stats": dict(chosen), "unique": unique.strip()}
            if not made["unique"] and old.get("aspect"):  # kept from the import
                made["aspect"] = old["aspect"]
            if made["unique"] and made["unique"] == old.get("unique") and old.get("rarity"):
                made["rarity"] = old["rarity"]
            v["slots"][slot] = made
        else:
            v["slots"].pop(slot, None)


class Library:
    """All saved builds and which one is in use."""

    def __init__(self, folder=DEFAULT_FOLDER):
        self.folder = Path(folder)
        self.builds = self.folder / "builds"
        self.builds.mkdir(parents=True, exist_ok=True)
        self.state = self.folder / "state.json"
        self.plans, self.broken = {}, []
        for path in sorted(self.builds.glob("*.json")):
            try:
                self.plans[path.stem] = tidy(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.broken.append(f"{path.name}: {error}")
        try:
            saved = json.loads(self.state.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        self.current = saved.get("build", "")
        self.levelling = bool(saved.get("levelling", False))
        folded = saved.get("collapsed")
        self.collapsed = {k: [s for s in v if isinstance(s, str)]
                          for k, v in folded.items() if isinstance(v, list)} \
            if isinstance(folded, dict) else {}
        self.skill_order = bool(saved.get("skill_order", False))
        self.paragon_order = bool(saved.get("paragon_order", False))
        ticks = saved.get("ticked")
        self.ticks = {k: sorted({n for n in v if isinstance(n, int)})
                      for k, v in ticks.items() if isinstance(v, list)} \
            if isinstance(ticks, dict) else {}
        if self.current not in self.plans:
            self.current = next(iter(self.plans), "")

    @staticmethod
    def _write(path, data):
        spare = path.with_suffix(".tmp")  # never leave a half-written build
        spare.write_text(json.dumps(data, indent=2), encoding="utf-8")
        spare.replace(path)

    @property
    def plan(self):
        return self.plans[self.current]

    def use(self, key):
        if key not in self.plans:
            raise KeyError(key)
        self.current = key
        self._remember()

    def _remember(self):
        self._write(self.state, {"build": self.current, "levelling": self.levelling,
                                 "collapsed": {k: v for k, v in self.collapsed.items() if v},
                                 "skill_order": self.skill_order,
                                 "paragon_order": self.paragon_order,
                                 "ticked": {k: v for k, v in self.ticks.items() if v}})

    def set_levelling(self, on):
        self.levelling = bool(on)
        self._remember()

    def folded(self):
        """Slots of the build in use whose panel card is collapsed."""
        return set(self.collapsed.get(self.current, []))

    def set_folded(self, slot, on):
        slots = [s for s in self.collapsed.get(self.current, []) if s != slot]
        self.collapsed[self.current] = slots + [slot] if on else slots
        self._remember()

    def set_skill_order(self, on):
        """The Skills tab shows every point in levelling order instead of totals."""
        self.skill_order = bool(on)
        self._remember()

    def set_paragon_order(self, on):
        """The Paragon tab lists every point in levelling order."""
        self.paragon_order = bool(on)
        self._remember()

    def _tick_key(self, kind):
        key = f"{self.current}/{self.plan.get('active', '')}"
        return key if kind == "skills" else f"{key}/{kind}"

    def ticked(self, kind="skills"):
        """Points (numbered from 1) ticked off in levelling order on the Skills or Paragon
        tab ("skills" or "paragon"), for the build and version in use."""
        return set(self.ticks.get(self._tick_key(kind), []))

    def set_ticked(self, points, kind="skills"):
        self.ticks[self._tick_key(kind)] = sorted(points)
        self._remember()

    def core_stat(self):
        """The class's main stat, from the class name if the import gave one."""
        from gear_import import CORE_STAT
        return CORE_STAT.get((self.plan.get("class") or "").casefold(), "")

    def save(self, key=None):
        key = key or self.current
        self.plans[key].pop("starter_file", None)  # edited: now it is yours
        self._write(self.builds / f"{key}.json", self.plans[key])

    def add(self, plan, use=True):
        plan = tidy(plan)
        slug = re.sub(r"[^a-z0-9]+", "-", plan["name"].casefold()).strip("-")[:40] or "build"
        key, n = slug, 2
        while key in self.plans or (self.builds / f"{key}.json").exists():
            key, n = f"{slug}-{n}", n + 1
        names = {p["name"] for p in self.plans.values()}
        base, n = plan["name"], 2
        while plan["name"] in names:
            plan["name"], n = f"{base} ({n})", n + 1
        self.plans[key] = plan
        self.save(key)
        if use or not self.current:
            self.use(key)
        # The built-in example goes once there is a real build, if never edited.
        for old in [k for k, p in self.plans.items() if k != key and p.get("starter_file")]:
            del self.plans[old]
            (self.builds / f"{old}.json").unlink(missing_ok=True)
        return key

    def seed(self, path):
        """First run: start from the build that comes with the app."""
        if self.plans:
            return
        data = tidy(json.loads(Path(path).read_text(encoding="utf-8")))
        data["name"] = "Dance of Knives (starter example)"
        key = self.add(data)
        self.plans[key]["starter_file"] = True
        self._write(self.builds / f"{key}.json", self.plans[key])

    def replace(self, key, plan):
        self.plans[key] = tidy(plan)
        self.save(key)

    def from_source(self, source):
        """The saved build that came from this link, if any."""
        return next((k for k, p in self.plans.items()
                     if source and p.get("source") == source), None)

    def delete(self, key):
        if len(self.plans) < 2:
            raise ValueError("Keep at least one build")
        (self.builds / f"{key}.json").unlink(missing_ok=True)
        del self.plans[key]
        self.ticks = {k: v for k, v in self.ticks.items() if not k.startswith(key + "/")}
        if self.current == key:
            self.use(next(iter(self.plans)))

    def active_skills(self):
        return version(self.plan).get("skills") or {}

    def active_build(self):
        chosen = version(self.plan)
        return to_build(chosen, self.plan["name"])

    def other_builds(self):
        """Everything not in use, named as the tooltip should show it."""
        out = [to_build(v, v["name"]) for v in self.plan["versions"]
               if v["id"] != self.plan["active"]]
        for key, plan in self.plans.items():
            if key != self.current:
                out += [to_build(v, f"{plan['name']} / {v['name']}") for v in plan["versions"]]
        return out

    def known(self):
        """Stat names, and unique names per slot type, across all saved builds."""
        stats, uniques = set(), {}
        for plan in self.plans.values():
            for v in plan["versions"]:
                for slot, target in v["slots"].items():
                    stats.update(target["stats"])
                    if target.get("unique"):
                        uniques.setdefault(engine.slot_type(slot), set()).add(target["unique"])
        return stats, uniques
