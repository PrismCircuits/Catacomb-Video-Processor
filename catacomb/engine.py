"""GPU renderer. Owns every texture and runs the passes in shaders.py."""
import numpy as np
import moderngl

from . import shaders as S
from .params import WEB_SOURCES, WEB_DESTS

QUAD = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")

# where each web destination is applied: pass -> {uniform: dest}
WEB_UNIFORMS = {
    "osc": {"wd_afreq": "oscA_freq", "wd_aphase": "oscA_phase",
            "wd_bfreq": "oscB_freq", "wd_bphase": "oscB_phase"},
    "camA": {"wd_disp": "camA_disp", "wd_hue": "camA_hue"},
    "camB": {"wd_disp": "camB_disp", "wd_hue": "camB_hue"},
    "mix": {"wd_ktol": "key_tol"},
    "fb": {"wd_zoom": "fb_zoom", "wd_rot": "fb_rot"},
}
assert {d for m in WEB_UNIFORMS.values() for d in m.values()} == set(WEB_DESTS)


def setu(prog, name, value):
    u = prog.get(name, None)
    if u is not None:
        u.value = value


class PingPong:
    def __init__(self, ctx, size, dtype="f1", attachments=1):
        self.tex = [[ctx.texture(size, 4, dtype=dtype) for _ in range(attachments)] for _ in range(2)]
        for pair in self.tex:
            for t in pair:
                t.repeat_x = t.repeat_y = False
                t.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.fbo = [ctx.framebuffer(color_attachments=pair) for pair in self.tex]
        self.cur = 0
        for f in self.fbo:
            f.clear(0, 0, 0, 1)

    def swap(self):
        self.cur ^= 1

    def now(self, i=0):
        return self.tex[self.cur][i]

    def prev(self, i=0):
        return self.tex[self.cur ^ 1][i]

    @property
    def fbo_now(self):
        return self.fbo[self.cur]


