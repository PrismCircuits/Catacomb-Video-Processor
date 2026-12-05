#!/bin/bash
# Stops vsynth starting at boot and removes the program. Your scenes stay in ~/.local/share/vsynth.
[ -x /opt/vsynth/bootsplash.sh ] && bash /opt/vsynth/bootsplash.sh off || true
[ -x /opt/vsynth/kiosk.sh ] && bash /opt/vsynth/kiosk.sh off || true
sudo rm -f /usr/share/xsessions/catacomb.desktop
rm -f "$HOME/.config/autostart/vsynth.desktop"
rm -f "$HOME/Desktop/vsynth.desktop" "$HOME/.local/share/applications/vsynth.desktop"
pkill -f "python -m vsynth" || true
sudo rm -rf /opt/vsynth
echo "vsynth removed. Scenes kept in ~/.local/share/vsynth/scenes"
