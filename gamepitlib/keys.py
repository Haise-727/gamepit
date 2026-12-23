"""Key names, as the kernel numbers them, and which input device is what."""
import fcntl
import glob

from .common import die

# linux/input-event-codes.h
CODES = dict(pair.split("=") for pair in (
    "ESC=1 1=2 2=3 3=4 4=5 5=6 6=7 7=8 8=9 9=10 0=11 MINUS=12 EQUAL=13 BACKSPACE=14 TAB=15 Q=16 W=17 "
    "E=18 R=19 T=20 Y=21 U=22 I=23 O=24 P=25 LEFTBRACE=26 RIGHTBRACE=27 ENTER=28 LEFTCTRL=29 A=30 S=31 "
    "D=32 F=33 G=34 H=35 J=36 K=37 L=38 SEMICOLON=39 APOSTROPHE=40 GRAVE=41 LEFTSHIFT=42 BACKSLASH=43 "
    "Z=44 X=45 C=46 V=47 B=48 N=49 M=50 COMMA=51 DOT=52 SLASH=53 RIGHTSHIFT=54 KPASTERISK=55 LEFTALT=56 "
    "SPACE=57 CAPSLOCK=58 F1=59 F2=60 F3=61 F4=62 F5=63 F6=64 F7=65 F8=66 F9=67 F10=68 NUMLOCK=69 "
    "SCROLLLOCK=70 KP7=71 KP8=72 KP9=73 KPMINUS=74 KP4=75 KP5=76 KP6=77 KPPLUS=78 KP1=79 KP2=80 KP3=81 "
    "KP0=82 KPDOT=83 102ND=86 F11=87 F12=88 KPENTER=96 RIGHTCTRL=97 KPSLASH=98 SYSRQ=99 RIGHTALT=100 "
    "HOME=102 UP=103 PAGEUP=104 LEFT=105 RIGHT=106 END=107 DOWN=108 PAGEDOWN=109 INSERT=110 DELETE=111 "
    "MUTE=113 VOLUMEDOWN=114 VOLUMEUP=115 PAUSE=119 LEFTMETA=125 RIGHTMETA=126 COMPOSE=127 F13=183 "
    "F14=184 F15=185 F16=186 F17=187 F18=188 F19=189 F20=190 F21=191 F22=192 F23=193 F24=194 "
    "MOUSE1=272 MOUSE2=273 MOUSE3=274 MOUSE4=275 MOUSE5=276 "
    # keys no desktop listens to: the tests press only these
    "MACRO1=656 MACRO2=657 MACRO3=658 MACRO4=659 MACRO5=660 MACRO6=661").split())
CODES = {name: int(code) for name, code in CODES.items()}
NAMES = {code: name for name, code in CODES.items()}

# what people actually type
ALIASES = {
    "ESCAPE": "ESC", "RETURN": "ENTER", "SHIFT": "LEFTSHIFT", "LSHIFT": "LEFTSHIFT", "RSHIFT": "RIGHTSHIFT",
    "CTRL": "LEFTCTRL", "CONTROL": "LEFTCTRL", "LCTRL": "LEFTCTRL", "RCTRL": "RIGHTCTRL", "ALT": "LEFTALT",
    "LALT": "LEFTALT", "RALT": "RIGHTALT", "ALTGR": "RIGHTALT", "SUPER": "LEFTMETA", "WIN": "LEFTMETA",
    "META": "LEFTMETA", "CAPS": "CAPSLOCK", "DEL": "DELETE", "INS": "INSERT", "PGUP": "PAGEUP",
    "PGDN": "PAGEDOWN", "BKSP": "BACKSPACE", "SPACEBAR": "SPACE", "PERIOD": "DOT", "TILDE": "GRAVE",
    "BACKQUOTE": "GRAVE", "LMB": "MOUSE1", "RMB": "MOUSE2", "MMB": "MOUSE3",
}

MOUSE_BUTTONS = range(272, 280)

# what gamepit shows in lists, in an order a person would look
COMMON = ([chr(c) for c in range(ord("A"), ord("Z") + 1)] + list("1234567890")
          + ["SPACE", "ENTER", "ESC", "TAB", "BACKSPACE", "LEFTSHIFT", "RIGHTSHIFT", "LEFTCTRL", "RIGHTCTRL",
             "LEFTALT", "RIGHTALT", "LEFTMETA", "CAPSLOCK", "UP", "DOWN", "LEFT", "RIGHT", "INSERT",
             "DELETE", "HOME", "END", "PAGEUP", "PAGEDOWN", "GRAVE", "MINUS", "EQUAL", "LEFTBRACE",
             "RIGHTBRACE", "SEMICOLON", "APOSTROPHE", "COMMA", "DOT", "SLASH", "BACKSLASH"]
          + [f"F{n}" for n in range(1, 13)]
          + [f"KP{n}" for n in range(10)] + ["KPSLASH", "KPASTERISK", "KPMINUS", "KPPLUS", "KPENTER", "KPDOT"]
          + [f"MOUSE{n}" for n in range(1, 6)])


def code(name):
    word = str(name).strip().upper().removeprefix("KEY_")
    word = ALIASES.get(word, word)
    if word not in CODES:
        die(f"{name!r} is not a key name (see: gamepit remap keys)")
    return CODES[word]


def name(number):
    return NAMES.get(number, str(number))


# ---------------------------------------------------------------- devices

def _ioc(direction, kind, number, size):
    return (direction << 30) | (size << 16) | (ord(kind) << 8) | number


EVIOCGRAB = _ioc(1, "E", 0x90, 4)


def _bits(handle, request, size):
    buffer = bytearray(size)
    fcntl.ioctl(handle, _ioc(2, "E", request, size), buffer)
    return int.from_bytes(buffer, "little")


def keys_down(handle):
    """The keys of a device that are held right now."""
    bits = _bits(handle, 0x18, 96)
    return [key for key in range(bits.bit_length()) if bits >> key & 1]


# What a device is, is told from /sys: opening every device to ask would be slow
# (the kernel takes its time closing one) and needs the right to read it.
SYS = "/sys/class/input"


def _sys(path, file):
    try:
        with open(f"{SYS}/{path.rsplit('/', 1)[-1]}/device/{file}") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def _words(text):
    bits = 0
    for word in text.split():
        bits = bits << 64 | int(word, 16)
    return bits


def nodes():
    return sorted("/dev/input/" + folder.rsplit("/", 1)[1] for folder in glob.glob(SYS + "/event*"))


def device_name(path):
    return _sys(path, "name")


def is_gamepad(path):
    """Gamepad buttons and two stick axes. (A keyboard may claim to have every
    button there is, and has no sticks.)"""
    bits = _words(_sys(path, "capabilities/key"))
    return bool(bits >> 304 & 1 or bits >> 288 & 1) and _words(_sys(path, "capabilities/abs")) & 3 == 3


def is_keyboard(path):
    bits = _words(_sys(path, "capabilities/key"))
    return all(bits >> CODES[k] & 1 for k in ("A", "Z", "SPACE")) and not is_gamepad(path)


def is_mouse(path):
    return bool(_words(_sys(path, "capabilities/key")) >> 272 & 1       # BTN_LEFT
                and _words(_sys(path, "capabilities/rel")) & 1)         # REL_X


def keyboard_nodes():
    """Paths of the keyboards, for hiding them from a sandboxed game."""
    return [path for path in nodes() if is_keyboard(path)]
