#!/usr/bin/env bash
# Builds the two downloads from what is committed, into dist/.
#
#   packaging/release.sh [VERSION]
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
version="${1:-$(git describe --tags --always)}"
mkdir -p dist

git archive --prefix="gamepit-$version/" -o "dist/gamepit-$version.tar.gz" HEAD \
    gamepit gamepitlib install.sh LICENSE README.md CROSS-SAVES.md link-saves.bat link-saves.ps1
git archive --prefix="gamepit-window-$version/" --add-file=LICENSE \
    -o "dist/gamepit-window-$version.tar.gz" HEAD:window

(cd dist && sha256sum "gamepit-$version.tar.gz" "gamepit-window-$version.tar.gz" > "SHA256SUMS-$version")
ls -l dist
