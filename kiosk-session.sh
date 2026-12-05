#!/bin/bash
# Catacomb "no desktop" session: a bare X display running only Catacomb (no desktop,
# wallpaper, panel or window manager drawing in the background). Quitting Catacomb
# (Esc twice) opens the normal Raspberry Pi desktop.
xset s off -dpms s noblank 2>/dev/null
# Put the two HDMI screens side by side (X can start them overlapped)
mapfile -t OUTS < <(xrandr --query 2>/dev/null | awk '/ connected/{print $1}')
if [ "${#OUTS[@]}" -ge 2 ]; then
    xrandr --output "${OUTS[0]}" --auto --pos 0x0 --output "${OUTS[1]}" --auto --right-of "${OUTS[0]}" 2>/dev/null
fi
export CATACOMB_KIOSK=1
/opt/catacomb/run.sh
# Quit on purpose, or it could not start: show the normal desktop
# after quitting, open the normal Pi desktop on this same display
for d in /usr/bin/startx-rpd /usr/bin/startlxde-pi /usr/bin/lxsession; do
    [ -x "$d" ] && exec "$d"
done
exec x-terminal-emulator
