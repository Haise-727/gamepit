"""Pressing the keys. While a game has focus the keyboards are taken (grabbed),
and what you press is typed again on a keyboard of gamepit's own, with your
changes. At any other time nothing is read at all.

Safety: the kernel gives a keyboard back the moment this process ends; it is
never taken while a key is down; it is given back on the lock screen; and both
Shift keys with Esc switch the whole thing off."""
import fcntl
import json
import os
import select
import shutil
import signal
import socket
import struct
import subprocess
import time
from pathlib import Path

from . import keys, remap
from .common import STATE, load, notify, read_json, write_json

EVENT = struct.Struct("llHHi")  # time (two words), type, code, value
EV_SYN, EV_KEY, EV_REL = 0, 1, 2
SYN_DROPPED = 3
PANIC = (keys.CODES["LEFTSHIFT"], keys.CODES["RIGHTSHIFT"], keys.CODES["ESC"])
LOCKFILE = STATE / "remap.pid"
STATUS = STATE / "remap.json"
GAP = 0.03  # seconds between rounds of a repeating macro


# ---------------------------------------------------------------- the rules

class Playing:
    def __init__(self, steps, repeat, now):
        self.steps, self.repeat, self.index = steps, repeat, 0
        self.at = now + steps[0][0] / 1000
        self.down = {}  # key -> how many times this macro holds it


class Mapper:
    """Keys in, keys out. No devices here, so that it can be tested."""

    def __init__(self):
        self.keys, self.macros = {}, {}
        self.held = {}     # key pressed -> what it became, or None if it started a macro
        self.count = {}    # key typed -> how many things hold it
        self.playing = {}  # trigger -> Playing

    def load(self, table, macros):
        """Take another game's rules. Keys already held keep what they became."""
        if table == self.keys and macros == self.macros:
            return []
        out = self.stop_macros()
        self.keys, self.macros = table, macros
        return out

    def press(self, code):
        self.count[code] = self.count.get(code, 0) + 1
        return [(code, 1)] if self.count[code] == 1 else []

    def release(self, code):
        if not self.count.get(code):
            return []
        self.count[code] -= 1
        if self.count[code]:
            return []
        del self.count[code]
        return [(code, 0)]

    def stop(self, trigger):
        play = self.playing.pop(trigger, None)
        out = []
        for code, times in (play.down.items() if play else ()):
            for _ in range(times):
                out += self.release(code)
        return out

    def stop_macros(self):
        return [event for trigger in list(self.playing) for event in self.stop(trigger)]

    def release_all(self):
        out = self.stop_macros() + [(code, 0) for code in self.count]
        self.held, self.count = {}, {}
        return out

    def trigger(self, code, value, now):
        """A key that starts a macro went down or up."""
        if code not in self.macros:
            return []
        steps, repeat = self.macros[code]
        if value == 1:
            if code in self.playing:
                return self.stop(code) if repeat == "toggle" else []
            self.playing[code] = Playing(steps, repeat, now)
            return self.tick(now)
        if value == 0 and repeat == "hold":
            return self.stop(code)
        return []

    def feed(self, code, value, now):
        """What to type for one key event."""
        if value == 2:  # the key is repeating
            made = self.held.get(code, code)
            return [] if made is None else [(made, 2)]
        if value == 1:
            if code in self.held:
                return []
            if code in self.macros:
                self.held[code] = None
                return self.trigger(code, 1, now)
            made = self.held[code] = self.keys.get(code, code)
            return self.press(made)
        if code not in self.held:
            return [(code, 0)]  # pressed before we were listening: let it go
        made = self.held.pop(code)
        return self.trigger(code, 0, now) if made is None else self.release(made)

    def tick(self, now):
        """The macro keys that are due."""
        out = []
        for trigger, play in list(self.playing.items()):
            while play.at <= now:
                _, code, value = play.steps[play.index]
                if value:
                    play.down[code] = play.down.get(code, 0) + 1
                    out += self.press(code)
                elif play.down.get(code):
                    play.down[code] -= 1
                    out += self.release(code)
                play.index += 1
                if play.index == len(play.steps):
                    if play.repeat == "once":
                        out += self.stop(trigger)
                    else:  # round again, never in the same instant
                        play.index = 0
                        play.at = now + GAP + play.steps[0][0] / 1000
                    break
                # counted from now: a late round must not press and let go at once
                play.at = now + play.steps[play.index][0] / 1000
        return out

    def next_time(self):
        return min((play.at for play in self.playing.values()), default=None)

    def idle(self):
        return not self.held and not self.playing


# ---------------------------------------------------------------- devices

