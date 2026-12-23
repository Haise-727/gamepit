#!/usr/bin/env python3
"""The remapping service against the real kernel, on a keyboard made up for the
test. It needs the right to make devices (/dev/uinput), so it is not part of
test_library.py:  python3 tests/live_remap.py

Nothing is typed on your desktop: the service is told to read only the made-up
keyboard, the test takes the service's keyboard for itself, and the keys pressed
are ones no program listens to."""
import fcntl
import json
import os
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOME = Path(tempfile.mkdtemp())
os.environ["HOME"] = str(HOME)
sys.path.insert(0, str(REPO))
from gamepitlib import engine, keys  # noqa: E402

FAKE, OUT = "gamepit-test-kbd", "gamepit-test"
K = keys.CODES
failed = []


def check(what, good, seen=""):
    print(("ok   " if good else "FAIL ") + what + ("" if good else f"   (saw {seen})"))
    if not good:
        failed.append(what)


def find(name, patience=5):
    until = time.monotonic() + patience
    while time.monotonic() < until:
        for path in keys.nodes():
            if keys.device_name(path) == name and os.access(path, os.R_OK):
                return os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        time.sleep(0.1)
    raise SystemExit(f"the device {name!r} did not appear (or cannot be read)")


def taken(handle):
    """Is the keyboard held by someone else? (Asking takes it for an instant.)"""
    try:
        fcntl.ioctl(handle, keys.EVIOCGRAB, 1)
    except OSError:
        return True
    fcntl.ioctl(handle, keys.EVIOCGRAB, 0)
    return False


def wait_taken(handle, wanted, patience=4):
    until = time.monotonic() + patience
    while time.monotonic() < until:
        if taken(handle) == wanted:
            return True
        time.sleep(0.15)
    return False


def typed(handle, seconds=0.5):
    """What came out of the service's keyboard."""
    got, until = [], time.monotonic() + seconds
    while (left := until - time.monotonic()) > 0:
        if select.select([handle], [], [], left)[0]:
            data = os.read(handle, engine.EVENT.size * 64)
            got += [(c, v, time.monotonic()) for _, _, t, c, v in engine.EVENT.iter_unpack(data)
                    if t == 1 and v != 2]
    return got


def plain(events):
    return [(keys.name(c), v) for c, v, _ in events]


