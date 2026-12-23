"""Starting and stopping games: the sandbox, Proton, what a game needs on its
first run, and the desktop staying out of the way while it plays."""
import grp
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from . import steam
from .common import (CACHE, COMPAT, HERE, HOME, PREFIXES, RUNNING, RUNTIMES, STATE, die, game_of,
                     notify, read_json)
from .saves import adopt_saves, backup, link_saves, save_dirs


def version_numbers(path):
    return [int(n) for n in re.findall(r"\d+", path.name)]


def proton_path(game):
    if game.get("proton"):
        path = COMPAT / game["proton"]
        if not path.is_dir():
            die(f"{game['proton']} is not in {COMPAT}")
        return path
    found = sorted(COMPAT.glob("GE-Proton*"), key=version_numbers)
    if not found:
        die(f"no GE-Proton in {COMPAT} (run install.sh)")
    return found[-1]


def sandbox(data, ident, game, prefix, throwaway=False, write=None, read=()):
    """bubblewrap arguments: the game sees its own folder, its prefix and its
    saves, not your home or your other drives. The network stays on. This keeps
    a game away from your files; it is not a wall against a determined attack."""
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    cache = CACHE / ident
    umu = HOME / ".local/share/umu"
    for folder in (cache, umu):
        folder.mkdir(parents=True, exist_ok=True)
    args = ["bwrap", "--die-with-parent", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev",
            # Proton starts a sandbox of its own, which has to write to /proc.
            "--proc", "/proc",
            "--tmpfs", str(HOME), "--tmpfs", "/media", "--tmpfs", "/mnt",
            "--tmpfs", "/tmp", "--tmpfs", str(runtime)]
    sockets = [*runtime.glob("wayland-*"), runtime / "pipewire-0", runtime / "pulse"]
    for path in sockets:
        args += ["--ro-bind-try", str(path), str(path)]
    args += ["--ro-bind-try", "/tmp/.X11-unix", "/tmp/.X11-unix"]
    if os.environ.get("XAUTHORITY"):
        args += ["--ro-bind-try", os.environ["XAUTHORITY"], os.environ["XAUTHORITY"]]
    for path in (COMPAT, HOME / ".config/MangoHud", *read):
        args += ["--ro-bind-try", str(path), str(path)]
    writable = [umu, prefix, cache]
    if write is not None:  # not playing: only what the caller names
        writable += write
    else:
        folder = str(game.get("folder") or Path(game["exe"]).parent)
        if not throwaway:
            writable += [Path(folder), *(shared for _, _, shared in save_dirs(data, ident))]
    for path in writable:
        args += ["--bind", str(path), str(path)]
    if throwaway:
        # The real folder underneath, every change kept in memory and dropped.
        args += ["--overlay-src", folder, "--tmp-overlay", folder]
    args += ["--setenv", "XDG_CACHE_HOME", str(cache)]
    # Proton needs a session bus. It gets an empty one of its own, so the game
    # cannot ask your services to do things for it.
    return [*args, "dbus-run-session", "--"]


def rtp_wanted(game):
    """The RPG Maker runtime a game asks for in Game.ini, if it does."""
    ini = Path(game["exe"]).parent / "Game.ini"
    if not ini.is_file():
        return None
    found = re.search(r"(?im)^rtp1?[ \t]*=[ \t]*(RPGVXAce|RPGVX|Standard)[ \t]*\r?$",
                      ini.read_text(errors="ignore"))
    return found.group(1) if found else None