def _uioctl(number, size=0, direction=0):
    return (direction << 30) | (size << 16) | (ord("U") << 8) | number


UI_DEV_CREATE, UI_DEV_DESTROY = _uioctl(1), _uioctl(2)
UI_DEV_SETUP = _uioctl(3, 92, 1)
UI_SET_EVBIT, UI_SET_KEYBIT, UI_SET_RELBIT = _uioctl(100, 4, 1), _uioctl(101, 4, 1), _uioctl(102, 4, 1)


class Virtual:
    """A keyboard or mouse that only this program types on."""

    def __init__(self, name, codes, pointer=False):
        self.handle = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.handle, UI_SET_EVBIT, EV_KEY)
        for code in codes:
            fcntl.ioctl(self.handle, UI_SET_KEYBIT, code)
        if pointer:  # without movement a mouse button is not taken for one
            fcntl.ioctl(self.handle, UI_SET_EVBIT, EV_REL)
            for axis in (0, 1):
                fcntl.ioctl(self.handle, UI_SET_RELBIT, axis)
        setup = struct.pack("HHHH80sI", 0x06, 0x6770, 2 if pointer else 1, 1, name.encode(), 0)
        fcntl.ioctl(self.handle, UI_DEV_SETUP, setup)
        fcntl.ioctl(self.handle, UI_DEV_CREATE)

    def send(self, code, value):
        os.write(self.handle, EVENT.pack(0, 0, EV_KEY, code, value) + EVENT.pack(0, 0, EV_SYN, 0, 0))

    def close(self):
        fcntl.ioctl(self.handle, UI_DEV_DESTROY)
        os.close(self.handle)


class Source:
    """A keyboard or mouse being read. Which of its keys are held is kept here,
    from the events: asking the kernel throws away the events not yet read, so
    it is only asked where nothing is about to be read."""

    def __init__(self, path, handle, keyboard):
        self.path, self.handle, self.keyboard, self.grabbed = path, handle, keyboard, False
        self.down = set()

    def grab(self):
        """Take the keyboard, but only while nothing on it is down: the desktop
        would never hear the key come up again."""
        if keys.keys_down(self.handle):
            return
        try:  # what was typed before now has already reached the desktop
            while os.read(self.handle, EVENT.size * 64):
                pass
        except BlockingIOError:
            pass
        fcntl.ioctl(self.handle, keys.EVIOCGRAB, 1)
        self.grabbed = True
        self.down.clear()
        if keys.keys_down(self.handle):  # one went down just as it was taken
            self.ungrab()

    def ungrab(self):
        fcntl.ioctl(self.handle, keys.EVIOCGRAB, 0)
        self.grabbed = False

    def events(self):
        """[(key, value)], with a key of None where the kernel says it lost some."""
        data = os.read(self.handle, EVENT.size * 64)
        return [(code if kind == EV_KEY else None, value)
                for _, _, kind, code, value in EVENT.iter_unpack(data[:len(data) - len(data) % EVENT.size])
                if kind == EV_KEY or (kind, code) == (EV_SYN, SYN_DROPPED)]


def open_sources(have, mouse, only=None):
    """Add the keyboards (and, to hear a mouse button, mice) not open yet."""
    for path in keys.nodes():
        name = keys.device_name(path)
        ours = name.startswith("gamepit ") or "ydotool" in name
        if path in have or ours or (only is not None and name not in only):
            continue
        keyboard = keys.is_keyboard(path)
        if keyboard or (mouse and keys.is_mouse(path)):
            try:
                have[path] = Source(path, os.open(path, os.O_RDONLY | os.O_NONBLOCK), keyboard)
            except OSError:
                pass


# ---------------------------------------------------------------- the desktop

class Hyprland:
    """Which window has focus, told by Hyprland itself."""

    def __init__(self):
        self.base = self.find()
        self.events = socket.socket(socket.AF_UNIX)
        self.events.connect(str(self.base / ".socket2.sock"))
        self.events.setblocking(False)

    @staticmethod
    def find():
        """This session's instance: the one on the same Wayland display."""
        root = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "hypr"
        display = os.environ.get("WAYLAND_DISPLAY", "")
        named = root / os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "none")
        every = sorted(root.glob("*/"), key=lambda p: p.name.split("_")[1:], reverse=True)

        def same_display(folder):
            try:
                return not display or (folder / "hyprland.lock").read_text().split()[1] == display
            except (OSError, IndexError):
                return False

        for folder in [named, *filter(same_display, every), *every]:
            probe = socket.socket(socket.AF_UNIX)
            try:
                probe.connect(str(folder / ".socket2.sock"))
                return folder
            except OSError:
                continue
            finally:
                probe.close()
        raise OSError("Hyprland is not running")

    def ask(self, what):
        with socket.socket(socket.AF_UNIX) as line:
            line.settimeout(2)
            line.connect(str(self.base / ".socket.sock"))
            line.send(what.encode())
            answer = b""
            while chunk := line.recv(65536):
                answer += chunk
        return json.loads(answer or b"{}")

    def fileno(self):
        return self.events.fileno()

    def changed(self):
        try:
            data = self.events.recv(65536)
        except BlockingIOError:
            return False
        if not data:
            raise OSError("Hyprland went away")
        return any(w in data for w in (b"activewindow", b"closewindow", b"workspace", b"focusedmon"))

    def window(self):
        return self.ask("j/activewindow")

    def locked(self):
        return any("LOCK" in (m.get("solitaryBlockedBy") or []) for m in self.ask("j/monitors"))


