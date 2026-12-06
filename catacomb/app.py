"""Main program: windows on both HDMI ports, the frame loop and keyboard control."""
import argparse
import os
import random
import sys
import time

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

import moderngl

from .control import Controller, SceneStore
from .engine import Engine
from .modulation import Modulation
from .params import MOD_SOURCES, N_MOD_SLOTS, ParamBank
from .sources import open_sources
from .ui import ControlUI, gl_layout, meters

HERE = os.path.dirname(os.path.abspath(__file__))
import glob as _glob
CONFIG_PATHS = ["/boot/firmware/catacomb/config.toml",
                *sorted(_glob.glob("/boot/firmware/catacomb-*/config.toml"), reverse=True), "/boot/firmware/vsynth/config.toml", os.path.expanduser("~/.config/catacomb/config.toml"),
                os.path.expanduser("~/.config/vsynth/config.toml"),
                os.path.join(HERE, "..", "config.toml")]
# 3-letter names shown next to a parameter for each mod matrix source routed to it
SRC_TAGS = {"lfo1": "LF1", "lfo2": "LF2", "lfo3": "LF3", "lfo4": "LF4", "env": "ENV",
            "random": "RND", "seq step": "SEQ", "macro1": "MC1", "macro2": "MC2",
            "macro3": "MC3", "macro4": "MC4", "camA bright": "ABR", "camA motion": "AMO",
            "camA hue": "AHU", "camB bright": "BBR", "camB motion": "BMO", "camB hue": "BHU"}
DATA_DIR = os.path.expanduser("~/.local/share/catacomb")


def _parse_toml_forgiving(text):
    """Parse a settings file; if a line is broken or a setting appears twice, skip the bad
    line / keep the last copy instead of refusing to start."""
    try:
        return tomllib.loads(text), []
    except tomllib.TOMLDecodeError:
        pass
    cfg, bad = {}, []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            cfg.update(tomllib.loads(line))
        except tomllib.TOMLDecodeError:
            bad.append(n)
    return cfg, bad


def load_config(path=None):
    for p in ([path] if path else CONFIG_PATHS):
        if p and os.path.exists(p) and tomllib:
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    cfg, bad = _parse_toml_forgiving(f.read())
            except OSError as e:
                print(f"settings: cannot read {p}: {e}", flush=True)
                continue
            if bad:
                print(f"settings: skipped broken line(s) {bad} in {p}", flush=True)
            cfg["_path"] = p
            print(f"settings: {p}", flush=True)
            return cfg
    return {}