def install_runtime(data, game, prefix, start):
    name = rtp_wanted(game)
    if not name:
        return
    engine = {"RPGVXAce": "RGSS3", "RPGVX": "RGSS2", "Standard": "RGSS"}[name]
    marker = prefix / f".rtp-{name}"
    if marker.exists():
        return
    # Take it from the Windows install, and keep a copy for when it is not mounted.
    kept = RUNTIMES / engine / name
    home = Path(data["windows_home"] or "/nonexistent")
    theirs = home.parent.parent / "Program Files (x86)/Common Files/Enterbrain" / engine / name
    if not kept.is_dir() and theirs.is_dir():
        shutil.copytree(theirs, kept, copy_function=shutil.copyfile, dirs_exist_ok=True)
    if not kept.is_dir():
        print(f"this game needs the RPG Maker {name} runtime. Install it on Windows, "
              f"or unpack it to {kept}", flush=True)
        return
    inside = prefix / "drive_c/Program Files (x86)/Common Files/Enterbrain" / engine / name
    shutil.copytree(kept, inside, copy_function=shutil.copyfile, dirs_exist_ok=True)
    windows_path = f"C:\\Program Files (x86)\\Common Files\\Enterbrain\\{engine}\\{name}\\"
    if start("reg", "add", f"HKLM\\Software\\Enterbrain\\{engine}\\RTP", "/v", name,
             "/t", "REG_SZ", "/d", windows_path, "/f", "/reg:32") == 0:
        marker.touch()


def wanted_verbs(game):
    """Windows components to add to the prefix (winetricks names)."""
    verbs = list(game.get("verbs", []))
    # Unreal games stop at a "Visual C++ Runtime is not installed" box.
    if (Path(game.get("folder") or Path(game["exe"]).parent) / "Engine").is_dir():
        verbs.append("vcrun2022")
    return dict.fromkeys(verbs)


def install_verbs(game, prefix, start):
    for verb in wanted_verbs(game):
        marker = prefix / f".verb-{verb}"
        if marker.exists():
            continue
        print(f"first run: installing {verb}", flush=True)
        if start("winetricks", "-q", verb) == 0:
            marker.touch()
        else:
            print(f"{verb} did not install; see the log", flush=True)


def windows_on_screen():
    out = subprocess.run(["hyprctl", "clients", "-j"], capture_output=True, text=True).stdout
    return {c["address"]: c for c in json.loads(out or "[]")}


def check(data, ident, seconds=60, setup=300):
    """Start a game on workspace 9 with a throwaway prefix, over a layer that
    catches every write to its folder. Saves and game files stay as they are."""
    game = game_of(data, ident)
    scratch = CACHE / "check"
    shutil.rmtree(scratch, ignore_errors=True)
    scratch.mkdir(parents=True)
    subprocess.run(["hyprctl", "eval", 'hl.window_rule({ match = { class = "^(.*[.]exe|steam_app.*|steam_proton)$" }, '
                    'workspace = "9 silent", no_initial_focus = true })'], capture_output=True)
    before = windows_on_screen()
    command = [sys.executable, str(HERE / "gamepit"), "run", ident, "--throwaway", str(scratch)]
    # The throwaway layer can only change files whose group is the current one, so
    # on a drive owned by another of your groups the run starts under that group.
    group = Path(game.get("folder") or Path(game["exe"]).parent).stat().st_gid
    typed = None
    if group != os.getgid() and group in os.getgroups():
        typed = "exec " + shlex.join(command) + "\n"
        command = ["newgrp", grp.getgrgid(group).gr_name]
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, start_new_session=True,
                               stdin=subprocess.PIPE if typed else None, text=True)
    if typed:
        process.stdin.write(typed)
        process.stdin.close()
    seen, began = {}, time.time()
    try:
        first = None
        while process.poll() is None and time.time() - began < (first - began + seconds if first else setup):
            time.sleep(3)
            if seen and not first:
                first = time.time()
            seen.update({a: w for a, w in windows_on_screen().items() if a not in before
                         and w["class"].lower().endswith(".exe")})
        alive = process.poll() is None
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
        shutil.rmtree(scratch, ignore_errors=True)
    big = [w for w in seen.values() if w["size"][0] >= 700]
    small = sorted({w["title"] for w in seen.values() if w["size"][0] < 700 and w["title"]})
    verdict = ("works (a game window was up)" if alive and big else
               "showed only a small window, likely an error box" if seen and not big else
               "opened and then closed by itself" if seen else "never opened a window")
    if small:
        verdict += f", with a dialog called {', '.join(small)!r}"
    print(f"{ident}: {verdict}; log: {STATE / 'logs' / (ident + '.check.log')}")


