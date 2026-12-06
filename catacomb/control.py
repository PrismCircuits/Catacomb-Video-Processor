"""MIDI, OSC and scene handling. Input threads only queue events; the main
loop applies them, so nothing touches the parameter bank from two threads."""
import json
import os
import queue
import threading
import time

from .midimap import default_map

try:
    import mido
except Exception:  # pragma: no cover
    mido = None

try:
    from pythonosc.dispatcher import Dispatcher
    from pythonosc.osc_server import ThreadingOSCUDPServer
except Exception:  # pragma: no cover
    Dispatcher = None


class MidiIn(threading.Thread):
    """Opens every MIDI input (except Midi Through) and re-scans for hot-plugged devices."""

    def __init__(self, q):
        super().__init__(daemon=True)
        self.q = q
        self.ports = {}
        self.running = True

    def run(self):
        if mido is None:
            return
        while self.running:
            try:
                names = [n for n in mido.get_input_names() if "Through" not in n]
            except Exception:
                names = []
            for n in names:
                if n not in self.ports:
                    try:
                        self.ports[n] = mido.open_input(n, callback=lambda m, n=n: self.q.put(("midi", m)))
                    except Exception:
                        pass
            for n in list(self.ports):
                if n not in names:
                    try:
                        self.ports.pop(n).close()
                    except Exception:
                        pass
            time.sleep(2)

    @property
    def names(self):
        return [n.split(":")[0] for n in self.ports]