class Xorg:
    """For other desktops: the focused X window, which every Proton game is."""

    def __init__(self):
        if not shutil.which("xprop"):
            raise OSError("xprop is not installed")
        os.environ.setdefault("DISPLAY", ":0")
        self.read("-root", "_NET_ACTIVE_WINDOW")

    def read(self, *words):
        done = subprocess.run(["xprop", *words], capture_output=True, text=True, timeout=3)
        if done.returncode:
            raise OSError(done.stderr.strip() or "no X display")
        return done.stdout

    def fileno(self):
        return None

    def changed(self):
        return True

    def window(self):
        ident = self.read("-root", "_NET_ACTIVE_WINDOW").split()[-1]
        if not ident.startswith("0x") or int(ident, 16) == 0:
            return {}
        found = {}
        for line in self.read("-id", ident, "WM_CLASS", "_NET_WM_NAME", "_NET_WM_PID").splitlines():
            if line.startswith("WM_CLASS") and '"' in line:
                found["class"] = line.split('"')[-2]
            elif line.startswith("_NET_WM_NAME") and '"' in line:
                found["title"] = line.split('"', 1)[1].rstrip('"')
            elif line.startswith("_NET_WM_PID") and "=" in line:
                found["pid"] = int(line.split("=")[1])
        return found

    def locked(self):
        session = os.environ.get("XDG_SESSION_ID", "")
        if not session:
            return False
        done = subprocess.run(["loginctl", "show-session", session, "-p", "LockedHint", "--value"],
                              capture_output=True, text=True, timeout=3)
        return done.stdout.strip() == "yes"


class Told:
    """A focus written to a file, for tests."""

    def __init__(self, path):
        self.path = path

    def fileno(self):
        return None

    def changed(self):
        return True

    def window(self):
        return read_json(self.path, {})

    def locked(self):
        return read_json(self.path, {}).get("locked", False)


def desktop():
    if os.environ.get("GAMEPIT_FOCUS"):
        return Told(os.environ["GAMEPIT_FOCUS"])
    for kind in (Hyprland, Xorg):
        try:
            return kind()
        except (OSError, subprocess.TimeoutExpired):
            continue
    return None


# ---------------------------------------------------------------- the service

