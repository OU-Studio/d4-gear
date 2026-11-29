"""Where things live.

The app's own files (icons, the example build) sit next to the code, or inside the
installed app. Everything the app writes (settings, saved builds, skill tree maps, the
error log) goes in Documents\\D4Gear, so installing an update never touches it.
"""
import json
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)          # running the installed .exe
APP = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
DATA = Path.home() / "Documents" / "D4Gear"
# Where the screen reader file writes what the game says.
TTS_LOG = Path.home() / "Documents" / "D4ME" / "tts_log.txt"


def resource(name):
    """A file that ships with the app."""
    return APP / name


def data(name):
    """A file the app writes."""
    DATA.mkdir(parents=True, exist_ok=True)
    return DATA / name


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    spare = path.with_suffix(".tmp")
    spare.write_text(json.dumps(value, indent=1), encoding="utf-8")
    spare.replace(path)
