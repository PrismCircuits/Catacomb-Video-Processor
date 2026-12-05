"""Control-rate modulation: LFOs, AD envelope, clock, p-lock sequencer, mod matrix."""
import math
import random

from .params import MOD_SOURCES, N_MOD_SLOTS, N_STEPS

DIV_BEATS = [0.25, 0.5, 1, 2, 4, 8, 16, 32]  # 1/16 note .. 8 bars, in beats


class LFO:
    def __init__(self, seed):
        self.phase = 0.0
        self.rng = random.Random(seed)
        self.sh_prev = 0.0
        self.sh = self.rng.uniform(-1, 1)
        self.out = 0.0

    def step(self, dt, hz, shape, offset=0.0, beat_phase=None):
        prev = self.phase
        if beat_phase is not None:          # clock synced: phase follows the beat
            self.phase = beat_phase % 1.0
        else:
            self.phase = (self.phase + dt * hz) % 1.0
        if self.phase < prev:               # wrapped: new random value
            self.sh_prev, self.sh = self.sh, self.rng.uniform(-1, 1)
        p = (self.phase + offset) % 1.0
        s = int(shape)
        if s == 0:
            o = math.sin(p * 2 * math.pi)
        elif s == 1:
            o = 1 - 4 * abs(p - 0.5)
        elif s == 2:
            o = 1 - 2 * p
        elif s == 3:
            o = 2 * p - 1
        elif s == 4:
            o = 1.0 if p < 0.5 else -1.0
        elif s == 5:
            o = self.sh
        else:
            t = self.phase * self.phase * (3 - 2 * self.phase)
            o = self.sh_prev + (self.sh - self.sh_prev) * t
        self.out = o
        return o


class Envelope:
    """Retriggerable AD envelope, 0..1, scaled by velocity."""

    def __init__(self):
        self.stage = 0
        self.level = 0.0
        self.peak = 1.0

    def trigger(self, vel=1.0):
        self.stage, self.peak = 1, max(0.05, min(vel, 1.0))

    def step(self, dt, attack, decay):
        if self.stage == 1:
            self.level += dt / attack * self.peak
            if self.level >= self.peak:
                self.level, self.stage = self.peak, 2
        elif self.stage == 2:
            self.level -= dt / decay * self.peak
            if self.level <= 0:
                self.level, self.stage = 0.0, 0
        return self.level


class Clock:
    """Internal tempo; MIDI clock takes over while it is arriving."""

    def __init__(self):
        self.beat = 0.0
        self.ext_bpm = None
        self.ext_age = 99.0
        self._last = None
        self._iv = []
        self.running = True

    def midi_tick(self, now):
        if self._last is not None:
            dt = now - self._last
            if 0 < dt < 0.25:
                self._iv = (self._iv + [dt])[-48:]
                avg = sum(self._iv) / len(self._iv)
                self.ext_bpm = 60.0 / (avg * 24)
        self._last = now
        self.ext_age = 0.0

    def midi_start(self):
        self.beat = 0.0
        self.running = True

    def midi_stop(self):
        self.running = False

    @property
    def external(self):
        return self.ext_age < 0.5 and self.ext_bpm is not None

    def step(self, dt, internal_bpm):
        self.ext_age += dt
        bpm = self.ext_bpm if self.external else internal_bpm
        if self.running:
            self.beat += dt * bpm / 60.0
        return bpm


class Sequencer:
    """16 steps of parameter locks (real units). Locked params jump to the lock;
    the mod matrix still moves them on top, like p-locks on a groovebox."""

    def __init__(self):
        self.steps = [dict() for _ in range(N_STEPS)]
        self.index = -1

    def update(self, bank, beat, on, length, div):
        bank.locks.clear()
        if not on:
            self.index = -1
            return
        self.index = int(beat / DIV_BEATS[int(div)]) % max(1, int(length))
        for n, v in self.steps[self.index].items():
            if n in bank:
                bank.locks[n] = bank.defs[n].to_norm(v)

    def to_json(self):
        return [dict(s) for s in self.steps]

    def load(self, steps):
        self.steps = [dict(s) for s in (steps or [])][:N_STEPS]
        self.steps += [dict() for _ in range(N_STEPS - len(self.steps))]


class Modulation:
    def __init__(self, bank):
        self.bank = bank
        self.lfos = [LFO(i) for i in range(4)]
        self.env = Envelope()
        self.clock = Clock()
        self.seq = Sequencer()
        self.src = {s: 0.0 for s in MOD_SOURCES}
        self.cam_stats = {}   # filled by the video inputs
        self.rng = random.Random(7)
        self.bpm = 120.0

    def step(self, dt):
        b = self.bank
        b.mod.clear()
        b.locks.clear()
        v0 = b.compute()
        self.seq.update(b, self.clock.beat, v0["seq_on"] >= 0.5, v0["seq_len"], v0["seq_div"])
        v = b.compute()  # values with locks, before modulation
        self.bpm = self.clock.step(dt, v["bpm"])
        for i, lfo in enumerate(self.lfos, 1):
            if v[f"lfo{i}_sync"] >= 0.5:
                bp = self.clock.beat / DIV_BEATS[int(v[f"lfo{i}_div"])]
                o = lfo.step(dt, 0, v[f"lfo{i}_shape"], v[f"lfo{i}_phase"], beat_phase=bp)
            else:
                o = lfo.step(dt, v[f"lfo{i}_rate"], v[f"lfo{i}_shape"], v[f"lfo{i}_phase"])
            self.src[f"lfo{i}"] = o
        self.src["env"] = self.env.step(dt, v["env_attack"], v["env_decay"])
        self.src["random"] = self.rng.uniform(-1, 1)
        n = max(1, int(v["seq_len"]))
        self.src["seq step"] = (max(self.seq.index, 0) / max(n - 1, 1)) * 2 - 1
        for i in range(1, 5):
            self.src[f"macro{i}"] = v[f"macro{i}"]
        for cam in ("A", "B"):
            st = self.cam_stats.get(cam, {})
            self.src[f"cam{cam} bright"] = st.get("bright", 0.0)
            self.src[f"cam{cam} motion"] = st.get("motion", 0.0)
            self.src[f"cam{cam} hue"] = st.get("hue", 0.0)
        # slots are applied in order, so slot 1 can modulate slot 2's depth
        mod = b.mod
        for i in range(1, N_MOD_SLOTS + 1):
            src = MOD_SOURCES[int(v[f"mod{i}_src"])]
            dst = b.mod_dests[int(v[f"mod{i}_dst"])]
            if src == "off" or dst == "(none)":
                continue
            p = b.defs[f"mod{i}_depth"]
            depth = p.from_norm(b.locks.get(p.name, b.base[p.name]) + mod.get(p.name, 0.0))
            mod[dst] = mod.get(dst, 0.0) + self.src[src] * depth
        return b.compute()
