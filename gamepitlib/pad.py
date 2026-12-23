"""A game controller as words on stdout (left, accept, back...), for the library
window. Reads the kernel's joystick devices, so it needs nothing installed."""
import glob
import os
import select
import struct
import sys
import time

EVENT = struct.Struct("IhBB")  # time, value, type, number
BUTTONS = {0: "accept", 1: "back", 2: "options", 3: "favourite", 4: "previous", 5: "next", 7: "menu"}
AXES = {0: ("left", "right"), 1: ("up", "down"), 6: ("left", "right"), 7: ("up", "down")}
PUSHED = 20000  # past this a stick or the d-pad counts as pressed
FIRST, AGAIN = 0.4, 0.14  # seconds before a held direction repeats, and between repeats


class Pad:
    def __init__(self):
        self.held = {}  # axis -> [word, when it repeats next]

    def feed(self, value, kind, number, now):
        """The word this event stands for, or None."""
        if kind == 1:  # a button
            if value == 1:
                return BUTTONS.get(number)
            # letting go of A matters where it is held to confirm
            return "accept-up" if value == 0 and BUTTONS.get(number) == "accept" else None
        if kind != 2 or number not in AXES:  # also skips the opening state (kind & 0x80)
            return None
        word = AXES[number][value > 0] if abs(value) > PUSHED else None
        if word is None:
            self.held.pop(number, None)
        elif self.held.get(number, [None])[0] != word:
            self.held[number] = [word, now + FIRST]
            return word
        return None

    def repeats(self, now):
        for entry in self.held.values():
            if now >= entry[1]:
                entry[1] = now + AGAIN
                yield entry[0]


def say(word):
    print(word, flush=True)


def read(device=None):
    pad = Pad()
    if device:  # a recording, for tests
        with open(device, "rb") as recording:
            for _, value, kind, number in EVENT.iter_unpack(recording.read()):
                word = pad.feed(value, kind, number, time.monotonic())
                if word:
                    say(word)
        return
    opened, looked = {}, 0
    parent = os.getppid()
    while os.getppid() == parent:  # stop once whoever was listening is gone
        now = time.monotonic()
        if now - looked > 2:  # a controller can be plugged in at any time
            looked = now
            for path in glob.glob("/dev/input/js*"):
                if path not in opened:
                    try:
                        opened[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                    except OSError:
                        pass
        if not opened:
            time.sleep(1)
            continue
        for handle in select.select(list(opened.values()), [], [], 0.05)[0]:
            try:
                data = os.read(handle, EVENT.size * 64)
            except BlockingIOError:
                continue
            except OSError:  # unplugged
                os.close(handle)
                opened = {p: h for p, h in opened.items() if h != handle}
                pad.held.clear()
                continue
            for _, value, kind, number in EVENT.iter_unpack(data[:len(data) - len(data) % EVENT.size]):
                word = pad.feed(value, kind, number, time.monotonic())
                if word:
                    say(word)
        for word in pad.repeats(time.monotonic()):
            say(word)
        sys.stdout.flush()
