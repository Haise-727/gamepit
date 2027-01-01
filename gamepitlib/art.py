"""Pictures and facts about games: your own pictures, Steam's cache, the
Steam store (searched by the game's name) and the icon inside the .exe."""
import html
import json
import mmap
import re
import struct
import time
import urllib.error
import urllib.parse
from pathlib import Path

from . import steam
from .common import (COVERS, HOME, INFO, PICTURES, PREFIXES, STEAM, dir_size, die, download,
                     game_of, normal, notify, pick, read_json, store_config, write_json)

COVER_ART = ("library_capsule_2x", "library_capsule", "header")
BANNER_ART = ("library_hero_2x", "library_hero", "header")
# what engines and installers put where a game's name should be
NOT_NAMES = {"", "game", "launcher", "application", "setup", "unityplayer", "unrealgame",
             "bootstrappackagedgame"}


def resources(exe, kind):
    """The resources of one kind inside a Windows program, as {id: bytes}."""
    with open(exe, "rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
        def number(form, at):
            return struct.unpack_from("<" + form, data, at)[0]
        header = number("I", 0x3C)
        sections, optional = number("H", header + 6), header + 24
        directories = optional + (112 if number("H", optional) == 0x20B else 96)
        table = optional + number("H", header + 20)
        layout = [struct.unpack_from("<IIII", data, table + i * 40 + 8) for i in range(sections)]

        def offset(address):
            for size, start, raw, where in layout:
                if start <= address < start + max(size, raw):
                    return where + address - start
            raise ValueError("address outside the file")

        base = offset(number("I", directories + 16))

        def entries(at):
            for i in range(number("H", at + 12) + number("H", at + 14)):
                ident, value = struct.unpack_from("<II", data, at + 16 + i * 8)
                yield ident, value

        def leaf(value):
            while value & 0x80000000:
                value = next(entries(base + (value & 0x7FFFFFFF)))[1]
            address, size = struct.unpack_from("<II", data, base + value)
            return data[offset(address):offset(address) + size]

        kinds = dict(entries(base))
        return {ident: leaf(value) for ident, value in entries(base + (kinds[kind] & 0x7FFFFFFF))}


def exe_icon(exe):
    """The largest icon inside a Windows program, as the bytes of an .ico file."""
    try:
        images, group = resources(exe, 3), next(iter(resources(exe, 14).values()))
        picked = max((struct.unpack_from("<BBBBHHIH", group, 6 + i * 14)
                      for i in range(struct.unpack_from("<H", group, 4)[0])),
                     key=lambda e: (e[0] or 256, e[5]))
        image = images[picked[7]]
        return (struct.pack("<HHHBBBBHHII", 0, 1, 1, picked[0], picked[1], picked[2], 0,
                            picked[4], picked[5], len(image), 22) + image)
    except (OSError, ValueError, KeyError, StopIteration, struct.error):
        return None


def exe_names(exe):
    """What a program calls itself. That is often the name the store knows, when
    the folder is called something shorter."""
    try:
        info = next(iter(resources(exe, 16).values()))
    except (OSError, ValueError, KeyError, StopIteration, struct.error):
        return []
    names = []
    for key in ("ProductName", "FileDescription"):
        mark = (key + "\0").encode("utf-16le")
        at = info.find(mark)
        if at >= 0:
            text = info[at + len(mark):].decode("utf-16le", "ignore").lstrip("\0").split("\0")[0].strip()
            if normal(text) not in NOT_NAMES and text not in names:
                names.append(text)
    return names


def store_search(text):
    """What the Steam store has under these words: [{id, name, image}]."""
    # The search finds nothing for "Name - Subtitle", so only the words go in.
    words = " ".join(re.sub(r"[^\w']+", " ", text).split())
    query = urllib.parse.urlencode({"term": words, "cc": "us", "l": "english"})
    found = json.loads(download("https://store.steampowered.com/api/storesearch/?" + query))
    return [{"id": str(i["id"]), "name": i["name"], "image": i.get("tiny_image", "")}
            for i in found.get("items", []) if i.get("type", "app") == "app"]


def match_app(name, whole=False):
    """The Steam store's id for a game of this name, or None. Only a close match
    counts, so that an unrelated game never lends its art; with `whole`, only
    the very same name."""
    wanted = normal(name)
    items = store_search(name)
    match = [i for i in items if normal(i["name"]) == wanted]
    if not match and not whole and len(wanted) >= 6:
        match = [i for i in items if normal(i["name"]).startswith(wanted)]
    return match[0]["id"] if match else None


NOISE = re.compile(
    r"(?i)\s*(?:[-–—_:]+\s*)?\b("
    r"v(?:er(?:sion)?)?\s*\.?\d+(?:\.\d+)*[a-z]?"
    r"|build\s*\.?\d+"
    r"|uncensored|censored|english|eng|multi\d*|repack|portable|gog|win(?:32|64)?|x64|x86"
    r")\b.*$"
)


def clean_title(name):
    """Strip trailing version/edition tags for store lookup."""
    stripped = NOISE.sub("", name).strip(" -–—_.:")
    return stripped or name


def find_app(game):
    """A game in the store: the one you chose, else by the name in the library
    (as written, then without version and edition tags), else by the name inside
    its program."""
    chosen = game.get("match")
    if chosen:
        return None if chosen == "none" else chosen
    if game.get("steam"):
        return game["steam"]
    raw = game["name"]
    cleaned = clean_title(raw)
    appid = match_app(raw)
    if not appid and cleaned != raw:
        appid = match_app(cleaned)
    if not appid and game.get("exe"):
        for name in exe_names(game["exe"]):
            appid = match_app(name, whole=True)
            if appid:
                break
    return appid


def store_assets(appid):
    """{kind: address} of the pictures the store has for a game."""
    request = {"ids": [{"appid": int(appid)}], "context": {"language": "english", "country_code": "US"},
               "data_request": {"include_assets": True}}
    query = urllib.parse.urlencode({"input_json": json.dumps(request)})
    answer = json.loads(download("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?" + query))
    items = answer.get("response", {}).get("store_items") or [{}]
    assets = items[0].get("assets", {})
    form = assets.get("asset_url_format", "")
    return {kind: "https://shared.akamai.steamstatic.com/store_item_assets/"
            + form.replace("${FILENAME}", name)
            for kind, name in assets.items()
            if form and kind != "asset_url_format" and isinstance(name, str)}


def first_picture(assets, kinds):
    for kind in kinds:
        if kind in assets:
            try:
                return download(assets[kind])
            except urllib.error.HTTPError:
                continue
    return None


def store_info(appid):
    answer = json.loads(download(
        f"https://store.steampowered.com/api/appdetails?appids={appid}&l=english&cc=us"))
    entry = answer.get(str(appid), {})
    if not entry.get("success"):
        return {}
    data = entry["data"]
    year = re.search(r"\d{4}", data.get("release_date", {}).get("date", ""))
    return {"about": html.unescape(data.get("short_description", "")),
            "year": year.group(0) if year else "",
            "developer": ", ".join(data.get("developers", [])[:2]),
            "genres": [g["description"] for g in data.get("genres", [])][:3]}


def own_picture(folder, name):
    for suffix in PICTURES:
        if (folder / (name + suffix)).is_file():
            return str(folder / (name + suffix))
    return ""


def steam_cache(appid, *names):
    """A picture the Steam client has already downloaded."""
    cache = STEAM / "appcache/librarycache" / appid
    for name in names:
        found = sorted(cache.rglob(name + ".jpg")) if cache.is_dir() else []
        if found:
            return str(found[0])
    return ""


def cover_of(ident, game):
    """The tall picture: your own, Steam's, one in the game folder, or a fetched one."""
    picture = own_picture(COVERS, ident)
    if not picture and game.get("steam"):
        picture = steam_cache(game["steam"], "library_600x900", "library_capsule")
    if not picture and game.get("exe"):
        folder = Path(game.get("folder") or Path(game["exe"]).parent)
        picture = next(filter(None, (own_picture(folder, n) for n in ("cover", "poster", "folder"))), "")
    picture = picture or own_picture(COVERS / "online", ident)
    if not picture and game.get("steam"):
        picture = steam_cache(game["steam"], "header", "library_header")
    return picture


def banner_of(ident, game):
    """The wide picture behind a game's title."""
    picture = own_picture(COVERS / "own-banners", ident)
    if not picture and game.get("steam"):
        picture = steam_cache(game["steam"], "library_hero")
    return picture or own_picture(COVERS / "banners", ident)


def info_of(ident):
    return read_json(INFO / f"{ident}.json", {})


def refresh(data, force=False, only=None):
    """Fetch what is missing: icon, cover, banner, facts and sizes. A game the
    store does not know is remembered; renaming it or --force looks again."""
    for folder in (COVERS / "online", COVERS / "banners", COVERS / "icons", INFO):
        folder.mkdir(parents=True, exist_ok=True)
    for ident, game in data["games"].items():
        if only and ident != only:
            continue
        info = info_of(ident)
        icon = COVERS / "icons" / (ident + ".ico")
        if game.get("exe") and (force or not icon.is_file()):
            found = exe_icon(game["exe"])
            if found:
                icon.write_bytes(found)
        if force or info.get("name") != game["name"] or not info.get("looked"):
            info.update(name=game["name"], looked=False)
            try:
                appid = find_app(game)
                if appid:
                    assets = store_assets(appid)
                    for folder, kinds in (("online", COVER_ART), ("banners", BANNER_ART)):
                        art = first_picture(assets, kinds)
                        if art:
                            (COVERS / folder / (ident + ".jpg")).write_bytes(art)
                    info.update(store_info(appid))
                    print(f"{ident}: found in the Steam store")
                else:
                    print(f"{ident}: not in the Steam store")
                info["looked"] = True
            except (OSError, ValueError, KeyError):
                pass  # offline, or the store answered oddly: try another time
        if force or time.time() - info.get("sized", 0) > 86400:
            info["sized"] = time.time()
            info["size"] = (steam.size_of(game["steam"]) if game.get("steam")
                            else dir_size(game.get("folder") or Path(game["exe"]).parent))
            if not game.get("steam"):
                info["prefix_size"] = dir_size(PREFIXES / ident)
        write_json(INFO / f"{ident}.json", info)


def choose_match(data, ident, appid):
    """Take the art and facts of the store page you picked, none at all, or go
    back to finding it by name."""
    game = game_of(data, ident)
    if appid == "auto":
        game.pop("match", None)
    elif appid == "none" or appid.isdigit():
        game["match"] = appid
    else:
        die("give a store id from 'gamepit search', or none, or auto")
    store_config(data)
    forget(ident)
    refresh(data, only=ident)


def forget(ident):
    """Drop what was fetched for a removed game. Pictures you chose are kept."""
    for folder in ("online", "banners", "icons"):
        for suffix in (".jpg", ".ico"):
            (COVERS / folder / (ident + suffix)).unlink(missing_ok=True)
    (INFO / f"{ident}.json").unlink(missing_ok=True)


def set_picture(data, ident, image=None, banner=False):
    game_of(data, ident)
    what = "banner" if banner else "cover"
    image = image or pick(f"Choose a {what} picture", str(HOME))
    if not image:
        return
    source = Path(image)
    if source.suffix.lower() not in PICTURES or not source.is_file():
        notify(f"The {what} did not change", f"{source.name} is not a picture")
        die(f"{source} is not a picture")
    folder = COVERS / "own-banners" if banner else COVERS
    folder.mkdir(parents=True, exist_ok=True)
    picture = source.read_bytes()  # before the old one goes: it may be the same file
    for suffix in PICTURES:
        (folder / (ident + suffix)).unlink(missing_ok=True)
    (folder / (ident + source.suffix.lower())).write_bytes(picture)
