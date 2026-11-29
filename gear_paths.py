"""Where things live.

The app's own files (icons, the example build) sit next to the code, or inside the
installed app. Everything the app writes (settings, saved builds, skill tree maps, the
error log) goes in Documents\\Gheed's Gear, so installing an update never touches it.
Before 1.0.5 that folder was Documents\\D4Gear; move_old_data() brings it across.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)          # running the installed .exe
APP = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
DATA = Path.home() / "Documents" / "Gheed's Gear"
OLD_DATA = Path.home() / "Documents" / "D4Gear"      # the folder's name before 1.0.5
# Where the screen reader file writes what the game says.
TTS_LOG = Path.home() / "Documents" / "D4ME" / "tts_log.txt"


def resource(name):
    """A file that ships with the app."""
    return APP / name


def data(name):
    """A file the app writes."""
    DATA.mkdir(parents=True, exist_ok=True)
    return DATA / name


def move_old_data(old=None, new=None, tries=8):
    """Moves everything from the old Documents\\D4Gear folder into the new one.

    Run once at start, before anything is written. A file that can't be moved yet (the
    updater may still be writing its log just after an update) is left where it is and
    moved on a later start. Where a file is in both folders the new one is kept and the
    old one stays put, so nothing is ever deleted or overwritten. Returns what was left.
    """
    old = Path(old or OLD_DATA)
    new = Path(new or DATA)
    if not old.is_dir():
        return []
    if not new.exists():
        for attempt in range(tries):       # the whole folder in one go, when nothing's open
            try:
                old.rename(new)
                return []
            except OSError:
                if attempt < tries - 1:
                    time.sleep(0.5)
    left = _move_into(old, new)
    try:
        old.rmdir()                        # only goes if it's empty now
    except OSError:
        pass
    return left


def _move_into(old, new):
    left = []
    new.mkdir(parents=True, exist_ok=True)
    for item in list(old.iterdir()):
        target = new / item.name
        if item.is_dir() and not item.is_symlink():
            moved = False
            if not target.exists():
                try:
                    os.replace(item, target)
                    moved = True
                except OSError:
                    pass
            if not moved:                  # merge it a file at a time
                left += _move_into(item, target)
                try:
                    item.rmdir()
                except OSError:
                    pass
        elif target.exists():
            left.append(item)              # keep the new one, leave the old one alone
        elif not _move_file(item, target):
            left.append(item)
    return left


def _move_file(item, target):
    try:
        os.replace(item, target)
        return True
    except OSError:
        pass
    try:                                   # on another drive: copy, then remove the old one
        shutil.copy2(item, target)
    except OSError:
        return False
    try:
        item.unlink()
        return True
    except OSError:                        # still in use: try again next start
        target.unlink(missing_ok=True)
        return False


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
