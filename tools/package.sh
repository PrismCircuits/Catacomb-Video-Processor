#!/bin/bash
# Builds catacomb-update-<version>.zip (folder catacomb-update-<version>/) and catacomb-<version>.zip (the full program, folder catacomb-<version>/) into $1.
set -e
cd "$(dirname "$0")/.."
V=$(grep -o '[0-9][0-9.]*' catacomb/__init__.py | tail -1)
OUT=${1:?output folder}
# version and date shown at the top of the README and in VERSION.txt (seen on the GitHub front page)
D=$(date +%Y-%m-%d)
printf 'Catacomb %s (%s)\n' "$V" "$D" > VERSION.txt
sed -i -E "s/^\*\*Version [0-9.]+\*\* .*$/**Version $V** · updated $D/" README.md
T=$(mktemp -d)
mkdir -p "$T/catacomb-update-$V" "$T/catacomb-$V" "$OUT"
tar cf - --exclude=__pycache__ --exclude=catacomb-render catacomb run.sh MIDI_MAP.md README.md VERSION.txt config.toml \
    update.sh uninstall.sh install.sh desktop-icon.sh kiosk.sh kiosk-session.sh bootsplash.sh | tar xf - -C "$T/catacomb-update-$V"
tar cf - --exclude=__pycache__ --exclude=catacomb-render . | tar xf - -C "$T/catacomb-$V"
rm -f "$OUT/catacomb-update-$V.zip" "$OUT/catacomb-$V.zip"
(cd "$T" && zip -qr "$OUT/catacomb-update-$V.zip" "catacomb-update-$V" && zip -qr "$OUT/catacomb-$V.zip" "catacomb-$V")
echo "built $OUT/catacomb-update-$V.zip"
