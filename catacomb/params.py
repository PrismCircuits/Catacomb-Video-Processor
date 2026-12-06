"""Parameter bank.

Every control in the synth is a Param. MIDI CCs, the mod matrix, OSC and
sequencer locks all work in normalized space (0..1), so one depth means the
same amount of movement on any destination. Scenes store real units.
"""
import math
from dataclasses import dataclass, field

LFO_SHAPES = ["sine", "tri", "saw", "ramp", "square", "s&h", "smooth"]
DIV_NAMES = ["1/16", "1/8", "1/4", "1/2", "1", "2", "4", "8"]  # bars
OSC_SHAPES = ["lines", "rings", "spiral", "grid", "noise"]
COMBINE = ["mix", "ring", "diff", "max", "wrap"]
SOURCES = ["cam A", "cam B", "osc", "feedback", "black"]
MIX_MODES = ["crossfade", "add", "multiply", "screen", "lighten", "darken",
             "difference", "subtract", "luma key", "chroma key", "cross key",
             "hue split", "chan swap", "brightest", "darkest"]
XKEY_METRIC = ["hue", "chroma", "rgb"]
SWAPS = ["rgb", "rbg", "grb", "gbr", "brg", "bgr"]
FB_MODES = ["mix", "add", "lighten", "difference"]
MIRRORS = ["off", "horiz", "vert", "quad"]
CAM_MIRRORS = ["off", "left-right", "top-bottom", "both"]
MIRROR_STYLES = ["reflect", "copy"]   # reflect = seamless (flipped), copy = the same image repeated
WEB_SIG = ["luma", "red", "green", "blue", "hue", "sat"]
WEB_SOURCES = ["oscA", "oscB", "camA", "camB", "fb"]
WEB_DESTS = ["oscA_freq", "oscA_phase", "oscB_freq", "oscB_phase",
             "camA_disp", "camA_hue", "camB_disp", "camB_hue",
             "key_tol", "fb_zoom", "fb_rot"]
MOD_SOURCES = ["off", "lfo1", "lfo2", "lfo3", "lfo4", "env", "random", "seq step",
               "macro1", "macro2", "macro3", "macro4",
               "camA bright", "camA motion", "camA hue",
               "camB bright", "camB motion", "camB hue"]
N_MOD_SLOTS = 8
N_STEPS = 16


@dataclass
class Param:
    name: str
    lo: float
    hi: float
    default: float
    integer: bool = False
    curve: str = "lin"          # "lin" or "exp" (exp needs lo > 0)
    group: str = ""
    labels: list = field(default_factory=list)  # names for integer choices
    modulatable: bool = True
    neutral: float = None       # "no change" value that zeroing uses instead of 0 (e.g. gain 1)

    def zero_value(self):
        return 0.0 if self.neutral is None else self.neutral

    def to_norm(self, v):
        v = min(max(float(v), self.lo), self.hi)
        if self.curve == "exp":
            return math.log(v / self.lo) / math.log(self.hi / self.lo)
        return (v - self.lo) / (self.hi - self.lo)

    def from_norm(self, n):
        n = min(max(n, 0.0), 1.0)
        if self.curve == "exp":
            v = self.lo * (self.hi / self.lo) ** n
        else:
            v = self.lo + n * (self.hi - self.lo)
        return float(round(v)) if self.integer else v

    def fmt(self, v):
        if self.labels:
            i = int(round(v))
            return self.labels[i] if 0 <= i < len(self.labels) else str(i)
        if self.integer:
            return str(int(v))
        a = abs(v)
        return f"{v:.3f}" if a < 10 else f"{v:.1f}"


# Pages shown on the control screen, in order. Each page maps to a MIDI channel
# (see midimap.py) so the CC layout stays predictable.
PAGES = []


