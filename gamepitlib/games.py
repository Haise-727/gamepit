"""What is in the library: finding games, adding them and their options."""
import re
import shlex
from pathlib import Path

from . import steam
from .common import (COMPAT, COVERS, HOME, die, game_of, notify, pick, slug, store_config)
from .saves import find_windows_home, import_settings


NOT_A_GAME = re.compile(r"unins|setup|install|redist|vcredist|dxsetup|crash(report|pad|handler)|"
                        r"unitycrash|dotnet|oalinst|cleanup|touchup|activation|launcherpatch|"
                        r"trainer|_x86\.exe$|patch|helper|cef|8za|checkenv|selector", re.I)


def find_exe(folder):
    """The most likely game executable in a folder, or None."""
    best = None
    for path in folder.rglob("*"):
        if path.suffix.lower() != ".exe" or NOT_A_GAME.search(path.name):
            continue
        parts = [p.lower() for p in path.relative_to(folder).parts]
        if any(p.startswith(("_", "redist", "support", "installer")) or p in ("engine", "aio")
               for p in parts[:-1]):
            continue
        name = path.stem.lower()
        score = (
            path.with_name(path.stem + "_Data").is_dir() * 100      # Unity
            + (name == "game") * 80                                  # RPG Maker
            + (name in re.sub(r"[^a-z0-9]", "", "".join(parts[:-1]))) * 40
            - ("shipping" in name) * 10
            - len(parts) * 5
            + min(path.stat().st_size / 10_000_000, 30))
        if best is None or score > best[0]:
            best = (score, path)
    return best and best[1]


def candidates(data):
    """Everything that could be added and is not in the library yet."""
    taken = {g.get("steam") for g in data["games"].values()}
    out = [{"id": slug(name), "name": name, "steam": appid}
           for appid, name in steam.games() if appid not in taken]
    known = [Path(g["exe"]) for g in data["games"].values() if g.get("exe")]
    for root in map(Path, data.get("folders", [])):
        if not root.is_dir():
            continue
        for folder in sorted(p for p in root.iterdir() if p.is_dir()):
            # A Steam install is listed through its manifests, and installers cannot run.
            if (folder / "steamapps").is_dir() or list(folder.glob("setup*.bin")):
                continue
            if any(folder in exe.parents for exe in known):
                continue
            exe = find_exe(folder)
            if exe:
                name = re.sub(r"\s*[\[(].*?[\])]", "", folder.name).strip()
                out.append({"id": slug(name), "name": name, "exe": str(exe), "folder": str(folder)})
    return sorted(out, key=lambda c: c["name"].lower())


def add(data, what, name=None, configs=True):
    """Put one game in the library: a candidate's id, or a path to an .exe."""
    if what.lower().endswith(".exe"):
        exe = Path(what).resolve()
        if not exe.is_file():
            die(f"{exe} does not exist")
        # Inside a games folder, the game is the folder right under it, however
        # deep its .exe sits.
        folder = exe.parent
        for root in (Path(r).resolve() for r in data.get("folders", [])):
            if root in exe.parents and exe.parent != root:
                folder = root / exe.relative_to(root).parts[0]
        name = name or re.sub(r"\s*[\[(].*?[\])]", "", folder.name).strip() or exe.stem
        ident, entry = slug(name), {"name": name, "exe": str(exe), "folder": str(folder)}
    else:
        match = [c for c in candidates(data) if c["id"] == what]
        if not match:
            die(f"nothing called {what!r} to add (see: gamepit candidates)")
        entry = match[0]
        ident = entry.pop("id")
        entry["name"] = name or entry["name"]
    if ident in data["games"]:
        die(f"{ident} is already in the library")
    data["games"][ident] = {**entry, "saves": []}
    data["windows_home"] = data["windows_home"] or find_windows_home()
    store_config(data)
    print(f"added {ident}")
    if configs:
        import_settings(data, ident)


def browse(data):
    """Add a picked .exe. Started from a menu, so the outcome is a notification."""
    start = next((f for f in data.get("folders", []) if Path(f).is_dir()), str(HOME))
    picked = pick("Choose the game's .exe", start)
    if not picked:
        return
    try:
        if not picked.lower().endswith(".exe"):
            die(f"{Path(picked).name} is not a .exe")
        add(data, picked)
    except SystemExit as error:
        notify("Game not added", str(error))
        raise
    notify("Game added", list(data["games"].values())[-1]["name"])


SWITCHES = ("hud", "sandbox", "favourite", "gamemode", "hidden")
OPTIONS = (*SWITCHES, "fps", "env", "verbs", "proton", "args", "exe")


def rename(data, ident, name):
    if not name.strip():
        die("a game needs a name")
    game_of(data, ident)["name"] = name.strip()
    store_config(data)


def set_option(data, ident, key, value):
    game = game_of(data, ident)
    if key in SWITCHES:
        if value not in ("true", "false"):
            die(f"{key} is true or false")
        game[key] = value == "true"
    elif key == "fps":
        if value and not (value.isdigit() and 20 <= int(value) <= 1000):
            die("the frame limit is a number from 20 to 1000, or nothing")
        game[key] = int(value) if value else 0
    elif key == "env":
        env = {}
        for pair in shlex.split(value):
            name, equals, setting = pair.partition("=")
            if not equals or not re.fullmatch(r"[A-Za-z_]\w*", name):
                die(f"write settings as NAME=value, not {pair!r}")
            if name in ("WINEPREFIX", "PROTONPATH"):
                die(f"gamepit sets {name} itself")
            env[name] = setting
        game[key] = env
    elif key == "verbs":
        verbs = value.split()
        if not all(re.fullmatch(r"[a-z0-9][a-z0-9_=.]*", v) for v in verbs):
            die("component names are winetricks names, such as vcrun2022")
        game[key] = verbs
    elif key == "proton":
        if value and not (COMPAT / value).is_dir():
            die(f"{value} is not in {COMPAT}")
        game[key] = value
    elif key == "args":
        game[key] = shlex.split(value)
    elif key == "exe":
        if game.get("steam"):
            die("Steam starts its own games")
        value = value or pick("Choose the game's .exe", str(Path(game["exe"]).parent))
        if not value:
            return
        exe = Path(value).resolve()
        if exe.suffix.lower() != ".exe" or not exe.is_file():
            die(f"{exe} is not a .exe")
        game["exe"] = str(exe)
        if Path(game["folder"]) not in exe.parents:
            game["folder"] = str(exe.parent)
        (COVERS / "icons" / (ident + ".ico")).unlink(missing_ok=True)
    else:
        die("the options are " + ", ".join(OPTIONS))
    store_config(data)
