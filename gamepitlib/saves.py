"""Saves and settings: bringing them over from Windows, and sharing one copy
between the two systems. Nothing here deletes a save without keeping a copy."""
import json
import re
import shutil
import time
from pathlib import Path

from . import steam
from .common import (HERE, PREFIXES, ROOTS, STATE, die, game_of, normal, prefix_of,
                     store_config)


def save_dirs(data, ident):
    """(root, relative path, shared folder) for every save folder of a game."""
    out = []
    for spec in data["games"][ident].get("saves", []):
        root, rel = spec.split(":", 1)
        shared = Path(data["store"]) / ident / root / Path(rel).name
        out.append((root, rel, shared))
    return out


def merge(src, dst):
    """Copy files that are missing or newer in src. Nothing is deleted."""
    count = 0
    for path in src.rglob("*"):
        if not path.is_file():
            continue
        target = dst / path.relative_to(src)
        if target.exists() and target.stat().st_mtime >= path.stat().st_mtime - 2:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        # No copying of times: the data drive (NTFS) refuses it for other users.
        # A copy is therefore dated now, and only a later change beats it.
        shutil.copyfile(path, target)
        count += 1
    return count


def backup(data, ident, keep=10):
    """Snapshot the shared saves before the game can touch them."""
    source = Path(data["store"] or "/nonexistent") / ident
    if not source.is_dir():
        return
    dest = STATE / "backups" / ident
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, dest / time.strftime("%Y%m%d-%H%M%S"), dirs_exist_ok=True)
    # Only these dated ones take turns. Copies with a name (made when saves were first
    # shared, or before a prefix was deleted) lie here too and stay.
    for old in sorted(p for p in dest.iterdir() if p.name[:1].isdigit())[:-keep]:
        shutil.rmtree(old)


def find_windows_home():
    """The Windows user with the most app data: the one a person actually uses."""
    best = None
    for line in Path("/proc/mounts").read_text().splitlines():
        mount = Path(line.split()[1].replace("\\040", " "))
        if mount == Path("/"):
            continue
        try:
            users = list((mount / "Users").iterdir())
        except OSError:
            continue
        for user in users:
            try:
                size = sum(1 for part in ("Local", "Roaming") for _ in (user / "AppData" / part).iterdir())
            except OSError:
                continue
            if user.name not in ("Default", "Public") and (best is None or size > best[0]):
                best = (size, user)
    return str(best[1]) if best else ""


def windows_source(data, root, rel):
    """The folder on the Windows drive that holds this save, or None."""
    home = Path(data["windows_home"] or "/nonexistent")
    if root == "PublicDocuments":
        bases = [home.parent / "Public/Documents"]
    elif root == "Documents":
        # OneDrive moves Documents, sometimes under a translated name.
        bases = [home / "Documents", *sorted(home.glob("OneDrive*/*"))]
    else:
        bases = [home / ROOTS[root].removeprefix("steamuser/")]
    for base in bases:
        if (base / rel).is_dir():
            return base / rel
    return None


def link_saves(data, ident, prefix):
    """Point each save folder in the prefix at the shared one."""
    for root, rel, shared in save_dirs(data, ident):
        inside = prefix / "drive_c/users" / ROOTS[root] / rel
        source = windows_source(data, root, rel)
        if source and not source.is_symlink() and not (shared.is_dir() and any(shared.iterdir())):
            merge(source, shared)
        shared.mkdir(parents=True, exist_ok=True)
        if inside.is_symlink():
            if inside.resolve() == shared.resolve():
                continue
            inside.unlink()
        elif inside.exists():
            merge(inside, shared)
            inside.rename(unused(inside.with_name(f"{inside.name}.before-link-{int(time.time())}")))
        inside.parent.mkdir(parents=True, exist_ok=True)
        inside.symlink_to(shared, target_is_directory=True)