class GameMode:
    """Animations, blur and shadows off while a game runs, then back. Uses the
    Ashura shell when it is there and does nothing on other setups."""

    KEYS = {"animations:enabled": 0, "decoration:blur:enabled": 0,
            "decoration:shadow:enabled": 0}
    SCRIPT = HOME / ".config/quickshell/ashura/scripts/hyprland/hyprconfigurator.py"
    TARGET = HOME / ".config/hypr/hyprland/shellOverrides/main.lua"

    def __enter__(self):
        self.on = False
        try:
            out = subprocess.run(["hyprctl", "getoption", "animations:enabled", "-j"],
                                 capture_output=True, text=True, timeout=5).stdout
            option = json.loads(out)
            enabled = option.get("int", option.get("bool"))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return self
        # Already off: the user turned game mode on by hand, so leave it alone.
        if enabled and self.SCRIPT.exists():
            self.on = self.apply([a for k, v in self.KEYS.items() for a in ("--set", k, str(v))])
        return self

    def __exit__(self, *_):
        if self.on:
            self.apply([a for k in self.KEYS for a in ("--reset", k)])

    def apply(self, args):
        return subprocess.run([str(self.SCRIPT), "--file", str(self.TARGET), *args],
                              capture_output=True).returncode == 0


def record_play(ident, began, seconds):
    record = STATE / "played.json"
    record.parent.mkdir(parents=True, exist_ok=True)
    played = json.loads(record.read_text()) if record.exists() else {}
    played[ident] = {"last": int(began),
                     "seconds": int(seconds) + played.get(ident, {}).get("seconds", 0)}
    record.write_text(json.dumps(played))


def environment(game, prefix, hud=False):
    env = dict(os.environ, WINEPREFIX=str(prefix), PROTONPATH=str(proton_path(game)),
               GAMEID=game.get("gameid", "umu-default"))
    env.update(game.get("env", {}))
    if hud or game.get("hud"):
        env["MANGOHUD"] = "1"
    if game.get("fps"):  # both graphics layers Proton uses read their own
        env["DXVK_FRAME_RATE"] = env["VKD3D_FRAME_RATE"] = str(game["fps"])
    return env


def wrapper(data, ident, game, prefix, boxed=True, **paths):
    """What goes in front of umu-run."""
    wrap = sandbox(data, ident, game, prefix, **paths) if boxed and game.get("sandbox", True) else []
    # gamemoderun goes outside the sandbox, where it can reach its daemon.
    if game.get("gamemode", True) and shutil.which("gamemoderun"):
        wrap = ["gamemoderun", *wrap]
    return wrap


def starter(wrap, env, out, cwd):
    """A function that runs one Windows program the way the game runs."""
    if not shutil.which("umu-run"):
        die("umu-run is not installed: sudo pacman -S umu-launcher")

    def start(*command, at=None):
        return subprocess.run([*wrap, "umu-run", *command], env=env, cwd=at or cwd,
                              stdout=out, stderr=subprocess.STDOUT).returncode
    return start


def is_running(ident):
    """"setup" or "running" while a `gamepit run` for this game is alive, else "".
    For games outside Steam."""
    try:
        pid, phase = (RUNNING / ident).read_text().split()[:2]
        words = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except (OSError, ValueError):
        return ""
    return phase if ident.encode() in words and b"run" in words else ""


def mark_running(ident, phase):
    RUNNING.mkdir(parents=True, exist_ok=True)
    (RUNNING / ident).write_text(f"{os.getpid()} {phase}")


