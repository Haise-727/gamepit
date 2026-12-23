"""Where gamepit keeps things, and the helpers every part uses."""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HOME = Path.home()
CONFIG = HOME / ".config/gamepit/games.json"
STATE = HOME / ".local/state/gamepit"
DATA = HOME / ".local/share/gamepit"
CACHE = HOME / ".cache/gamepit"
PREFIXES = HOME / "Games/prefixes"
STEAM = HOME / ".local/share/Steam"
COMPAT = STEAM / "compatibilitytools.d"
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


def notify(title, body):
    """For things started from a menu or window, where nothing printed is seen."""
    subprocess.run(["notify-send", "-a", "gamepit", title, body], check=False)


def load():
    data = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    data.setdefault("store", "")
    data.setdefault("windows_home", "")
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