def start_osc(q, port):
    """OSC addresses (all floats unless noted):
      /vs/param/<name> 0..1     normalized value
      /vs/set/<name> v          real value
      /vs/trig [velocity]       fire the envelope
      /vs/scene n (int 1-8)     load scene
      /vs/clear                 clear feedback
      /vs/freeze/a|b 0|1        freeze an input
    """
    if Dispatcher is None:
        return None
    d = Dispatcher()
    d.set_default_handler(lambda addr, *args: q.put(("osc", addr, args)))
    try:
        srv = ThreadingOSCUDPServer(("0.0.0.0", port), d)
    except OSError:
        return None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class Controller:
    def __init__(self, app, cfg):
        self.app = app
        self.bank = app.bank
        self.q = queue.Queue()
        self.cc_map = default_map(self.bank)      # (ch, cc) -> name
        self.map_file = os.path.expanduser(cfg.get("midi_map_file", "~/.local/share/catacomb/midi_map.json"))
        self.user_map = {}                         # (ch, cc) -> name, your own mappings (saved)
        self.map_note = None                       # (ch, note) of the MIDI MAP button
        self.map_held = False
        self.map_done = None                       # (ch, cc) mapped during this hold
        self.note_learn = False                    # M key: next note becomes the MAP button
        self.cc_target = {}                        # name -> knob position, approached smoothly
        # MASTER knob: always edits the selected parameter. (ch, cc) or None; K / note 28 learns it
        self.master = None
        mc = int(cfg.get("master_cc", 102))          # CC 102 on any channel (no chart CC uses it)
        if mc >= 0:
            self.master = (int(cfg.get("master_channel", 0)), mc)   # channel 0 = any
        self.master_mode = str(cfg.get("master_mode", "jump"))    # jump (glides) / delta / relative
        self.master_learn = False
        self.master_last = None
        self._smooth_t = time.monotonic()
        # notes that jump to pages / move the selection: (ch or 0 = any, note) -> action
        self.note_actions = {}
        start = int(cfg.get("page_note_start", 1))
        if start >= 0:
            for i, pg in enumerate(self.bank.pages):
                self.note_actions[(0, start + i)] = ("page", pg)
        for key, act, dflt in (("row_up_note", ("row", -1), 19), ("row_down_note", ("row", 1), 20),
                               ("zero_note", ("zero", 0), 21), ("reset_note", ("reset", 0), 22),
                               ("black_note", ("black", 0), 23), ("zero_page_note", ("zero_page", 0), 24),
                               ("init_note", ("init", 0), 25),
                               ("reset_all_note", ("reset_all", 0), -1),
                               ("page_prev_note", ("page_step", -1), 26), ("page_next_note", ("page_step", 1), 27),
                               ("master_learn_note", ("master_learn", 0), 28)):
            n = int(cfg.get(key, dflt))
            if n >= 0:
                self.note_actions[(0, n)] = act
        self.user_notes = {}                       # (ch, note) -> ("page", name), set with MAP
        self.learned_note = None                   # MAP button picked with the M key
        cfg_note = int(cfg.get("midi_map_note", 0))     # default MAP button: note number 0, any channel
        if cfg_note >= 0:
            self.map_note = (int(cfg.get("midi_map_channel", 0)), cfg_note)   # channel 0 = any
        self.load_map()                                   # a button picked with M wins
        self.learn_target = None
        self.pickup = set()                        # soft takeover (only in knob_mode = "pickup")
        self.knob_mode = str(cfg.get("knob_mode", "catchup"))
        self.catchup_time = max(0.02, float(cfg.get("catchup_time", 0.4)))
        self.catching = set()                      # parameters gliding a long way to their knob
        self.last_cc = {}
        self.last_cc_name = ""
        self.midi = MidiIn(self.q)
        self.midi.start()
        self.osc = start_osc(self.q, int(cfg.get("osc_port", 10111)))
        self.keys = RawKeyboard(self.q)
        if cfg.get("keyboard_direct", True):
            self.keys.scan()
            self.keys.start()

    # ------------------------------------------------------------ MIDI map
    def load_map(self):
        try:
            with open(self.map_file) as f:
                d = json.load(f)
        except (OSError, ValueError):
            return
        self.user_map = {(int(ch), int(c)): n for ch, c, n in d.get("map", []) if n in self.bank}
        self.cc_map.update(self.user_map)
        self.user_notes = {(int(ch), int(n)): (a, v) for ch, n, a, v in d.get("notes", [])
                           if a == "page" and v in self.bank.pages}
        if d.get("map_note"):
            self.map_note = self.learned_note = tuple(int(x) for x in d["map_note"])
        if d.get("master"):
            self.master = tuple(int(x) for x in d["master"])

    def save_map(self):
        d = {"map": [[ch, c, n] for (ch, c), n in sorted(self.user_map.items())],
             "map_note": list(self.learned_note) if self.learned_note else None,
             "master": list(self.master) if self.master else None,
             "notes": [[ch, n, a, v] for (ch, n), (a, v) in sorted(self.user_notes.items())]}
        try:
            os.makedirs(os.path.dirname(self.map_file), exist_ok=True)
            tmp = self.map_file + ".tmp"
            with open(tmp, "w") as f:
                json.dump(d, f, indent=1)
            os.replace(tmp, self.map_file)
        except OSError as e:
            print("could not save MIDI map:", e, flush=True)

    def assign(self, key, name):
        """Point knob `key` (ch, cc) at parameter `name`, replacing whatever it did before."""
        self.cc_map[key] = name
        self.user_map[key] = name
        self.pickup.discard(name)
        self.save_map()
        self.app.flash(f"mapped ch{key[0]} cc{key[1]} -> {name}")

    def set_master(self, key):
        self.master, self.master_last, self.master_learn = key, None, False
        self.save_map()
        self.app.flash(f"MASTER knob = cc{key[1]} on ch{key[0]}: it edits the selected parameter"
                       if key else "MASTER knob off")

    def master_turn(self, value):
        """MASTER knob moved: change the selected parameter. In delta mode the knob nudges the
        value by how far it turned, so selecting another parameter never makes it jump."""
        app = self.app
        name = app.selected()
        if name not in self.bank:
            return
        p = self.bank.defs[name]
        cur = self.cc_target.get(name, self.bank.base[name])
        if self.master_mode == "jump":
            new = value / 127.0
        elif self.master_mode == "relative":       # endless encoders: 1..63 up, 65..127 down
            step = value if value < 64 else value - 128
            new = cur + step * (1.0 / max(p.hi - p.lo, 1) if p.integer else 0.004)
        else:
            last, self.master_last = self.master_last, value
            if last is None:
                return
            new = cur + (value - last) / 127.0
        new = min(1.0, max(0.0, new))
        self.pickup.discard(name)
        if p.integer or app.lock_edit:
            self.cc_target.pop(name, None)
            app.set_param_norm(name, new)
        else:
            self.cc_target[name] = new
        self.last_cc_name = name

    def reset_map(self):
        self.user_map = {}
        self.user_notes = {}
        self.cc_map = default_map(self.bank)
        self.save_map()
        self.app.flash("MIDI map reset to the default chart")

    def note_action(self, m):
        return (self.user_notes.get((m.channel + 1, m.note))
                or self.note_actions.get((0, m.note)))

    def is_map_note(self, m):
        if not self.map_note:
            return False
        ch, note = self.map_note
        return m.note == note and (ch == 0 or ch == m.channel + 1)

    def mode_text(self):
        if self.note_learn:
            return "press a MIDI note or pad to make it the MAP button"
        if self.master_learn:
            return "turn a knob to make it the MASTER knob (K again cancels)"
        if self.map_held:
            return f"MAP: turn a knob for {self.app.selected()}, or hit a pad for this page"
        if self.learn_target:
            return f"LEARN: move a control for {self.learn_target}"
        return None

    def smooth(self):
        """Glide toward knob positions. Small moves follow in about 25 ms, so 7-bit CC steps
        don't show. When the knob is far from the value (after a scene load, a reset, or
        selecting another parameter for the master knob), the value glides over to the knob
        in about catchup_time seconds instead of jumping."""
        now = time.monotonic()
        dt, self._smooth_t = min(now - self._smooth_t, 0.05), now
        if not self.cc_target:
            return
        k_fast = min(1.0, dt / 0.025)
        k_slow = min(1.0, dt / (self.catchup_time / 3.0))
        done = []
        for name, target in self.cc_target.items():
            cur = self.bank.base[name]
            if abs(target - cur) > 0.06:
                self.catching.add(name)
            if abs(target - cur) < 0.0005 or self.app.lock_edit:
                self.app.set_param_norm(name, target)
                done.append(name)
            else:
                k = k_slow if name in self.catching else k_fast
                self.app.set_param_norm(name, cur + (target - cur) * k)
        for name in done:
            del self.cc_target[name]
            self.catching.discard(name)

    # ------------------------------------------------------------ events
    def poll(self):
        while True:
            try:
                ev = self.q.get_nowait()
            except queue.Empty:
                self.smooth()
                return
            if ev[0] == "midi":
                self.on_midi(ev[1])
            elif ev[0] == "osc":
                self.on_osc(ev[1], ev[2])
            elif ev[0] == "key":
                self.app.on_linux_key(ev[1], ev[2])

    def on_midi(self, m):
        app = self.app
        t = m.type
        if t == "clock":
            app.mod.clock.midi_tick(time.monotonic())
        elif t in ("start", "continue"):
            app.mod.clock.midi_start()
        elif t == "stop":
            app.mod.clock.midi_stop()
        elif t in ("note_on", "note_off"):
            down = t == "note_on" and m.velocity > 0
            if self.note_learn and down:
                self.map_note = self.learned_note = (m.channel + 1, m.note)
                self.note_learn = False
                self.save_map()
                app.flash(f"MAP button = note {m.note} on ch{m.channel + 1}. Hold it and turn a knob.")
            elif self.is_map_note(m):
                self.map_held = down
                self.map_done = None
            elif down and self.map_held:              # MAP + pad: that pad now opens this page
                pg = app.bank.pages[app.page]
                key = (m.channel + 1, m.note)
                self.user_notes = {k: v for k, v in self.user_notes.items() if v != ("page", pg)}
                self.user_notes[key] = ("page", pg)
                self.map_done = ("note", key)
                self.save_map()
                app.flash(f"note {m.note} on ch{key[0]} -> page {pg}")
            elif down and self.note_action(m):
                act, val = self.note_action(m)
                if act == "page":
                    app.go_page(app.bank.pages.index(val))
                elif act == "master_learn":
                    self.master_learn = not self.master_learn
                elif act == "page_step":
                    app.go_page(app.page + val)
                elif act == "row":
                    app.move_row(val)
                elif act == "zero":
                    app.zero_selected()
                elif act == "reset":
                    app.reset_selected()
                elif act == "black":
                    app.toggle_black()
                elif act == "zero_page":
                    app.zero_page()
                elif act == "reset_all":
                    app.reset_all()
                elif act == "init":
                    app.init_all()
            elif down:
                app.mod.env.trigger(m.velocity / 127.0)
        elif t == "program_change" and m.program < 8:
            app.load_scene(m.program + 1)
        elif t == "control_change":
            key = (m.channel + 1, m.control)
            n = m.value / 127.0
            if self.master_learn:
                self.set_master(key)
                self.master_last = m.value
                return
            if self.master and m.control == self.master[1] and self.master[0] in (0, key[0]):
                self.master_turn(m.value)
                return
            if self.map_held and self.map_done != (key, app.selected()):
                self.map_done = (key, app.selected())   # still held: pick another row to map more knobs
                self.assign(key, app.selected())
            elif self.learn_target:
                self.assign(key, self.learn_target)
                self.learn_target = None
            name = self.cc_map.get(key)
            if not name:
                return
            if self.knob_mode != "pickup":
                self.pickup.discard(name)
            if name in self.pickup:   # soft takeover: wait until the knob reaches the value
                base = self.bank.base[name]
                last = self.last_cc.get(name)
                if abs(n - base) < 0.03 or (last is not None and (last - base) * (n - base) <= 0):
                    self.pickup.discard(name)
                else:
                    self.last_cc[name] = n
                    return
            self.last_cc[name] = n
            self.last_cc_name = name
            if self.bank.defs[name].integer or app.lock_edit:
                self.cc_target.pop(name, None)
                app.set_param_norm(name, n)
            else:
                self.cc_target[name] = n

    def on_osc(self, addr, args):
        app = self.app
        parts = addr.strip("/").split("/")
        if not parts or parts[0] != "vs":
            return
        cmd = parts[1] if len(parts) > 1 else ""
        a0 = args[0] if args else None
        if cmd == "param" and len(parts) > 2 and a0 is not None:
            app.set_param_norm(parts[2], float(a0))
        elif cmd == "set" and len(parts) > 2 and a0 is not None:
            if parts[2] in self.bank:
                app.set_param_norm(parts[2], self.bank.defs[parts[2]].to_norm(float(a0)))
        elif cmd == "trig":
            app.mod.env.trigger(float(a0) if a0 is not None else 1.0)
        elif cmd == "scene" and a0 is not None:
            app.load_scene(int(a0))
        elif cmd == "clear":
            app.engine.clear_feedback()
        elif cmd == "freeze" and len(parts) > 2:
            s = {"a": "sa_freeze", "b": "sb_freeze"}.get(parts[2])
            if s:
                self.bank.set_real(s, 1.0 if (a0 is None or float(a0) > 0.5) else 0.0)