# Folders that are never one game's own, so never worth copying.
SHARED = {"microsoft", "temp", "packages", "programs", "nvidia", "google", "mozilla",
          "steam", "epicgames", "games", "mygames", "crashdumps", "unrealengine",
          "applicationdata", "localsettings"}


def game_names(game):
    """What this game's settings folder could be called."""
    names = {game["name"]}
    if game.get("exe"):
        folder = Path(game.get("folder") or Path(game["exe"]).parent)
        names |= {Path(game["exe"]).stem, folder.name}
        if folder.is_dir():
            # An Unreal project folder names its own settings folder. Other
            # subfolders (Logs, Data) are too common to go by.
            names |= {p.name for p in folder.iterdir()
                      if p.name != "Engine" and ((p / "Binaries").is_dir() or (p / "Content").is_dir())}
    return {n for n in map(normal, names) if len(n) >= 4} - SHARED - {
        "engine", "game", "data", "system", "redist", "commonredist", "binaries"}


def windows_folders(data, game):
    """(root, relative path) of this game's folders on the Windows side."""
    names = game_names(game)
    found = []
    home = Path(data["windows_home"] or "/nonexistent")
    for root, inside in ROOTS.items():
        if root == "PublicDocuments":
            bases = [home.parent / "Public/Documents"]
        elif root == "Documents":
            bases = [home / "Documents", *sorted(home.glob("OneDrive*/*"))]
        else:
            bases = [home / inside.removeprefix("steamuser/")]
        for base in bases:
            if not base.is_dir():
                continue
            for folder in base.iterdir():
                if not folder.is_dir():
                    continue
                if normal(folder.name) in names:
                    found.append((root, folder.name, folder))
                elif normal(folder.name) not in SHARED - {"games", "mygames"}:
                    # Publisher/Game layouts, one level down.
                    try:
                        found += [(root, f"{folder.name}/{p.name}", p) for p in folder.iterdir()
                                  if p.is_dir() and normal(p.name) in names]
                    except OSError:
                        continue
    return found


def import_settings(data, ident):
    """Copy this one game's folders from Windows. Once, and never over newer files."""
    game = game_of(data, ident)
    prefix = prefix_of(ident, game)
    if game.get("steam"):
        # Steam makes the folder on first launch and may keep it on another library.
        for library in steam.libraries():
            there = library / f"steamapps/compatdata/{game['steam']}/pfx"
            if there.is_dir():
                prefix = there
        if not prefix.is_dir():
            print(f"start it once in Steam, then: gamepit import {ident}")
            return
    found = windows_folders(data, game)
    for root, rel, source in found:
        count = merge(source, prefix / "drive_c/users" / ROOTS[root] / rel)
        print(f"brought {count} files from Windows {root}/{rel}")
    if not found:
        print("no settings folder for this game on Windows")


SKIP = {"microsoft", "temp", "crashdumps", "crashreportclient", "nvidia", "nvidia corporation",
        "unrealengine", "d3dscache", "vulkan", "mesa_shader_cache", "openvr"}
SAVE_FILE = re.compile(r"\.(sav|sl2|save|rvdata2|rvdata|rxdata|rpgsave|rmmzsave|profile)$|^save", re.I)


def holds_saves(folder, root):
    files = [p for p in folder.rglob("*") if p.is_file() and not p.name.endswith(".log")]
    if root == "LocalLow":  # Unity keeps a game's saves under any name it likes
        return bool(files)
    return any(SAVE_FILE.search(p.name) or
               any(SAVE_FILE.search(d) for d in p.relative_to(folder).parts[:-1])
               for p in files)


