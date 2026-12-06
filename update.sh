#!/bin/bash
# Updates an installed Catacomb (in /opt/catacomb) from this folder, without internet.
# Run it from a USB stick:   bash /media/synth/*/catacomb-update-<version>/update.sh
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/catacomb
pkill -f "/opt/(vsynth|catacomb)/run.sh" 2>/dev/null || true
pkill -f "python -m (vsynth|catacomb)" 2>/dev/null || true
# older installs used /opt/vsynth: move it to /opt/catacomb and leave a link so old commands still work
if [ -d /opt/vsynth ] && [ ! -L /opt/vsynth ] && [ ! -e "$DEST" ]; then
    echo "Moving Catacomb from /opt/vsynth to $DEST ..."
    sudo mv /opt/vsynth "$DEST"
    sudo ln -s "$DEST" /opt/vsynth
fi
[ -d "$DEST" ] && sudo chown -R "$USER": "$DEST" 2>/dev/null || true
if [ ! -d "$DEST/venv" ]; then
    echo "Catacomb is not installed in $DEST. Use install.sh instead."
    exit 1
fi
echo "Updating Catacomb in $DEST ..."
# saved scenes, MIDI map and log lived in .../vsynth folders before 0.1.35: move them over
for d in share state; do
    if [ -d "$HOME/.local/$d/vsynth" ] && [ ! -L "$HOME/.local/$d/vsynth" ] && [ ! -e "$HOME/.local/$d/catacomb" ]; then
        mv "$HOME/.local/$d/vsynth" "$HOME/.local/$d/catacomb" && ln -s "$HOME/.local/$d/catacomb" "$HOME/.local/$d/vsynth"
    fi
done

pkill -f "$DEST/run.sh" 2>/dev/null || true
pkill -f "python -m catacomb" 2>/dev/null || true
sleep 1
# make sure every file in the program folder belongs to you (some could have been left owned by
# root, e.g. Python's cache files after a run with sudo), so the update can replace them
sudo chown -R "$USER": "$DEST" 2>/dev/null || true
# the code folder was called vsynth before 0.1.35
sudo rm -rf "$DEST/vsynth"
mkdir -p "$DEST/catacomb"
cp -r "$SRC/catacomb/." "$DEST/catacomb/"
for f in run.sh install.sh uninstall.sh update.sh desktop-icon.sh kiosk.sh kiosk-session.sh bootsplash.sh config.toml README.md MIDI_MAP.md VERSION.txt; do
    [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DEST/$f"
done
chmod +x "$DEST"/*.sh
bash "$DEST/desktop-icon.sh" || true
# start-up entries now point at /opt/catacomb
for a in "$HOME/.config/autostart/vsynth.desktop" "$HOME/.config/autostart/vsynth.desktop.off"; do
    [ -f "$a" ] && sed -i 's|/opt/vsynth/|/opt/catacomb/|g' "$a" && mv "$a" "${a/vsynth.desktop/catacomb.desktop}"
done
[ -f /usr/share/xsessions/catacomb.desktop ] && sudo sed -i 's|/opt/vsynth/|/opt/catacomb/|g' /usr/share/xsessions/catacomb.desktop
# 0.1.21: effects render at 960x540 and are scaled up to the screens (the Pi 5 GPU could not
# keep up at 1920x1080). Only changes the two values if they are still a size we set before.
BOOTCFG=/boot/firmware/catacomb/config.toml
[ -f "$BOOTCFG" ] || BOOTCFG=/boot/firmware/vsynth/config.toml
if [ -f "$BOOTCFG" ] && grep -Eq '^render_width = (1280|1920)$' "$BOOTCFG"; then
    sudo sed -i -E 's/^render_width = (1280|1920)$/render_width = 960/; s/^render_height = (720|1080)$/render_height = 540/' "$BOOTCFG" \
        && echo "Effects now render at 960x540 (edit render_width/height in $BOOTCFG to change)."
fi
# 0.1.30: the splash lasts 8 s (it was 2 s)
if [ -f "$BOOTCFG" ] && grep -Eq "^splash_time = 2(\.0)?( .*)?$" "$BOOTCFG"; then sudo sed -i -E "s/^splash_time = 2(\.0)?/splash_time = 8.0/" "$BOOTCFG"; fi
echo "Catacomb updated to version $(grep -o '[0-9.]*' "$DEST/catacomb/__init__.py" | tail -1). Starting the synth..."
nohup "$DEST/run.sh" >/dev/null 2>&1 &