class Engine:
    def __init__(self, ctx, width=1280, height=720, control_size=(1280, 720), hdr_feedback=False,
                 cam_size=(960, 540)):
        self.ctx = ctx
        self.size = (width, height)
        self.aspect = width / height
        self.texel = (1.0 / width, 1.0 / height)
        prog = lambda fs: ctx.program(vertex_shader=S.VERT, fragment_shader=fs)
        self.p = {
            "osc": prog(S.OSC), "camA": prog(S.CAM), "camB": None, "mix": prog(S.MIX),
            "fb": prog(S.FEEDBACK), "out": prog(S.OUTPUT), "ctrl": prog(S.CONTROL),
        }
        self.p["camB"] = self.p["camA"]
        vbo = ctx.buffer(QUAD.tobytes())
        self.vao = {k: ctx.vertex_array(p, [(vbo, "2f", "in_vert")]) for k, p in self.p.items() if p}
        size = self.size
        self.osc = PingPong(ctx, size, attachments=2)        # 0 colour, 1 raw (a, b, c)
        # camera stages run at their own (smaller) size: webcams don't have more detail than
        # this, and it saves the GPU a lot of work. They are scaled up smoothly in the mixer.
        self.cam_size = (min(cam_size[0], width), min(cam_size[1], height))
        self.cam = [PingPong(ctx, self.cam_size), PingPong(ctx, self.cam_size)]
        self.profile = False          # set True to time each stage on the GPU (one frame)
        self.timings = {}
        self._queries = {}
        fb_dtype = "f1"
        if hdr_feedback:
            try:
                PingPong(ctx, (8, 8), dtype="f2")
                fb_dtype = "f2"
            except Exception:
                pass
        self.fb = PingPong(ctx, size, dtype=fb_dtype)
        self.mix_tex = ctx.texture(size, 4)
        self.mix_fbo = ctx.framebuffer(color_attachments=[self.mix_tex])
        self.out_tex = ctx.texture(size, 4)
        self.out_fbo = ctx.framebuffer(color_attachments=[self.out_tex])
        self.black = ctx.texture((4, 4), 4, data=bytes([0, 0, 0, 255] * 16))
        self.inputs = [None, None]   # raw camera textures (top-down rows)
        self.control_size = control_size
        self.ctrl_tex = ctx.texture(control_size, 4)
        self.ctrl_fbo = ctx.framebuffer(color_attachments=[self.ctrl_tex])
        self.ui_tex = ctx.texture(control_size, 4)
        self.ui_tex.write(bytes(control_size[0] * control_size[1] * 4))
        self.phase = [0.0, 0.0]
        self.time = 0.0
        self.fade_level = 1.0         # fade-to-black level: 1 = picture, 0 = black

    # ---------------------------------------------------------------- inputs
    def upload_input(self, idx, frame):
        """frame: HxWx3 (RGB) or HxWx4 (RGBA) uint8 array, rows top-down.
        RGBA is preferred: the Pi's GPU has no 3-byte texture format, so RGB costs an extra
        conversion on the render thread."""
        h, w, c = frame.shape
        t = self.inputs[idx]
        if t is None or t.size != (w, h) or t.components != c:
            if t is not None:
                t.release()
            t = self.ctx.texture((w, h), c)
            t.repeat_x = t.repeat_y = False
            self.inputs[idx] = t
        t.write(frame if frame.flags.c_contiguous else np.ascontiguousarray(frame))

    def clear_feedback(self):
        for f in self.fb.fbo:
            f.clear(0, 0, 0, 1)

    # ---------------------------------------------------------------- frame
    def _common(self, prog):
        setu(prog, "u_time", self.time)
        setu(prog, "u_aspect", self.aspect)
        setu(prog, "u_texel", self.texel)

    def _web(self, prog, pass_name, v):
        on = 0
        for uni, dst in WEB_UNIFORMS[pass_name].items():
            d = [v[f"web_{s}_to_{dst}"] for s in WEB_SOURCES]
            if any(abs(x) > 1e-4 for x in d):
                on = 1
            setu(prog, uni, d)
        setu(prog, "w_on", on)
        if on:
            setu(prog, "w_sig", [0.0, 0.0] + [v[f"web_{s}_sig"] for s in WEB_SOURCES[2:]])
            self.osc.prev(1).use(4)
            self.cam[0].prev().use(5)
            self.cam[1].prev().use(6)
            self.fb.prev().use(7)
            for name, unit in (("w_osc", 4), ("w_ca", 5), ("w_cb", 6), ("w_fb", 7)):
                setu(prog, name, unit)

    def _strip(self, prog, pre, v):
        for k in ("detail", "edge", "bright", "contrast", "gamma", "sat", "hue", "swap", "solar",
                  "invert", "quant", "tear", "block", "rgbshift", "drop", "crush"):
            setu(prog, f"s_{k}", v[f"{pre}_{k}"])
        setu(prog, "s_gain", (v[f"{pre}_red"], v[f"{pre}_green"], v[f"{pre}_blue"]))

    def _draw(self, label, vao):
        if not self.profile:
            self.vao[vao].render(moderngl.TRIANGLE_STRIP)
            return
        q = self._queries.get(label)
        if q is None:
            q = self._queries[label] = self.ctx.query(time=True)
        with q:
            self.vao[vao].render(moderngl.TRIANGLE_STRIP)
        self._timed.append(label)

    def start_profile(self):
        self.profile, self._timed = True, []

    def end_profile(self):
        """GPU milliseconds per stage for the frame(s) drawn since start_profile."""
        self.profile = False
        out = {}
        for label in self._timed:
            try:
                out[label] = self._queries[label].elapsed / 1e6
            except Exception:
                pass
        self.timings = out
        return out

    def render(self, v, dt):
        self.time += dt
        # fade to black: glide toward black / picture, out_black_time seconds end to end
        target = 0.0 if v["out_black"] >= 0.5 else 1.0
        t = v["out_black_time"]
        step = dt / t if t > 1e-3 else 1.0
        f = self.fade_level
        self.fade_level = min(target, f + step) if target > f else max(target, f - step)
        ctx = self.ctx
        ctx.disable(moderngl.BLEND)
        for f in (self.osc, self.cam[0], self.cam[1], self.fb):
            f.swap()

        # 1. oscillators
        for i, o in enumerate("ab"):
            self.phase[i] = (self.phase[i] + dt * v[f"osc{o}_speed"]) % 1000.0
        p = self.p["osc"]
        self._common(p)
        self._web(p, "osc", v)
        for i, o in enumerate("ab"):
            pre = f"osc{o}"
            setu(p, f"u_{o}0", (v[f"{pre}_freq"], v[f"{pre}_vfreq"], self.phase[i] + v[f"{pre}_phase"], v[f"{pre}_rot"]))
            setu(p, f"u_{o}1", (v[f"{pre}_shape"], v[f"{pre}_pw"], v[f"{pre}_sharp"], v[f"{pre}_fold"]))
            setu(p, f"u_{o}2", (v[f"{pre}_lpf"], v[f"{pre}_hpf"], v[f"{pre}_quant"], v[f"{pre}_fm"]))
        setu(p, "u_level", (v["osca_level"], v["oscb_level"]))
        setu(p, "u_sync", v["oscb_sync"])
        setu(p, "u_combine", v["osc_combine"])
        setu(p, "u_balance", v["osc_balance"])
        setu(p, "u_col", (v["color_hue"], v["color_spread"], v["color_sat"], v["color_steps"]))
        setu(p, "u_boff", v["color_b_offset"])
        self.osc.fbo_now.use()
        self._draw("osc", "osc")

        # 2. camera strips
        for i, (name, pre) in enumerate((("camA", "sa"), ("camB", "sb"))):
            p = self.p[name]
            self._common(p)
            self._web(p, name, v)
            self._strip(p, pre, v)
            setu(p, "u_disp", v[f"{pre}_disp"])
            setu(p, "c_xf", (v[f"{pre}_x"], v[f"{pre}_y"], v[f"{pre}_zoom"]))
            setu(p, "c_mir", (v[f"{pre}_mirror"], v[f"{pre}_mirstyle"]))
            setu(p, "u_texel", (1.0 / self.cam_size[0], 1.0 / self.cam_size[1]))
            (self.inputs[i] or self.black).use(0)
            setu(p, "t_in", 0)
            self.cam[i].fbo_now.use()
            self._draw(name, "camA")

        # 3. mixer
        srcs = [self.cam[0].now(), self.cam[1].now(), self.osc.now(0), self.fb.prev(), self.black]
        p = self.p["mix"]
        self._common(p)
        self._web(p, "mix", v)
        for unit, key in ((0, "mix_a_src"), (1, "mix_b_src"), (2, "mix_under")):
            srcs[int(v[key])].use(unit)
        setu(p, "t_a", 0); setu(p, "t_b", 1); setu(p, "t_u", 2)
        for u, k in (("m_mode", "mix_mode"), ("m_x", "mix_xfade"), ("k_th", "key_thresh"),
                     ("k_soft", "key_soft"), ("k_inv", "key_invert"), ("k_hue", "key_hue"),
                     ("k_tol", "key_tol"), ("k_metric", "xkey_metric")):
            setu(p, u, v[k])
        self.mix_fbo.use()
        self._draw("mix", "mix")

        # 4. feedback
        p = self.p["fb"]
        self._common(p)
        self._web(p, "fb", v)
        self._strip(p, "sf", v)
        self.mix_tex.use(0)
        self.fb.prev().use(1)
        setu(p, "t_mix", 0); setu(p, "t_prev", 1)
        setu(p, "f_xf", (v["fb_zoom"], v["fb_rot"], v["fb_x"], v["fb_y"]))
        setu(p, "f_c", (v["fb_amount"], v["fb_hue"], v["fb_decay"], v["fb_displace"]))
        setu(p, "f_m", (v["fb_mode"], v["fb_key"], v["fb_wrap"]))
        self.fb.fbo_now.use()
        self._draw("fb", "fb")

        # 5. output stage
        p = self.p["out"]
        self._common(p)
        self.fb.now().use(0)
        setu(p, "t_src", 0)
        for u, k in (("o_mirror", "out_mirror"), ("o_kal", "out_kaleido"), ("o_bright", "out_bright"),
                     ("o_contrast", "out_contrast"), ("o_sat", "out_sat"), ("o_inv", "out_invert"),
                     ("o_post", "out_posterize")):
            setu(p, u, v[k])
        f = self.fade_level
        b = f * f * (3.0 - 2.0 * f)     # smooth start and end
        setu(p, "o_fade", v["out_fade"] * b)
        self.out_fbo.use()
        self._draw("out", "out")
        return self.out_tex

    # ---------------------------------------------------------------- control screen
    def update_ui(self, rgba_bytes, rect=None):
        """rect: (x, y, w, h) in texture pixels (rows top-down) for a partial update."""
        self.ui_tex.write(rgba_bytes, viewport=rect)

    def render_control(self, layout):
        p = self.p["ctrl"]
        self._common(p)
        texs = (self.out_tex, self.osc.now(0), self.cam[0].now(), self.cam[1].now(), self.fb.now(), self.ui_tex)
        for unit, (t, name) in enumerate(zip(texs, ("t_out", "t_osc", "t_ca", "t_cb", "t_fb", "t_ui"))):
            t.use(unit)
            setu(p, name, unit)
        for k, r in layout.items():
            setu(p, f"r_{k}", r)
        self.ctrl_fbo.use()
        self._draw("ctrl", "ctrl")
        return self.ctrl_tex

    def read_rgb(self, tex):
        data = tex.read()
        a = np.frombuffer(data, dtype=np.uint8).reshape(tex.size[1], tex.size[0], tex.components)
        return a[::-1, :, :3]
