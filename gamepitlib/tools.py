"""The rest of looking after games: installing from a setup program, running
other programs in a game's folder, and seeing and freeing the space used."""
import os
import re
import shutil
import time
from pathlib import Path

from . import art, launch, proton, steam
from .common import (CACHE, HOME, PREFIXES, STATE, detach, die, dir_size, game_of, notify, pick,
                     read_json, slug, store_config, write_json)
from .games import NOT_A_GAME, mark_hidden_for_agents
from .saves import import_settings

INSTALLS = STATE / "installs"


def keep_user_files(ident, prefix, why):
    """Copy a prefix's user folder aside before the prefix is deleted. The whole
    folder, not only what looks like a save: a guess could miss one."""
    users = prefix / "drive_c/users"
    if not users.is_dir():
        return None
    target = STATE / "backups" / ident / f"{why}-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copytree(users, target, symlinks=True, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("Temp", "*Cache*", "*cache*", "CrashDumps"))
    return target


def delete_prefix(ident, why):
    prefix = PREFIXES / ident
    if prefix.is_dir() and not prefix.is_symlink():
        keep_user_files(ident, prefix, why)
        # rmtree removes links, never what they point to, so shared saves stay.
        shutil.rmtree(prefix)
    shutil.rmtree(CACHE / ident, ignore_errors=True)


def remove(data, ident, delete_files=False):
    """Take a game off the list. Its own files are never touched; its Windows
    folder on Linux goes too only when asked."""
    game = game_of(data, ident)
    if launch.is_running(ident):
        die("close the game first")
    if delete_files and not game.get("steam"):
        delete_prefix(ident, "removed")
    art.forget(ident)
    mark_hidden_for_agents(game, False)
    del data["games"][ident]
    store_config(data)


def leftovers(data):
    """Windows folders that belong to no game in the library."""
    used = set(data["games"]) | {record["id"] for record in installs()}
    if not PREFIXES.is_dir():
        return []
    return [{"name": p.name, "size": dir_size(p)} for p in sorted(PREFIXES.iterdir())
            if p.is_dir() and not p.is_symlink() and p.name not in used]


def delete_leftover(data, name):
    if name not in {entry["name"] for entry in leftovers(data)}:
        die(f"{name!r} is not a leftover folder")
    delete_prefix(name, "deleted")


def space(data):
    """What takes up room, measured now."""
    games = []
    for ident, game in data["games"].items():
        info = art.info_of(ident)
        prefix = PREFIXES / ident
        inside = bool(game.get("exe")) and prefix in Path(game["exe"]).parents
        games.append({"id": ident, "name": game["name"], "steam": game.get("steam", ""),
                      "size": info.get("size", 0), "inside": inside,
                      "prefix": 0 if game.get("steam") else dir_size(prefix)})
    games.sort(key=lambda g: -g["prefix"])
    shared = [{"name": name, "size": dir_size(path)} for name, path in (
        ("Proton's runtime", HOME / ".local/share/umu"),) if path.is_dir()]
    return {"games": games, "leftovers": leftovers(data), "shared": shared,
            "protons": proton.installed(data), "free": shutil.disk_usage(HOME).free}


# ---------------------------------------------------------------- other programs

def run_in(data, ident, what, program=""):
    """Run something else in a game's Windows folder: a patch or settings tool,
    Wine's own settings, or show the folder."""
    game = game_of(data, ident)
    if game.get("steam"):
        die("Steam looks after this game's Windows folder")
    prefix = PREFIXES / ident
    if not (prefix / "drive_c").is_dir():
        die("play it once first: its Windows folder does not exist yet")
    if what == "folder":
        detach(["xdg-open", str(prefix / "drive_c")])
        return
    if what == "winecfg":
        command, at = ["winecfg"], prefix
    elif what == "program":
        program = program or pick("Choose a program to run for this game", str(Path(game["exe"]).parent))
        if not program:
            return
        path = Path(program).resolve()
        command, at = windows_command(path), path.parent
    else:
        die("the tools are program, winecfg and folder")
    log = STATE / "logs" / f"{ident}.tool.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    wrap = launch.wrapper(data, ident, game, prefix, read=(() if at == prefix else (at,)))
    with log.open("w") as out:
        code = launch.starter(wrap, launch.environment(game, prefix), out, at)(*command)
    if code:
        notify(game["name"], f"The program ended with code {code}. Log: {log}")


def windows_command(path):
    """How to start a .exe, .msi or .bat."""
    kind = path.suffix.lower()
    if kind not in (".exe", ".msi", ".bat") or not path.is_file():
        die(f"{path.name} is not a Windows program")
    # A .bat goes as it is: "cmd /c" reads a Linux path as switches and splits on &.
    return ["msiexec", "/i", str(path)] if kind == ".msi" else [str(path)]


# ---------------------------------------------------------------- installing

