"""What is wrong, in plain words: a check of the whole setup, and reading a
failed start out of its log."""
import importlib.util
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from . import proton, steam
from .common import (COMPAT, CONFIG, HOME, PICKER, PREFIXES, STATE, read_json, write_json)

PROBLEMS = STATE / "problems"

# (what the log says, why in words, what to do)
SIGNS = (
    (r"bwrap: .*(Operation not permitted|No permissions|uid map|new namespace|Permission denied)",
     "The sandbox could not start.",
     "Turn the sandbox off for this game, and see gamepit doctor."),
    (r"Read-only file system",
     "The game's drive is read only.",
     "Shut Windows down fully (Fast Startup off), then mount the drive again."),
    (r"No space left on device",
     "The disk is full.", "Free some room: the Space page shows what takes it."),
    (r"err:module:import_dll Library (d3dx9_\d+|d3dcompiler_43)\.dll",
     "It needs old DirectX files.", "Add d3dx9 under Windows components."),
    (r"err:module:import_dll Library (msvc[pr]1[0-4]0|vcruntime140\w*)\.dll"
     r"|Microsoft Visual C\+\+ (Runtime|Redistributable)",
     "It needs the Visual C++ runtime.", "Add vcrun2022 under Windows components."),
    (r"err:module:import_dll Library ([\w.+-]+\.dll)",
     "A file it needs is missing: {0}.",
     "Check that the game is complete, or add the Windows component that has that file."),
    (r"VK_ERROR_INCOMPATIBLE_DRIVER|Failed to initialize DXVK|Failed to create Vulkan instance"
     r"|DXVK: No adapters found",
     "The graphics could not start.",
     "Check the graphics driver and its 32 bit libraries with gamepit doctor."),
    (r"(?:\.NET Framework|mscoree)[^\n]*(?:not installed|is required|could not)",
     "It needs .NET.", "Add dotnet48 under Windows components."),
    (r"(?i)(?:easyanticheat|battleye)[^\n]*(?:error|fail|cannot|not supported)",
     "Its anti cheat stopped it.",
     "Many games with anti cheat do not run outside Windows."),
    (r"(?i)(?:umu|steamrt)[^\n]*(?:ConnectionError|Network is unreachable|name resolution)",
     "Proton's runtime could not be downloaded.",
     "Connect to the internet and try again. It is only needed once."),
)


def diagnose(text):
    """(why, what to do) for the first sign found in a log, or None."""
    for sign, why, hint in SIGNS:
        found = re.search(sign, text)
        if found:
            return why.format(*(found.groups() or ("",))), hint
    return None


def record_problem(ident, why, hint="", log=""):
    write_json(PROBLEMS / f"{ident}.json", {"why": why, "hint": hint, "log": log, "when": int(time.time())})


def clear_problem(ident):
    (PROBLEMS / f"{ident}.json").unlink(missing_ok=True)


def problem_of(ident):
    return read_json(PROBLEMS / f"{ident}.json", None)


def closed_early(ident, log):
    """A game that was gone almost at once: note why, and give the words."""
    try:
        with open(log, "rb") as handle:
            handle.seek(0, 2)
            handle.seek(max(0, handle.tell() - 400_000))
            text = handle.read().decode(errors="ignore")
    except OSError:
        text = ""
    why, hint = diagnose(text) or ("It closed by itself right after starting.",
                                   "Try it once with the sandbox off. The log has the details.")
    record_problem(ident, why, hint, str(log))
    return why, hint


# ---------------------------------------------------------------- the check

PACKAGES = {  # what each thing is called by each family of distributions
    "bubblewrap": {"arch": "bubblewrap", "debian": "bubblewrap", "fedora": "bubblewrap", "suse": "bubblewrap"},
    "dbus": {"arch": "dbus", "debian": "dbus", "fedora": "dbus-daemon", "suse": "dbus-1"},
    "umu": {"arch": "umu-launcher", "fedora": "umu-launcher"},
    "gamemode": {"arch": "gamemode", "debian": "gamemode", "fedora": "gamemode", "suse": "gamemoded"},
    "mangohud": {"arch": "mangohud", "debian": "mangohud", "fedora": "mangohud", "suse": "mangohud"},
    "zenity": {"arch": "zenity", "debian": "zenity", "fedora": "zenity", "suse": "zenity"},
    "notify": {"arch": "libnotify", "debian": "libnotify-bin", "fedora": "libnotify", "suse": "libnotify-tools"},
    "pyside6": {"arch": "pyside6", "fedora": "python3-pyside6", "suse": "python3-pyside6"},
}
INSTALL = {"arch": "sudo pacman -S", "debian": "sudo apt install", "fedora": "sudo dnf install",
           "suse": "sudo zypper install"}


