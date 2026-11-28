"""Skill tree help: what the build wants for the skill under the mouse.

The game reads a skill's tooltip out when you hover it:
    Dance of Knives / RANK 19/15 / (Item Contribution: 4) / ...
and a modifier's:
    Star Shards / <what it does> / You may only select one modifier. / [Not Yet Learned]
"""
import re
from collections import Counter
from dataclasses import dataclass

RANK = re.compile(r"^RANK (\d+)/(\d+)$")
FROM_ITEMS = re.compile(r"^\(Item Contribution: (\d+)\)$")
SPENT = re.compile(r"^(\d+) points spent$")
ONE_MODIFIER = "You may only select one modifier."
SMALL = {"of", "and", "the", "to", "a", "an", "on", "in", "for"}


def slugify(text):
    text = text.casefold().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def title_from_slug(slug):
    words = slug.split("-")
    return " ".join(w if i and w in SMALL else w.capitalize() for i, w in enumerate(words))


@dataclass
class Hovered:
    name: str
    kind: str                      # "skill" or "modifier"
    rank: int = 0                  # shown rank, including points from items
    from_items: int = 0
    learned: bool = False
    text: str = ""

    @property
    def bought(self):
        return max(0, self.rank - self.from_items)


def read_tooltip(lines):
    """The last skill or modifier tooltip in these lines, or None."""
    lines = [x.strip() for x in lines]
    found = None
    for i, line in enumerate(lines):
        if i >= 1 and RANK.match(line):
            found = ("skill", i)
        elif i >= 2 and line == ONE_MODIFIER:
            found = ("modifier", i)
    if not found:
        return None
    kind, i = found
    if kind == "skill":
        rank = int(RANK.match(lines[i]).group(1))
        items = FROM_ITEMS.match(lines[i + 1]) if i + 1 < len(lines) else None
        return Hovered(lines[i - 1], "skill", rank, int(items.group(1)) if items else 0,
                       rank > 0, " ".join(lines[i + 1:]))
    after = lines[i + 1:i + 3]
    return Hovered(lines[i - 2], "modifier", learned="Not Yet Learned" not in after,
                   text=" ".join([lines[i - 1]] + lines[i + 1:]))


class SkillPlan:
    """A version's skill points: the order to buy them in, and the totals."""

    def __init__(self, data):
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

    def label(self, slug):
        parent = self.parent(slug)
        return f"{self.name(parent)}: {self.name(slug)}" if parent else self.name(slug)

    def modifiers(self, parent):
        return [s for s in self.want if self.want[s] > 0 and self.parent(s) == parent]

    def skill_in(self, text):
        """The build skill a description talks about, if any."""
        text = text.casefold()
        hits = [b for b in self.bases if self.name(b).casefold() in text]
        return max(hits, key=lambda b: len(self.name(b)), default=None)