def state_of(ident, game, steam_running):
    """"", "starting", "setup" or "running". `steam_running` is steam.running()."""
    if not game.get("steam"):
        return is_running(ident)
    mark = RUNNING / ident
    if game["steam"] in steam_running:
        mark.unlink(missing_ok=True)
        return "running"
    # Steam takes a while to get to the game: say so for a minute and a half.
    if mark.is_file() and time.time() - mark.stat().st_mtime < 90:
        return "starting"
    return ""


def stop(data, ident):
    """Close a game: everything running in its own prefix, then its launcher."""
    game = game_of(data, ident)
    if game.get("steam"):
        (RUNNING / ident).unlink(missing_ok=True)
        if not steam.stop(game["steam"]):
            die(f"{game['name']} is not running")
        return
    phase = is_running(ident)
    if not phase:
        die(f"{ident} is not running")
    launcher = int((RUNNING / ident).read_text().split()[0])
    prefix = str(PREFIXES / ident)
    # tells the launcher this was asked for, not a crash
    (RUNNING / ident).write_text(f"{launcher} stopping")
    for process in Path("/proc").glob("[0-9]*"):
        try:
            variables = (process / "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        inside = any(v.startswith(b"WINEPREFIX=") and
                     (v[11:].decode(errors="ignore") + "/").startswith(prefix + "/") for v in variables)
        if inside and int(process.name) not in (os.getpid(), launcher):
            try:
                os.kill(int(process.name), signal.SIGTERM)
            except OSError:
                pass
    # The launcher then ends by itself and counts the time played. It is closed
    # only if it does not, or during setup, where it would go on to the game.
    for _ in range(0 if phase == "setup" else 16):
        if not is_running(ident):
            return
        time.sleep(0.5)
    try:
        os.kill(launcher, signal.SIGTERM)
    except OSError:
        pass


def run(data, ident, hud=False, boxed=True, throwaway=None):
    game = game_of(data, ident)
    if game.get("steam"):
        if throwaway:
            die("check is for games outside Steam")
        record_play(ident, time.time(), 0)
        RUNNING.mkdir(parents=True, exist_ok=True)
        (RUNNING / ident).write_text("0 starting")
        steam.launch(game["steam"])
        return 0
    exe = Path(game["exe"])
    if not exe.is_file():
        die(f"{exe} is missing (is the data drive mounted?)")
    if not throwaway and is_running(ident):
        die(f"{game['name']} is already running")
    stopped = False
    prefix = Path(throwaway) if throwaway else PREFIXES / ident
    prefix.mkdir(parents=True, exist_ok=True)
    env = environment(game, prefix, hud)
    wrap = (sandbox(data, ident, game, prefix, throwaway=True) if throwaway
            else wrapper(data, ident, game, prefix, boxed))
    log = STATE / "logs" / (f"{ident}.check.log" if throwaway else f"{ident}.log")
    log.parent.mkdir(parents=True, exist_ok=True)

    with log.open("w") as out:
        start = starter(wrap, env, out, exe.parent)
        fresh = not (prefix / "user.reg").exists()
        try:
            if not throwaway:
                mark_running(ident, "setup" if fresh else "running")
            if fresh:
                print("first run: setting up the Windows folders", flush=True)
                start("wineboot", "-u")
            install_runtime(data, game, prefix, start)
            install_verbs(game, prefix, start)
            if throwaway:
                return start(str(exe), *game.get("args", []))
            link_saves(data, ident, prefix)
            backup(data, ident)
            mark_running(ident, "running")
            began = time.time()
            with GameMode():
                code = start(str(exe), *game.get("args", []))
        finally:
            if not throwaway and (RUNNING / ident).exists():
                stopped = (RUNNING / ident).read_text().endswith("stopping")
                (RUNNING / ident).unlink()
    adopt_saves(data, ident, prefix)
    if time.time() - began < 20 and not stopped:
        notify(game["name"] + " closed at once",
               f"Try: gamepit run {ident} --no-sandbox\nLog: {log}")
    record_play(ident, began, time.time() - began)
    print(f"exited with {code}; log: {log}")
    return code
