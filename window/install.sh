#!/usr/bin/env bash
# Installs the gamepit window: your library in a window of its own. gamepit
# itself, the first download, does the work and is installed separately.
#
#   install.sh                 PySide6, then gamepit in your apps menu
#   install.sh --no-packages   only the command and the menu entry
#   install.sh --remove        take the window off
#
# From a git clone it runs in place. From a download it is copied to
# ~/.local/lib/gamepit/window, and the download can be thrown away.
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
LIB="$HOME/.local/lib/gamepit/window"
BIN="$HOME/.local/bin"
VENV="$HOME/.local/share/gamepit-window/venv"

pyside() {
    python3 -c 'import PySide6.QtQuick' 2>/dev/null || [ -x "$VENV/bin/python" ]
}

packages() {
    local sudo=""
    [ "$(id -u)" = 0 ] || sudo=sudo
    if command -v pacman >/dev/null; then
        $sudo pacman -S --needed pyside6 qt6-svg
    elif command -v apt-get >/dev/null; then
        if apt-cache show python3-pyside6.qtquick >/dev/null 2>&1; then
            $sudo apt-get install -y \
                python3-pyside6.{qtcore,qtgui,qtqml,qtquick,qtquickcontrols2,qtnetwork} \
                qml6-module-qtquick{,-controls,-effects,-layouts,-templates,-window} \
                qml6-module-qtqml-workerscript qt6-svg-plugins qt6-wayland
        else
            $sudo apt-get install -y python3-venv libgl1 libegl1 libxkbcommon0 libfontconfig1 libdbus-1-3
        fi
    elif command -v dnf >/dev/null; then
        $sudo dnf install -y python3-pyside6
    elif command -v zypper >/dev/null; then
        $sudo zypper install -y python3-pyside6
    fi
    pyside && return
    echo "no PySide6 package for this system, so it is put in $VENV"
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install --upgrade PySide6-Essentials
}

case "${1:-}" in
    --remove)
        if [ -x "$HERE/gamepit-window" ]; then "$HERE/gamepit-window" --remove-menu-entry; fi
        rm -f "$BIN/gamepit-window"
        rm -rf "$LIB" "$VENV"
        rmdir "$HOME/.local/lib/gamepit" 2>/dev/null || true
        echo "the gamepit window is removed"
        exit 0 ;;
    --no-packages) ;;
    "") pyside || packages ;;
    *) echo "usage: install.sh [--no-packages | --remove]" >&2; exit 2 ;;
esac

target="$HERE"
if [ ! -e "$HERE/../.git" ] && [ "$HERE" != "$LIB" ]; then
    mkdir -p "$LIB"
    rm -rf "$LIB/qml" "$LIB/assets" "$LIB/fonts"
    cp -r "$HERE/gamepit-window" "$HERE/host.py" "$HERE/install.sh" "$HERE/qml" "$HERE/assets" \
        "$HERE/fonts" "$LIB/"
    if [ -f "$HERE/LICENSE" ]; then cp "$HERE/LICENSE" "$LIB/"; fi
    target="$LIB"
fi
mkdir -p "$BIN"
ln -sfn "$target/gamepit-window" "$BIN/gamepit-window"
"$target/gamepit-window" --menu-entry

if ! command -v gamepit >/dev/null && [ ! -x "$BIN/gamepit" ]; then
    echo "The window needs gamepit itself too. Install that download as well."
fi
pyside || echo "PySide6 is still missing, so the window cannot open yet."
echo "the gamepit window is installed: open gamepit from your apps"
