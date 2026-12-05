"""Control screen drawn with Pillow in a background thread.

The GPU draws the live previews (see CONTROL in shaders.py); this module draws
the text, bars and boxes on a transparent RGBA image laid over them.
"""
import threading
import time

from PIL import Image, ImageDraw, ImageFont

from . import __version__
from .params import MOD_SOURCES, N_STEPS

W, H = 1280, 720
BG = (16, 17, 20, 255)
PANEL = (26, 28, 33, 255)
INK = (232, 232, 236, 255)
DIM = (140, 144, 152, 255)
ACCENT = (90, 170, 255, 255)
MODC = (255, 170, 60, 255)
LOCKC = (120, 220, 140, 255)
WARN = (255, 110, 90, 255)

# preview rectangles in image pixels (x0, y0, x1, y1), y down
RECTS = {
    "out": (16, 16, 624, 358),
    "osc": (640, 16, 952, 191),
    "ca": (960, 16, 1264, 191),
    "cb": (640, 199, 952, 358),
    "fb": (960, 199, 1264, 358),
}
LABELS = {"out": "OUTPUT", "osc": "OSCILLATORS", "ca": "CAM A", "cb": "CAM B", "fb": "FEEDBACK"}


def gl_layout():
    """RECTS converted to GL space (0..1, y up) for the CONTROL shader."""
    out = {}
    for k, (x0, y0, x1, y1) in RECTS.items():
        out[k] = (x0 / W, 1 - y1 / H, x1 / W, 1 - y0 / H)
    return out


def _font(size, bold=False):
    names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for n in names:
        for d in ("/usr/share/fonts/truetype/dejavu/", ""):
            try:
                return ImageFont.truetype(d + n, size)
            except OSError:
                pass
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


# Panels are redrawn separately, only when what they show changes, and only the changed
# rectangle is uploaded to the GPU. (x0, y0, x1, y1), y down; they must not overlap.
PANELS = {
    "top": (0, 0, W, 372),
    "params": (0, 372, 890, H),
    "status": (890, 372, W, H),
}
PANEL_KEYS = {
    "top": ("sources",),
    "params": ("pages", "page", "rows", "row", "scroll", "lock_edit", "edit_step", "learn"),
    "status": ("scene", "fps", "bpm", "ext_clock", "midi", "meters", "seq_on", "seq_len",
               "seq_index", "edit_step", "lock_edit", "step_locks", "flash"),
}
# how often things that move on their own (meters, modulated values) are repainted
LIVE_INTERVAL = {"status": 1 / 20, "params": 1 / 15}


def _freeze(v):
    if isinstance(v, (list, tuple)):
        return tuple(_freeze(x) for x in v)
    if isinstance(v, dict):
        return tuple(sorted((k, _freeze(x)) for k, x in v.items()))
    return v


def _sigs(st, panel):
    """(user, live): user changes (key presses, MIDI) redraw at once; live-only changes
    (LFO meters, modulated values) are redrawn at most LIVE_INTERVAL apart."""
    if panel == "params":
        rows = st["rows"]
        user = (_freeze([st[k] for k in PANEL_KEYS[panel] if k != "rows"]),
                tuple((r[0], round(r[2] * 440), r[5], r[6], r[8]) for r in rows))
        live = tuple((round(r[3] * 220), r[4], r[7]) for r in rows)
        return user, live
    if panel == "status":
        user = _freeze([st[k] for k in ("scene", "flash", "seq_on", "seq_len", "lock_edit",
                                         "edit_step", "step_locks", "midi", "ext_clock", "black")])
        live = (round(st["fps"]), round(st["bpm"], 1), st["seq_index"],
                tuple(round(v * 200) for _, v, _ in st["meters"]))
        return user, live
    return _freeze([st[k] for k in PANEL_KEYS[panel]]), None


