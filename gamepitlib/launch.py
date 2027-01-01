"""Starting and stopping games: the sandbox, Proton, what a game needs on its
first run, and the desktop staying out of the way while it plays."""
import contextlib
import ctypes
import grp
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import doctor, keys, steam
from .common import (CACHE, COMPAT, HERE, HOME, PREFIXES, RUNNING, RUNTIMES, STATE, detach, die,
                     game_of, load, locked, notify, read_json, write_json)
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
        die("no GE-Proton yet. Get it with: gamepit proton install")
    return found[-1]


# Top folders of the system itself. Anything mounted elsewhere is a drive of yours.
SYSTEM = {"bin", "boot", "dev", "efi", "etc", "gnu", "home", "lib", "lib32", "lib64", "nix", "opt", "proc",
          "root", "run", "sbin", "snap", "srv", "sys", "tmp", "usr", "var"}


def drives(mounts=Path("/proc/self/mounts"), usual=("/media", "/mnt", "/run/media")):
    """The folders your other drives are under. Only those that exist: a
    sandbox cannot put an empty folder where the system has none."""
    hide = [Path(place) for place in usual if Path(place).is_dir()]
    for line in mounts.read_text().splitlines():
        at = Path(line.split()[1].replace("\\040", " "))
        if (len(at.parts) > 1 and at.parts[1] not in SYSTEM and at.is_dir()
                and not any(at == place or place in at.parents for place in hide)):
            hide.append(at)
    return hide