def takes(path):
    """A lock on the service's file, or None if one is running already."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def running():
    """The process id of the running service, or 0."""
    handle = takes(LOCKFILE)
    if handle:
        handle.close()
        return 0
    try:
        return int(LOCKFILE.read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return 0


class Daemon:
    def __init__(self):
        only = os.environ.get("GAMEPIT_DEVICES")
        self.only = set(only.split(";")) if only else None
        self.name = os.environ.get("GAMEPIT_VIRTUAL", "gamepit")
        self.mapper, self.sources, self.desk = Mapper(), {}, None
        self.data, self.library, self.read_at = remap.load(), {}, None
        self.game, self.active, self.protected = None, False, ""
        self.over, self.looked, self.scanned = False, 0, 0
        codes = [*range(1, 249), *(c for c in keys.NAMES if c > 500)]
        self.board = Virtual(f"{self.name} keyboard", codes)
        self.mouse = Virtual(f"{self.name} mouse", keys.MOUSE_BUTTONS, pointer=True)

    def send(self, events):
        for code, value in events:
            (self.mouse if code in keys.MOUSE_BUTTONS else self.board).send(code, value)

    def reload(self):
        """Take up changes to the settings without being restarted."""
        try:
            stamp = remap.SETTINGS.stat().st_mtime_ns
        except OSError:
            stamp = 0
        if stamp == self.read_at:
            return False
        self.read_at = stamp
        self.data = remap.load()
        if not self.data["on"]:
            self.over = True
        return True

    def look(self):
        """Whose window has focus, and what that means."""
        window = {} if self.desk.locked() else self.desk.window()
        self.library = load()["games"]
        game = remap.game_of_window(self.data, self.library, window)
        table, macros, protected = {}, {}, ""
        if game:
            protected = remap.anticheat_of(self.data, self.library, game, window.get("pid"))
            table, macros = remap.rules_for(self.data, game, protected)
        active = bool(table or macros)
        self.send(self.mapper.load(table, macros))
        if (game, active, protected) != (self.game, self.active, self.protected):
            self.game, self.active, self.protected = game, active, protected
            write_json(STATUS, {"game": game, "active": active, "anticheat": protected})

    def settle(self):
        """Take or give back the keyboards, as the focus asks."""
        if self.active:
            if not self.sources or time.monotonic() - self.scanned > 2:  # one may be plugged in
                self.scanned = time.monotonic()
                mice = any(t in keys.MOUSE_BUTTONS for t in self.mapper.macros)
                open_sources(self.sources, mice, self.only)
            for source in self.sources.values():
                if source.keyboard and not source.grabbed:
                    source.grab()
            return
        if self.sources and self.mapper.idle():
            for source in list(self.sources.values()):
                if source.grabbed and source.down:
                    continue  # still holding something: give it back when it is up
                self.drop(source)

    def give_back(self):
        """Everything up and every keyboard returned, right now."""
        self.send(self.mapper.release_all())
        for source in list(self.sources.values()):
            self.drop(source)

    def drop(self, source):
        try:
            if source.grabbed:
                source.ungrab()
            os.close(source.handle)
        except OSError:
            pass
        self.sources.pop(source.path, None)

    def read(self, source):
        try:
            events = source.events()
        except BlockingIOError:
            return
        except OSError:  # unplugged
            self.give_back()
            return
        for code, value in events:
            now = time.monotonic()
            if code is None:  # events were lost: let everything up and look again
                self.send(self.mapper.release_all())
                source.down = set(keys.keys_down(source.handle))
                return
            if value:
                source.down.add(code)
            else:
                source.down.discard(code)
            if source.grabbed:
                self.send(self.mapper.feed(code, value, now))
                if all(k in source.down for k in PANIC):
                    return self.panic()
            elif not source.keyboard and self.active:  # a mouse button is only listened to
                self.send(self.mapper.trigger(code, value, now))

    def panic(self):
        data = remap.load()
        data["on"] = False
        remap.store(data)
        self.over = True
        notify("Remapping is off", "Both Shift keys and Esc were pressed. Turn it on again in gamepit.")

    def close(self):
        self.give_back()
        self.board.close()
        self.mouse.close()
        STATUS.unlink(missing_ok=True)

    def step(self):
        now = time.monotonic()
        self.send(self.mapper.tick(now))
        changed = self.reload()
        if self.over:
            return
        if not self.desk:
            self.desk = desktop()
            if not self.desk:
                self.active = False
                self.give_back()
                time.sleep(2)
                return
            changed = True
        watch = [s.handle for s in self.sources.values()]
        line = self.desk.fileno()
        due = self.mapper.next_time()
        wait = 0.1 if self.sources else 0.5
        if due is not None:
            wait = max(0.0, min(wait, due - time.monotonic()))
        ready = select.select(watch + ([line] if line is not None else []), [], [], wait)[0]
        try:
            if line in ready:
                changed = self.desk.changed() or changed
            # a lock screen does not take the focus away, so it is asked about
            if changed or time.monotonic() - self.looked > (0.4 if self.active else 1.5):
                self.looked = time.monotonic()
                self.look()
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.desk, self.active = None, False  # not knowing what has focus: hands off
            self.send(self.mapper.load({}, {}))
            self.give_back()
            return
        try:
            self.settle()
        except OSError:  # a keyboard went away while being asked
            self.give_back()
            return
        for source in list(self.sources.values()):
            if source.handle in ready:
                self.read(source)

    def run(self):
        try:
            while not self.over:
                self.step()
        finally:
            self.close()


def daemon():
    """Run until switched off. Only one at a time."""
    lock = takes(LOCKFILE)
    if not lock:
        return
    lock.seek(0)
    lock.truncate()
    lock.write(f"{os.getpid()}\n")
    lock.flush()
    signal.signal(signal.SIGINT, signal.default_int_handler)
    if remap.load()["on"]:
        Daemon().run()


def access():
    """"" if remapping can work here, else what is in the way."""
    if not os.access("/dev/uinput", os.W_OK):
        return "no right to make a keyboard (/dev/uinput)"
    if any(os.access(path, os.R_OK) for path in keys.keyboard_nodes()):
        return ""
    return "no right to read the keyboard (/dev/input)"
