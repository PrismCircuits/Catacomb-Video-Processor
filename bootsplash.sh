#!/bin/bash
# Shows the Catacomb picture while the Pi boots (instead of the Raspberry Pi logo).
#   bash /opt/catacomb/bootsplash.sh on     use the Catacomb picture
#   bash /opt/catacomb/bootsplash.sh off    put the Raspberry Pi picture back
# Takes about a minute (the boot files are rebuilt). Reboot afterwards to see it.
set -e
THEME=${BOOTSPLASH_THEME:-/usr/share/plymouth/themes/pix}
DIR=$(cd "$(dirname "$0")" && pwd)
PIC=/boot/firmware/catacomb/splash.png
[ -f "$PIC" ] || PIC=/boot/firmware/catacomb/splash.jpg
[ -f "$PIC" ] || PIC=/boot/firmware/vsynth/splash.png
[ -f "$PIC" ] || PIC=/boot/firmware/vsynth/splash.jpg
[ -f "$PIC" ] || PIC="$DIR/catacomb/assets/splash.jpg"
if [ ! -f "$THEME/splash.png" ]; then
    echo "This Pi's boot picture isn't where expected ($THEME). Nothing changed."
    exit 1
fi
case "$1" in
  on)
    [ -f "$THEME/splash.png.raspberrypi" ] || sudo cp "$THEME/splash.png" "$THEME/splash.png.raspberrypi"
    python3 -c "
from PIL import Image; import sys
Image.open(sys.argv[1]).convert('RGB').resize((1920, 1080)).save('/tmp/catacomb-splash.png')" "$PIC"
    sudo cp /tmp/catacomb-splash.png "$THEME/splash.png"
    ;;
  off)
    if [ -f "$THEME/splash.png.raspberrypi" ]; then
        sudo cp "$THEME/splash.png.raspberrypi" "$THEME/splash.png"
    fi
    ;;
  *) echo "use: bash $0 on|off"; exit 1 ;;
esac
grep -qs splash /boot/firmware/cmdline.txt || echo "Note: 'splash' is not in /boot/firmware/cmdline.txt, so no boot picture is shown at all."
echo "Rebuilding the boot files (about a minute)..."
sudo update-initramfs -u >/dev/null 2>&1 || true
echo "Done. Reboot to see it: sudo reboot"
