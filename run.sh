#!/bin/bash
# Starts Catacomb and restarts it if it crashes. Pressing Esc twice quits to the desktop.
DIR="$(cd "$(dirname "$0")" && pwd)"
# saved scenes, MIDI map and log lived in .../vsynth folders before 0.1.35: move them over
for d in share state; do
    if [ -d "$HOME/.local/$d/vsynth" ] && [ ! -L "$HOME/.local/$d/vsynth" ] && [ ! -e "$HOME/.local/$d/catacomb" ]; then
        mv "$HOME/.local/$d/vsynth" "$HOME/.local/$d/catacomb" && ln -s "$HOME/.local/$d/catacomb" "$HOME/.local/$d/vsynth"
    fi
done
STATE="$HOME/.local/state/catacomb"
mkdir -p "$STATE"
LOG="$STATE/catacomb.log"
exec 9>"$STATE/lock"
flock -n 9 || exit 0                       # already running

# Pi 5 Mesa exposes OpenGL 3.1; these let the GL 3.3 shaders load (all features used exist on the GPU).
export MESA_GL_VERSION_OVERRIDE=3.3
export MESA_GLSL_VERSION_OVERRIDE=330
# Run through the desktop's X11 layer (XWayland): the graphics library attaches to X11 (GLX) contexts.
export PYGLFW_LIBRARY_VARIANT="${PYGLFW_LIBRARY_VARIANT:-x11}"
unset WAYLAND_DISPLAY

sleep 3                                    # let the desktop finish starting
cd "$DIR"
fails=0
while true; do
    [ -f "$LOG" ] && [ "$(stat -c %s "$LOG")" -gt 5000000 ] && mv "$LOG" "$LOG.old"
    echo "=== start $(date) ($PYGLFW_LIBRARY_VARIANT)" >> "$LOG"
    started=$(date +%s)
    "$DIR/venv/bin/python" -m catacomb "$@" >> "$LOG" 2>&1
    code=$?
    [ $code -eq 0 ] && exit 0               # quit on purpose
    if [ $(( $(date +%s) - started )) -lt 15 ]; then fails=$((fails + 1)); else fails=0; fi
    [ $fails -ge 5 ] && { echo "=== giving up after repeated crashes" >> "$LOG"; exit 1; }
    sleep 2
done
