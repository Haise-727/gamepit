"""Steam achievements, read from the files Steam keeps on this computer. No
sign-in and no key: Steam has already saved the list and what you have."""
import struct

from .common import STEAM

STATS = STEAM / "appcache/stats"
ICONS = "https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/"


def parse(data):
    """Steam's binary key and value format, as nested dicts."""
    at = 0

    def text():
        nonlocal at
        end = data.index(b"\0", at)
        value, at = data[at:end].decode("utf-8", "replace"), end + 1
        return value

    def number(form):
        nonlocal at
        value = struct.unpack_from(form, data, at)[0]
        at += struct.calcsize(form)
        return value

    # the kinds of number, by the byte that stands before the key
    forms = {2: "<i", 3: "<f", 4: "<i", 6: "<i", 7: "<Q", 10: "<q"}

    def node():
        nonlocal at
        out = {}
        while at < len(data):
            kind = data[at]
            at += 1
            if kind in (8, 11):
                break
            key = text()
            if kind == 0:
                out[key] = node()
            elif kind == 1:
                out[key] = text()
            elif kind in forms:
                out[key] = number(forms[kind])
            else:
                raise ValueError(f"unknown kind of value: {kind}")
        return out

    return node()


def contents(path):
    try:
        return parse(path.read_bytes())
    except (OSError, ValueError, struct.error, RecursionError):
        return {}


def english(value):
    if not isinstance(value, dict):
        return str(value or "")
    return value.get("english") or next((v for k, v in value.items() if k != "token"), "")


def every(appid):
    """Each achievement of a game, in Steam's order, with whether you have it."""
    appid = str(appid)
    schema = contents(STATS / f"UserGameStatsSchema_{appid}.bin").get(appid, {}).get("stats", {})
    # one file for each account that has played; the newest is the one in use
    saved = sorted(STATS.glob(f"UserGameStats_*_{appid}.bin"), key=lambda p: p.stat().st_mtime)
    mine = contents(saved[-1]).get("cache", {}) if saved else {}
    for number, stat in schema.items():
        have = mine.get(number, {})
        for key, bit in stat.get("bits", {}).items():
            index = int(bit.get("bit", key))
            done = bool((have.get("data", 0) & 0xffffffff) >> index & 1)
            shown = bit.get("display", {})
            picture = shown.get("icon" if done else "icon_gray", "")
            yield {"name": english(shown.get("name")) or bit.get("name", ""),
                   "desc": english(shown.get("desc")), "done": done,
                   "when": have.get("AchievementTimes", {}).get(str(index), 0) if done else 0,
                   "secret": str(shown.get("hidden", "0")) == "1",
                   "icon": f"{ICONS}{appid}/{picture}" if picture else ""}


def count(appid):
    """{"done", "total"}, or None when Steam has none saved for this game."""
    found = [row["done"] for row in every(appid)]
    return {"done": sum(found), "total": len(found)} if found else None


def read(appid):
    """What the window shows: yours newest first, then the rest. Secret ones
    you do not have yet are only counted, as Steam does."""
    rows = list(every(appid))
    if not rows:
        return None
    listed = [row for row in rows if row["done"] or not row["secret"]]
    listed.sort(key=lambda row: (not row["done"], -row["when"]))
    return {"done": sum(row["done"] for row in rows), "total": len(rows),
            "hidden": len(rows) - len(listed),
            "list": [{k: v for k, v in row.items() if k != "secret"} for row in listed]}
