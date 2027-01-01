"""gamepit's page in the Ashura menu, and where the library window is."""
import json
import shutil
from pathlib import Path

from . import steam
from .common import HERE, HOME, die, read_json, store_config
from .games import candidates

MENU = HOME / ".config/ashura/menu.json"


ENTRIES = {
    "games": {"label": "Games", "icon": "sports_esports", "needs": "gamepit", "search": True,
              "rows": ["gamepit", "menu", "games"], "words": ["play", "game library", "gamepit"]},
    "games.add": {"label": "Add a game", "icon": "add", "needs": "gamepit",
                  "rows": ["gamepit", "menu", "add"], "words": ["new game", "add to library"]},
    "games.remove": {"label": "Take a game off the list", "icon": "delete", "needs": "gamepit",
                     "rows": ["gamepit", "menu", "remove"], "words": ["remove game"]},
}
# There only while switched on in Settings. It has no "search", so that a hidden
# game's name never turns up in the menu's search.
HIDDEN = {"label": "Hidden games", "icon": "visibility_off", "needs": "gamepit",
          "rows": ["gamepit", "menu", "hidden"]}


def window():
    """The gamepit-window program, a download of its own, or None."""
    beside = HERE / "window/gamepit-window"
    if beside.is_file():
        return beside
    found = shutil.which("gamepit-window")
    return Path(found) if found else None


def menu_rows(data, page):
    """The library as rows of a launcher menu."""
    command = str(HERE / "gamepit")
    shown = data.get("show_hidden", False)
    plain = {i: g for i, g in data["games"].items() if not g.get("hidden")}
    hidden = {i: g for i, g in data["games"].items() if shown and g.get("hidden")}

    def hint(label, icon):
        return [{"id": "hint", "label": label, "icon": icon}]

    def play(games):
        return [{"id": i, "label": g["name"], "icon": "sports_esports", "verb": "Play",
                 "words": ["game", f"play {g['name']}"], "run": [command, "run", i]}
                for i, g in games.items()]

    if page == "add":
        rows = [{"id": c["id"], "label": c["name"], "icon": "add", "verb": "Add", "keep": True,
                 "note": "Steam" if "steam" in c else "EXE", "run": [command, "add", c["id"]]}
                for c in candidates(data)]
        return rows + [{"id": "browse", "label": "Browse for a .exe…", "icon": "folder_open",
                        "verb": "Browse", "run": [command, "browse"]}]
    if page == "hidden":
        return play(hidden) or hint("No hidden games", "visibility_off")
    if page == "remove":
        rows = [{"id": i, "label": g["name"], "icon": "delete", "verb": "Hold to remove",
                 "keep": True, "hold": True, "run": [command, "remove", i]}
                for i, g in {**plain, **hidden}.items()]
        return rows or hint("No games added yet", "sports_esports")
    rows = play(plain) or hint("No games added yet", "sports_esports")
    if window():
        rows.append({"id": "library", "label": "Open the game library", "icon": "grid_view",
                     "verb": "Open", "run": [command, "app"]})
    if steam.command():
        rows.append({"id": "steam", "label": "Open Steam", "icon": "open_in_new",
                     "verb": "Open", "run": [command, "steam"]})
    return rows


def _write_menu(menu):
    MENU.parent.mkdir(parents=True, exist_ok=True)
    MENU.write_text(json.dumps(menu, indent=2, ensure_ascii=False) + "\n")


def ashura_menu(remove=False, hidden=False):
    """Add or take out the Games entries in your own Ashura menu file."""
    try:
        menu = json.loads(MENU.read_text()) if MENU.exists() else {}
    except ValueError:
        die(f"{MENU} is not valid JSON; fix it first")
    for key in (*ENTRIES, "games.hidden"):
        menu.pop(key, None)
    if not remove:
        menu.update(ENTRIES)
        if hidden:
            menu["games.hidden"] = HIDDEN
    _write_menu(menu)
    print(("removed from " if remove else "added to ") + str(MENU))


def set_show_hidden(data, enabled):
    """The switch for the window's Hidden tab and the menu's Hidden games page."""
    data["show_hidden"] = enabled
    store_config(data)
    menu = read_json(MENU, {})
    if "games.add" not in menu:  # gamepit's pages were never put in the menu
        return
    menu.pop("games.hidden", None)
    if enabled:
        menu["games.hidden"] = HIDDEN
    _write_menu(menu)
