"""Where gamepit keeps things, and the helpers every part uses."""
import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
CONFIG = HOME / ".config/gamepit/games.json"
STATE = HOME / ".local/state/gamepit"
DATA = HOME / ".local/share/gamepit"
CACHE = HOME / ".cache/gamepit"
PREFIXES = HOME / "Games/prefixes"


def find_steam():
    """The folder of whichever Steam is installed here."""
    chosen = os.environ.get("GAMEPIT_STEAM")
    if chosen:
        return Path(chosen)
    places = [HOME / place for place in (
        ".local/share/Steam",
        ".steam/steam",                                          # older installs link here
        ".steam/debian-installation",                            # Debian and Ubuntu
        ".var/app/com.valvesoftware.Steam/.local/share/Steam",   # Flatpak
        ".var/app/com.valvesoftware.Steam/data/Steam",
        "snap/steam/common/.local/share/Steam")]
    # A folder that only holds Proton versions is not an installed Steam.
    for marker in ("config/libraryfolders.vdf", "steamapps", "userdata"):
        for place in places:
            if (place / marker).exists():
                return place
    return places[0]


STEAM = find_steam()


def find_compat():
    """Where Proton versions live: Steam's folder for them, unless versions were
    already put in the usual place before this Steam was installed."""
    usual = HOME / ".local/share/Steam/compatibilitytools.d"
    return usual if any(usual.glob("GE-Proton*")) else STEAM / "compatibilitytools.d"


COMPAT = find_compat()
COVERS = DATA / "covers"
INFO = DATA / "info"
RUNTIMES = DATA / "runtimes"
RUNNING = STATE / "running"
HERE = Path(__file__).resolve().parent.parent
PICTURES = (".jpg", ".jpeg", ".png", ".webp")


# Where each root sits inside a Proton prefix, under drive_c/users.
ROOTS = {
    "AppData": "steamuser/AppData/Roaming",
    "LocalAppData": "steamuser/AppData/Local",
    "LocalLow": "steamuser/AppData/LocalLow",
    "Documents": "steamuser/Documents",
    "SavedGames": "steamuser/Saved Games",
    "PublicDocuments": "Public/Documents",
}


def die(message):
    sys.exit("gamepit: " + message)


def notify(about, body):
    """For things started from a menu or window, where nothing printed is seen.
    Every message is headed "gamepit"; `about` says what it is about, or is empty."""
    words = f"{about}: {body}" if about else body
    words = words.replace("\\", "\\\\")  # notify-send reads backslashes as escapes
    subprocess.run(["notify-send", "-a", "gamepit", "gamepit", words], check=False)


def load():
    try:
        data = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    except (ValueError, OSError) as error:
        die(f"cannot read {CONFIG}: {error}")
    data.setdefault("store", "")
    data.setdefault("windows_home", "")
    data.setdefault("agent_privacy", True)
    data.setdefault("show_hidden", False)
    data.setdefault("games", {})
    return data


def store_config(data):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(CONFIG)


def game_of(data, ident):
    if ident not in data["games"]:
        die(f"no game called {ident!r} (see: gamepit list)")
    return data["games"][ident]


def normal(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "game"


def prefix_of(ident, game):
    """The folder that stands in for a Windows install for this game."""
    if game.get("steam"):
        return STEAM / f"steamapps/compatdata/{game['steam']}/pfx"
    return PREFIXES / ident


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


@contextlib.contextmanager
def locked(name):
    """Keep two gamepit processes from rewriting one file at the same moment."""
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / f".{name}.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value))
    tmp.replace(path)


def dir_size(path):
    """Bytes used by the files in a folder. Links are not followed, so a save
    folder shared with Windows is not counted twice."""
    total, stack = 0, [path]
    while stack:
        try:
            with os.scandir(stack.pop()) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
        except OSError:
            continue
    return total


def detach(command, **more):
    """Start something that should outlive gamepit."""
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True, **more)


def download(url):
    import urllib.request  # slow to load, and only needed for this
    request = urllib.request.Request(url, headers={"User-Agent": "gamepit"})
    with urllib.request.urlopen(request, timeout=15) as answer:
        return answer.read()


PICKER = HOME / ".config/quickshell/ashura/scripts/ashura/pick-file"


def pick(title, start, directory=False):
    """Ask for one file or folder: Ashura's picker if it is there, else zenity or kdialog."""
    if PICKER.exists():
        command = [str(PICKER), "--title", title, "--folder", start] + (["--directory"] if directory else [])
    elif shutil.which("zenity"):
        command = ["zenity", "--file-selection", "--title", title, "--filename", start + "/"]
        command += ["--directory"] if directory else []
    elif shutil.which("kdialog"):
        command = ["kdialog", "--title", title,
                   "--getexistingdirectory" if directory else "--getopenfilename", start]
    else:
        die("no file window: install zenity, or give the path on the command line")
    return subprocess.run(command, capture_output=True, text=True).stdout.strip()