class ControlUI:
    def __init__(self):
        self.f = _font(14)
        self.fb = _font(14, True)
        self.fs = _font(12)
        self.fl = _font(18, True)
        self.state = None
        self.canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.canvas)
        self.drawn = {}            # panel -> (user, live) signatures last drawn
        self.live_t = {}
        self.pending = {}          # panel -> (rect, bytes) waiting for upload
        self._cv = threading.Condition()
        self.running = True
        self._busy = 0.0
        threading.Thread(target=self._loop, daemon=True).start()

    def submit(self, state):
        with self._cv:
            self.state = state
            self._cv.notify()

    def busy_ms(self, seconds):
        """Milliseconds per second the drawing thread spent drawing (then resets)."""
        b, self._busy = self._busy, 0.0
        return b * 1000 / max(seconds, 1e-3)

    def take(self):
        """Changed regions since last call: list of ((x, y, w, h), rgba bytes), y down."""
        with self._cv:
            out, self.pending = list(self.pending.values()), {}
        return out

    def _loop(self):
        while self.running:
            with self._cv:
                self._cv.wait(0.1)
                st = self.state
                self.state = None
            if st is None:
                continue
            t0 = time.monotonic()
            done = self.update(st)
            self._busy += time.monotonic() - t0
            for panel, rect in done:
                with self._cv:
                    self.pending[panel] = rect

    def update(self, st, force=False):
        """Redraw panels whose content changed; returns [(panel, (rect, bytes))]."""
        out = []
        now = time.monotonic()
        for panel in PANELS:
            user, live = _sigs(st, panel)
            old = self.drawn.get(panel)
            if not force and old is not None:
                if old == (user, live):
                    continue
                if old[0] == user:
                    # only moving values changed: repaint just those bits (no full redraw)
                    if now - self.live_t.get(panel, 0.0) < LIVE_INTERVAL.get(panel, 0.1):
                        continue
                    self.live_t[panel] = now
                    self.drawn[panel] = (user, live)
                    x0, y0, x1, y1 = getattr(self, "live_" + panel)(self.d, st)
                    data = self.canvas.crop((x0, y0, x1, y1)).tobytes()
                    out.append((panel + "_live", ((x0, y0, x1 - x0, y1 - y0), data)))
                    continue
            self.live_t[panel] = now
            self.drawn[panel] = (user, live)
            x0, y0, x1, y1 = PANELS[panel]
            self.d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=(0, 0, 0, 0) if panel == "top" else BG)
            getattr(self, "draw_" + panel)(self.d, st)
            data = self.canvas.crop((x0, y0, x1, y1)).tobytes()
            out.append((panel, ((x0, y0, x1 - x0, y1 - y0), data)))
        return out

    def draw(self, st):
        """Whole screen as RGBA bytes (used for screenshots/tests)."""
        self.update(st, force=True)
        return self.canvas.tobytes()

    # ------------------------------------------------------------ drawing
    @staticmethod
    def fit(d, txt, font, width):
        if d.textlength(txt, font=font) <= width:
            return txt
        if width < 12:
            return ""
        while txt and d.textlength(txt + "…", font=font) > width:
            txt = txt[:-1]
        return txt + "…"

    def draw_top(self, d, st):
        # frame around previews
        for k, (x0, y0, x1, y1) in RECTS.items():
            d.rectangle((x0 - 1, y0 - 1, x1, y1), outline=(60, 63, 70, 255))
            tw = d.textlength(LABELS[k], font=self.fs)
            d.rectangle((x0, y0, x0 + tw + 10, y0 + 18), fill=(0, 0, 0, 170))
            d.text((x0 + 5, y0 + 2), LABELS[k], font=self.fs, fill=INK)
        src = st["sources"]
        for k, i in (("ca", 0), ("cb", 1)):
            x0, y0, x1, y1 = RECTS[k]
            s = src[i]
            txt = f"{s[0]}  {s[1]}" + ("  FROZEN" if s[2] else "")
            tw = d.textlength(txt, font=self.fs)
            d.rectangle((x0, y1 - 18, x0 + tw + 10, y1), fill=(0, 0, 0, 170))
            d.text((x0 + 5, y1 - 16), txt, font=self.fs, fill=WARN if s[2] else DIM)

    def draw_params(self, d, st):
        # page list
        y = 382
        for i, pg in enumerate(st["pages"]):
            sel = i == st["page"]
            if sel:
                d.rectangle((8, y - 2, 208, y + 16), fill=PANEL)
                d.rectangle((8, y - 2, 11, y + 16), fill=ACCENT)
            d.text((18, y), pg, font=self.fb if sel else self.f, fill=INK if sel else DIM)
            y += 18

        # parameter rows
        rows = st["rows"]
        x0 = 228
        top = st["scroll"]
        y = 382
        title = st["pages"][st["page"]].upper()
        d.text((x0, y), title, font=self.fl, fill=INK)
        tx = x0 + int(d.textlength(title, font=self.fl)) + 12
        if len(rows) > 15:      # which rows are shown, with arrows for more above / below
            more = ("▲ " if top > 0 else "") + f"{top + 1}-{min(len(rows), top + 15)} of {len(rows)}" \
                + (" ▼" if top + 15 < len(rows) else "")
            d.text((tx, y + 5), more, font=self.fs, fill=DIM)
            tx += int(d.textlength(more, font=self.fs)) + 16
        mode = []
        if st["lock_edit"]:
            mode.append(f"LOCK EDIT step {st['edit_step'] + 1}")
        if st["learn"]:
            mode.append(st["learn"])
        if mode:
            d.text((max(tx, x0 + 260), y + 3), self.fit(d, "   ".join(mode), self.fb, 880 - max(tx, x0 + 260)),
                   font=self.fb, fill=LOCKC if st["lock_edit"] else MODC)
        y += 28
        for idx in range(top, min(len(rows), top + 15)):
            name, label, base_n, final_n, vtxt, cc, locked, modded, tags = rows[idx]
            sel = idx == st["row"]
            if sel:
                d.rectangle((x0 - 6, y - 2, 880, y + 18), fill=PANEL)
            lf = self.fb if sel else self.f
            d.text((x0, y), label, font=lf, fill=INK if sel else DIM)
            bx, bw = x0 + 205, 175
            if tags:     # what modulates this parameter, e.g. LF1/ENV, right after its name
                tx = x0 + int(d.textlength(label, font=lf)) + 7
                d.text((tx, y + 1), self.fit(d, tags, self.fs, bx - 8 - tx), font=self.fs, fill=MODC)
            self.row_value(d, y, rows[idx])
            d.text((x0 + 580, y + 1), cc, font=self.fs, fill=DIM)
            y += 21

    PX0 = 228
    BX, BW = PX0 + 205, 175

    def row_value(self, d, y, row):
        name, label, base_n, final_n, vtxt, cc, locked, modded, tags = row
        bx, bw = self.BX, self.BW
        d.rectangle((bx, y + 5, bx + bw, y + 11), fill=(48, 50, 56, 255))
        d.rectangle((bx, y + 5, bx + int(bw * base_n), y + 11), fill=LOCKC if locked else ACCENT)
        if modded:
            mx = bx + int(bw * min(max(final_n, 0), 1))
            d.rectangle((mx - 1, y + 1, mx + 1, y + 15), fill=MODC)
        d.text((bx + bw + 10, y), self.fit(d, vtxt, self.f, 175), font=self.f, fill=INK)

    def live_params(self, d, st):
        """Repaint only the bars and values of rows that are being modulated."""
        rows, top = st["rows"], st["scroll"]
        y = 410
        for idx in range(top, min(len(rows), top + 15)):
            if rows[idx][7]:
                bg = PANEL if idx == st["row"] else BG
                d.rectangle((self.BX - 2, y - 2, self.PX0 + 575, y + 18), fill=bg)
                self.row_value(d, y, rows[idx])
            y += 21
        return (self.BX - 2, 408, self.PX0 + 576, 408 + 15 * 21)

    def status_fps(self, d, st):
        d.rectangle((1050, 382, 1128, 402), fill=BG)
        d.text((1050, 385), f"{st['fps']:.0f} fps", font=self.f, fill=DIM)

    def status_moving(self, d, st, labels=False):
        """LFO / envelope / motion meters and the sequencer steps (y positions are fixed)."""
        x, y = 900, 454
        for name, val, bip in st["meters"]:
            if labels:
                d.text((x, y), name, font=self.fs, fill=DIM)
            bx, bw = x + 70, 200
            d.rectangle((bx, y + 4, bx + bw, y + 10), fill=(48, 50, 56, 255))
            if bip:
                c = bx + bw // 2
                e = c + int(val * bw / 2)
                d.rectangle((min(c, e), y + 4, max(c, e), y + 10), fill=MODC)
            else:
                d.rectangle((bx, y + 4, bx + int(bw * max(0, min(val, 1))), y + 10), fill=MODC)
            y += 17
        y = 599
        for i in range(N_STEPS):
            sx = x + i * 22
            active = i < st["seq_len"]
            fill = ACCENT if i == st["seq_index"] else (PANEL if active else BG)
            d.rectangle((sx, y, sx + 18, y + 18), fill=fill,
                        outline=LOCKC if (st["lock_edit"] and i == st["edit_step"]) else (70, 72, 80, 255))
            if st["step_locks"][i]:
                d.ellipse((sx + 6, y + 6, sx + 12, y + 12), fill=LOCKC)

    def live_status(self, d, st):
        self.status_fps(d, st)
        self.status_moving(d, st)
        return (900, 382, 1272, 620)

    def draw_status(self, d, st):
        x = 900
        y = 382
        d.text((x, y), f"SCENE {st['scene'] or '-'}", font=self.fl, fill=INK)
        self.status_fps(d, st)
        on, lvl = st.get("black", (False, 1.0))
        if on or lvl < 1.0:
            txt = "BLACK" if lvl <= 0.0 else f"FADE {'OUT' if on else 'IN'} {int(lvl * 100)}%"
            d.text((x + 230, y + 3), txt, font=self.fb, fill=WARN)
        y += 28
        d.text((x, y), f"{st['bpm']:.1f} bpm  {'MIDI clock' if st['ext_clock'] else 'internal'}",
               font=self.f, fill=INK)
        y += 22
        midi = ", ".join(st["midi"]) or "no MIDI devices"
        d.text((x, y), midi[:44], font=self.fs, fill=DIM)
        y += 22
        self.status_moving(d, st, labels=True)
        y = 579
        d.text((x, y), "SEQ " + ("on" if st["seq_on"] else "off"), font=self.fb, fill=INK)
        y = 627
        if st["flash"]:
            d.text((x, y), st["flash"][:46], font=self.f, fill=MODC)
        d.text((x, 672), f"CATACOMB {__version__}", font=self.fs, fill=ACCENT)
        d.text((x, 690), "Tab page  Arrows edit  Enter learn  M map button", font=self.fs, fill=DIM)
        d.text((x, 704), "1-8 scene  Shift+1-8 save  L lock  C clear  A/B freeze", font=self.fs, fill=DIM)


def meters(mod):
    out = [(f"LFO {i}", mod.src[f"lfo{i}"], True) for i in range(1, 5)]
    out.append(("ENV", mod.src["env"], False))
    for c in "AB":
        out.append((f"cam{c} mot", mod.src[f"cam{c} motion"], False))
    return out


__all__ = ["ControlUI", "gl_layout", "meters", "MOD_SOURCES"]