class App:
    def __init__(self, ctx, cfg, headless=False):
        self.cfg = cfg
        self.bank = ParamBank()
        self.mod = Modulation(self.bank)
        w, h = cfg.get("render_width", 960), cfg.get("render_height", 540)
        cs = cfg.get("camera_process_size", [960, 540])
        self.engine = Engine(ctx, w, h, hdr_feedback=cfg.get("hdr_feedback", False),
                             cam_size=(int(cs[0]), int(cs[1])))
        self.sources = open_sources(cfg)
        self.ctrl = Controller(self, cfg) if not headless else None
        self.scenes = SceneStore(cfg.get("scene_folder", os.path.join(DATA_DIR, "scenes")))
        self.ui = ControlUI()
        self.layout = gl_layout()
        self.page = 0
        self.row = 0
        self.scroll = 0
        self.scene = None
        self.lock_edit = False
        self.edit_step = 0
        self.flash_msg, self.flash_t = "", 0.0
        self.fps = 0.0
        self.last_ids = [-1, -1]
        self.esc_t = 0.0
        self.quit = False
        self.single_view = "output"
        start = cfg.get("start_scene", 1)
        if start and self.scenes.exists(start):
            self.load_scene(start)

    # ------------------------------------------------------------ helpers
    def flash(self, msg):
        self.flash_msg, self.flash_t = msg, time.monotonic()

    def page_rows(self):
        return self.bank.by_page[self.bank.pages[self.page]]

    def selected(self):
        rows = self.page_rows()
        return rows[min(self.row, len(rows) - 1)]

    def set_param_norm(self, name, n):
        if name not in self.bank:
            return
        if self.lock_edit and self.bank.defs[name].modulatable:
            self.mod.seq.steps[self.edit_step][name] = round(self.bank.defs[name].from_norm(n), 6)
        else:
            self.bank.set_norm(name, n)

    def nudge(self, steps, coarse):
        """Arrow keys: holding a key speeds up (up to 6x) so long sweeps don't take ages."""
        name = self.selected()
        now = time.monotonic()
        same = getattr(self, "_nudge_last", (None, 0, 0.0))
        held = same[1] + 1 if same[0] == (name, steps > 0) and now - same[2] < 0.25 else 0
        self._nudge_last = ((name, steps > 0), held, now)
        if not self.bank.defs[name].integer:
            steps *= 1 + min(held // 6, 5)
        p = self.bank.defs[name]
        if self.lock_edit and p.modulatable:
            cur = self.mod.seq.steps[self.edit_step].get(name, self.bank.real_base(name))
            n = p.to_norm(cur)
            n = p.to_norm(cur + steps) if p.integer else n + steps * (0.02 if coarse else 0.004)
            self.set_param_norm(name, n)
        else:
            self.bank.nudge(name, steps, coarse)

    def scene_data(self):
        cc = [[ch, c, n] for (ch, c), n in self.ctrl.cc_map.items()] if self.ctrl else None
        return {"version": 1, "params": self.bank.snapshot(), "seq": self.mod.seq.to_json(), "cc_map": cc}

    def save_scene(self, n):
        self.scenes.save(n, self.scene_data())
        self.scene = n
        self.flash(f"saved scene {n}")

    def load_scene(self, n):
        if not self.scenes.exists(n):
            self.flash(f"scene {n} is empty")
            return
        d = self.scenes.load(n)
        self.bank.reset()
        self.bank.load(d.get("params", {}))
        self.mod.seq.load(d.get("seq"))
        if self.ctrl:     # MIDI mappings belong to your controller, so scenes keep them as they are
            self.ctrl.cc_target.clear()
            self.ctrl.pickup = set(self.ctrl.cc_map.values())
        self.scene = n
        self.flash(f"loaded scene {n}")

    def randomize_page(self):
        for name in self.page_rows():
            p = self.bank.defs[name]
            if not p.modulatable or name.endswith(("_src", "_level")) or name in ("out_fade", "fb_decay", "out_black", "out_black_time"):
                continue
            if name.startswith("web_") or name.startswith("mod"):
                self.bank.set_real(name, random.choice([0, 0, 0, random.uniform(-0.4, 0.4)]))
            else:
                self.bank.set_norm(name, random.random())
        self.flash("randomized " + self.bank.pages[self.page])

    # ------------------------------------------------------------ keyboard
    # Linux input key codes -> GLFW key names, for keyboards read straight from /dev/input
    LINUX_KEYS = {1: "ESCAPE", 15: "TAB", 103: "UP", 108: "DOWN", 105: "LEFT", 106: "RIGHT",
                  28: "ENTER", 96: "KP_ENTER", 14: "BACKSPACE", 111: "DELETE", 57: "SPACE",
                  46: "C", 30: "A", 48: "B", 49: "N", 19: "R", 38: "L", 31: "S", 35: "H",
                  51: "COMMA", 52: "PERIOD", 2: "1", 3: "2", 4: "3", 5: "4", 6: "5", 7: "6",
                  8: "7", 9: "8", 50: "M", 11: "0", 33: "F", 37: "K"}

    def on_linux_key(self, code, shift):
        import glfw
        name = self.LINUX_KEYS.get(code)
        if name:
            self.on_key(getattr(glfw, "KEY_" + name), glfw.MOD_SHIFT if shift else 0)

    def on_window_key(self, key, mods):
        # when keyboards are read directly, ignore the window's copy of the same key press
        if self.ctrl and self.ctrl.keys.active:
            return
        self.on_key(key, mods)

    def on_key(self, key, mods):
        import glfw
        shift = bool(mods & glfw.MOD_SHIFT)
        rows = self.page_rows()
        if key == glfw.KEY_ESCAPE:
            now = time.monotonic()
            if now - self.esc_t < 1.5:
                self.quit = True
            self.esc_t = now
            self.flash("press Esc again to quit")
        elif key == glfw.KEY_TAB:
            self.page = (self.page + (-1 if shift else 1)) % len(self.bank.pages)
            self.row = self.scroll = 0
        elif key == glfw.KEY_UP:
            self.row = (self.row - 1) % len(rows)
        elif key == glfw.KEY_DOWN:
            self.row = (self.row + 1) % len(rows)
        elif key == glfw.KEY_RIGHT:
            self.nudge(1, shift)
        elif key == glfw.KEY_LEFT:
            self.nudge(-1, shift)
        elif key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER) and self.ctrl:
            name = self.selected()
            self.ctrl.learn_target = None if self.ctrl.learn_target == name else name
        elif key == glfw.KEY_BACKSPACE and shift:
            self.init_all()
        elif key == glfw.KEY_BACKSPACE:
            self.reset_selected()
        elif key == glfw.KEY_DELETE and self.lock_edit and shift:
            self.mod.seq.steps[self.edit_step].clear()
            self.flash(f"cleared step {self.edit_step + 1}")
        elif key == glfw.KEY_0 and shift:
            self.zero_page()
        elif key in (glfw.KEY_DELETE, glfw.KEY_0):
            self.zero_selected()
        elif key == glfw.KEY_SPACE:
            self.mod.env.trigger(1.0)
        elif key == glfw.KEY_C:
            self.engine.clear_feedback()
        elif key in (glfw.KEY_A, glfw.KEY_B):
            n = "sa_freeze" if key == glfw.KEY_A else "sb_freeze"
            self.bank.set_real(n, 0.0 if self.bank.real_base(n) > 0.5 else 1.0)
        elif key == glfw.KEY_N:
            for s in self.sources:
                if s is not None and s.kind == "clips":
                    s.next_clip()
        elif key == glfw.KEY_R:
            self.randomize_page()
        elif key == glfw.KEY_L:
            self.lock_edit = not self.lock_edit
        elif key == glfw.KEY_S:
            self.bank.set_real("seq_on", 0.0 if self.bank.real_base("seq_on") > 0.5 else 1.0)
        elif key in (glfw.KEY_COMMA, glfw.KEY_PERIOD) and self.lock_edit:
            self.edit_step = (self.edit_step + (1 if key == glfw.KEY_PERIOD else -1)) % 16
        elif key == glfw.KEY_M and self.ctrl:
            if shift:
                self.ctrl.reset_map()
            else:
                self.ctrl.note_learn = not self.ctrl.note_learn
        elif key == glfw.KEY_K and self.ctrl:
            if shift:
                self.ctrl.set_master(None)
            else:
                self.ctrl.master_learn = not self.ctrl.master_learn
        elif key == glfw.KEY_F:
            self.toggle_black()
        elif key == glfw.KEY_H:
            self.single_view = "control" if self.single_view == "output" else "output"
        elif glfw.KEY_1 <= key <= glfw.KEY_8:
            n = key - glfw.KEY_0
            self.save_scene(n) if shift else self.load_scene(n)
        self.keep_row_visible()

    def toggle_black(self):
        on = self.bank.real_base("out_black") < 0.5
        self.bank.set_real("out_black", 1.0 if on else 0.0)
        t = self.bank.real_base("out_black_time")
        self.flash(f"fade to black ({t:.1f} s)" if on else f"fade back in ({t:.1f} s)")

    def zero_selected(self):
        """Set the selected parameter to zero, or to its "no change" value for gains like
        contrast (1.0), or its lowest value if it can't go to zero."""
        name = self.selected()
        p = self.bank.defs[name]
        if self.ctrl:
            self.ctrl.cc_target.pop(name, None)
            self.ctrl.pickup.add(name)       # the knob takes over again once it passes zero
        z = p.to_norm(p.zero_value())
        self.set_param_norm(name, z)
        self.flash(f"{name} = {p.fmt(p.from_norm(z))}")

    def zero_page(self):
        """Every parameter on the page on screen to zero (or its lowest value)."""
        for name in self.page_rows():
            p = self.bank.defs[name]
            if self.ctrl:
                self.ctrl.cc_target.pop(name, None)
                self.ctrl.pickup.add(name)
            self.set_param_norm(name, p.to_norm(p.zero_value()))
        self.flash(f"zeroed page {self.bank.pages[self.page]}")

    INIT_VALUES = {"mix_a_src": 0, "mix_b_src": 1, "mix_mode": 0, "mix_xfade": 0.0,
                   "fb_amount": 0.0, "fb_zoom": 1.0, "fb_rot": 0.0, "fb_hue": 0.0, "fb_x": 0.0,
                   "fb_y": 0.0, "fb_displace": 0.0, "fb_key": 0.0, "seq_on": 0}
    INIT_NEUTRAL_PREFIXES = ("sa_", "sb_", "sf_", "out_", "web_", "macro", "mod")

    def init_all(self):
        """Initialize the whole synth: camera A straight to the output, cameras unprocessed,
        no feedback, no modulation, no web, output untouched. Crossfade brings in camera B."""
        self.bank.reset()
        for name, p in self.bank.defs.items():
            if name.startswith(self.INIT_NEUTRAL_PREFIXES) and name != "out_black_time":
                self.bank.base[name] = p.to_norm(p.zero_value())
        for name, v in self.INIT_VALUES.items():
            if name in self.bank:
                self.bank.base[name] = self.bank.defs[name].to_norm(v)
        self.bank.locks.clear() if isinstance(self.bank.locks, dict) else None
        self.mod.seq.load(None)
        self.bank.compute()
        if self.ctrl:
            self.ctrl.cc_target.clear()
            self.ctrl.catching.clear()
        self.scene = None
        self.flash("INIT: clean camera, everything neutral")

    def reset_all(self):
        """Every parameter on every page back to its default (the start-up patch)."""
        self.bank.reset()
        self.mod.seq.load(None)
        if self.ctrl:
            self.ctrl.cc_target.clear()
            self.ctrl.pickup = set(self.ctrl.cc_map.values())
        self.scene = None
        self.flash("all parameters reset to default")

    def reset_selected(self):
        name = self.selected()
        if self.lock_edit:
            self.mod.seq.steps[self.edit_step].pop(name, None)
        else:
            self.bank.reset([name])
            if self.ctrl:
                self.ctrl.cc_target.pop(name, None)
                self.ctrl.pickup.add(name)

    def go_page(self, i):
        self.page = i % len(self.bank.pages)
        self.row = self.scroll = 0

    def move_row(self, d):
        self.row = (self.row + d) % len(self.page_rows())
        self.keep_row_visible()

    def keep_row_visible(self):
        if self.row < self.scroll:
            self.scroll = self.row
        elif self.row >= self.scroll + 15:
            self.scroll = self.row - 14

    # ------------------------------------------------------------ frame
    def update_inputs(self):
        v = self.bank.values
        for i, s in enumerate(self.sources):
            if s is None:
                continue
            self.mod.cam_stats["AB"[i]] = s.stats
            if v.get(("sa_freeze", "sb_freeze")[i], 0) >= 0.5:
                continue
            frame, fid = s.latest()
            if frame is not None and fid != self.last_ids[i]:
                self.engine.upload_input(i, frame)
                self.last_ids[i] = fid

    def step(self, dt):
        if self.ctrl:
            self.ctrl.poll()
        self.update_inputs()
        v = self.mod.step(dt)
        self.engine.render(v, dt)
        return v

    def ui_state(self):
        b = self.bank
        rows = []
        cc_rev = {}
        if self.ctrl:
            for (ch, c), n in list(self.ctrl.cc_map.items()) + list(self.ctrl.user_map.items()):
                cc_rev[n] = f"ch{ch} cc{c}"
        step_locks = self.mod.seq.steps[self.edit_step] if self.lock_edit else {}
        # short names of the sources routed to each parameter in the mod matrix
        tags = {}
        for i in range(1, N_MOD_SLOTS + 1):
            src = MOD_SOURCES[int(b.real_base(f"mod{i}_src"))]
            dst = b.mod_dests[int(b.real_base(f"mod{i}_dst"))]
            if src != "off" and dst != "(none)" and abs(b.real_base(f"mod{i}_depth")) > 1e-4:
                t = SRC_TAGS.get(src, src[:3].upper())
                if t not in tags.setdefault(dst, []):
                    tags[dst].append(t)
        for n in self.page_rows():
            p = b.defs[n]
            locked = n in step_locks
            base_n = p.to_norm(step_locks[n]) if locked else b.base[n]
            final = b.values[n]
            label = n.split("_", 1)[1] if n.count("_") and not n.startswith(("web_", "mod")) else n
            rows.append((n, label, base_n, p.to_norm(final), p.fmt(final), cc_rev.get(n, ""),
                         locked or n in b.locks, abs(b.mod.get(n, 0.0)) > 1e-4, "/".join(tags.get(n, []))))
        src = []
        for s in self.sources:
            if s is None:
                src.append(("none", "", False))
            else:
                extra = getattr(s, "clip", "") or s.status
                src.append((s.label, extra, False))
        for i, k in enumerate(("sa_freeze", "sb_freeze")):
            src[i] = (src[i][0], src[i][1], b.values[k] >= 0.5)
        return {
            "pages": b.pages, "page": self.page, "rows": rows, "row": self.row, "scroll": self.scroll,
            "scene": self.scene, "fps": self.fps, "bpm": self.mod.bpm, "ext_clock": self.mod.clock.external,
            "midi": self.ctrl.midi.names if self.ctrl else [], "meters": meters(self.mod),
            "seq_on": b.values["seq_on"] >= 0.5, "seq_len": int(b.values["seq_len"]),
            "seq_index": self.mod.seq.index, "edit_step": self.edit_step, "lock_edit": self.lock_edit,
            "step_locks": [bool(s) for s in self.mod.seq.steps],
            "learn": self.ctrl.mode_text() if self.ctrl else None,
            "flash": self.flash_msg if time.monotonic() - self.flash_t < 3 else "",
            "sources": src,
            "black": (b.values["out_black"] >= 0.5, round(self.engine.fade_level, 2)),
        }

    def control_frame(self):
        for rect, data in self.ui.take():
            self.engine.update_ui(data, rect)
        return self.engine.render_control(self.layout)