def main():
    focus = HOME / "focus.json"

    def look_at(**window):
        focus.write_text(json.dumps(window))

    stand_in = HOME / "bin/notify-send"
    stand_in.parent.mkdir()
    stand_in.write_text(f'#!/bin/sh\necho "$@" >> "{HOME}/notes"\n')
    stand_in.chmod(0o755)
    (HOME / "guarded/EasyAntiCheat").mkdir(parents=True)
    settings = HOME / ".config/gamepit/remaps.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"on": True, "all": {
        "keys": {"MACRO1": "MACRO2"},
        "macros": [{"trigger": "MACRO3", "steps": "MACRO4, wait 80, MACRO5", "repeat": "once"}]}}))
    look_at()
    codes = [K["A"], K["Z"], K["SPACE"], K["LEFTSHIFT"], K["RIGHTSHIFT"], K["ESC"],
             *(K[f"MACRO{n}"] for n in range(1, 7))]
    fake = engine.Virtual(FAKE, codes)
    env = dict(os.environ, GAMEPIT_DEVICES=FAKE, GAMEPIT_VIRTUAL=OUT, GAMEPIT_FOCUS=str(focus),
               PATH=f"{stand_in.parent}:{os.environ['PATH']}")
    service = guard = None
    try:
        source = find(FAKE)
        service = subprocess.Popen([sys.executable, str(REPO / "gamepit"), "remap", "daemon"], env=env)
        out = find(f"{OUT} keyboard")
        fcntl.ioctl(out, keys.EVIOCGRAB, 1)  # before anything is typed: the desktop hears none of it

        time.sleep(1.2)
        check("no game in front: the keyboard is left alone", not taken(source))

        look_at(**{"class": "game.exe"})
        check("a game in front: the keyboard is taken", wait_taken(source, True))
        if not taken(source):
            raise SystemExit("stopping: the keyboard is not held, so nothing more is pressed")
        typed(out, 0.2)

        fake.send(K["MACRO1"], 1)
        fake.send(K["MACRO1"], 0)
        got = typed(out)
        check("one key types another", plain(got) == [("MACRO2", 1), ("MACRO2", 0)], plain(got))

        fake.send(K["MACRO3"], 1)
        fake.send(K["MACRO3"], 0)
        got = typed(out, 0.8)
        check("a macro presses its keys in order",
              plain(got) == [("MACRO4", 1), ("MACRO4", 0), ("MACRO5", 1), ("MACRO5", 0)], plain(got))
        if len(got) == 4:
            gap = (got[2][2] - got[1][2]) * 1000
            check("with its pause", 60 < gap < 250, f"{gap:.0f} ms")

        delays, lost = [], 0
        for _ in range(40):
            began = time.monotonic()
            fake.send(K["MACRO6"], 1)
            if select.select([out], [], [], 0.5)[0]:
                delays.append((time.monotonic() - began) * 1000)
                os.read(out, 4096)
            else:
                lost += 1
            fake.send(K["MACRO6"], 0)
            typed(out, 0.05)
        check("no key is lost", not lost, f"{lost} of 40")
        delays.sort()
        middle = delays[len(delays) // 2] if delays else 999
        print(f"     delay added to a key: middle {middle:.2f} ms, worst {max(delays, default=999):.2f} ms")
        check("keys come through quickly", middle < 8, f"{middle:.1f} ms")

        look_at(**{"class": "game.exe", "locked": True})
        check("the lock screen gets the keyboard back", wait_taken(source, False))
        look_at(**{"class": "game.exe"})
        check("and it is taken again after", wait_taken(source, True))

        fake.send(K["MACRO1"], 1)
        typed(out, 0.2)
        look_at(**{"class": "kitty"})
        time.sleep(1)
        check("a key held while leaving keeps the keyboard", taken(source))
        fake.send(K["MACRO1"], 0)
        got = typed(out)
        check("and comes up as what it became", plain(got) == [("MACRO2", 0)], plain(got))
        check("then the keyboard is given back", wait_taken(source, False))

        fake.send(K["MACRO6"], 1)
        look_at(**{"class": "game.exe"})
        time.sleep(1)
        check("not taken while a key is down", not taken(source))
        fake.send(K["MACRO6"], 0)
        check("taken once it is up", wait_taken(source, True))

        guard = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=HOME / "guarded")
        time.sleep(0.2)
        look_at(**{"class": "shooter.exe", "pid": guard.pid})
        time.sleep(1.5)
        typed(out, 0.2)
        fake.send(K["MACRO3"], 1)
        fake.send(K["MACRO3"], 0)
        got = typed(out, 0.8)
        check("with anti cheat a macro key stays an ordinary key",
              plain(got) == [("MACRO3", 1), ("MACRO3", 0)], plain(got))

        check("still holding it before the stop keys", wait_taken(source, True))
        if not taken(source):
            raise SystemExit("stopping: the keyboard is not held")
        for key in ("LEFTSHIFT", "RIGHTSHIFT", "ESC"):
            fake.send(K[key], 1)
        time.sleep(0.3)
        for key in ("ESC", "RIGHTSHIFT", "LEFTSHIFT"):
            fake.send(K[key], 0)
        try:
            service.wait(4)
        except subprocess.TimeoutExpired:
            pass
        check("both Shifts and Esc end it", service.poll() is not None, "still running")
        check("and it stays off", json.loads(settings.read_text())["on"] is False)
        check("the keyboard is free", not taken(source))
        check("you are told", "Remapping is off" in (HOME / "notes").read_text())
    finally:
        for process in (service, guard):
            if process and process.poll() is None:
                process.terminate()
                process.wait(5)
        fake.close()
    print(f"{len(failed)} failed" if failed else "all good")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
