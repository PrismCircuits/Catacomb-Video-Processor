# Catacomb: a video synthesizer for Raspberry Pi 5

**Version 0.1.38** · updated 2026-12-06

Two video oscillators, two live camera inputs, a mixer with keys and cross key, a feedback loop,
4 LFOs, an 8-slot mod matrix, a 16-step parameter-lock sequencer, and a pixel-by-pixel modulation
web. One HDMI port shows the control screen, the other sends a clean picture to a projector.
Every parameter has a MIDI CC (see `MIDI_MAP.md`). It starts by itself at power-on.

## What you need

- Raspberry Pi 5 (4 or 8 GB), Active Cooler, official 27 W USB-C supply
- microSD card, 16 GB or larger
- Two micro-HDMI to HDMI cables: one to the control monitor, one to the projector or TV
- Cameras: Pi camera module (CSI port), USB webcams, or HDMI cameras through USB HDMI capture dongles
- A USB keyboard for setup, and any USB MIDI controller to play it
- Internet (Wi-Fi or Ethernet) during the one-time install

## Install

Start with a Raspberry Pi 5 running **Raspberry Pi OS (64-bit) with desktop**. If you need a fresh
card: on your computer, open Raspberry Pi Imager, choose *Raspberry Pi 5*, then *Raspberry Pi OS
(64-bit)*. In the settings, set a username, password and your Wi-Fi, and write the card.

Connect both screens (control screen on **HDMI 0**, the port next to the power socket; projector on
**HDMI 1**), a keyboard, and internet. Then pick one of these:

### Option A: download from GitHub (easiest)

On the Pi, open *Terminal* and type:

```
git clone https://github.com/PrismCircuits/Catacomb-Video-Processor $HOME/catacomb
bash $HOME/catacomb/install.sh
sudo reboot
```

### Option B: copy it onto the SD card

1. Unzip `catacomb-<version>.zip` on your computer (for example `catacomb-0.1.36.zip`). Put the SD
   card in the computer: a drive called `bootfs` appears. Copy the whole `catacomb-<version>` folder
   onto it, so you have for example `bootfs/catacomb-0.1.36/install.sh`.
2. Put the card in the Pi, start it, open *Terminal* and type:

```
bash /boot/firmware/catacomb-*/install.sh
sudo reboot
```

Either way the install takes 5 to 10 minutes. It installs the libraries, puts Catacomb in
`/opt/catacomb`, sets the Pi to log in automatically, turns off screen blanking, adds a Catacomb
icon to the desktop and menu, and makes Catacomb start by itself about 20 to 30 seconds after power-on.

## Settings

The settings file is `/opt/catacomb/config.toml`. If the SD card's `bootfs` drive has a
`catacomb` (or `catacomb-<version>`) folder with a `config.toml` in it, that one is used instead, and you can edit it from any computer. It sets which port is which,
the render size, which camera goes to input A and B, the MIDI notes, and more.

## Update

