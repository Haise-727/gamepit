"""Key remaps and macros for games: what you set, which game a window belongs
to, and what is allowed there. engine.py does the pressing."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from . import keys, steam
from .common import CONFIG, HERE, PREFIXES, detach, die, normal, read_json, write_json

SETTINGS = CONFIG.parent / "remaps.json"

# Windows programs that come with a prefix and are not games, and other things
# that are games although nothing says so.
EXCLUDE = ["explorer.exe", "winecfg.exe", "regedit.exe", "winetricks", "taskmgr.exe", "control.exe"]
INCLUDE = ["gamescope"]

REPEATS = ("once", "hold", "toggle")

# names of files and folders that anti cheat systems bring with them
ANTICHEAT = {
    "easyanticheat": "Easy Anti-Cheat", "easyanticheat_eos": "Easy Anti-Cheat", "battleye": "BattlEye",
    "beservice": "BattlEye", "beclient": "BattlEye", "anticheatexpert": "Anti-Cheat Expert",
    "xigncode": "XIGNCODE", "gameguard": "nProtect GameGuard", "mhyprot": "miHoYo Protect",
    "equ8": "EQU8", "faceit": "FACEIT", "punkbuster": "PunkBuster", "pbsvc": "PunkBuster",
    "npggnt": "nProtect GameGuard", "vanguard": "Riot Vanguard", "ricochet": "Ricochet",
}

WARNING = ("Some online games ban remappers and macros. gamepit turns macros off where it finds "
           "anti cheat, but it cannot find every kind. Use this at your own risk.")


def load():
    data = read_json(SETTINGS, {})
    data.setdefault("on", False)
    data.setdefault("all", {})
    data.setdefault("games", {})
    data.setdefault("include", list(INCLUDE))
    data.setdefault("exclude", list(EXCLUDE))
    data.setdefault("anticheat", [])
    return data


def store(data):
    write_json(SETTINGS, data)


def profile(data, ident):
    """The entry to edit: the one for every game, or one game's own."""
    if ident in ("all", "default", ""):
        return data["all"]
    return data["games"].setdefault(ident, {"use": "own"})


# ---------------------------------------------------------------- macros

def parse_steps(text):
    """A macro written as steps with commas between: "E", "E 500" (held for
    half a second), "wait 100", "LSHIFT+W 200", "W down", "W up".
    Gives [(milliseconds to wait first, key, 1 down or 0 up)]."""
    events, wait = [], 0
    for part in filter(None, (p.strip() for p in str(text).split(","))):
        words = part.split()
        if words[0].lower() == "wait":
            if len(words) != 2 or not words[1].isdigit():
                die(f"write a pause as: wait 100, not {part!r}")
            wait += int(words[1])
            continue
        if len(words) > 2:
            die(f"one key to a step, with commas between: {part!r}")
        chord = [keys.code(k) for k in words[0].split("+")]
        how = words[1].lower() if len(words) == 2 else ""
        if how in ("down", "up"):
            for key in chord:
                events.append((wait, key, int(how == "down")))
                wait = 0
            continue
        if how and not how.isdigit():
            die(f"after a key comes a time in milliseconds, down or up: {part!r}")
        held = int(how) if how else 30
        for key in chord:
            events.append((wait, key, 1))
            wait = 0
        for key in reversed(chord):
            events.append((held, key, 0))
            held = 0
        wait = 30  # a game that looks once a frame must see the gap
    if not events:
        die("a macro needs at least one key")
    if sum(e[0] for e in events) + wait > 60_000:
        die("a macro may run for a minute at most")
    return events


# ---------------------------------------------------------------- editing

def set_key(data, ident, source, target):
    entry = profile(data, ident)
    table = entry.setdefault("keys", {})
    source = keys.name(keys.code(source))
    if target in ("", "none"):
        table.pop(source, None)
    else:
        target = keys.name(keys.code(target))
        if keys.CODES[source] in keys.MOUSE_BUTTONS:
            die("a mouse button can start a macro but cannot be turned into another key")
        if keys.CODES[source] == keys.CODES["ESC"] and target != "ESC":
            die("ESC stays as it is: it is part of the keys that switch remapping off")
        table[source] = target


def set_macro(data, ident, trigger, steps, repeat="once"):
    entry = profile(data, ident)
    trigger = keys.name(keys.code(trigger))
    macros = [m for m in entry.get("macros", []) if m["trigger"] != trigger]
    if steps not in ("", "none"):
        if repeat not in REPEATS:
            die("a macro repeats once, while held (hold) or until pressed again (toggle)")
        if trigger in ("ESC", "MOUSE1", "MOUSE2"):
            die(f"{trigger} cannot start a macro")
        parse_steps(steps)
        macros.append({"trigger": trigger, "steps": steps, "repeat": repeat})
    entry["macros"] = macros


def set_game(data, ident, use):
    if use not in ("all", "own", "only", "off"):
        die("a game uses the keys for all games (all), its own on top of those (own), "
            "only its own (only), or none (off)")
    data["games"].setdefault(ident, {})["use"] = use