def find_saves(prefix):
    """(root, relative path) of folders in a prefix that hold a game's saves."""
    found = []
    for root, inside in ROOTS.items():
        base = prefix / "drive_c/users" / inside
        if not base.is_dir():
            continue
        folders = [p for p in base.iterdir()
                   if p.is_dir() and not p.is_symlink() and p.name.lower() not in SKIP]
        # Company/Game layouts: look one level further down.
        for parent in list(folders):
            if root == "LocalLow" or parent.name in ("My Games", "Goldberg SteamEmu Saves", "GSE Saves"):
                folders.remove(parent)
                folders += [p for p in parent.iterdir()
                            if p.is_dir() and not p.is_symlink() and p.name != "settings"]
        for folder in folders:
            unreal = folder / "Saved/SaveGames"
            if unreal.is_dir() and any(unreal.rglob("*")):
                folder = unreal
            if holds_saves(folder, root):
                found.append((root, folder.relative_to(base).as_posix()))
    return found


def adopt_saves(data, ident, prefix):
    """After a game with no save folders listed has run, share the ones it made."""
    game = data["games"][ident]
    if (not data.get("cross_save") or not data["store"] or game.get("saves")
            or game.get("share_off")):
        return
    found = find_saves(prefix)
    if not found:
        return
    game["saves"] = [f"{root}:{rel}" for root, rel in found]
    for root, rel, shared in save_dirs(data, ident):
        source = windows_source(data, root, rel)
        if source:
            # Windows has played further than this first run: its files go in first,
            # and link_saves only replaces them with something changed later.
            merge(source, shared)
            inside = prefix / "drive_c/users" / ROOTS[root] / rel
            inside.rename(inside.with_name(f"{inside.name}.first-run"))
    link_saves(data, ident, prefix)
    store_config(data)
    windows_script(data)
    print("saves now shared: " + ", ".join(game["saves"]) +
          ". Run link-saves.bat on Windows again to link them there.")


def show_saves(data, do_import):
    for ident, game in data["games"].items():
        dirs = save_dirs(data, ident)
        if not dirs:
            print(f"{ident}: nothing to sync (saves are in the game folder or Steam Cloud)")
        for root, rel, shared in dirs:
            source = windows_source(data, root, rel)
            if do_import and source and not source.is_symlink():
                print(f"{ident}: copied {merge(source, shared)} newer files from {source}")
            files = sum(1 for p in shared.rglob("*") if p.is_file()) if shared.is_dir() else 0
            print(f"{ident}: {root}/{rel}: {files} files in {shared}; "
                  f"Windows copy {'found' if source else 'not found'}")


def windows_script(data):
    store = Path(data["store"])
    entries = [{"game": i, "root": root, "rel": rel.replace("/", "\\"),
                "shared": shared.relative_to(store).as_posix().replace("/", "\\")}
               for i in data["games"] for root, rel, shared in save_dirs(data, i)]
    store.mkdir(parents=True, exist_ok=True)
    (store / "saves.json").write_text(json.dumps(entries, indent=2) + "\n")
    for name in ("link-saves.ps1", "link-saves.bat"):
        (store / name).write_bytes((HERE / name).read_text().replace("\n", "\r\n").encode("ascii"))
    print(f"wrote {store}/link-saves.bat ({len(entries)} folders); run it once from Windows")


def save_places(data, ident):
    """(root, relative path) of the folders sharing covers: those listed already,
    or those holding saves on either system."""
    game = data["games"][ident]
    if game.get("saves"):
        return [tuple(spec.split(":", 1)) for spec in game["saves"]]
    places = find_saves(PREFIXES / ident)
    for root, rel, source in windows_folders(data, game):
        if (source / "Saved/SaveGames").is_dir():
            rel, source = rel + "/Saved/SaveGames", source / "Saved/SaveGames"
        if (root, rel) not in places and holds_saves(source, root):
            places.append((root, rel))
    # A folder inside another listed one is already covered.
    return [(root, rel) for root, rel in places
            if not any(r == root and rel.startswith(other + "/") for r, other in places)]


def unused(path):
    """This path, or with a number added if something is already there."""
    free, number = path, 2
    while free.exists() or free.is_symlink():
        free, number = path.with_name(f"{path.name}-{number}"), number + 1
    return free