# ---------------------------------------------------------------- windows
def _gl_flush(ctx):
    """glFlush (moderngl only offers glFinish, which stalls until the GPU is idle)."""
    import ctypes
    import ctypes.util
    for name in ("libGL.so.1", ctypes.util.find_library("GL") or "", "libOpenGL.so.0"):
        try:
            fn = ctypes.CDLL(name).glFlush
            fn.restype = None
            return fn
        except (OSError, AttributeError):
            continue
    return ctx.finish

class Blitter:
    """Draws one texture to a window's default framebuffer, in that window's context."""

    def __init__(self, ctx, tex=None, external=None):
        from .shaders import VERT, BLIT
        from .engine import QUAD
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=VERT, fragment_shader=BLIT)
        self.vao = ctx.vertex_array(self.prog, [(ctx.buffer(QUAD.tobytes()), "2f", "in_vert")])
        self.tex = tex
        if external is not None:   # texture created in another (shared) context
            glo, size = external
            self.tex = ctx.external_texture(glo, size, 4, 0, "f1")
            self.tex.filter = (moderngl.LINEAR, moderngl.LINEAR)

    def draw(self, size, tex=None, viewport=None):
        self.ctx.screen.use()
        self.ctx.viewport = viewport or (0, 0, size[0], size[1])
        (tex or self.tex).use(0)
        self.prog["t_src"].value = 0
        self.vao.render(moderngl.TRIANGLE_STRIP)