def _defs():
    P = Param
    d = []

    def page(name):
        PAGES.append(name)
        return name

    for o, f, r, s, shape in (("a", 8.0, 0.0, 0.25, 0), ("b", 3.0, 0.25, -0.1, 1)):
        g = page(f"osc {o.upper()}")
        n = f"osc{o}"
        d += [
            P(f"{n}_freq", 0.25, 120.0, f, curve="exp", group=g),
            P(f"{n}_vfreq", 0.0, 4.0, 1.0, group=g),       # vertical freq ratio (grid/aspect)
            P(f"{n}_speed", -4.0, 4.0, s, group=g),        # cycles per second
            P(f"{n}_phase", 0.0, 1.0, 0.0, group=g),
            P(f"{n}_rot", 0.0, 1.0, r, group=g),           # turns
            P(f"{n}_shape", 0, 4, shape, integer=True, group=g, labels=OSC_SHAPES),
            P(f"{n}_pw", 0.05, 0.95, 0.5, group=g),        # pulse width
            P(f"{n}_sharp", 0.0, 1.0, 0.0, group=g),       # sine -> square
            P(f"{n}_fold", 0.0, 1.0, 0.0, group=g),        # wave folder
            P(f"{n}_lpf", 0.0, 1.0, 0.0, group=g),         # soften edges
            P(f"{n}_hpf", 0.0, 1.0, 0.0, group=g),         # outlines only
            P(f"{n}_quant", 0, 16, 0, integer=True, group=g),
            P(f"{n}_fm", 0.0, 4.0, 0.0, group=g),          # cross-FM from the other osc
            P(f"{n}_level", 0.0, 1.0, 1.0, group=g),
        ]
    g = page("osc mix + color")
    d += [
        P("oscb_sync", 0, 1, 0, integer=True, group=g, labels=["off", "on"]),  # B hard-synced to A
        P("osc_combine", 0, 4, 0, integer=True, group=g, labels=COMBINE),
        P("osc_balance", 0.0, 1.0, 0.5, group=g),
        P("color_hue", 0.0, 1.0, 0.0, group=g),
        P("color_spread", 0.0, 2.0, 0.6, group=g),
        P("color_sat", 0.0, 1.0, 0.8, group=g),
        P("color_steps", 0, 16, 0, integer=True, group=g),
        P("color_b_offset", 0.0, 1.0, 0.5, group=g),     # osc B's colour, as a hue shift from A
    ]
    g = page("mixer")
    d += [
        P("mix_a_src", 0, 4, 0, integer=True, group=g, labels=SOURCES),
        P("mix_b_src", 0, 4, 2, integer=True, group=g, labels=SOURCES),
        P("mix_under", 0, 4, 3, integer=True, group=g, labels=SOURCES),
        P("mix_mode", 0, 14, 0, integer=True, group=g, labels=MIX_MODES),
        P("mix_xfade", 0.0, 1.0, 0.5, group=g),
        P("key_thresh", 0.0, 1.0, 0.5, group=g),
        P("key_soft", 0.001, 0.5, 0.05, group=g),
        P("key_invert", 0, 1, 0, integer=True, group=g, labels=["off", "on"]),
        P("key_hue", 0.0, 1.0, 0.33, group=g),          # chroma key colour / hue split centre
        P("key_tol", 0.0, 1.0, 0.15, group=g),          # chroma/cross key tolerance, hue split width
        P("xkey_metric", 0, 2, 0, integer=True, group=g, labels=XKEY_METRIC),
    ]
    for s, label in (("sa", "strip cam A"), ("sb", "strip cam B"), ("sf", "strip feedback")):
        g = page(label)
        d += [
            P(f"{s}_detail", -1.0, 1.0, 0.0, group=g),     # blur <- 0 -> sharpen
            P(f"{s}_edge", 0.0, 1.0, 0.0, group=g),
            P(f"{s}_bright", -0.5, 0.5, 0.0, group=g),
            P(f"{s}_contrast", 0.25, 3.0, 1.0, neutral=1.0, curve="exp", group=g),
            P(f"{s}_gamma", 0.3, 3.0, 1.0, neutral=1.0, curve="exp", group=g),
            P(f"{s}_sat", 0.0, 2.0, 1.0, neutral=1.0, group=g),
            P(f"{s}_hue", -0.5, 0.5, 0.0, group=g),
            P(f"{s}_red", 0.0, 2.0, 1.0, neutral=1.0, group=g),
            P(f"{s}_green", 0.0, 2.0, 1.0, neutral=1.0, group=g),
            P(f"{s}_blue", 0.0, 2.0, 1.0, neutral=1.0, group=g),
            P(f"{s}_swap", 0, 5, 0, integer=True, group=g, labels=SWAPS),
            P(f"{s}_solar", 0.0, 1.0, 0.0, group=g),
            P(f"{s}_invert", 0.0, 1.0, 0.0, group=g),
            P(f"{s}_quant", 0, 16, 0, integer=True, group=g),
            P(f"{s}_tear", 0.0, 1.0, 0.0, group=g),
            P(f"{s}_block", 0.0, 1.0, 0.0, group=g),
            P(f"{s}_rgbshift", 0.0, 1.0, 0.0, group=g),
            P(f"{s}_drop", 0.0, 1.0, 0.0, group=g),
            P(f"{s}_crush", 0.0, 1.0, 0.0, group=g),
            P(f"{s}_disp", 0.0, 1.0, 0.25, group=g),       # depth of web displacement
        ]
        if s != "sf":
            d.append(P(f"{s}_freeze", 0, 1, 0, integer=True, group=g, labels=["off", "on"],
                       modulatable=False))
    g = page("feedback")
    d += [
        P("fb_amount", 0.0, 1.0, 0.7, group=g),
        P("fb_mode", 0, 3, 0, integer=True, group=g, labels=FB_MODES),
        P("fb_key", 0.0, 1.0, 0.0, group=g),
        P("fb_zoom", 0.9, 1.1, 1.01, neutral=1.0, group=g),
        P("fb_rot", -0.1, 0.1, 0.004, group=g),
        P("fb_x", -0.02, 0.02, 0.0, group=g),
        P("fb_y", -0.02, 0.02, 0.0, group=g),
        P("fb_hue", -0.1, 0.1, 0.005, group=g),
        P("fb_decay", 0.8, 1.02, 0.97, group=g),
        P("fb_displace", 0.0, 0.05, 0.0, group=g),
        P("fb_wrap", 0, 1, 0, integer=True, group=g, labels=["black", "mirror"]),
    ]
    g = page("output")
    d += [
        P("out_mirror", 0, 3, 0, integer=True, group=g, labels=MIRRORS),
        P("out_kaleido", 0, 16, 0, integer=True, group=g),
        P("out_bright", -0.5, 0.5, 0.0, group=g),
        P("out_contrast", 0.25, 3.0, 1.0, curve="exp", neutral=1.0, group=g),
        P("out_sat", 0.0, 2.0, 1.0, neutral=1.0, group=g),
        P("out_invert", 0.0, 1.0, 0.0, group=g),
        P("out_posterize", 0, 16, 0, integer=True, group=g),
        P("out_fade", 0.0, 1.0, 1.0, neutral=1.0, group=g),          # master fade to black
        P("out_black", 0, 1, 0, integer=True, group=g, labels=["off", "on"]),  # fade-to-black button
        P("out_black_time", 0.0, 10.0, 2.0, group=g),  # seconds to fade out, and back in
    ]
    for i in range(1, 5):
        g = page(f"lfo {i}")
        d += [
            P(f"lfo{i}_rate", 0.01, 20.0, [0.1, 0.23, 0.05, 1.0][i - 1], curve="exp", group=g),
            P(f"lfo{i}_shape", 0, 6, 0, integer=True, group=g, labels=LFO_SHAPES),
            P(f"lfo{i}_sync", 0, 1, 0, integer=True, group=g, labels=["free", "clock"]),
            P(f"lfo{i}_div", 0, 7, 4, integer=True, group=g, labels=DIV_NAMES),
            P(f"lfo{i}_phase", 0.0, 1.0, 0.0, group=g),
        ]
    g = page("env + clock + seq")
    d += [
        P("env_attack", 0.001, 4.0, 0.01, curve="exp", group=g),
        P("env_decay", 0.01, 8.0, 0.6, curve="exp", group=g),
        P("bpm", 30.0, 240.0, 120.0, group=g),
        P("seq_on", 0, 1, 0, integer=True, group=g, labels=["off", "on"], modulatable=False),
        P("seq_len", 1, N_STEPS, 16, integer=True, group=g),
        P("seq_div", 0, 7, 2, integer=True, group=g, labels=DIV_NAMES),
    ]
    g = page("macros")
    for i in range(1, 5):
        d.append(P(f"macro{i}", 0.0, 1.0, 0.0, group=g))
    g = page("mod matrix")
    for i in range(1, N_MOD_SLOTS + 1):
        d += [
            P(f"mod{i}_src", 0, len(MOD_SOURCES) - 1, 0, integer=True, group=g,
              labels=MOD_SOURCES, modulatable=False),
            P(f"mod{i}_dst", 0, 1, 0, integer=True, group=g, modulatable=False),  # range set below
            P(f"mod{i}_depth", -1.0, 1.0, 0.0, group=g),
        ]
    g = page("web sources")
    for s, sig in zip(WEB_SOURCES, (0, 0, 0, 0, 0)):
        d.append(P(f"web_{s}_sig", 0, len(WEB_SIG) - 1, sig, integer=True, group=g,
                   labels=WEB_SIG, modulatable=False))
    g = page("web patch")
    for dst in WEB_DESTS:
        for s in WEB_SOURCES:
            d.append(P(f"web_{s}_to_{dst}", -1.0, 1.0, 0.0, group=g))
    # Added in 0.1.37: camera position, zoom and mirroring. Kept at the end of the list so saved
    # scenes and mod matrix routings keep pointing at the same parameters; the strip pages
    # show them first (see ParamBank).
    for s, label in (("sa", "strip cam A"), ("sb", "strip cam B")):
        d += [
            P(f"{s}_x", -1.0, 1.0, 0.0, group=label),
            P(f"{s}_y", -1.0, 1.0, 0.0, group=label),
            P(f"{s}_zoom", 0.25, 4.0, 1.0, curve="exp", neutral=1.0, group=label),
            P(f"{s}_mirror", 0, 3, 0, integer=True, group=label, labels=CAM_MIRRORS),
            P(f"{s}_mirstyle", 0, 1, 0, integer=True, group=label, labels=MIRROR_STYLES),
        ]
    return d


