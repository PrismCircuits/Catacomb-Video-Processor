#!/bin/bash
# Installs vsynth on Raspberry Pi OS (64-bit, with desktop) and makes it start at boot.
# Run once, from the Pi, with an internet connection:   bash /boot/firmware/catacomb/install.sh
set -e
if [ "$(id -u)" -eq 0 ]; then
    echo "Run this as your normal user (without sudo). It asks for sudo when it needs it."
    exit 1
fi
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/vsynth

echo "==> Installing system packages"
sudo apt-get update
sudo apt-get install -y python3-venv python3-pip python3-numpy python3-pil python3-opencv \
    python3-mido python3-rtmidi fonts-dejavu-core libegl1 libgl1-mesa-dri rsync
sudo apt-get install -y python3-picamera2 || echo "(picamera2 not available, Pi camera input disabled)"
sudo apt-get install -y libglfw3-wayland || sudo apt-get install -y libglfw3 || true

echo "==> Copying program to $DEST"
sudo mkdir -p "$DEST"
sudo chown "$USER": "$DEST"
rsync -a --delete --exclude venv --exclude __pycache__ "$SRC"/ "$DEST"/
chmod +x "$DEST"/run.sh "$DEST"/install.sh "$DEST"/uninstall.sh

echo "==> Creating Python environment"
python3 -m venv --system-site-packages "$DEST/venv"
"$DEST/venv/bin/pip" install --upgrade "moderngl>=5.10" "glfw>=2.7" "python-osc>=1.8"

echo "==> Factory scenes"
mkdir -p "$HOME/.local/share/vsynth/scenes"
for f in "$DEST"/scenes/*.json; do
    [ -e "$HOME/.local/share/vsynth/scenes/$(basename "$f")" ] || cp "$f" "$HOME/.local/share/vsynth/scenes/"
done

echo "==> Start at boot"
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/vsynth.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Catacomb
Exec=$DEST/run.sh
X-GNOME-Autostart-enabled=true
DESK
bash "$DEST/desktop-icon.sh" || true
# boot to the desktop with automatic login, and never blank the screens
sudo raspi-config nonint do_boot_behaviour B4 || true
sudo raspi-config nonint do_blanking 1 || true
sudo usermod -aG video,render,audio "$USER" || true

echo "==> Quick self-test (renders 30 frames without a screen)"
cd "$DEST" && MESA_GL_VERSION_OVERRIDE=3.3 MESA_GLSL_VERSION_OVERRIDE=330 \
    "$DEST/venv/bin/python" -m vsynth --headless 30 --out /tmp/vsynth-selftest \
    && echo "Self-test passed." || echo "Self-test failed: see the message above (the synth may still run on screen)."

echo
echo "Done. Reboot to start the synth:  sudo reboot"