SPLASH_FRAG = """
#version 330
in vec2 uv;
out vec4 frag;
uniform sampler2D t_src;
uniform float u_alpha;
uniform float u_t;        // seconds since the splash appeared
uniform vec2 u_scale;     // fills the screen, cropping the image edges if the shapes differ
uniform vec2 u_iris;      // centre of the iris, image 0..1, y up
uniform vec2 u_gaze;      // where the eye looks: offset of the iris, image 0..1
uniform float u_img_aspect;

vec3 hue_rot(vec3 c, float a) {
    const mat3 toYIQ = mat3(0.299, 0.596, 0.211, 0.587, -0.274, -0.523, 0.114, -0.322, 0.312);
    const mat3 toRGB = mat3(1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703);
    vec3 y = toYIQ * c;
    float h = atan(y.z, y.y) + a, ch = length(y.yz);
    return toRGB * vec3(y.x, ch * cos(h), ch * sin(h));
}

void main() {
    float t = u_t;
    float ramp = smoothstep(0.0, 1.5, t);            // starts exactly as the still picture
    vec2 p = (uv - 0.5) * u_scale + 0.5;
    // the eye looks around: the iris slides inside the eye, the lids and lashes stay put
    vec2 dv = (p - u_iris) * vec2(u_img_aspect, 1.0);
    float d = length(dv * vec2(0.8, 1.2));
    float move = 1.0 - smoothstep(0.17, 0.31, d);
    p -= u_gaze * move;
    // gentle melt: slow liquid ripples, stronger toward the bottom where the paint drips
    float drip = 0.6 + 0.8 * (1.0 - p.y);
    p += ramp * drip * vec2(0.0035 * sin(p.y * 17.0 + t * 1.3) + 0.002 * sin(p.y * 41.0 - t * 2.1),
                            0.0045 * sin(p.x * 13.0 + t * 0.9) + 0.0025 * cos(p.x * 29.0 + t * 1.7));
    // slight colour split that breathes
    float ab = ramp * 0.0025 * (0.6 + 0.4 * sin(t * 1.7));
    vec3 c = vec3(texture(t_src, p + vec2(ab, 0.0)).r, texture(t_src, p).g,
                  texture(t_src, p - vec2(ab, 0.0)).b);
    // colours cycle through the palette; the cream lettering keeps its colour
    float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
    float sat = mx - mn;
    float colourful = smoothstep(0.12, 0.35, sat);
    c = mix(c, clamp(hue_rot(c, ramp * t * 0.55), 0.0, 1.0), colourful);
    // the CATACOMB lettering glows in a slow pulse
    float letters = smoothstep(0.55, 0.8, mx) * (1.0 - smoothstep(0.12, 0.3, sat));
    c += letters * ramp * 0.18 * (0.5 + 0.5 * sin(t * 2.6)) * vec3(1.0, 0.92, 0.8);
    // soft breathing vignette and faint film flicker
    float v = length((uv - 0.5) * vec2(1.6, 1.0));
    c *= 1.0 - ramp * (0.18 + 0.06 * sin(t * 1.1)) * smoothstep(0.35, 1.0, v);
    c *= 1.0 + ramp * 0.025 * sin(t * 37.0) * sin(t * 13.0);
    frag = vec4(c, u_alpha);
}
"""
SPLASH_PATHS = ["/boot/firmware/catacomb/splash.png", "/boot/firmware/catacomb/splash.jpg",
                "/boot/firmware/vsynth/splash.png", "/boot/firmware/vsynth/splash.jpg",
                os.path.join(HERE, "assets", "splash.jpg")]


