#!/usr/bin/env bash
# Installs what gamepit needs and puts it on PATH. Arch Linux.
#
#   install.sh            packages, newest GE-Proton, gamepit on PATH
#   install.sh --remove   take the command off PATH (games and saves stay)
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
LINK="$HOME/.local/bin/gamepit"
COMPAT="$HOME/.local/share/Steam/compatibilitytools.d"

if [ "${1:-}" = "--remove" ]; then
    "$HERE/gamepit" ashura --remove
    rm -f "$LINK"
    echo "removed $LINK"
    exit 0
fi

sudo pacman -S --needed umu-launcher gamemode lib32-gamemode mangohud lib32-mangohud bubblewrap

if ! compgen -G "$COMPAT/GE-Proton*" >/dev/null; then
    api=https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases/latest
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    curl -fsSL "$api" | grep -oE 'https://[^"]+x86_64\.(tar\.gz|sha512sum)' | while read -r url; do
        curl -fL --progress-bar -o "$tmp/${url##*/}" "$url"
    done
    (cd "$tmp" && sha512sum -c ./*.sha512sum)
    mkdir -p "$COMPAT"
    tar -xzf "$tmp"/*.tar.gz -C "$COMPAT"
fi

mkdir -p "$(dirname "$LINK")"
ln -sfn "$HERE/gamepit" "$LINK"
# A Games page in the Ashura menu, where Ashura is installed.
[ -d "$HOME/.config/quickshell/ashura" ] && "$HERE/gamepit" ashura
echo "installed. Add a game with: gamepit folder add PATH, then gamepit candidates"