def edit_list(data, which, action, word):
    word = word.strip().lower()
    if not word:
        die("which window? give its class or a word from its title")
    items = [w for w in data[which] if w != word]
    data[which] = items + [word] if action == "add" else items


# ---------------------------------------------------------------- what applies

def rules_for(data, ident, protected):
    """(keys, macros) for one game, as numbers. Both empty means leave the
    keyboard alone. With anti cheat only one key for one key is kept."""
    entry = data["games"].get(ident, {})
    use = entry.get("use", "all")
    if use == "off":
        return {}, {}
    shared = {} if use == "only" else data["all"]
    table = dict(shared.get("keys", {}))
    macros = {m["trigger"]: m for m in shared.get("macros", [])}
    if use in ("own", "only"):
        table.update(entry.get("keys", {}))
        macros.update({m["trigger"]: m for m in entry.get("macros", [])})
    mapped, made = {}, {}
    for source, target in table.items():
        if source in keys.CODES and target in keys.CODES:
            mapped[keys.CODES[source]] = keys.CODES[target]
    if not protected:
        for trigger, macro in macros.items():
            try:
                made[keys.CODES[trigger]] = (parse_steps(macro["steps"]), macro.get("repeat", "once"))
            except (KeyError, SystemExit):
                continue
    return mapped, made


# ---------------------------------------------------------------- anti cheat

def anticheat_in(folder, depth=4):
    """The name of an anti cheat whose files are in a game's folder, or ""."""
    start = str(folder)
    if not start or not os.path.isdir(start) or Path(start) == Path.home():
        return ""
    seen = 0
    for root, folders, files in os.walk(start):
        if root[len(start):].count(os.sep) >= depth:
            folders.clear()
        for item in [*folders, *files]:
            word = normal(item.rsplit(".", 1)[0])
            for sign, called in ANTICHEAT.items():
                if word == normal(sign) or word.startswith(normal(sign)):
                    return called
        seen += len(folders) + len(files)
        if seen > 40_000:
            break
    return ""


def steam_folder(appid):
    for found in steam.manifests():
        if found["appid"] == appid and found.get("installdir"):
            return found["library"] / "steamapps/common" / found["installdir"]
    return ""


_known = {}


def anticheat_of(data, library, ident, pid=None):
    """What protects a game: a name, "yes" if you said so, or ""."""
    if ident in data["anticheat"]:
        return "yes"
    game = library.get(ident, {})
    folder = game.get("folder") or (game.get("exe") and str(Path(game["exe"]).parent))
    appid = game.get("steam") or (ident.split(":", 1)[1] if ident.startswith("steam:") else "")
    if appid:
        folder = steam_folder(appid)
    if not folder and pid:
        try:
            folder = os.readlink(f"/proc/{pid}/cwd")
        except OSError:
            folder = ""
    if not folder:
        return ""
    if str(folder) not in _known:
        _known[str(folder)] = anticheat_in(folder)
    return _known[str(folder)]


# ---------------------------------------------------------------- whose window

def environment_of(pid):
    try:
        pairs = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
    except OSError:
        return {}
    return dict(p.decode(errors="replace").split("=", 1) for p in pairs if b"=" in p)


def game_of_window(data, library, window):
    """Which game a window is: a library id, "steam:N" for a Steam game not in
    the library, "other" for a game nothing more is known about, or None."""
    if not window:
        return None
    kind = str(window.get("class", "")).lower()
    words = f"{kind} {str(window.get('title', '')).lower()}"
    if not kind or any(w in words for w in data["exclude"]):
        return None
    pid = window.get("pid") or 0
    variables = environment_of(pid) if pid > 0 else {}
    prefix = variables.get("WINEPREFIX", "")
    if prefix.startswith(str(PREFIXES) + "/"):
        return prefix[len(str(PREFIXES)) + 1:].split("/")[0]
    found = re.fullmatch(r"steam_app_(\d+)", kind)
    appid = found.group(1) if found else variables.get("SteamAppId", "")
    if appid.isdigit() and appid != "0":
        return next((i for i, g in library.items() if g.get("steam") == appid), f"steam:{appid}")
    if kind.endswith(".exe") or kind == "steam_proton" or any(w in words for w in data["include"]):
        return "other"
    return None


def report(data, library, ident):
    """What a window shows for one game (or for all games)."""
    entry = data["all"] if ident in ("", "all") else data["games"].get(ident, {})
    return {"on": data["on"], "use": entry.get("use", "all"), "keys": entry.get("keys", {}),
            "macros": entry.get("macros", []), "include": data["include"], "exclude": data["exclude"],
            "anticheat": "" if ident in ("", "all") else anticheat_of(data, library, ident),
            # the games that are not simply like every other
            "profiles": {i: e.get("use", "all") for i, e in data["games"].items()
                         if e.get("use", "all") != "all" or e.get("keys") or e.get("macros")},
            "marked": ident in data["anticheat"], "warning": WARNING}