def family(release="/etc/os-release"):
    try:
        pairs = dict(line.split("=", 1) for line in Path(release).read_text().splitlines() if "=" in line)
    except OSError:
        return ""
    words = f"{pairs.get('ID', '')} {pairs.get('ID_LIKE', '')}".replace('"', "").split()
    for word, name in (("arch", "arch"), ("debian", "debian"), ("ubuntu", "debian"),
                       ("fedora", "fedora"), ("suse", "suse"), ("opensuse", "suse")):
        if word in words:
            return name
    return ""


def how_to_install(thing):
    name = family()
    package = PACKAGES.get(thing, {}).get(name)
    if package:
        return f"{INSTALL[name]} {package}"
    if thing == "umu":  # no package here: install.sh fetches the single file
        return "run gamepit's install.sh again"
    if thing == "pyside6":
        return "run the window's install.sh again"
    return f"install {thing} with your package manager"


def check(ident, title, state, detail, how="", fix=()):
    """state is ok, warn or fail. `how` is something to type, `fix` is a gamepit
    command a button can run."""
    return {"id": ident, "title": title, "state": state, "detail": detail, "how": how, "fix": list(fix)}


def sandbox_works():
    try:
        done = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "true"],
                              capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as error:
        return str(error)
    return "" if done.returncode == 0 else done.stderr.strip() or "it failed"


def tools_checks(data, windows_games):
    needed = "fail" if windows_games else "warn"
    if shutil.which("umu-run"):
        yield check("umu", "Proton launcher", "ok", "umu-run is installed")
    else:
        yield check("umu", "Proton launcher", needed, "umu-run is not installed, so Windows games cannot start",
                    how_to_install("umu"))
    versions = [v for v in proton.versions() if v.startswith("GE-Proton")]
    if versions:
        yield check("proton", "Proton", "ok", versions[0])
    else:
        yield check("proton", "Proton", needed, "No GE-Proton yet, so Windows games cannot start",
                    "gamepit proton install", ("proton", "install"))
    if not shutil.which("bwrap"):
        yield check("sandbox", "Sandbox", needed, "bubblewrap is not installed", how_to_install("bubblewrap"))
    elif not shutil.which("dbus-run-session"):
        yield check("sandbox", "Sandbox", needed, "dbus-run-session is missing", how_to_install("dbus"))
    else:
        why = sandbox_works()
        yield (check("sandbox", "Sandbox", needed, "This system does not let bubblewrap make a sandbox: "
                     + why.splitlines()[-1], "see the README, under Sandbox") if why
               else check("sandbox", "Sandbox", "ok", "games cannot read your home or other drives"))


def graphics_checks():
    drivers = [*Path("/usr/share/vulkan/icd.d").glob("*.json"), *Path("/etc/vulkan/icd.d").glob("*.json")]
    if not drivers:
        yield check("vulkan", "Graphics", "warn", "No Vulkan driver was found, so most 3D games cannot start",
                    "install the Vulkan driver for your graphics card")
        return
    small = ("/usr/lib32/libvulkan.so.1", "/usr/lib/i386-linux-gnu/libvulkan.so.1", "/usr/lib/libvulkan.so.1")
    wide = Path("/usr/lib64").is_dir() and not Path("/usr/lib64").is_symlink()
    found = any(Path(p).exists() for p in (small if wide else small[:2]))
    yield (check("vulkan", "Graphics", "ok", "Vulkan, with the 32 bit library older games need") if found
           else check("vulkan", "Graphics", "warn", "The 32 bit Vulkan library is missing, so older games "
                      "may not start", "install the 32 bit Vulkan driver"))


