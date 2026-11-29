"""Gheed's Gear: price checks on the item tooltip, and listing items from the app
("Press F8 to send to Gheed"). Talks to the trade site's open API; nothing here touches the game.

Settings (and the API key) are kept in Documents\\Gheed's Gear\\gheed.json.

All of this stays hidden (no prices, no F8, no Gheed's Gear button) until a tester code is
typed into Setup. Only a salted hash of the code is kept here, never the code itself.
"""
import hashlib
import json
import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import gear_panel

API = "https://gheeds-gear-production.up.railway.app"
SITE = "https://gheeds.framework.ou.studio"
REGIONS = {"americas": "Americas", "europe": "Europe", "asia": "Asia"}
DEFAULTS = {"api": API, "site": SITE, "key": "", "unlock": "", "season": True, "hardcore": False,
            "region": "europe", "prices": True}
UNLOCK_SALT = bytes.fromhex("321ac860d6f55aee")
UNLOCK_HASH = "a1d516bf8a98b43b6787a497e67d43e86c70db39d5e2ddc916b7fcd8b208de15"
SLOTS = {"helm", "chest", "gloves", "pants", "boots", "amulet", "ring", "weapon", "ranged",
         "offhand"}


def code_matches(code):
    """True for the tester code that turns on trading (spaces and case don't matter)."""
    code = re.sub(r"\s+", "", str(code)).upper()
    if not code:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", code.encode(), UNLOCK_SALT, 200_000).hex()
    return digest == UNLOCK_HASH


def gold(n):
    """2100000000 -> "2.1B" """
    for size, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= size:
            text = f"{n / size:.2f}".rstrip("0").rstrip(".")
            return text + unit
    return str(int(n))


def parse_gold(text):
    """ "2.5b", "750m", "1,500,000" -> number, or None."""
    text = str(text).strip().lower().replace(",", "").replace(" ", "")
    units = {"": 1, "k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}
    number, unit = (text[:-1], text[-1]) if text[-1:] in units and text[-1:] else (text, "")
    try:
        value = float(number) * units[unit]
    except ValueError:
        return None
    return int(round(value)) if value >= 1 else None


def game_line(line):
    """ "+10 Dexterity [1 - 20]" -> "+10 Dexterity": the line as shown without Advanced Tooltips."""
    return re.sub(r"\s*\+?\[[^\]]*\]%?", "", line).strip()


def payload(scan):
    """The item as the API wants it, or None if it can't be traded."""
    item = scan.item
    if scan.bound or item.slot not in SLOTS:
        return None
    stats = []
    for index, affix in enumerate(item.affixes):
        stat = {"name": affix.name[:80], "ga": bool(affix.ga)}
        if affix.name in item.values:
            stat["value"] = item.values[affix.name]
        if index < len(scan.stat_lines):
            stat["text"] = game_line(scan.stat_lines[index])[:120]
        stats.append(stat)
    out = {"name": gear_panel.title_case(item.name)[:80] or "Item", "rarity": item.rarity,
           "slot": item.slot, "kind": (scan.kind or "")[:40],
           "item_power": max(1, min(2000, scan.item_power or item.item_power or 1)),
           "stats": stats[:6], "account_bound": False}
    if item.dps:
        out["dps"] = item.dps
    if item.armor:
        out["armor"] = item.armor
    return out


class Gheed:
    def __init__(self, folder):
        self.path = Path(folder) / "gheed.json"
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        self.settings = {**DEFAULTS, **saved}
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.prices = {}            # item key -> Future of the API's answer
        self.unlocked = code_matches(self.settings["unlock"])

    def unlock(self, code):
        """Turns trading on if the code is right. Returns whether it is now on."""
        if not code_matches(code):
            return False
        self.unlocked = True
        self.save(unlock=re.sub(r"\s+", "", code).upper())
        return True

    def lock(self):
        self.unlocked = False
        self.save(unlock="")

    def save(self, **changes):
        self.settings.update(changes)
        self.prices.clear()         # season or mode may have changed
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.settings, indent=1), encoding="utf-8")

    @property
    def ready(self):
        return bool(self.settings["key"])

    def _call(self, method, path, body=None, signed=False):
        request = urllib.request.Request(
            self.settings["api"].rstrip("/") + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": "GheedsGear"})
        if signed:
            request.add_header("Authorization", f"Bearer {self.settings['key']}")
        try:
            with urllib.request.urlopen(request, timeout=15) as reply:
                return json.loads(reply.read().decode() or "{}")
        except urllib.error.HTTPError as error:
            try:
                message = json.loads(error.read().decode()).get("message")
            except ValueError:
                message = None
            raise RuntimeError(message or f"Gheed's Gear said no ({error.code})") from None
        except OSError as error:
            raise RuntimeError(f"Couldn't reach Gheed's Gear: {error}") from None

    def realm(self):
        return {"season": self.settings["season"], "hardcore": self.settings["hardcore"],
                "region": self.settings["region"]}

    # Price checks -------------------------------------------------------------------
    def price_line(self, key, scan):
        """A line for the tooltip: the price if known, else starts asking. None: not tradeable."""
        if not self.unlocked or not self.settings["prices"]:
            return None
        item = payload(scan)
        if item is None:
            return "Account Bound: can't be traded" if scan.bound else None
        future = self.prices.get(key)
        if future is None:
            realm = {"season": self.settings["season"], "hardcore": self.settings["hardcore"]}
            future = self.pool.submit(self._call, "POST", "/v1/price-check",
                                      {"item": item, "realm": realm})
            self.prices[key] = future
        if not future.done():
            return "Gheed: checking price…"
        if future.exception():
            self.prices.pop(key, None)   # try again next hover
            return "Gheed: price check failed"
        return self.describe(future.result())

    @staticmethod
    def describe(answer):
        price = answer.get("price")
        if not price:
            return "Gheed: no price yet" + (f" ({answer['count']} similar)" if answer.get("count") else "")
        basis = "sold" if answer.get("basis") == "sold" else "listed"
        return f"Gheed: ~{gold(price['typical'])} ({answer.get('count', 0)} {basis})"

    def suggested(self, key):
        future = self.prices.get(key)
        if future and future.done() and not future.exception():
            price = future.result().get("price")
            return price["typical"] if price else None
        return None

    # Listing ----------------------------------------------------------------------
    def send(self, scan, price, note=""):
        """A Future of the new listing."""
        item = payload(scan)
        if item is None:
            raise RuntimeError("Account Bound items can't be traded.")
        body = {"item": item, "realm": self.realm(), "price": int(price), "note": note[:200]}
        return self.pool.submit(self._call, "POST", "/v1/listings", body, True)

    def check_key(self):
        return self.pool.submit(self._call, "GET", "/v1/me", None, True)

    def listing_url(self, listing_id):
        return f"{self.settings['site'].rstrip('/')}/listing?id={listing_id}"
