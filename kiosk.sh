#!/bin/bash
# Boot straight into Catacomb with no desktop running behind it (faster), or go back.
#   bash /opt/catacomb/kiosk.sh on     then  sudo reboot
#   bash /opt/catacomb/kiosk.sh off    then  sudo reboot
set -e
DEST=${KIOSK_DEST:-/opt/catacomb}
CONF=${KIOSK_CONF:-/etc/lightdm/lightdm.conf}
SESS=${KIOSK_SESSIONS:-/usr/share/xsessions}
AUTO="$HOME/.config/autostart/catacomb.desktop"
case "$1" in
on)
    printf '[Desktop Entry]\nType=Application\nName=Catacomb (no desktop)\nExec=%s/kiosk-session.sh\n' "$DEST" \
        | sudo tee "$SESS/catacomb.desktop" >/dev/null
    chmod +x "$DEST/kiosk-session.sh"
    # remember what the Pi booted into before, for "off"
    [ -f "$DEST/.kiosk-previous" ] || grep -E '^autologin-session=' "$CONF" | cut -d= -f2 > "$DEST/.kiosk-previous" || true
    if grep -q '^autologin-session=' "$CONF"; then
        sudo sed -i 's/^autologin-session=.*/autologin-session=catacomb/' "$CONF"
    else
        sudo sed -i 's/^\[Seat:\*\]/[Seat:*]\nautologin-session=catacomb/' "$CONF"
    fi
    # the desktop you get after quitting must not start Catacomb again
    [ -f "$AUTO" ] && mv "$AUTO" "$AUTO.off"
    echo "Catacomb will start without the desktop from the next boot. Type: sudo reboot"
    echo "To go back: bash $DEST/kiosk.sh off"
    ;;
off)
    prev=$(cat "$DEST/.kiosk-previous" 2>/dev/null || true)
    prev=${prev:-rpd-labwc}
    sudo sed -i "s/^autologin-session=.*/autologin-session=$prev/" "$CONF"
    rm -f "$DEST/.kiosk-previous"
    [ -f "$AUTO.off" ] && mv "$AUTO.off" "$AUTO"
    echo "Back to the normal desktop from the next boot (Catacomb still starts by itself). Type: sudo reboot"
    ;;
*)
    echo "usage: bash $DEST/kiosk.sh on|off"
    exit 1
    ;;
esac
