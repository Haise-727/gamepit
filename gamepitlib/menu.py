"""gamepit's page in the Ashura menu, and where the library window is."""
import json
import shutil
from pathlib import Path

from . import steam
from .common import HERE, HOME, die
from .games import candidates

MENU = HOME / ".config/ashura/menu.json"
DESKTOP = HOME / ".local/share/applications/gamepit.desktop"
SYSTEM_DESKTOP = Path("/usr/share/applications/gamepit.desktop")  # a package brings this one


ENTRIES = {
    "games": {"label": "Games", "icon": "sports_esports", "needs": "gamepit", "search": True,
              "rows": ["gamepit", "menu", "games"], "words": ["play", "game library", "gamepit"]},
    "games.add": {"label": "Add a game", "icon": "add", "needs": "gamepit",
                  "rows": ["gamepit", "menu", "add"], "words": ["new game", "add to library"]},
    "games.remove": {"label": "Take a game off the list", "icon": "delete", "needs": "gamepit",
                     "rows": ["gamepit", "menu", "remove"], "words": ["remove game"]},
}


def window():
    """The gamepit-window program, a download of its own, or None."""
    beside = HERE / "window/gamepit-window"
    if beside.is_file():
        return beside
    found = shutil.which("gamepit-window")
    return Path(found) if found else None


def desktop_entry(program):
    """The window in the app list, like any other program."""
    icon = program.resolve().parent / "assets/gamepit.svg"
    return ("[Desktop Entry]\nType=Application\nName=gamepit\nGenericName=Game library\n"
            f"Comment=Your game library\nExec={program}\n"
            f"Icon={icon if icon.is_file() else 'applications-games'}\nTerminal=false\n"
            "Categories=Game;\nStartupWMClass=gamepit\nKeywords=games;library;play;\n")


def menu_rows(data, page):
    """The library as rows of a launcher menu."""
    command = str(HERE / "gamepit")

    def hint(label, icon):
        return [{"id": "hint", "label": label, "icon": icon}]

    if page == "add":
        rows = [{"id": c["id"], "label": c["name"], "icon": "add", "verb": "Add", "keep": True,
                 "note": "Steam" if "steam" in c else "EXE", "run": [command, "add", c["id"]]}
                for c in candidates(data)]
        return rows + [{"id": "browse", "label": "Browse for a .exe…", "icon": "folder_open",
                        "verb": "Browse", "run": [command, "browse"]}]
    if page == "remove":
        rows = [{"id": i, "label": g["name"], "icon": "delete", "verb": "Hold to remove",
                 "keep": True, "hold": True, "run": [command, "remove", i]}
                for i, g in data["games"].items()]
    else:
        rows = [{"id": i, "label": g["name"], "icon": "sports_esports", "verb": "Play",
                 "words": ["game", f"play {g['name']}"], "run": [command, "run", i]}
                for i, g in data["games"].items()]
        rows = rows or hint("No games added yet", "sports_esports")
        if window():
            rows.append({"id": "library", "label": "Open the game library", "icon": "grid_view",
                         "verb": "Open", "run": [command, "app"]})
        if steam.command():
            rows.append({"id": "steam", "label": "Open Steam", "icon": "open_in_new",
                         "verb": "Open", "run": [command, "steam"]})
        return rows
    return rows or hint("No games added yet", "sports_esports")


def ashura_menu(remove=False):
    """Add or take out the Games entries in your own Ashura menu file."""
    try:
        menu = json.loads(MENU.read_text()) if MENU.exists() else {}
    except ValueError:
        die(f"{MENU} is not valid JSON; fix it first")
    for key in ENTRIES:
        menu.pop(key, None)
    if not remove:
        menu.update(ENTRIES)
    MENU.parent.mkdir(parents=True, exist_ok=True)
    MENU.write_text(json.dumps(menu, indent=2, ensure_ascii=False) + "\n")
    program = window()
    if remove or not program or SYSTEM_DESKTOP.exists():
        DESKTOP.unlink(missing_ok=True)
    else:
        DESKTOP.parent.mkdir(parents=True, exist_ok=True)
        DESKTOP.write_text(desktop_entry(program))
    print(("removed from " if remove else "added to ") + str(MENU))