def desktop_checks(data):
    client = steam.command()
    if client:
        count = len(list(steam.games()))
        yield check("steam", "Steam", "ok", f"{count} installed game{'' if count == 1 else 's'} found")
    else:
        yield check("steam", "Steam", "warn", "Steam was not found. Only Windows games outside Steam will work")
    if PICKER.exists() or shutil.which("zenity") or shutil.which("kdialog"):
        yield check("picker", "File window", "ok", "choosing files and folders works")
    else:
        yield check("picker", "File window", "warn", "No file window, so files must be typed as paths",
                    how_to_install("zenity"))
    if not shutil.which("notify-send"):
        yield check("notify", "Messages", "warn", "notify-send is missing, so problems stay unseen",
                    how_to_install("notify"))
    from . import menu
    own = HOME / ".local/share/gamepit-window/venv/bin/python"  # made by its install.sh
    if menu.window() and not own.exists() and not importlib.util.find_spec("PySide6"):
        yield check("window", "Library window", "warn", "gamepit-window is here but PySide6 is not, so it "
                    "cannot open", how_to_install("pyside6"))
    for name, program, option in (("mangohud", "mangohud", "hud"), ("gamemode", "gamemoded", "gamemode")):
        asking = [g["name"] for g in data["games"].values() if g.get(option, False)]
        if asking and not shutil.which(program):
            yield check(name, name, "warn", f"{', '.join(asking[:3])} asks for it, but it is not installed",
                        how_to_install(name))


def game_checks(data):
    for ident, game in data["games"].items():
        name, id_ = game["name"], f"game:{ident}"
        if game.get("steam"):
            if game["steam"] not in {appid for appid, _ in steam.games()}:
                yield check(id_, name, "warn", "Steam no longer has it installed")
            continue
        exe = Path(game["exe"])
        folder = Path(game.get("folder") or exe.parent)
        if not exe.is_file():
            yield check(id_, name, "fail", f"{exe} is missing. Is its drive mounted?")
        elif os.statvfs(folder).f_flag & os.ST_RDONLY:
            yield check(id_, name, "fail", "Its drive is read only. Shut Windows down fully "
                        "(Fast Startup off), then mount the drive again")
        elif not os.access(folder, os.W_OK):
            yield check(id_, name, "warn", f"Your user cannot write to {folder}, so it may not save")
        elif problem_of(ident):
            last = problem_of(ident)
            yield check(id_, name, "warn", f"Last start failed. {last['why']} {last['hint']}".strip(),
                        f"log: {last['log']}" if last["log"] else "")


def room_check():
    place = PREFIXES if PREFIXES.is_dir() else HOME
    free = shutil.disk_usage(place).free / 1e9
    return (check("room", "Free space", "warn", f"Only {free:.1f} GB left for games' Windows folders")
            if free < 5 else check("room", "Free space", "ok", f"{free:.0f} GB free"))


def remap_checks():
    from . import engine, remap
    if not remap.load()["on"]:
        return
    trouble = engine.access()
    if trouble:
        yield check("remap", "Remapping", "fail", f"It is on, but there is {trouble}",
                    "see the README, under Remapping")
    elif not engine.running():
        yield check("remap", "Remapping", "fail", "It is on, but its service is not running",
                    "gamepit remap on", ("remap", "on"))
    else:
        yield check("remap", "Remapping", "ok", "ready for the next game")


def checks(data, more=()):
    """Every check, worst first."""
    found = []
    if CONFIG.exists() and read_json(CONFIG, None) is None:
        found.append(check("config", "Library file", "fail", f"{CONFIG} is not valid JSON"))
    windows_games = any(g.get("exe") for g in data["games"].values())
    found += [*tools_checks(data, windows_games), *graphics_checks(), *desktop_checks(data),
              *game_checks(data), room_check(), *remap_checks(), *more]
    order = {"fail": 0, "warn": 1, "ok": 2}
    return sorted(found, key=lambda c: order[c["state"]])


def show(found):
    for row in found:
        print(f"{row['state']:5} {row['title']}: {row['detail']}")
        if row["state"] != "ok" and row["how"]:
            print(f"      {row['how']}")
    bad = sum(row["state"] == "fail" for row in found)
    worry = sum(row["state"] == "warn" for row in found)
    print("everything needed is here" if not bad and not worry else
          f"{bad} to fix, {worry} to look at")
    return 1 if bad else 0
