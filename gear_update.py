"""Updates: on launch, ask GitHub for the newest release; if it's newer, offer it.

"Update now" downloads that release's installer and runs it quietly; the installer closes
the app, updates it and opens it again. Your builds and settings (Documents\\Gheed's Gear) are
never touched by an update.
"""
import json
import os
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path

import gear_paths as paths
from version import NAME, REPO, VERSION

LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
INSTALLER = re.compile(r"GheedsGear-Setup-.*\.exe$", re.I)


def as_tuple(version):
    """ "v1.10.2" -> (1, 10, 2), so versions compare properly."""
    return tuple(int(n) for n in re.findall(r"\d+", version)[:3]) or (0,)


def _get(url, timeout=10):
    request = urllib.request.Request(url, headers={
        "User-Agent": f"GheedsGear/{VERSION}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=timeout) as reply:
        return json.loads(reply.read().decode())


def check(current=VERSION, fetch=_get):
    """The newer release, as {"version", "notes", "url", "size"}, or None.
    Releases the user chose to skip are left out."""
    release = fetch(LATEST)
    version = release.get("tag_name", "")
    if as_tuple(version) <= as_tuple(current):
        return None
    if paths.read_json(paths.data("update.json"), {}).get("skip") == version:
        return None
    asset = next((a for a in release.get("assets", []) if INSTALLER.search(a.get("name", ""))), None)
    if not asset:
        return None
    return {"version": version.lstrip("vV"), "tag": version, "notes": release.get("body") or "",
            "url": asset["browser_download_url"], "size": asset.get("size", 0)}


def skip(update):
    paths.write_json(paths.data("update.json"), {"skip": update["tag"]})


def download(update, progress=lambda done, total: None):
    """Saves the installer to a temporary folder and returns its path."""
    target = Path(tempfile.gettempdir()) / f"GheedsGear-Setup-{update['version']}.exe"
    request = urllib.request.Request(update["url"], headers={"User-Agent": f"GheedsGear/{VERSION}"})
    with urllib.request.urlopen(request, timeout=30) as reply, open(target, "wb") as out:
        total = int(reply.headers.get("Content-Length") or update.get("size") or 0)
        done = 0
        while chunk := reply.read(256 * 1024):
            out.write(chunk)
            done += len(chunk)
            progress(done, total)
    if total and done != total:
        raise OSError("The download was cut short. Try again.")
    return target


def install(installer):
    """Starts the installer quietly. The caller should quit straight after."""
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([str(installer), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-",
                      "/UPDATE=1", f"/LOG={paths.data('update-install.log')}"], creationflags=flags, close_fds=True,
                     cwd=os.path.dirname(str(installer)))


def can_update():
    """Only the installed app updates itself; running from the code doesn't."""
    return paths.FROZEN


__all__ = ["check", "download", "install", "skip", "can_update", "NAME"]