def sandbox(data, ident, game, prefix, throwaway=False, write=None, read=()):
    """bubblewrap arguments: the game sees its own folder, its prefix, its saves
    and the folders you let it into, not your home or your other drives. The network stays on. This keeps
    a game away from your files; it is not a wall against a determined attack."""
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    cache = CACHE / ident
    umu = HOME / ".local/share/umu"
    for folder in (cache, umu):
        folder.mkdir(parents=True, exist_ok=True)
    args = ["bwrap", "--die-with-parent", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev"]
    # A game gets no keyboard of yours to listen to, and cannot make one to type
    # on your desktop with. Controllers stay.
    for node in ("/dev/uinput", *keys.keyboard_nodes()):
        if os.path.exists(node):
            args += ["--dev-bind", "/dev/null", node]
    args += [# Proton starts a sandbox of its own, which has to write to /proc.
            "--proc", "/proc",
            "--tmpfs", str(HOME), "--tmpfs", "/tmp", "--tmpfs", str(runtime)]
    for place in drives():
        args += ["--tmpfs", str(place)]
    sockets = [*runtime.glob("wayland-*"), runtime / "pipewire-0", runtime / "pulse"]
    for path in sockets:
        args += ["--ro-bind-try", str(path), str(path)]
    args += ["--ro-bind-try", "/tmp/.X11-unix", "/tmp/.X11-unix"]
    if os.environ.get("XAUTHORITY"):
        args += ["--ro-bind-try", os.environ["XAUTHORITY"], os.environ["XAUTHORITY"]]
    for path in (COMPAT, HOME / ".config/MangoHud", *read):
        args += ["--ro-bind-try", str(path), str(path)]
    # The folders you let this game into. Parents go first, so that a folder
    # inside another keeps its own setting, and before the game's own, which
    # stays writable whatever holds it.
    if write is None:
        for entry in sorted(game.get("access", []), key=lambda e: len(Path(e["path"]).parts)):
            how = "--bind-try" if entry["write"] and not throwaway else "--ro-bind-try"
            args += [how, entry["path"], entry["path"]]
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


def unreal(game):
    """Unreal keeps Engine/ beside the game, which may sit a folder or more down."""
    exe = Path(game["exe"])
    top = Path(game.get("folder") or exe.parent)
    between = [folder for folder in exe.parents if folder.is_relative_to(top)]
    return any((folder / "Engine").is_dir() for folder in (top, *between))


def wanted_verbs(game):
    """Windows components to add to the prefix (winetricks names)."""
    verbs = list(game.get("verbs", []))
    # Unreal games stop at a "Visual C++ Runtime is not installed" box.
    if unreal(game):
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
    subprocess.run(["hyprctl", "eval", 'gamepit_check = hl.window_rule({ match = { class = "^(.*[.]exe|steam_app.*|steam_proton)$" }, '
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
        # games you start yourself open where you are again
        subprocess.run(["hyprctl", "eval", "gamepit_check:set_enabled(false)"], capture_output=True)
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


def calm_desktop(game):
    """The game's "game mode" switch covers the desktop's effects too."""
    return GameMode() if game.get("gamemode", True) else contextlib.nullcontext()


def record_play(ident, began, seconds):
    """Add to the time played. `began` is when this session started, or None to
    leave that as it is."""
    record = STATE / "played.json"
    with locked("played"):
        played = read_json(record, {})
        old = played.get(ident, {})
        played[ident] = {"last": old.get("last", 0) if began is None else int(began),
                         "seconds": int(seconds) + old.get("seconds", 0)}
        write_json(record, played)


BEAT = 60  # seconds between writes of the time played while a game is up


@contextlib.contextmanager
def timed(ident):
    """Count the time a game is up. Sleep is not counted. It is written down once
    a minute and again at the end, however the launcher ends, so a crash or a
    power cut loses a minute at most. Gives a function for the seconds so far."""
    began, counted, over = time.monotonic(), 0, threading.Event()
    record_play(ident, time.time(), 0)

    def add():
        nonlocal counted
        now = int(time.monotonic() - began)
        record_play(ident, None, now - counted)
        counted = now

    def beat():
        while not over.wait(BEAT):
            add()

    writer = threading.Thread(target=beat, daemon=True)
    writer.start()
    try:
        yield lambda: time.monotonic() - began
    finally:
        over.set()
        writer.join()
        add()


def environment(game, prefix, hud=False):
    env = dict(os.environ, WINEPREFIX=str(prefix), PROTONPATH=str(proton_path(game)),
               GAMEID=game.get("gameid", "umu-default"))
    # NVIDIA's driver empties its shader cache once it outgrows a small limit,
    # and a big game then compiles while it is being played. Steam lifts the
    # limit for its games; do the same, and leave alone what you set yourself.
    env.setdefault("__GL_SHADER_DISK_CACHE_SKIP_CLEANUP", "1")
    env.setdefault("__GL_SHADER_DISK_CACHE_SIZE", str(12 * 1024**3))
    env.update(game.get("env", {}))
    if hud or game.get("hud"):
        env["MANGOHUD"] = "1"
    if game.get("fps"):  # both graphics layers Proton uses read their own
        env["DXVK_FRAME_RATE"] = env["VKD3D_FRAME_RATE"] = str(game["fps"])
    return env


def wrapper(data, ident, game, prefix, boxed=True, **paths):
    """What goes in front of umu-run."""
    boxed = boxed and game.get("sandbox", True)
    if boxed and not shutil.which("bwrap"):
        # Running it anyway would give it your files without saying so.
        die(f"the sandbox needs bubblewrap. Install it, or turn the sandbox off: "
            f"gamepit set {ident} sandbox false")
    return sandbox(data, ident, game, prefix, **paths) if boxed else []


@contextlib.contextmanager
def performance(game):
    """Ask GameMode to keep the computer at full speed while the game runs.
    It is asked once, from outside the sandbox. gamemoderun would instead load
    its library into every program of the game, where it cannot reach its
    daemon and holds up each one: a start took a minute instead of seconds."""
    asker = None
    if game.get("gamemode", True) and shutil.which("gamemoded"):
        libc = ctypes.CDLL(None)
        with contextlib.suppress(OSError):
            asker = subprocess.Popen(  # holds the request for as long as it lives
                ["gamemoded", "-r"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                preexec_fn=lambda: libc.prctl(1, signal.SIGTERM))  # and dies with us
    try:
        yield
    finally:
        if asker:
            asker.terminate()
            asker.wait()


def starter(wrap, env, out, cwd):
    """A function that runs one Windows program the way the game runs."""
    if not shutil.which("umu-run"):
        die("umu-run is not installed: " + doctor.how_to_install("umu"))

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


STARTING = 90   # seconds a Steam launch is shown as starting with no other news
ASKING = 600    # and how long while Steam is waiting for an answer
CANCEL = 120    # how long a cancelled launch is watched for


def marked(ident):
    """(what the launch mark says, when it was written), or ("", 0)."""
    mark = RUNNING / ident
    try:
        return mark.read_text().split()[-1], mark.stat().st_mtime
    except (OSError, IndexError):
        return "", 0


def state_of(ident, game, steam_running):
    """"", "starting", "setup" or "running". `steam_running` is steam.running()."""
    if not game.get("steam"):
        return is_running(ident)
    return steam_state(ident, game, steam_running)[0]


def steam_state(ident, game, steam_running):
    """(phase, the launch step in words, whether Steam is asking something)."""
    mark = RUNNING / ident
    word, since = marked(ident)
    if game["steam"] in steam_running:
        if word != "cancel":
            mark.unlink(missing_ok=True)
        return "running", "", False
    if word != "starting":
        return "", "", False
    news = steam.launch_progress(game["steam"], since)
    age = time.time() - since
    if news["ended"] and age > 3:
        mark.unlink(missing_ok=True)
        return "", "", False
    if age < STARTING or (news["asking"] and age < ASKING):
        return "starting", news["step"], news["asking"]
    return "", "", False


def cancel_watch(data, ident, patience=CANCEL):
    """Steam has no way to take back a launch, and until the game has a process
    there is nothing to close. So wait for it to appear and close it then. Ends
    when the game is started again, or after a while."""
    appid = game_of(data, ident)["steam"]
    until, quiet = time.monotonic() + patience, 0
    while time.monotonic() < until and marked(ident)[0] == "cancel":
        if appid in steam.running():
            steam.stop(appid)
            quiet = 0
        elif steam.launch_progress(appid, marked(ident)[1])["ended"]:
            quiet += 1
            if quiet > 3:
                break
        time.sleep(0.5)
    if marked(ident)[0] == "cancel":
        (RUNNING / ident).unlink(missing_ok=True)


def stop(data, ident):
    """Close a game: everything running in its own prefix, then its launcher.
    A Steam game that is still starting is cancelled."""
    game = game_of(data, ident)
    if game.get("steam"):
        starting = marked(ident)[0] == "starting" and state_of(ident, game, set()) == "starting"
        closed = steam.stop(game["steam"])
        if starting:
            RUNNING.mkdir(parents=True, exist_ok=True)
            (RUNNING / ident).write_text("0 cancel")
            detach([sys.executable, str(HERE / "gamepit"), "cancel-watch", ident])
        else:
            (RUNNING / ident).unlink(missing_ok=True)
            if not closed:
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

    command = [str(exe), *game.get("args", [])]  # Proton starts a .bat by itself, too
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
                return start(*command)
            link_saves(data, ident, prefix)
            backup(data, ident)
            mark_running(ident, "running")
            with calm_desktop(game), performance(game), timed(ident) as up:
                code = start(*command)
                lasted = up()
        finally:
            if not throwaway and (RUNNING / ident).exists():
                stopped = (RUNNING / ident).read_text().endswith("stopping")
                (RUNNING / ident).unlink()
    data = load()  # the library may have changed while the game was up
    if ident in data["games"]:
        adopt_saves(data, ident, prefix)
    if lasted < 20 and not stopped:
        why, hint = doctor.closed_early(ident, log)
        notify(game["name"], f"did not start. {why} {hint}")
        print(f"{why} {hint}")
    else:
        doctor.clear_problem(ident)
    print(f"exited with {code}; log: {log}")
    return code
