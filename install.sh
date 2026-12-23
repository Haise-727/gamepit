#!/usr/bin/env bash
# Installs gamepit, the command that does the work: what it needs to run games,
# the newest GE-Proton, and `gamepit` on your PATH. The library window is a
# second install, window/install.sh.
#
#   install.sh                 everything above
#   install.sh --no-packages   only put gamepit on PATH
#   install.sh --remove        take it off (games, saves and settings stay)
#
# From a git clone it runs in place, so `git pull` updates it. From a download
# it is copied to ~/.local/lib/gamepit, and the download can be thrown away.
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
LIB="$HOME/.local/lib/gamepit"
BIN="$HOME/.local/bin"
FILES=(gamepit install.sh LICENSE README.md CROSS-SAVES.md link-saves.bat link-saves.ps1)

remove() {
    if [ -x "$BIN/gamepit" ]; then "$BIN/gamepit" ashura --remove >/dev/null || true; fi
    rm -f "$BIN/gamepit"
    if [ -d "$LIB" ]; then
        rm -rf "$LIB/gamepitlib"
        for file in "${FILES[@]}"; do rm -f "$LIB/$file"; done
        rmdir "$LIB" 2>/dev/null || true
        if [ -d "$LIB/window" ]; then echo "the window is still in $LIB/window"; fi
    fi
    echo "gamepit removed. Your games, saves and settings stay."
}

packages() {
    local sudo=""
    [ "$(id -u)" = 0 ] || sudo=sudo
    if command -v pacman >/dev/null; then
        local want=(python bubblewrap dbus libnotify zenity gamemode mangohud curl) extra
        for extra in umu-launcher lib32-gamemode lib32-mangohud; do  # these need multilib
            if pacman -Si "$extra" >/dev/null 2>&1; then want+=("$extra"); fi
        done
        $sudo pacman -S --needed "${want[@]}"
    elif command -v apt-get >/dev/null; then
        $sudo apt-get install -y python3 bubblewrap dbus libnotify-bin zenity gamemode mangohud curl ca-certificates
    elif command -v dnf >/dev/null; then
        local want=(python3 bubblewrap dbus-daemon libnotify zenity gamemode mangohud curl)
        if dnf -q info umu-launcher >/dev/null 2>&1; then want+=(umu-launcher); fi  # not in every release
        $sudo dnf install -y "${want[@]}"
    elif command -v zypper >/dev/null; then
        $sudo zypper install -y python3 bubblewrap dbus-1 libnotify-tools zenity gamemoded mangohud curl
    else
        echo "This system's package manager is not known here. Install bubblewrap,"
        echo "dbus-run-session, notify-send and zenity yourself, then run this again"
        echo "with --no-packages."
        exit 1
    fi
}

# Where there is no package for umu-run, its makers' single file is used.
umu() {
    command -v umu-run >/dev/null || [ -x "$BIN/umu-run" ] && return
    local tmp url sum
    tmp="$(mktemp -d)"
    read -r url sum < <(curl -fsSL https://api.github.com/repos/Open-Wine-Components/umu-launcher/releases/latest |
        python3 -c 'import json, sys
for asset in json.load(sys.stdin)["assets"]:
    if asset["name"].endswith("-zipapp.tar"):
        print(asset["browser_download_url"], asset["digest"].removeprefix("sha256:"))')
    curl -fL --progress-bar -o "$tmp/umu.tar" "$url"
    echo "$sum  $tmp/umu.tar" | sha256sum -c -
    tar -xf "$tmp/umu.tar" -C "$tmp" umu/umu-run
    install -Dm755 "$tmp/umu/umu-run" "$BIN/umu-run"
    rm -rf "$tmp"
}

wanted=yes
case "${1:-}" in
    --remove) remove; exit 0 ;;
    --no-packages) wanted="" ;;
    "") ;;
    *) echo "usage: install.sh [--no-packages | --remove]" >&2; exit 2 ;;
esac

[ -z "$wanted" ] || { packages; umu; }

target="$HERE"
if [ ! -e "$HERE/.git" ] && [ "$HERE" != "$LIB" ]; then
    mkdir -p "$LIB"
    rm -rf "$LIB/gamepitlib"
    cp -r "$HERE/gamepitlib" "$LIB/"
    for file in "${FILES[@]}"; do cp "$HERE/$file" "$LIB/"; done
    target="$LIB"
fi
mkdir -p "$BIN"
ln -sfn "$target/gamepit" "$BIN/gamepit"

[ -z "$wanted" ] || "$BIN/gamepit" proton install

# Under Ashura: a Games page in its menu, and the window its Games key opens.
if [ -d "$HOME/.config/quickshell/ashura" ]; then
    "$BIN/gamepit" ashura
    if [ -f "$target/window/install.sh" ]; then "$target/window/install.sh" ${1+"$1"}; fi
fi
case ":$PATH:" in
    *":$BIN:"*) ;;
    *) echo "note: $BIN is not on your PATH yet. Add it, or log out and in." ;;
esac
echo "gamepit is installed. Check it with: gamepit doctor"