def stamp_version(im):
    """Write the version number in the bottom-right corner of the splash picture."""
    from PIL import ImageDraw
    from . import __version__
    from .ui import _font
    w, h = im.size
    f = _font(max(14, h // 30), bold=True)
    text = f"v{__version__}"
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f)
    x, y = w - (x1 - x0) - w // 40, h - (y1 - y0) - h // 28
    for dx, dy in ((2, 2), (1, 1), (-1, 1), (1, -1)):        # soft dark outline
        d.text((x + dx - x0, y + dy - y0), text, font=f, fill=(15, 5, 15))
    d.text((x - x0, y - y0), text, font=f, fill=(245, 232, 210))
    return im


def load_splash(ctx, cfg):
    """The start-up picture as a texture, or None. A splash.png/.jpg in the boot folder's
    catacomb (or older vsynth) folder replaces the built-in one."""
    if not cfg.get("splash", True):
        return None
    from PIL import Image
    for path in [cfg.get("splash_image")] + SPLASH_PATHS:
        if path and os.path.exists(path):
            try:
                im = Image.open(path).convert("RGB")
                if cfg.get("splash_version", True):
                    im = stamp_version(im)
                im = im.transpose(Image.FLIP_TOP_BOTTOM)
                tex = ctx.texture(im.size, 3, im.tobytes())
                tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
                return tex
            except Exception as e:
                print("splash image could not be read:", path, e, flush=True)
    return None


class SplashDrawer:
    """Draws the splash picture over a window, faded by alpha (made per window context)."""

    # where the eye looks over time: (seconds, x, y), offsets in image units, y up
    GAZE = [(0.0, 0.0, 0.0), (1.2, 0.0, 0.0), (1.7, -0.045, 0.004), (2.6, -0.045, 0.004),
            (3.1, 0.05, -0.006), (4.0, 0.05, -0.006), (4.5, 0.025, 0.018), (5.3, 0.025, 0.018),
            (5.8, -0.03, -0.012), (6.4, -0.03, -0.012), (6.9, 0.0, 0.0)]

    @classmethod
    def gaze(cls, t):
        g = cls.GAZE
        if t >= g[-1][0]:
            return g[-1][1:]
        for (t0, x0, y0), (t1, x1, y1) in zip(g, g[1:]):
            if t0 <= t < t1:
                a = (t - t0) / (t1 - t0)
                a = a * a * (3 - 2 * a)          # quick eye movement, eases in and out
                return (x0 + (x1 - x0) * a, y0 + (y1 - y0) * a)
        return (0.0, 0.0)

    def __init__(self, ctx, tex):
        from .shaders import VERT
        from .engine import QUAD
        self.ctx, self.tex = ctx, tex
        self.prog = ctx.program(vertex_shader=VERT, fragment_shader=SPLASH_FRAG)
        self.vao = ctx.vertex_array(self.prog, [(ctx.buffer(QUAD.tobytes()), "2f", "in_vert")])

    def draw(self, size, alpha=1.0, viewport=None, t=0.0):
        vp = viewport or (0, 0, size[0], size[1])
        self.prog["u_t"].value = t
        self.prog["u_iris"].value = (0.478, 0.681)
        self.prog["u_gaze"].value = self.gaze(t)
        self.prog["u_img_aspect"].value = self.tex.width / max(self.tex.height, 1)
        self.ctx.screen.use()
        self.ctx.viewport = vp
        win_aspect = vp[2] / max(vp[3], 1)
        img_aspect = self.tex.width / max(self.tex.height, 1)
        self.prog["u_scale"].value = ((win_aspect / img_aspect, 1.0) if win_aspect < img_aspect
                                      else (1.0, img_aspect / win_aspect))
        self.prog["u_alpha"].value = max(0.0, min(1.0, alpha))
        self.prog["t_src"].value = 0
        self.tex.use(0)
        if alpha < 1.0:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.vao.render(moderngl.TRIANGLE_STRIP)
        if alpha < 1.0:
            self.ctx.disable(moderngl.BLEND)


def pick_monitors(glfw, cfg):
    mons = glfw.get_monitors() or []
    names = []
    for m in mons:
        n = glfw.get_monitor_name(m) or ""
        names.append(n.decode(errors="replace") if isinstance(n, bytes) else n)
    def norm(n):    # the desktop calls a port "HDMI-A-1", plain X calls the same port "HDMI-1"
        return n.replace("HDMI-A-", "HDMI-")

    def find(name):
        for m, n in zip(mons, names):
            if name and norm(name) == norm(n):
                return m
        for m, n in zip(mons, names):
            if name and norm(name) in norm(n):
                return m
        return None
    out = find(cfg.get("synth_output", "HDMI-A-2"))
    ctl = find(cfg.get("control_output", "HDMI-A-1"))
    if len(mons) >= 2:
        out = out or (mons[1] if mons[0] is ctl else mons[0] if ctl else mons[1])
        ctl = ctl if ctl is not None and ctl is not out else next(m for m in mons if m is not out)
        if cfg.get("swap_screens", False):
            out, ctl = ctl, out
    else:
        out, ctl = (mons[0] if mons else None), None
    return out, ctl, names


def run_windowed(cfg, windowed=False):
    # Load GLFW's X11 build and hide the Wayland socket, so windows open through XWayland.
    # (On a Wayland desktop pyGLFW would otherwise load a Wayland-only build.)
    os.environ["PYGLFW_LIBRARY_VARIANT"] = "x11"
    os.environ.pop("WAYLAND_DISPLAY", None)
    import glfw
    # Use X11 (XWayland on the Pi desktop): moderngl can attach to GLX contexts, but not to
    # the EGL contexts GLFW makes on native Wayland.
    try:
        glfw.init_hint(glfw.PLATFORM, glfw.PLATFORM_X11)
    except Exception:
        pass
    if not glfw.init():
        try:
            glfw.init_hint(glfw.PLATFORM, glfw.ANY_PLATFORM)
        except Exception:
            pass
        if not glfw.init():
            raise SystemExit("could not start the display (is the desktop running?)")
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, True)
    glfw.window_hint(glfw.AUTO_ICONIFY, False)
    # At boot a screen (often a projector) can appear a few seconds after the desktop.
    # Wait up to `screen_wait` seconds for the second one before going single-screen.
    t_end = time.monotonic() + float(cfg.get("screen_wait", 6))
    while len(glfw.get_monitors() or []) < 2 and time.monotonic() < t_end:
        glfw.poll_events()
        time.sleep(0.25)
    out_mon, ctl_mon, names = pick_monitors(glfw, cfg)
    print("monitors:", names, flush=True)

    def make(title, mon, share=None, size=(1280, 720)):
        if windowed or mon is None:
            return glfw.create_window(size[0], size[1], title, None, share)
        mode = glfw.get_video_mode(mon)
        w, h = mode.size.width, mode.size.height
        mx, my = glfw.get_monitor_pos(mon)
        if cfg.get("fullscreen_method", "positioned") == "direct":
            return glfw.create_window(w, h, title, mon, share)
        # Open a borderless window already sitting on its screen, then make it fullscreen
        # there. Under the Pi desktop the window manager otherwise puts every new window
        # on the same screen.
        glfw.window_hint(glfw.DECORATED, False)
        glfw.window_hint(glfw.VISIBLE, False)
        has_pos_hint = hasattr(glfw, "POSITION_X")
        if has_pos_hint:
            glfw.window_hint(glfw.POSITION_X, mx)
            glfw.window_hint(glfw.POSITION_Y, my)
        win = glfw.create_window(w, h, title, None, share)
        glfw.window_hint(glfw.DECORATED, True)
        glfw.window_hint(glfw.VISIBLE, True)
        if has_pos_hint:
            glfw.window_hint(glfw.POSITION_X, glfw.ANY_POSITION)
            glfw.window_hint(glfw.POSITION_Y, glfw.ANY_POSITION)
        if not win:
            return None
        glfw.set_window_pos(win, mx, my)
        glfw.show_window(win)
        glfw.poll_events()
        glfw.set_window_pos(win, mx, my)
        glfw.set_window_monitor(win, mon, mx, my, w, h, mode.refresh_rate)
        glfw.poll_events()
        print(f"{title}: screen at {mx},{my} {w}x{h}, window now at {glfw.get_window_pos(win)}", flush=True)
        return win

    def make_span(mons):
        """One borderless window covering both screens. One window means one buffer swap
        per frame: two windows through XWayland each wait for their own screen refresh,
        which can halve the frame rate and makes the control screen stutter."""
        rects = []
        for m in mons:
            mode = glfw.get_video_mode(m)
            mx, my = glfw.get_monitor_pos(m)
            rects.append((mx, my, mode.size.width, mode.size.height))
        ux, uy = min(r[0] for r in rects), min(r[1] for r in rects)
        uw = max(r[0] + r[2] for r in rects) - ux
        uh = max(r[1] + r[3] for r in rects) - uy
        glfw.window_hint(glfw.DECORATED, False)
        glfw.window_hint(glfw.VISIBLE, False)
        if hasattr(glfw, "POSITION_X"):
            glfw.window_hint(glfw.POSITION_X, ux)
            glfw.window_hint(glfw.POSITION_Y, uy)
        win = glfw.create_window(uw, uh, "Catacomb", None, None)
        glfw.window_hint(glfw.DECORATED, True)
        glfw.window_hint(glfw.VISIBLE, True)
        if hasattr(glfw, "POSITION_X"):
            glfw.window_hint(glfw.POSITION_X, glfw.ANY_POSITION)
            glfw.window_hint(glfw.POSITION_Y, glfw.ANY_POSITION)
        if not win:
            return None, None
        glfw.set_window_pos(win, ux, uy)
        glfw.show_window(win)
        for _ in range(5):
            glfw.poll_events()
            glfw.set_window_pos(win, ux, uy)
            glfw.set_window_size(win, uw, uh)
            time.sleep(0.05)
        glfw.poll_events()
        pos, size = glfw.get_window_pos(win), glfw.get_window_size(win)
        print(f"span window: wanted {ux},{uy} {uw}x{uh}, got {pos} {size}", flush=True)
        if abs(pos[0] - ux) > 2 or abs(pos[1] - uy) > 2 or abs(size[0] - uw) > 2 or abs(size[1] - uh) > 2:
            glfw.destroy_window(win)
            return None, None
        # GL viewports (origin bottom-left of the window) for each screen
        vps = [(r[0] - ux, uh - (r[1] - uy) - r[3], r[2], r[3]) for r in rects]
        return win, vps

    span_vps = None
    out_win = None
    if (not windowed and out_mon is not None and ctl_mon is not None
            and cfg.get("one_window", False) and cfg.get("fullscreen_method") != "direct"):
        out_win, span_vps = make_span([out_mon, ctl_mon])
        if out_win is None:
            print("span window refused by the desktop, using two windows", flush=True)
    if out_win is None:
        out_win = make("Catacomb output", out_mon)
    if not out_win:
        raise SystemExit("could not open the output window")
    ctl_win = None
    if span_vps is None:
        ctl_win = make("Catacomb control", ctl_mon, out_win) if (ctl_mon is not None or windowed) else None
    if windowed and ctl_win is None and span_vps is None:
        ctl_win = make("Catacomb control", None, out_win)
    try:                       # taskbar / window icon: the Catacomb eye
        from PIL import Image
        icon = Image.open(os.path.join(HERE, "assets", "icon.png")).convert("RGBA").resize((128, 128))
        for w in (out_win, ctl_win):
            if w:
                glfw.set_window_icon(w, 1, [icon])
    except Exception as e:
        print("window icon not set:", e, flush=True)
    glfw.make_context_current(out_win)
    glfw.swap_interval(1)
    try:
        platform = {glfw.PLATFORM_X11: "x11", glfw.PLATFORM_WAYLAND: "wayland"}.get(glfw.get_platform(), "other")
    except AttributeError:
        platform = "unknown"
    print("window system:", platform, flush=True)
    ctx = moderngl.create_context()
    print("GL:", ctx.info["GL_RENDERER"], ctx.info["GL_VERSION"], flush=True)
    # Splash picture on every screen while the cameras and effects start up
    splash_tex, splashes = None, {}
    try:
        splash_tex = load_splash(ctx, cfg)
        if splash_tex is not None:
            for key, win in (("out", out_win), ("ctl", ctl_win)):
                if not win:
                    continue
                glfw.make_context_current(win)
                splashes[key] = SplashDrawer(ctx, splash_tex)
                size = glfw.get_framebuffer_size(win)
                for _ in range(2):        # fill both buffers, so a late swap can't show black
                    if span_vps:
                        for vp in span_vps:
                            splashes[key].draw(size, 1.0, vp)
                    else:
                        splashes[key].draw(size)
                    glfw.swap_buffers(win)
            glfw.make_context_current(out_win)
            glfw.poll_events()
    except Exception as e:
        print("splash failed, starting without it:", e, flush=True)
        splashes = {}
        glfw.make_context_current(out_win)
    t_splash = time.monotonic()
    app = App(ctx, cfg)
    out_blit = Blitter(ctx, app.engine.out_tex)
    ctl_blit_single = Blitter(ctx, app.engine.ctrl_tex)
    ctl_blit = None
    if ctl_win:
        # The control window's GL context shares textures and programs with the output
        # window. Its vertex array is created while its own context is current, and
        # only used while it is current, so no second moderngl context is needed.
        try:
            glfw.make_context_current(ctl_win)
            glfw.swap_interval(0)
            ctl_blit = Blitter(ctx, app.engine.ctrl_tex)
        except Exception as e:
            print("control screen failed, continuing on one screen:", e, flush=True)
            glfw.destroy_window(ctl_win)
            ctl_win = None
        glfw.make_context_current(out_win)
    for win in (out_win, ctl_win):
        if win:
            if not windowed:
                glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_HIDDEN)
            glfw.set_key_callback(win, lambda w, k, sc, act, mods: act in (glfw.PRESS, glfw.REPEAT) and app.on_window_key(k, mods))
    glfw.focus_window(out_win)
    if app.ctrl and app.ctrl.keys.active:
        print("keyboard: reading", len(app.ctrl.keys.files), "input device(s) directly", flush=True)
    if ctl_win is None and span_vps is None:
        app.flash("one screen found: press H to switch views")
        app.single_view = "control" if cfg.get("single_screen_start", "control") == "control" else "output"

    gl_flush = _gl_flush(ctx) if cfg.get("control_sync", "flush") == "flush" else ctx.finish
    ctl_interval = 1.0 / max(1.0, float(cfg.get("control_fps", 60 if span_vps else 30)))
    last_ctl = 0.0
    last = time.monotonic()
    stop_at = last + float(os.environ.get("VSYNTH_TEST_SECONDS", "inf"))
    frame = 0
    fps_t, fps_n = last, 0
    cpu_ms, log_t, log_frames = 0.0, last, 0
    swap_ms, gpu_probe = 0.0, 0.0
    cam_ids = [0, 0]
    stage_ms = {}
    # The splash lasts splash_time seconds in all (loading included), the last splash_fade
    # of them fading into the synth
    splash_fade = max(0.05, float(cfg.get("splash_fade", 1.5)))
    splash_hold = max(0.0, float(cfg.get("splash_time", 8.0)) - splash_fade - (time.monotonic() - t_splash))
    splash_start = time.monotonic()

    def splash_alpha(now):
        if not splashes:
            return 0.0
        t = now - splash_start - splash_hold
        if t <= 0:
            return 1.0
        a = 1.0 - t / splash_fade
        return a * a * (3 - 2 * a) if a > 0 else 0.0

    while not app.quit and not glfw.window_should_close(out_win):
        now = time.monotonic()
        s_alpha = splash_alpha(now)
        if splashes and s_alpha <= 0.0:
            splashes = {}             # finished: stop drawing it
            splash_tex.release()
        if now > stop_at:
            print(f"test run done, {app.fps:.1f} fps, scene {app.scene}", flush=True)
            break
        dt = min(max(now - last, 1e-4), 0.1)
        last = now
        glfw.poll_events()
        t_cpu = time.monotonic()
        profiling = now - log_t >= 9.0 and not stage_ms    # time each GPU stage of one frame
        covered = s_alpha >= 1.0      # splash fully on top: give its animation the whole GPU
        if covered:
            profiling = False
            if app.ctrl:
                app.ctrl.poll()       # keys and MIDI still work (Esc quits)
        else:
            if profiling:
                app.engine.start_profile()
            app.step(dt)
            app.ui.submit(app.ui_state())     # the UI thread redraws right away if anything changed
        cpu_ms += (time.monotonic() - t_cpu) * 1000
        if now - log_t >= 9.9 and not gpu_probe:    # once per log line: time one frame on the GPU
            t_g = time.monotonic(); ctx.finish(); gpu_probe = (time.monotonic() - t_g) * 1000

        do_ctl = now - last_ctl >= ctl_interval * 0.9
        if do_ctl:
            last_ctl = now
        if (do_ctl or app.single_view == "control") and not covered:
            app.control_frame()
        if profiling:
            stage_ms = app.engine.end_profile()
        size = glfw.get_framebuffer_size(out_win)
        if span_vps:                          # one window over both screens, one swap
            if app.single_view == "control":
                ctl_blit_single.draw(size, viewport=span_vps[0])
            else:
                out_blit.draw(size, viewport=span_vps[0])
            ctl_blit_single.draw(size, viewport=span_vps[1])
        elif app.single_view == "control":   # H shows the control screen on the output screen
            ctl_blit_single.draw(size)
        else:
            out_blit.draw(size)
        if s_alpha > 0.0 and "out" in splashes:
            if span_vps:
                for vp in span_vps:
                    splashes["out"].draw(size, s_alpha, vp, now - t_splash)
            else:
                splashes["out"].draw(size, s_alpha, t=now - t_splash)
        if ctl_win and (do_ctl or s_alpha > 0.0):
            gl_flush()
            try:
                glfw.make_context_current(ctl_win)
                ctl_size = glfw.get_framebuffer_size(ctl_win)
                ctl_blit.draw(ctl_size)
                if s_alpha > 0.0 and "ctl" in splashes:
                    splashes["ctl"].draw(ctl_size, s_alpha, t=now - t_splash)
                glfw.swap_buffers(ctl_win)
            except Exception as e:
                print("control screen error, switching to one screen:", e, flush=True)
                glfw.destroy_window(ctl_win)
                ctl_win = None
            glfw.make_context_current(out_win)
        t_sw = time.monotonic()
        glfw.swap_buffers(out_win)
        swap_ms += (time.monotonic() - t_sw) * 1000
        frame += 1
        fps_n += 1
        if now - fps_t >= 1.0:
            app.fps = fps_n / (now - fps_t)
            fps_t, fps_n = now, 0
        if now - log_t >= 10.0:     # performance line in the log, for tuning on the Pi
            n = frame - log_frames
            cams = []
            for i, src in enumerate(app.sources):
                if src is not None:
                    cams.append(f"{src.label} {(src.frame_id - cam_ids[i]) / (now - log_t):.0f} fps")
                    cam_ids[i] = src.frame_id
            ui_ms = app.ui.busy_ms(now - log_t)
            print(f"perf: output {n / (now - log_t):.1f} fps, cpu {cpu_ms / max(n, 1):.1f} ms/frame, "
                  f"gpu {gpu_probe:.1f} ms, swap {swap_ms / max(n, 1):.1f} ms, ui {ui_ms:.0f} ms/s, "
                  f"render {app.engine.size[0]}x{app.engine.size[1]}, " + ", ".join(cams), flush=True)
            if stage_ms:
                print("perf stages (GPU ms): " + ", ".join(f"{k} {v:.1f}" for k, v in stage_ms.items()), flush=True)
            cpu_ms, log_t, log_frames = 0.0, now, frame
            swap_ms, gpu_probe = 0.0, 0.0
            stage_ms = {}
    glfw.terminate()


