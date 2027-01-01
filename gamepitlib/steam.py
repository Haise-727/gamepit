"""What gamepit reads from Steam: installed games, play time and what is
running. Steam's own files are only ever read."""
import os
import re
import shutil
import signal
import time
from pathlib import Path

from .common import HOME, STEAM, detach, die


FLATPAK = "com.valvesoftware.Steam"


def command():
    """How to start the Steam client that owns STEAM, or None."""
    if FLATPAK in STEAM.parts:
        return ["flatpak", "run", FLATPAK] if shutil.which("flatpak") else None
    if "snap" in STEAM.parts and shutil.which("snap"):
        return ["snap", "run", "steam"]
    return ["steam"] if shutil.which("steam") else None


def libraries():
    index = STEAM / "config/libraryfolders.vdf"
    if not index.is_file():
        return []
    found = [Path(p) for p in re.findall(r'"path"\s+"([^"]+)"', index.read_text(errors="ignore"))]
    if FLATPAK in STEAM.parts:  # it may write paths as they are inside its sandbox
        inside = HOME / ".var/app" / FLATPAK
        found = [inside / p.relative_to(HOME) if not p.is_dir() and HOME in p.parents else p
                 for p in found]
    return found


def manifests():
    for library in libraries():
        for manifest in sorted(library.glob("steamapps/appmanifest_*.acf")):
            found = dict(re.findall(r'"(appid|name|installdir|SizeOnDisk)"\s+"([^"]*)"',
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


def started(appid):
    """When the running Steam game was started, in seconds since 1970, or 0."""
    for process, words in processes():
        if b"SteamLaunch" in words and f"AppId={appid}".encode() in words:
            try:
                after = int((process / "stat").read_text().rpartition(")")[2].split()[19])
                boot = next(line for line in Path("/proc/stat").read_text().splitlines()
                            if line.startswith("btime "))
            except (OSError, ValueError, IndexError, StopIteration):
                continue
            return int(boot.split()[1]) + after // os.sysconf("SC_CLK_TCK")
    return 0


# the steps Steam writes down while it starts a game, in words
STEPS = {
    "CheckShaderDepotManifest": "Checking shaders",
    "ProcessingShaderCache": "Preparing shaders",
    "RunningInstallScript": "First time setup",
    "SynchronizingCloud": "Syncing saves",
    "SynchronizingStats": "Syncing achievements",
    "SynchronizingControllerConfig": "Syncing the controller layout",
    "ShowEula": "An agreement to accept",
    "ShowInterstitials": "Starting the game",
    "SiteLicenseSeatCheckout": "Starting the game",
    "DelayLaunch": "Starting the game",
    "CreatingProcess": "Starting the game",
    "WaitingGameWindow": "Waiting for the window",
    "Completed": "Waiting for the window",
}
STEP = re.compile(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] GameAction \[AppID (\d+), [^\]]*\] : "
                  r"LaunchApp (changed task to|waiting for user response to|continues with user response) "
                  r'"?(\w+)')
RELEASED = re.compile(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] ReleaseSession: appID (\d+) ")


def log_lines(name, size=65536):
    """The last lines of one of Steam's logs."""
    try:
        with open(STEAM / "logs" / name, "rb") as log:
            log.seek(0, 2)
            log.seek(max(0, log.tell() - size))
            return log.read().decode(errors="ignore").splitlines()
    except OSError:
        return []


def stamp(text):
    return time.mktime(time.strptime(text, "%Y-%m-%d %H:%M:%S"))


def launch_progress(appid, since):
    """What Steam says about a launch begun at `since`: the step it is on, in
    words, whether it is waiting for an answer from you, and whether the game has
    ended. Steam writes these down itself; a client that does not is no harm."""
    step, waiting, ended = "", None, False
    for line in log_lines("console_log.txt"):
        found = STEP.match(line)
        if not found or found.group(2) != appid or stamp(found.group(1)) < since - 2:
            continue
        kind, task = found.group(3), found.group(4)
        step = STEPS.get(task, step)
        waiting = stamp(found.group(1)) if kind.startswith("waiting") else None
    for line in log_lines("compat_log.txt"):
        found = RELEASED.match(line)
        if found and found.group(2) == appid and stamp(found.group(1)) >= since - 2:
            ended = True
    # Steam passes through most of these questions by itself within a second.
    return {"step": step, "asking": bool(waiting) and time.time() - waiting > 3 and not ended,
            "ended": ended}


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
    client = command() or die("Steam is not installed")
    # Left running on its own: when Steam was closed, this process is Steam.
    detach([*client, url])


def launch(appid):
    client = command() or die("Steam is not installed")
    # -silent: if Steam has to start for this, it stays in the tray.
    detach([*client, "-silent", "-applaunch", appid])


def compat_tools_used():
    """Proton versions Steam itself is set to use."""
    config = STEAM / "config/config.vdf"
    text = config.read_text(errors="ignore") if config.is_file() else ""
    at = text.find('"CompatToolMapping"')
    return set() if at < 0 else set(re.findall(r'"name"\s+"([^"]+)"', text[at:at + 20000]))