def show(data, library, ident):
    found = report(data, library, ident)
    if found["anticheat"]:
        print(f"anti cheat here ({found['anticheat']}): only one key for one key is used")
    if ident not in ("", "all"):
        print({"all": "uses the keys for all games", "own": "keys for all games, and its own:",
               "only": "only its own keys:", "off": "no remapping in this game"}[found["use"]])
    for source, target in found["keys"].items():
        print(f"  {source:12} -> {target}")
    for macro in found["macros"]:
        how = {"once": "", "hold": "  (again while held)", "toggle": "  (until pressed again)"}
        print(f"  {macro['trigger']:12} => {macro['steps']}{how[macro.get('repeat', 'once')]}")
    if not found["keys"] and not found["macros"]:
        print("  nothing set")


def as_json_text(data, library, ident):
    return json.dumps(report(data, library, ident))


# ---------------------------------------------------------------- the service

UNIT = Path.home() / ".config/systemd/user/gamepit-remap.service"


def _systemctl(*words):
    try:
        return subprocess.run(["systemctl", "--user", *words], capture_output=True, timeout=30).returncode
    except (OSError, subprocess.TimeoutExpired):
        return 1


def switch(on):
    """Turn remapping on or off, now and from the next login."""
    data = load()
    data["on"] = on
    store(data)
    managed = _systemctl("show-environment") == 0
    if not on:
        if managed and UNIT.exists():
            _systemctl("disable", "--now", UNIT.name)
        return  # a service started by hand sees the change and ends by itself
    script = HERE / "gamepit"
    if managed:
        UNIT.parent.mkdir(parents=True, exist_ok=True)
        UNIT.write_text("[Unit]\nDescription=gamepit key remaps (only while a game has focus)\n\n"
                        f'[Service]\nExecStart=/usr/bin/env python3 "{script}" remap daemon\n'
                        "Restart=on-failure\nRestartSec=3\n\n[Install]\nWantedBy=default.target\n")
        _systemctl("daemon-reload")
        _systemctl("enable", UNIT.name)
        _systemctl("restart", UNIT.name)
    else:
        detach([sys.executable, str(script), "remap", "daemon"])


def status():
    from . import engine
    data = load()
    seen = read_json(engine.STATUS, {})
    return {"on": data["on"], "running": bool(engine.running()), "access": engine.access(),
            "game": seen.get("game"), "active": seen.get("active", False),
            "anticheat": seen.get("anticheat", ""), "warning": WARNING}


def command(library, words, as_json=False, repeat="once"):
    """gamepit remap ..."""
    data = load()
    what, rest = (words[0], words[1:]) if words else ("status", [])

    def need(count, form):
        if len(rest) != count:
            die(f"write it as: gamepit remap {form}")
        return rest

    def game(ident):
        if ident not in ("all", "default") and ident not in library:
            die(f"no game called {ident!r} (see: gamepit list)")
        return ident

    if what == "status":
        found = status()
        if as_json:
            print(json.dumps(found))
        else:
            print(f"remapping is {'on' if found['on'] else 'off'}")
            if found["on"] and not found["running"]:
                print("the service is not running (gamepit remap on starts it)")
            if found["access"]:
                print(found["access"])
            print(WARNING)
        return
    if what == "keys":
        print(json.dumps({"names": keys.COMMON, "codes": keys.NAMES}) if as_json else " ".join(keys.COMMON))
        return
    if what == "daemon":
        from . import engine
        engine.daemon()
        return
    if what in ("on", "off"):
        if what == "on":
            from . import engine
            trouble = engine.access()
            if trouble:
                die(f"cannot remap: {trouble} (see the README, under Remapping)")
            print(WARNING)
        switch(what == "on")
        print(f"remapping is {what}")
        return
    if what == "show":
        ident = game(rest[0]) if rest else "all"
        if as_json:
            print(as_json_text(data, library, ident))
        else:
            show(data, library, ident)
        return
    if what == "set":
        ident, source, target = need(3, "set ID|all KEY NEWKEY (or none)")
        set_key(data, game(ident), source, target)
    elif what == "macro":
        ident, trigger, steps = need(3, 'macro ID|all KEY "STEPS" (or none)')
        set_macro(data, game(ident), trigger, steps, repeat)
    elif what == "game":
        ident, use = need(2, "game ID all|own|only|off")
        set_game(data, game(ident), use)
    elif what == "anticheat":
        ident, answer = need(2, "anticheat ID yes|no")
        marked = [i for i in data["anticheat"] if i != game(ident)]
        data["anticheat"] = marked + [ident] if answer == "yes" else marked
    elif what in ("include", "exclude"):
        action, word = need(2, f"{what} add|remove WORD")
        if action not in ("add", "remove"):
            die(f"write it as: gamepit remap {what} add|remove WORD")
        edit_list(data, what, action, word)
    else:
        die("remap takes: on, off, status, show, set, macro, game, anticheat, include, exclude, keys")
    store(data)
