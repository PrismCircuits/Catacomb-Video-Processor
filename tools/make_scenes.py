"""Writes the factory scenes into ./scenes (run from the project folder)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from catacomb.params import ParamBank, MOD_SOURCES, SOURCES, MIX_MODES

bank = ParamBank()
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenes")
os.makedirs(out, exist_ok=True)


def mod(slot, src, dst, depth):
    return {f"mod{slot}_src": MOD_SOURCES.index(src), f"mod{slot}_dst": bank.mod_dests.index(dst),
            f"mod{slot}_depth": depth}


def src(a, b, under="feedback"):
    return {"mix_a_src": SOURCES.index(a), "mix_b_src": SOURCES.index(b), "mix_under": SOURCES.index(under)}


SCENES = {
    1: ("Camera tunnel", {**src("cam A", "osc"), "mix_mode": MIX_MODES.index("screen"), "mix_xfade": 0.45,
        "fb_amount": 0.82, "fb_zoom": 1.025, "fb_rot": 0.012, "fb_hue": 0.012, "fb_decay": 0.96,
        "osca_freq": 5.0, "osca_shape": 1, "oscb_level": 0.0, "color_spread": 1.2,
        **mod(1, "lfo1", "fb_rot", 0.35), **mod(2, "lfo2", "osca_freq", 0.15), **mod(3, "env", "fb_zoom", 0.25)}, None),
    2: ("Cross key", {**src("cam A", "cam B"), "mix_mode": MIX_MODES.index("cross key"), "mix_xfade": 0.5,
        "key_tol": 0.22, "key_soft": 0.06, "xkey_metric": 1,
        "fb_amount": 0.9, "fb_zoom": 0.985, "fb_rot": -0.006, "fb_hue": 0.02, "fb_decay": 0.98,
        "sf_detail": -0.3, **mod(1, "lfo2", "key_tol", 0.2), **mod(2, "camA motion", "fb_hue", 0.5)}, None),
    3: ("Camera bends oscillators", {**src("osc", "cam A"), "mix_mode": MIX_MODES.index("lighten"), "mix_xfade": 0.35,
        "osca_shape": 0, "osca_freq": 14.0, "oscb_shape": 1, "oscb_freq": 4.0, "osc_combine": 1,
        "osc_balance": 0.7, "osca_fm": 0.6, "color_spread": 0.9, "color_sat": 0.9,
        "web_camA_to_oscA_freq": 0.55, "web_camA_to_oscB_phase": 0.4, "web_oscB_to_camA_disp": 0.5,
        "sa_disp": 0.6, "fb_amount": 0.55, "fb_zoom": 1.005, "fb_hue": -0.01,
        **mod(1, "lfo1", "web_camA_to_oscA_freq", 0.4)}, None),
    4: ("Glitch kaleido", {**src("cam A", "osc"), "mix_mode": MIX_MODES.index("difference"), "mix_xfade": 0.6,
        "osca_shape": 3, "osca_freq": 6.0, "osca_sharp": 0.8,
        "fb_amount": 0.75, "fb_zoom": 1.015, "fb_rot": 0.02, "fb_hue": 0.03, "fb_decay": 0.95,
        "sf_tear": 0.15, "sf_rgbshift": 0.2, "sf_block": 0.08, "out_kaleido": 6,
        "seq_on": 1, "seq_len": 8, "seq_div": 3, "lfo1_sync": 1, "lfo1_div": 4,
        **mod(1, "lfo1", "fb_rot", 0.4)},
        [{"out_kaleido": 6}, {}, {"fb_hue": -0.05}, {}, {"out_kaleido": 3, "sf_tear": 0.6},
         {}, {"fb_zoom": 0.97}, {"out_kaleido": 10, "sf_block": 0.5}]),
    5: ("Oscillator web", {**src("osc", "black"), "mix_mode": 0, "mix_xfade": 0.0,
        "osca_shape": 2, "osca_freq": 10.0, "osca_vfreq": 1.5, "oscb_shape": 1, "oscb_freq": 2.5,
        "osca_fm": 1.2, "oscb_fm": 0.8, "osca_fold": 0.4, "oscb_lpf": 0.4, "osc_combine": 2, "osc_balance": 0.8,
        "color_spread": 1.6, "color_steps": 6, "web_fb_to_oscA_phase": 0.3, "web_oscA_to_fb_zoom": 0.3,
        "fb_amount": 0.6, "fb_zoom": 1.0, "fb_hue": 0.008,
        **mod(1, "lfo1", "osca_freq", 0.2), **mod(2, "lfo3", "oscb_rot", 0.5), **mod(3, "lfo4", "osca_fold", 0.3)}, None),
}

for n, (name, params, seq) in SCENES.items():
    for k in params:
        assert k in bank, k
    for st in seq or []:
        for k in st:
            assert k in bank, k
    snap = bank.snapshot()
    snap.update(params)
    with open(os.path.join(out, f"scene_{n}.json"), "w") as f:
        json.dump({"version": 1, "name": name, "params": snap, "seq": seq or [], "cc_map": None}, f, indent=1)
    print("wrote scene", n, name)