def run_headless(cfg, frames, out_dir):
    """Render without a display (for testing): saves output and control-screen PNGs."""
    from PIL import Image
    ctx = moderngl.create_standalone_context(backend="egl")
    cfg = dict(cfg, input_a=cfg.get("input_a", "test"), input_b=cfg.get("input_b", "test2"))
    app = App(ctx, cfg, headless=True)
    time.sleep(0.3)
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.monotonic()
    for i in range(frames):
        app.step(1 / 60)
    ctx.finish()
    app.fps = frames / (time.monotonic() - t0)
    app.ui.submit(app.ui_state())
    img = app.ui.draw(app.ui.state)
    app.engine.update_ui(img)
    app.engine.render_control(app.layout)
    Image.fromarray(app.engine.read_rgb(app.engine.out_tex)).save(os.path.join(out_dir, "output.png"))
    Image.fromarray(app.engine.read_rgb(app.engine.ctrl_tex)).save(os.path.join(out_dir, "control.png"))
    print(f"rendered {frames} frames at {app.fps:.1f} fps -> {out_dir}")
    return app


def main(argv=None):
    ap = argparse.ArgumentParser(prog="catacomb")
    ap.add_argument("--config")
    ap.add_argument("--windowed", action="store_true", help="normal windows instead of fullscreen (desktop testing)")
    ap.add_argument("--headless", type=int, metavar="FRAMES", help="render FRAMES frames with no display and save PNGs")
    ap.add_argument("--scene", type=int, help="load this scene at start")
    ap.add_argument("--out", default="catacomb-render")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    if a.scene:
        cfg["start_scene"] = a.scene
    if a.headless:
        run_headless(cfg, a.headless, a.out)
    else:
        run_windowed(cfg, a.windowed)


if __name__ == "__main__":
    main(sys.argv[1:])
