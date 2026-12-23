"""What gamepit reads from Steam: installed games, play time and what is
running. Steam's own files are only ever read."""
import os
import re
import shutil
import signal
from pathlib import Path

from .common import STEAM, detach, die


def libraries():
    index = STEAM / "config/libraryfolders.vdf"
    if not index.is_file():
        return []
    return [Path(p) for p in re.findall(r'"path"\s+"([^"]+)"', index.read_text(errors="ignore"))]


def manifests():
    for library in libraries():
        for manifest in sorted(library.glob("steamapps/appmanifest_*.acf")):
            found = dict(re.findall(r'"(appid|name|SizeOnDisk)"\s+"([^"]*)"',
                                    manifest.read_text(errors="ignore")))
            if found.get("appid"):
                yield {**found, "library": library}


def games():
    """Installed Steam games, without Proton and the runtimes."""
    for found in manifests():
        name = found.get("name", "")
        if not re.match(r"Proton|Steam Linux Runtime|Steamworks", name):
            yield found["appid"], name


def size_of(appid):
    return next((int(m.get("SizeOnDisk", 0)) for m in manifests() if m["appid"] == appid), 0)


def play_stats():
    """{app id: (last played, seconds played)} as Steam counted them."""
    stats = {}
    for config in STEAM.glob("userdata/*/config/localconfig.vdf"):
        text = config.read_text(errors="ignore")
        for block in re.finditer(r'\n(\t+)"(\d+)"\n\1\{(.*?)\n\1\}', text, re.S):
            values = dict(re.findall(r'"(LastPlayed|Playtime)"\s+"(\d+)"', block.group(3)))
            if values:
                old = stats.get(block.group(2), (0, 0))
                stats[block.group(2)] = (max(int(values.get("LastPlayed", 0)), old[0]),
                                         max(int(values.get("Playtime", 0)) * 60, old[1]))
    return stats


def processes():
    for process in Path("/proc").glob("[0-9]*"):
        try:
            yield process, (process / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue


def running():
    """App ids of the Steam games running now. Steam starts each one under a
    "reaper" process that carries its id."""
    found = set()
    for _, words in processes():
        if b"SteamLaunch" in words:
            found.update(w[6:].decode() for w in words if w.startswith(b"AppId="))
    return found


def stop(appid):
    """Close a running Steam game: the processes Steam marked as this game."""
    marks = {f"SteamAppId={appid}".encode(), f"SteamGameId={appid}".encode()}
    closed = 0
    for process, words in processes():
        try:
            variables = set((process / "environ").read_bytes().split(b"\0"))
        except OSError:
            continue
        client = words[0].endswith((b"/steam", b"steamwebhelper"))
        if variables & marks and not client and int(process.name) != os.getpid():
            try:
                os.kill(int(process.name), signal.SIGTERM)
                closed += 1
            except OSError:
                pass
    return closed


def open_url(url="steam://open/main"):
    """Show a Steam window, starting Steam if it is not running."""
    if not shutil.which("steam"):
        die("Steam is not installed")
    # Left running on its own: when Steam was closed, this process is Steam.
    detach(["steam", url])


def launch(appid):
    if not shutil.which("steam"):
        die("Steam is not installed")
    # -silent: if Steam has to start for this, it stays in the tray.
    detach(["steam", "-silent", "-applaunch", appid])


def compat_tools_used():
    """Proton versions Steam itself is set to use."""
    config = STEAM / "config/config.vdf"
    text = config.read_text(errors="ignore") if config.is_file() else ""
    at = text.find('"CompatToolMapping"')
    return set() if at < 0 else set(re.findall(r'"name"\s+"([^"]+)"', text[at:at + 20000]))