CAM_GEOMETRY = ("x", "y", "zoom", "mirror", "mirstyle")


class ParamBank:
    def __init__(self):
        PAGES.clear()
        defs = _defs()
        self.defs = {p.name: p for p in defs}
        self.order = [p.name for p in defs]
        self.pages = list(PAGES)
        self.by_page = {pg: [p.name for p in defs if p.group == pg] for pg in self.pages}
        for pre, pg in (("sa", "strip cam A"), ("sb", "strip cam B")):   # position rows first
            first = [f"{pre}_{k}" for k in CAM_GEOMETRY]
            self.by_page[pg] = first + [n for n in self.by_page[pg] if n not in first]
        # mod matrix destinations: every modulatable parameter
        self.mod_dests = ["(none)"] + [p.name for p in defs if p.modulatable]
        for i in range(1, N_MOD_SLOTS + 1):
            p = self.defs[f"mod{i}_dst"]
            p.hi = len(self.mod_dests) - 1
            p.labels = self.mod_dests
        self.base = {n: p.to_norm(p.default) for n, p in self.defs.items()}
        self.locks = {}   # name -> normalized (sequencer step)
        self.mod = {}     # name -> normalized offset (mod matrix)
        self.values = {}
        self.compute()

    def __contains__(self, n):
        return n in self.defs

    def __getitem__(self, n):
        return self.values[n]

    def set_norm(self, name, n):
        if name in self.defs:
            self.base[name] = min(max(float(n), 0.0), 1.0)

    def set_real(self, name, v):
        if name in self.defs:
            self.base[name] = self.defs[name].to_norm(v)

    def nudge(self, name, steps, coarse=False):
        p = self.defs[name]
        if p.integer:
            self.set_real(name, self.real_base(name) + steps)
        else:
            self.set_norm(name, self.base[name] + steps * (0.02 if coarse else 0.004))

    def real_base(self, name):
        return self.defs[name].from_norm(self.base[name])

    def compute(self):
        v = {}
        for n, p in self.defs.items():
            norm = self.locks.get(n, self.base[n]) + self.mod.get(n, 0.0)
            v[n] = p.from_norm(norm)
        self.values = v
        return v

    def snapshot(self):
        return {n: round(self.real_base(n), 6) for n in self.order}

    def load(self, d):
        for n, v in d.items():
            self.set_real(n, v)

    def reset(self, names=None):
        for n in names or self.order:
            self.base[n] = self.defs[n].to_norm(self.defs[n].default)