def summary(folders):
    """How many save files and when the newest changed, or None for none."""
    times = [p.stat().st_mtime for folder in folders if folder and folder.is_dir()
             for p in folder.rglob("*") if p.is_file()]
    return {"files": len(times), "changed": int(max(times))} if times else None


def status(data, ident):
    """What the library window needs to offer sharing for a game."""
    game = game_of(data, ident)
    if game.get("steam"):
        return {"possible": False, "on": False, "why": "Steam Cloud looks after Steam games."}
    on = bool(game.get("saves"))
    places = save_places(data, ident)
    store = data["store"] or str(default_store(data) or "")
    linux = [PREFIXES / ident / "drive_c/users" / ROOTS[root] / rel for root, rel in places]
    why = ("" if places else "No save found yet. Play once, save, then try again.")
    if places and not store:
        why = "Add a games folder on the shared drive first."
    return {"possible": bool(places and store), "on": on, "why": why,
            "folders": [f"{root}:{rel}" for root, rel in places],
            "linux": summary([p for p in linux if not p.is_symlink()]),
            "windows": summary([windows_source(data, root, rel) for root, rel in places]),
            "script": str(Path(store) / "link-saves.bat") if store else ""}


def default_store(data):
    for folder in data.get("folders", []):
        if Path(folder).is_dir():
            return Path(folder) / "_saves"
    return None


def copy_tree(source, target):
    shutil.copytree(source, target, copy_function=shutil.copyfile, dirs_exist_ok=True,
                    ignore_dangling_symlinks=True)


def share(data, ident, keep=""):
    """Make both systems use one copy of a game's saves. When both have saves,
    `keep` says which one stays; every copy is set aside first."""
    state = status(data, ident)
    if not state["possible"]:
        die(state["why"])
    if state["on"]:
        die("these saves are shared already")
    if state["linux"] and state["windows"] and keep not in ("linux", "windows"):
        die("both systems have a save: choose one with --keep linux or --keep windows")
    keep = keep or ("linux" if state["linux"] else "windows")
    game = data["games"][ident]
    places = save_places(data, ident)
    data["store"] = data["store"] or str(default_store(data))
    game["saves"] = [f"{root}:{rel}" for root, rel in places]
    game.pop("share_off", None)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    aside = unused(STATE / "backups" / ident / f"share-{stamp}")
    for root, rel, shared in save_dirs(data, ident):
        inside = PREFIXES / ident / "drive_c/users" / ROOTS[root] / rel
        windows = windows_source(data, root, rel)
        sides = {"linux": inside if inside.is_dir() and not inside.is_symlink() else None,
                 "windows": windows, "shared": shared if shared.is_dir() else None}
        for side, folder in sides.items():
            if folder:
                copy_tree(folder, aside / side / root / rel)
        winner = sides[keep] or sides["linux"] or sides["windows"] or sides["shared"]
        winner = winner and aside / next(s for s, f in sides.items() if f == winner) / root / rel
        if shared.is_dir():  # left from sharing it before
            shared.rename(unused(shared.with_name(f"{shared.name}.before-share-{stamp}")))
        shared.mkdir(parents=True, exist_ok=True)
        if winner:
            copy_tree(winner, shared)
        if inside.is_symlink():
            inside.unlink()
        elif inside.exists():
            inside.rename(unused(inside.with_name(f"{inside.name}.before-link-{stamp}")))
        inside.parent.mkdir(parents=True, exist_ok=True)
        inside.symlink_to(shared, target_is_directory=True)
    store_config(data)
    windows_script(data)


def unshare(data, ident):
    """Give Linux its own copy again. The shared folder stays for Windows."""
    game = game_of(data, ident)
    for root, rel, shared in save_dirs(data, ident):
        inside = PREFIXES / ident / "drive_c/users" / ROOTS[root] / rel
        if inside.is_symlink():
            inside.unlink()
            if shared.is_dir():
                copy_tree(shared, inside)
    game["saves"] = []
    game["share_off"] = True
    store_config(data)
    windows_script(data)
