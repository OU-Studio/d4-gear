"""The build's skill points, for the panel's Skills tab.

A version's "skills" (from gear_import.read_skills) holds the guide's points in the
order it buys them: {"steps": [{"slug", "type", "remove"?}], "bar": [...], "names": {...}}.
Mobalytics gives slugs, so names come from the skill bar where it has them and from the
slug otherwise. A modifier's slug starts with its skill's: dance-of-knives-star-shards.
"""
import re
from collections import Counter

from gear_skill_names import pick_kind

SMALL = {"of", "and", "the", "to", "a", "an", "on", "in", "for"}


def slugify(text):
    text = text.casefold().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def title_from_slug(slug):
    words = slug.split("-")
    return " ".join(w if i and w in SMALL else w.capitalize() for i, w in enumerate(words))


class SkillPlan:
    """A version's skill points: the order to buy them in, and the totals."""

    def __init__(self, data):
        data = data or {}
        self.steps = [s for s in data.get("steps") or [] if s.get("slug")]
        self.bar = data.get("bar") or []
        self.names = dict(data.get("names") or {})
        self.want = Counter()
        for s in self.steps:
            self.want[s["slug"]] += -1 if s.get("remove") else 1
        self.bases = {s["slug"] for s in self.steps if s.get("type") == "basic"}
        self.bases |= set(self.bar)

    def parent(self, slug):
        """The skill a modifier belongs to (the longest skill name it starts with)."""
        heads = [b for b in self.bases if slug.startswith(b + "-")]
        return max(heads, key=len, default=None)

    def name(self, slug):
        if slug in self.names:
            return self.names[slug]
        parent = self.parent(slug)
        if parent:
            return title_from_slug(slug[len(parent) + 1:])
        return title_from_slug(slug)

    def kind(self, slug):
        """"skill", "passive", or for a node on a skill: "free" (a modifier such as Human
        that costs no point), "major", "minor" or "upgrade" (not in our name list)."""
        if slug in self.bases:
            return "skill"
        parent = self.parent(slug)
        return pick_kind(parent, slug) if parent else "passive"

    def _paid(self):
        """The steps that cost a skill point (free modifiers don't)."""
        return [s for s in self.steps if self.kind(s["slug"]) != "free"]

    def groups(self):
        """The normal Skills view: one entry per skill or passive, in the order the guide
        first puts a point in it. [{"slug", "name", "kind", "points", "free": [name, ...],
        "picks": [(name, kind), ...]}]: free modifiers (Human ...) apart, then the Major
        Upgrade before the Minor ones. Anything later refunded to nothing is left out."""
        out, by_slug = [], {}
        rank = {"major": 0, "minor": 1, "upgrade": 1}
        for step in self.steps:
            slug = step["slug"]
            if self.want[slug] <= 0:
                continue
            top = self.parent(slug) or slug
            if top not in by_slug:
                by_slug[top] = {"slug": top, "name": self.name(top), "kind": self.kind(top),
                                "points": max(0, self.want[top]), "free": [], "picks": []}
                out.append(by_slug[top])
            group, name, kind = by_slug[top], self.name(slug), self.kind(slug)
            if top == slug:
                continue
            if kind == "free":
                if name not in group["free"]:
                    group["free"].append(name)
            elif (name, kind) not in group["picks"]:
                group["picks"].append((name, kind))
        for group in out:
            group["picks"].sort(key=lambda p: rank[p[1]])  # stable: minors keep their order
        return out

    def order(self):
        """The levelling view: every point in order.
        [{"n": 1.., "skill": name, "pick": upgrade name or "", "kind", "count": "3 / 15",
          "remove": bool}]. Free modifiers are left out: they cost no point."""
        steps = self._paid()
        totals = Counter(s["slug"] for s in steps if not s.get("remove"))
        running = Counter()
        out = []
        for n, step in enumerate(steps, 1):
            slug, remove = step["slug"], bool(step.get("remove"))
            parent = self.parent(slug)
            if not remove:
                running[slug] += 1
            kind = self.kind(slug)
            count = "" if parent or remove or totals[slug] < 2 \
                else f"{running[slug]} / {totals[slug]}"
            out.append({"n": n, "skill": self.name(parent or slug),
                        "pick": self.name(slug) if parent else "", "kind": kind,
                        "count": count, "remove": remove})
        return out