def title_from(setup):
    """A game's name guessed from its setup file."""
    name = re.sub(r"[\[(].*?[\])]", " ", setup.stem)
    name = re.sub(r"[_.\-]+", " ", name)
    name = re.sub(r"(?i)\b(setup|installer|install|gog|multi\d*|win(32|64)?|x64|x86|v?\d+( \d+)+)\b",
                  " ", name)
    name = " ".join(name.split())
    if not name:
        return setup.parent.name
    return name.title() if name.islower() else name


def free_ident(data, name):
    base = ident = slug(name)
    number = 2
    while ident in data["games"] or (PREFIXES / ident).exists() or (INSTALLS / f"{ident}.json").exists():
        ident, number = f"{base}-{number}", number + 1
    return ident


def programs(root):
    """Programs under a folder that could be a game, the largest first."""
    if not root or not root.is_dir():
        return []
    windows = {"windows", "temp", "common files", "internet explorer", "windows media player",
               "windows nt", "microsoft", "microsoft.net", "windowsapps"}
    found = []
    for folder, names, files in os.walk(root):
        names[:] = [n for n in names
                    if n.lower() not in windows and not os.path.islink(os.path.join(folder, n))]
        found += [Path(folder) / f for f in files
                  if f.lower().endswith(".exe") and not NOT_A_GAME.search(f)]
    return sorted(found, key=lambda p: -p.stat().st_size)


def installs():
    """Installs that are running or waiting to be told which program is the game."""
    records = []
    for path in sorted(INSTALLS.glob("*.json")):
        record = read_json(path, None)
        if not record:
            continue
        if record["state"] == "running" and not Path(f"/proc/{record['pid']}").exists():
            record["state"] = "failed"
        records.append(record)
    return records


def install(data, setup="", name=""):
    """Run a setup program in a new Windows folder, then offer the programs it
    left behind. A folder on the games drive is shown to it as drive G:."""
    folders = [Path(f) for f in data.get("folders", []) if Path(f).is_dir()]
    setup = setup or pick("Choose the setup program", str(folders[0] if folders else HOME))
    if not setup:
        return
    setup = Path(setup).resolve()
    command = windows_command(setup)
    name = name or title_from(setup)
    ident = free_ident(data, name)
    prefix = PREFIXES / ident
    prefix.mkdir(parents=True)
    target = None
    if folders:
        target, number = folders[0] / name, 2
        while target.exists() and any(target.iterdir()):
            target, number = folders[0] / f"{name} {number}", number + 1
        target.mkdir(exist_ok=True)
    record = {"id": ident, "name": name, "setup": str(setup), "target": str(target or ""),
              "state": "running", "pid": os.getpid(), "exes": []}
    where = INSTALLS / f"{ident}.json"
    write_json(where, record)
    log = STATE / "logs" / f"{ident}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    entry = {"name": name, "exe": str(setup)}
    wrap = launch.wrapper(data, ident, entry, prefix, write=[target] if target else [],
                          read=(setup.parent,))
    try:
        with log.open("w") as out:
            start = launch.starter(wrap, launch.environment(entry, prefix), out, setup.parent)
            start("wineboot", "-u")
            drive = prefix / "dosdevices/g:"
            if target and drive.parent.is_dir() and not drive.is_symlink():
                drive.symlink_to(target)
            before = set(programs(prefix / "drive_c"))
            if target:
                notify(f"Installing {name}", "To keep it on the games drive, install it to G:\\")
            start(*command)
        found = programs(target) + [p for p in programs(prefix / "drive_c") if p not in before]
        record.update(state="choose" if found else "nothing", exes=[str(p) for p in found[:8]])
    finally:
        if record["state"] == "running":
            record["state"] = "failed"
        write_json(where, record)
    notify(name, "Installed. Choose the program that starts the game, on the Add games page."
           if found else f"The setup ended without leaving a program. Log: {log}")


def install_record(ident):
    record = read_json(INSTALLS / f"{ident}.json", None)
    if not record:
        die(f"nothing is being installed as {ident!r}")
    return record


def drop_record(record):
    (INSTALLS / f"{record['id']}.json").unlink(missing_ok=True)
    target = Path(record["target"]) if record["target"] else None
    if target and target.is_dir() and not any(target.iterdir()):
        target.rmdir()


def install_finish(data, ident, exe):
    record = install_record(ident)
    exe = Path(exe).resolve()
    if not exe.is_file():
        die(f"{exe} does not exist")
    target = Path(record["target"]) if record["target"] else None
    folder = target if target and target in exe.parents else exe.parent
    data["games"][ident] = {"name": record["name"], "exe": str(exe), "folder": str(folder), "saves": []}
    store_config(data)
    drop_record(record)
    import_settings(data, ident)


def install_cancel(data, ident):
    """Forget an install, with the Windows folder made for it. What it wrote to
    the games drive stays."""
    record = install_record(ident)
    if record["state"] == "running":
        die("close the setup program first")
    if ident not in data["games"]:
        delete_prefix(ident, "cancelled")
    drop_record(record)
