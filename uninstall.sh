#!/bin/bash
# Stops Catacomb starting at boot and removes the program. Your scenes stay in ~/.local/share/catacomb.
[ -x /opt/catacomb/bootsplash.sh ] && bash /opt/catacomb/bootsplash.sh off || true
[ -x /opt/catacomb/kiosk.sh ] && bash /opt/catacomb/kiosk.sh off || true
sudo rm -f /usr/share/xsessions/catacomb.desktop
rm -f "$HOME/.config/autostart/vsynth.desktop" "$HOME/.config/autostart/catacomb.desktop"*
rm -f "$HOME/Desktop/vsynth.desktop" "$HOME/.local/share/applications/vsynth.desktop" "$HOME/Desktop/catacomb.desktop" "$HOME/.local/share/applications/catacomb.desktop"
pkill -f "python -m (vsynth|catacomb)" || true
sudo rm -rf /opt/catacomb /opt/vsynth
echo "Catacomb removed. Scenes kept in ~/.local/share/catacomb/scenes"
