"""Builds browser_button.js (one line, for a bookmark) from the button's parts.

    python tools/make_button.py

tools/browser_button_core.js is the build reader; tools/browser_button_paragon.js
is the paragon reader and the scanning screen; tools/browser_button_ib.js reads a
build on InfinityBuilds and tools/browser_button_mx.js one on Maxroll. They are
written so their lines can be
joined: no // comments, and every statement ends with a semicolon.
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def squash(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    lines = [line.strip() for line in text.splitlines()]
    return " ".join(line for line in lines if line)


def build():
    core = (HERE / "browser_button_core.js").read_text(encoding="utf-8").strip()
    paragon = squash((HERE / "browser_button_paragon.js").read_text(encoding="utf-8"))
    infinity = squash((HERE / "browser_button_ib.js").read_text(encoding="utf-8"))
    maxroll = squash((HERE / "browser_button_mx.js").read_text(encoding="utf-8"))
    script = core.replace("/*PARAGON*/", paragon + " " + infinity + " " + maxroll)
    assert "/*" not in script and "//" not in script.replace("://", "")
    return script


if __name__ == "__main__":
    out = HERE.parent / "browser_button.js"
    out.write_text(build() + "\n", encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size} bytes")