- **From a USB stick:** copy the `catacomb-update-<version>` folder from the update zip onto a USB
  stick, plug it into the Pi, and type (replace `synth` with your Pi username if it's different):

  ```
  bash /media/synth/*/catacomb-update-<version>/update.sh
  ```

- **From GitHub** (if you installed with Option A):

  ```
  cd $HOME/catacomb && git pull && bash install.sh
  ```

Your saved scenes and MIDI mappings are kept. Installs from before version 0.1.34 lived in
`/opt/vsynth`; updating moves them to `/opt/catacomb` and keeps the old path working.

## Playing it

### Signal flow

```
Osc A <-FM-> Osc B -> combine + color ----\
Cam A -> pos/zoom/mirror + strip A -------+-> mixer (A, B, underlay) -> feedback loop -> output -> HDMI 1
Cam B -> pos/zoom/mirror + strip B -------/                 ^ last frame + strip /        \-> control screen (HDMI 0)
```

**Camera position, zoom and mirror** (top of the *strip cam A* / *strip cam B* pages, all in the
mod matrix and on MIDI):
- **x / y:** move the camera picture left/right and up/down.
- **zoom** (Z): 1 is normal, above 1 zooms in, below 1 zooms out.
- **mirror:** off, left-right, top-bottom, or both (four-way).
- **mirstyle:** *reflect* flips the mirrored half for seamless mirroring; *copy* repeats the same
  image. The same choice fills the edges when you move or zoom out: seamless flipped tiles, or
  repeated copies.

The mixer's A, B and underlay inputs can each be cam A, cam B, the oscillators, the feedback, or black.

### Keyboard (on either screen)

| Key | Action |
| --- | --- |
| Tab / Shift+Tab | Next / previous page |
| Up / Down | Select a parameter |
| Left / Right | Change it (hold Shift for big steps) |
| Enter | MIDI learn: then move a knob on your controller |
| Backspace | Reset the parameter to its default |
| Delete or 0 | Set the parameter to zero. Contrast, gamma, saturation, colour gains, output fade and feedback zoom go to their "no change" value (1.0) instead, so the picture never goes black |
| Shift+0 | Zero every parameter on this page, the same way (MIDI note 24). On a strip page this gives a clean, unprocessed camera |
| Shift+Backspace | INIT: the whole synth to a clean start. Camera A unprocessed on the output (crossfade brings in camera B), cameras normal, no feedback, no modulation or web, output neutral (MIDI note 25) |
| 1 to 8 | Load scene; **Shift+1 to 8** saves |
| Space | Fire the envelope |
| M | Choose the MIDI MAP button (then hit a pad). Shift+M resets all MIDI mappings |
| K | Choose the MASTER knob (then turn a knob). It always edits the selected parameter. Shift+K turns it off |
| F | Fade to black, press again to fade back in (time: `black_time` on the output page) |
| C | Clear the feedback |
| A / B | Freeze input A / B |
| N | Next clip (when playing clips from a USB drive) |
| R | Randomize the current page |
| S | Sequencer on / off |
| L | Lock edit: changes go into the selected sequencer step instead of the knob |
| , and . | Select step (in lock edit); Shift+Delete clears the step |
| H | Show the control screen on the main screen (press again to go back) |
| Esc twice | Quit to the desktop (the synth starts again at the next boot) |

### MIDI

- Every parameter has a fixed CC. Channels group the modules; `MIDI_MAP.md` lists them all.
- **MAP button.** MIDI note number 0 on any channel (shown as C-1 or C-2, depending on the maker).
  Set a pad on your controller to send it. To use another pad instead, press M on the control screen,
  then hit that pad (it is remembered).
  To map a knob, select a parameter on the control screen, hold the MAP pad and turn the knob. The knob
  now drives that parameter instead of what it did before. While still holding MAP, you can move to
  another row and turn another knob to map that too. The MAP pad never fires the envelope.
- **Page notes.** Notes 1 to 18 (any channel) open the 18 pages in order: 1 osc A, 2 osc B,
  3 osc mix + color, 4 mixer, 5 strip cam A, 6 strip cam B, 7 strip feedback, 8 feedback, 9 output,
  10 to 13 lfo 1 to 4, 14 env + clock + seq, 15 macros, 16 mod matrix, 17 web sources, 18 web patch.
  Note 19 selects the previous parameter and note 20 the next one. Note 21 sets the selected
  parameter to zero, and note 22 puts it back to its default. Note 23 is fade to black. Note 24 zeroes the whole page, note 25 initializes the whole synth (clean camera A, everything neutral). Notes 26 / 27 step to the previous / next page. Knobs never wait: if a knob isn't where the value is (after a scene load or reset), turning it makes the value glide smoothly to the knob in about 0.4 s (`knob_mode`, `catchup_time` in config.toml). **MASTER knob: CC 102** (any channel) always edits the selected parameter. Note 28, then turning a knob, picks a different knob for it (see `master_cc` and `master_mode` in config.toml).
  To use your own pads instead, open a page, hold MAP and hit a pad: that pad now opens that page.
  Notes 0 to 25 never fire the envelope; every other note does.
- MIDI learn (Enter) also works: press Enter, then move a knob.
- Your mappings are saved right away (`~/.local/share/catacomb/midi_map.json`) and stay the same when
  you change scenes. Shift+M goes back to the default chart.
- Knob moves glide over about 25 ms, so 7-bit CC steps don't show as jumps.
- After a scene loads, knobs use soft takeover: a parameter only moves once the knob passes its value.
- Notes fire the envelope (velocity sets the level). Program change 0 to 7 loads scenes 1 to 8.
- MIDI clock sets the tempo for synced LFOs and the sequencer. Start and stop reset and pause it.

### OSC (for norns and other gear on the network), port 10111

| Address | Arguments |
| --- | --- |
| `/vs/param/<name>` | value 0 to 1 |
| `/vs/set/<name>` | value in the parameter's own units |
| `/vs/trig` | optional velocity 0 to 1 |
| `/vs/scene` | scene number 1 to 8 |
| `/vs/clear` | none |
| `/vs/freeze/a` or `/b` | 1 freezes, 0 releases |

From a norns script (use your Pi's hostname or IP address): `osc.send({"catacomb.local", 10111}, "/vs/param/fb_zoom", {0.6})`
(use the Pi's hostname or IP address).

### Modulation

Right after each parameter name, orange tags show which mod matrix sources are routed to it, such as
`LF1/ENV/AMO`: LF1 to LF4 = LFOs, ENV = envelope, RND = random, SEQ = sequencer step,
MC1 to MC4 = macros, ABR / AMO / AHU = cam A brightness / motion / hue, BBR / BMO / BHU = cam B.

- **LFOs 1 to 4:** sine, triangle, saw, ramp, square, sample and hold, smooth random; free rate or
  clock-synced from 1/16 note to 8 bars.
- **Mod matrix (8 slots):** source, destination and a bipolar depth. Sources: the LFOs, envelope,
  random, sequencer step, macros 1 to 4, and each camera's brightness, motion and hue. Any parameter
  can be a destination, including LFO rates and other slots' depths.
- **Sequencer:** 16 steps of parameter locks. Turn on lock edit (L), pick a step, change parameters.
- **Modulation web:** the *web patch* page connects 5 sources (osc A, osc B, cam A, cam B, feedback)
  to 11 pixel-level destinations (oscillator frequency and phase, camera displacement and hue, cross
  key tolerance, feedback zoom and rotation). The *web sources* page picks which part of each camera
  drives it: brightness, red, green, blue, hue or saturation.

### Factory scenes

1 Camera tunnel, 2 Cross key (two cameras key each other out), 3 Camera bends oscillators,
4 Glitch kaleido (sequencer running), 5 Oscillator web. Slots 6 to 8 are empty.
Scenes are stored in `~/.local/share/catacomb/scenes`.

## Splash picture

The Catacomb picture shows on both screens while the synth loads and comes alive (the eye looks around, colour cycling, melting ripples, glowing lettering) for 8 seconds, then fades into the output.
To use a different picture, put a `splash.png` or `splash.jpg` (1920x1080 is best) in the
`catacomb` folder on the SD card's boot partition. Settings: `splash`, `splash_time`, `splash_fade`.

To also show it while the Pi itself boots (instead of the Raspberry Pi logo):

    bash /opt/catacomb/bootsplash.sh on
    sudo reboot

`bash /opt/catacomb/bootsplash.sh off` puts the Raspberry Pi logo back.

## Faster: start without the desktop

Catacomb normally runs on top of the Raspberry Pi desktop. For the smoothest picture, let the Pi
boot straight into Catacomb on a bare display, with no desktop drawing behind it:

    bash /opt/catacomb/kiosk.sh on
    sudo reboot

Quitting Catacomb (Esc twice) then opens the normal desktop, where Terminal works as usual.
To go back to the old way: `bash /opt/catacomb/kiosk.sh off` and `sudo reboot`.
If the screen ever stays on a login page, log in as synth / synth and run the "off" command.

## Troubleshooting

- **The screens are the wrong way round:** set `swap_screens = true` in `config.toml`.
- **A camera doesn't show:** check the label under CAM A or CAM B on the control screen. You can also
  set `input_a` or `input_b` in `config.toml` to a specific camera, such as `usb1` or `picam`.
- **One window over both screens (experimental):** `one_window = true` opens a single window across
  both screens, so each frame needs one screen refresh. On the Pi desktop this showed two black
  screens, so it is off by default.
- **Cameras lag or the output stutters:** every 10 seconds the log gets a `perf:` line with the output
  frame rate and each camera's frame rate. Webcams capture at 640x360 by default (`webcam_size`), which
  keeps the delay low. If the output frame rate is under 50, lower `render_width`/`render_height`
  (for example 960x540) or `control_fps`. A webcam in a dim room slows itself down to 15 fps or less,
  so more light also helps.
- **Desktop icon:** the updater adds a Catacomb icon to the desktop and the menu (Sound & Video).
  To add it by hand: `bash /opt/catacomb/desktop-icon.sh`
- **Log file:** `~/.local/state/catacomb/catacomb.log`
- **Run it by hand** (after quitting with Esc twice): `/opt/catacomb/run.sh`
- **Test without screens:** `cd /opt/catacomb && venv/bin/python -m catacomb --headless 60` saves PNGs.
- **Remove it:** `bash /opt/catacomb/uninstall.sh`

## Not yet checked on a real Pi 5

- Frame rate at 1280x720 with every stage active. Lower `render_width` and `render_height` if it stutters.
- Which name each HDMI port reports to the window system. If the names don't match, the program falls
  back to screen order, and `swap_screens` fixes it.
- Autostart through the desktop's startup folder on the current Raspberry Pi OS release.
- Pi camera and USB capture dongles at the same time.