class SceneStore:
    def __init__(self, folder):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)

    def path(self, n):
        return os.path.join(self.folder, f"scene_{n}.json")

    def exists(self, n):
        return os.path.exists(self.path(n))

    def save(self, n, data):
        tmp = self.path(n) + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, self.path(n))

    def load(self, n):
        with open(self.path(n)) as f:
            return json.load(f)


class RawKeyboard(threading.Thread):
    """Reads USB keyboards straight from /dev/input, so keys work even when the
    synth window does not have keyboard focus (common on a kiosk desktop).
    Queues ("key", linux_keycode, shift) events."""

    EV_KEY = 1
    SHIFTS = (42, 54)

    def __init__(self, q):
        super().__init__(daemon=True)
        self.q = q
        self.files = {}
        self.shift = set()
        self.running = True

    @property
    def active(self):
        return bool(self.files)

    def scan(self):
        import glob
        for path in glob.glob("/dev/input/event*"):
            if path in self.files:
                continue
            try:
                name = open(f"/sys/class/input/{os.path.basename(path)}/device/name").read().strip()
                caps = open(f"/sys/class/input/{os.path.basename(path)}/device/capabilities/key").read().split()
            except OSError:
                continue
            # a keyboard reports the letter keys: bit 30 (KEY_A) in the lowest word
            if not caps or not (int(caps[-1], 16) >> 30) & 1:
                continue
            try:
                self.files[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue

    def run(self):
        import select
        import struct
        fmt = "llHHi"
        size = struct.calcsize(fmt)
        last_scan = 0.0
        while self.running:
            now = time.monotonic()
            if now - last_scan > 3:
                self.scan()
                last_scan = now
            fds = list(self.files.values())
            if not fds:
                time.sleep(1)
                continue
            ready, _, _ = select.select(fds, [], [], 1.0)
            for fd in ready:
                try:
                    data = os.read(fd, size * 64)
                except OSError:
                    for p, f in list(self.files.items()):
                        if f == fd:
                            os.close(f)
                            del self.files[p]
                    continue
                for i in range(0, len(data) - size + 1, size):
                    _, _, typ, code, value = struct.unpack(fmt, data[i:i + size])
                    if typ != self.EV_KEY:
                        continue
                    if code in self.SHIFTS:
                        (self.shift.add if value else self.shift.discard)(code)
                    elif value in (1, 2):
                        self.q.put(("key", code, bool(self.shift)))