class SkillHelper:
    """Turns hovered skill tooltips into advice. Call use() when the version changes."""

    def __init__(self):
        self.plan = None
        self.spent = None          # skill points spent, read when the tree opens
        self.tab = ""
        self.last_skill = None
        self.last_key = None       # the node last hovered, named like the build's skills
        self.known = {}            # node -> points bought (1 or 0 for modifiers)
        self.opened = False        # a skill tree text was read since the last check

    def use(self, data):
        self.plan = SkillPlan(data) if data and data.get("steps") else None

    def watch(self, lines):
        for line in lines:
            line = line.strip()
            if line in ("Skill Tree", "Paragon"):
                self.tab = line
            m = SPENT.match(line)
            if m and self.tab != "Paragon":
                self.spent = int(m.group(1))
                self.opened = True

    def advise(self, lines):
        """(verdict, lines) for a hovered skill or modifier, or None."""
        self.watch(lines)
        hovered = read_tooltip(lines)
        if not hovered:
            return None
        self.opened = True
        plan = self.plan
        if not plan:
            return "Skill", ["No skill data for this version.",
                             "Import the build again to add skills."]
        if hovered.kind == "skill":
            slug = slugify(hovered.name)
            self.last_skill = self.last_key = slug
            self.last_kind = "skill"
            self.known[slug] = hovered.bought
            verdict, out = self._skill(hovered, slug)
        else:
            slug, verdict, out = self._modifier(hovered)
        return verdict, out + self._order(slug)

    def _skill(self, hovered, slug):
        want, have = max(0, self.plan.want[slug]), hovered.bought
        extra = [f"Rank {hovered.rank} = {have} bought + {hovered.from_items} from items"] \
            if hovered.from_items else []
        if not want:
            if have:
                return f"Refund {have}", ["Not in this build"] + extra
            return "Skip", ["Not in this build"] + extra
        line = f"Build: {want} points, you have {have}"
        if have < want:
            return f"Add {want - have}", [line] + extra
        if have > want:
            return f"Refund {have - want}", [line] + extra
        return "Done", [line] + extra

    def _modifier(self, hovered):
        plan = self.plan
        parent = plan.skill_in(hovered.text)
        if parent is None:  # the skill whose branch the mouse is on, even if not in the build
            parent = self.last_skill
        tail = "-" + slugify(hovered.name)
        options = [s for s in plan.want if plan.want[s] > 0 and s.endswith(tail)]
        slug = next((s for s in options if plan.parent(s) == parent), None)
        if slug is None and parent is None and len(options) == 1:
            slug = options[0]
        self.last_kind = "modifier"
        self.last_key = slug or (f"{parent}-{slugify(hovered.name)}" if parent
                                 else slugify(hovered.name))
        self.known[self.last_key] = int(hovered.learned)
        if slug:
            return slug, ("Done" if hovered.learned else "Learn"), \
                [f"Build takes this ({plan.name(plan.parent(slug))})"]
        out = ["Not in this build"]
        if parent in plan.bases:
            takes = [plan.name(s) for s in plan.modifiers(parent)]
            out.append(f"Build takes for {plan.name(parent)}: " +
                       (", ".join(takes) if takes else "none"))
        return None, ("Refund" if hovered.learned else "Skip"), out

    def _order(self, slug):
        """Where the levelling path is up to, from points spent."""
        steps, spent = self.plan.steps, self.spent
        if spent is None or spent >= len(steps):
            return []
        out = [f"Next point ({spent + 1} of {len(steps)}): {self.plan.label(steps[spent]['slug'])}"]
        if slug:
            later = [i + 1 for i, s in enumerate(steps[spent:], spent) if s["slug"] == slug]
            if later:
                out.append("This one at point " + ", ".join(map(str, later[:6])) +
                           ("…" if len(later) > 6 else ""))
        return out

    def marks(self):
        """What to draw on each node of the tree: {node: (text, style)}.
        style is "add", "done", "refund" or "next"."""
        plan = self.plan
        if not plan:
            return {}
        out = {}
        for slug, want in plan.want.items():
            if want <= 0:
                continue
            have = self.known.get(slug)
            if slug in plan.bases:
                if have is None:
                    out[slug] = (str(want), "add")
                elif have < want:
                    out[slug] = (f"+{want - have}", "add")
                elif have > want:
                    out[slug] = (f"-{have - want}", "refund")
                else:
                    out[slug] = ("\u2713", "done")
            else:
                out[slug] = ("\u2713", "done") if have else ("1", "add")
        for slug, have in self.known.items():
            if have and plan.want[slug] <= 0:
                out[slug] = ("\u2715", "refund")
        steps = plan.steps
        if self.spent is not None and self.spent < len(steps):
            slug = steps[self.spent]["slug"]
            out[slug] = (f"next: {out.get(slug, ('', ''))[0]}".rstrip(": "), "next")
        return out

    def unplaced(self, placed):
        """Build skills the overlay can't draw yet because they were never hovered."""
        if not self.plan:
            return []
        return [self.plan.label(s) for s, want in self.plan.want.items()
                if want > 0 and s not in placed]
