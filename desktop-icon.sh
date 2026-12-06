#!/bin/bash
# Adds a Catacomb icon to the desktop and an entry to the Pi menu (Sound & Video).
DEST=/opt/catacomb
ENTRY="[Desktop Entry]
Type=Application
Name=Catacomb
Comment=Catacomb video synthesizer
Exec=$DEST/run.sh
Icon=$DEST/catacomb/assets/icon.png
Terminal=false
Categories=AudioVideo;Video;"
mkdir -p "$HOME/Desktop" "$HOME/.local/share/applications"
rm -f "$HOME/Desktop/vsynth.desktop" "$HOME/.local/share/applications/vsynth.desktop"
printf '%s\n' "$ENTRY" > "$HOME/Desktop/catacomb.desktop"
printf '%s\n' "$ENTRY" > "$HOME/.local/share/applications/catacomb.desktop"
chmod +x "$HOME/Desktop/catacomb.desktop" "$HOME/.local/share/applications/catacomb.desktop"
# open desktop launchers without the "Execute / Open" question
CONF="$HOME/.config/libfm/libfm.conf"
mkdir -p "$(dirname "$CONF")"
if [ -f "$CONF" ] && grep -q '^quick_exec=' "$CONF"; then
    sed -i 's/^quick_exec=.*/quick_exec=1/' "$CONF"
elif [ -f "$CONF" ] && grep -q '^\[config\]' "$CONF"; then
    sed -i 's/^\[config\]/[config]\nquick_exec=1/' "$CONF"
else
    printf '[config]\nquick_exec=1\n' >> "$CONF"
fi
echo "Desktop icon and menu entry added."
