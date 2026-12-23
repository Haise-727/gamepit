"""GE-Proton versions: which are installed, fetching a newer one, removing an
unused one. Downloads are checked against the release's own checksum."""
import hashlib
import json
import re
import shutil
import subprocess
import time

from . import steam
from .common import (COMPAT, DATA, STATE, die, dir_size, download, notify, read_json, write_json)

RELEASE = "https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases/latest"
PROGRESS = STATE / "proton.json"


def number(name):
    return [int(n) for n in re.findall(r"\d+", name.removesuffix("-x86_64"))]


def versions():
    """Installed Proton versions, newest first."""
    return sorted((p.name for p in COMPAT.glob("*") if (p / "proton").is_file()),
                  key=number, reverse=True)


def installed(data):
    used = steam.compat_tools_used()
    newest = next((v for v in versions() if v.startswith("GE-Proton")), "")
    return [{"name": name, "newest": name == newest, "steam": name in used,
             "games": [g["name"] for g in data["games"].values() if g.get("proton") == name],
             "size": dir_size(COMPAT / name)} for name in versions()]


def latest():
    """The newest release: its folder name, files and whether it is here."""
    release = json.loads(download(RELEASE))
    files = {a["name"]: a for a in release["assets"]}
    archive = next((n for n in files if n.endswith(".tar.gz")
                    and not re.search(r"arm64|aarch64", n)), None)
    checksum = archive and archive.removesuffix(".tar.gz") + ".sha512sum"
    if checksum not in files:
        die("the newest release has no file for this computer")
    name = archive.removesuffix(".tar.gz")
    return {"tag": release["tag_name"], "name": name, "size": files[archive]["size"],
            "url": files[archive]["browser_download_url"],
            "sum": files[checksum]["browser_download_url"],
            "installed": (COMPAT / name).is_dir()}


def progress():
    """What the last or current download is doing."""
    return read_json(PROGRESS, {})


def install():
    """Download and unpack the newest GE-Proton, noting progress as it goes."""
    state = progress()
    if state.get("state") in ("downloading", "unpacking") and time.time() - state.get("at", 0) < 30:
        die("a download is already running")
    release = latest()
    name = release["name"]
    if release["installed"]:
        write_json(PROGRESS, {"state": "done", "name": name, "at": time.time()})
        return
    archive = DATA / "downloads" / (name + ".tar.gz")
    archive.parent.mkdir(parents=True, exist_ok=True)
    unpack = COMPAT / f".{name}.unpack"

    def note(step, done=0):
        write_json(PROGRESS, {"state": step, "name": name, "done": done,
                              "total": release["size"], "at": time.time()})
    try:
        note("downloading")
        seen = hashlib.sha512()
        import urllib.request  # slow to load, and only needed for this
        request = urllib.request.Request(release["url"], headers={"User-Agent": "gamepit"})
        with urllib.request.urlopen(request, timeout=60) as answer, archive.open("wb") as out:
            done, told = 0, time.time()
            while chunk := answer.read(1 << 20):
                out.write(chunk)
                seen.update(chunk)
                done += len(chunk)
                if time.time() - told > 0.7:
                    told = time.time()
                    note("downloading", done)
        if download(release["sum"]).split()[0].decode() != seen.hexdigest():
            die("the download does not match its checksum")
        note("unpacking", release["size"])
        shutil.rmtree(unpack, ignore_errors=True)
        unpack.mkdir(parents=True)
        subprocess.run(["tar", "-xzf", str(archive), "-C", str(unpack)], check=True)
        next(unpack.iterdir()).rename(COMPAT / name)
        note("done", release["size"])
        notify("", f"{name} is installed")
    except BaseException as error:
        write_json(PROGRESS, {"state": "failed", "name": name, "why": str(error), "at": time.time()})
        raise
    finally:
        archive.unlink(missing_ok=True)
        shutil.rmtree(unpack, ignore_errors=True)


def remove(data, name):
    found = next((v for v in installed(data) if v["name"] == name), None)
    if not found:
        die(f"{name!r} is not an installed Proton version")
    if found["games"]:
        die(f"{', '.join(found['games'])} uses it")
    if found["steam"]:
        die("Steam is set to use it")
    if found["newest"]:
        die("it is the newest one, which games use unless told otherwise")
    shutil.rmtree(COMPAT / name)
