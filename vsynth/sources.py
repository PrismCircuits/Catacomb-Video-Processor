"""Live video inputs. Each runs in its own thread and keeps only the newest frame.

Kinds: Pi camera (picamera2), USB capture / webcam (V4L2 via OpenCV),
clips from a USB drive (OpenCV), and a built-in test pattern.
"""
import colorsys
import glob
import os
import threading
import time

import numpy as np

try:
    import cv2
except Exception:  # pragma: no cover - optional on dev machines
    cv2 = None

CLIP_EXT = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mpg")


class Source(threading.Thread):
    kind = "source"

    def __init__(self, label):
        super().__init__(daemon=True)
        self.label = label
        self.frame = None
        self.frame_id = 0
        self.stats = {"bright": 0.0, "motion": 0.0, "hue": 0.0}
        self.status = "starting"
        self.running = True
        self._prev_small = None
        self._lock = threading.Lock()

    def publish(self, rgb):
        """rgb: HxWx3 RGB or HxWx4 RGBA uint8, rows top-down. RGBA uploads to the GPU fastest."""
        small = rgb[::16, ::16, :3].astype(np.float32) / 255.0
        lum = small @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
        motion = 0.0
        if self._prev_small is not None and self._prev_small.shape == lum.shape:
            motion = float(np.clip(np.abs(lum - self._prev_small).mean() * 8.0, 0.0, 1.0))
        self._prev_small = lum
        mean = small.reshape(-1, 3).mean(axis=0)
        h, s, _ = colorsys.rgb_to_hsv(*[float(x) for x in mean])
        # smooth motion a little so it is usable as a mod source
        self.stats = {"bright": float(lum.mean()),
                      "motion": 0.6 * self.stats["motion"] + 0.4 * motion,
                      "hue": h if s > 0.05 else self.stats["hue"]}
        with self._lock:
            self.frame = rgb
            self.frame_id += 1
        self.status = "live"

    def latest(self):
        with self._lock:
            return self.frame, self.frame_id

    def stop(self):
        self.running = False


class TestPattern(Source):
    kind = "test"

    def __init__(self, label="test", variant=0, size=(320, 180)):
        super().__init__(label)
        self.variant = variant
        self.size = size

    def run(self):
        w, h = self.size
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        bars = np.array([[255, 255, 255], [255, 255, 0], [0, 255, 255], [0, 255, 0],
                         [255, 0, 255], [255, 0, 0], [0, 0, 255], [20, 20, 20]], np.uint8)
        t0 = time.time()
        while self.running:
            t = time.time() - t0
            if self.variant == 0:   # scrolling colour bars with a bouncing ball
                idx = ((xx / w * 8 + t * 0.5) % 8).astype(int)
                img = bars[idx]
                cx = w * (0.5 + 0.35 * np.sin(t * 0.9)); cy = h * (0.5 + 0.3 * np.sin(t * 1.3))
                ball = (xx - cx) ** 2 + (yy - cy) ** 2 < (h * 0.18) ** 2
                img[ball] = (img[ball] // 3)
            else:                   # soft moving colour blobs, like a lit scene
                r = 0.5 + 0.5 * np.sin(xx / w * 6 + t * 0.7)
                g = 0.5 + 0.5 * np.sin(yy / h * 5 - t * 0.5)
                b = 0.5 + 0.5 * np.sin((xx + yy) / w * 4 + t * 1.1)
                img = (np.stack([r, g, b], -1) * 255).astype(np.uint8)
            self.publish(img)
            time.sleep(1 / 30)


class V4L2Source(Source):
    kind = "usb"

    def __init__(self, device, label=None, size=(640, 360), fps=30):
        super().__init__(label or os.path.basename(device))
        self.device = device
        self.size, self.fps = size, fps

    def open(self, plain=False):
        cap = cv2.VideoCapture(self.device, cv2.CAP_V4L2)
        if not plain:     # ask for a small MJPEG picture; "plain" keeps the camera's own format
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.size[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.size[1])
            cap.set(cv2.CAP_PROP_FPS, self.fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)   # never queue old frames
        return cap

    def run(self):
        plain = False
        while self.running:
            cap = self.open(plain)
            if not cap.isOpened():
                self.status = "not found, retrying"
                print(f"{self.label}: could not open {self.device}", flush=True)
                cap.release()
                time.sleep(2)
                continue
            ok, f = False, None
            for _ in range(10):          # some cameras need a few tries to start
                ok, f = cap.read()
                if ok:
                    break
                time.sleep(0.1)
            if not ok:
                cap.release()
                if not plain:
                    print(f"{self.label}: {self.device} gave no picture at {self.size[0]}x{self.size[1]} MJPEG, "
                          "trying the camera's own format", flush=True)
                    plain = True
                    continue
                self.status = "no picture, retrying"
                plain = False
                time.sleep(2)
                continue
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            print(f"{self.label}: {self.device} capturing {w}x{h} @ {cap.get(cv2.CAP_PROP_FPS):.0f} fps",
                  flush=True)
            while self.running:
                if f is None:
                    ok, f = cap.read()
                    if not ok:
                        self.status = "signal lost, retrying"
                        break
                self.publish(cv2.cvtColor(f, cv2.COLOR_BGR2RGBA))
                f = None
            cap.release()
            time.sleep(1)


class PiCamSource(Source):
    kind = "picam"

    def __init__(self, index=0, size=(1280, 720)):
        super().__init__(f"picam{index}")
        self.index, self.size = index, size

    def run(self):
        from picamera2 import Picamera2
        while self.running:
            try:
                cam = Picamera2(self.index)
                cfg = cam.create_video_configuration(main={"size": self.size, "format": "XRGB8888"},
                                                     buffer_count=3, queue=False)
                cam.configure(cfg)
                cam.start()
                while self.running:
                    f = cam.capture_array("main")      # "XRGB8888" arrives as B, G, R, X bytes
                    if cv2 is not None:
                        self.publish(cv2.cvtColor(f, cv2.COLOR_BGRA2RGBA))
                    else:
                        self.publish(np.ascontiguousarray(f[:, :, 2::-1]))
            except Exception as e:  # camera unplugged or busy
                self.status = f"error: {e}"[:60]
                time.sleep(2)


class ClipSource(Source):
    """Plays every clip found on external drives, in order, looping."""
    kind = "clips"

    def __init__(self, folders):
        super().__init__("clips")
        self.folders = folders
        self.clip = ""
        self.skip = False

    def next_clip(self):
        self.skip = True

    def run(self):
        while self.running:
            clips = find_clips(self.folders)
            if not clips:
                self.status = "no clips on drive"
                time.sleep(3)
                continue
            for path in clips:
                if not self.running:
                    return
                cap = cv2.VideoCapture(path)
                fps = cap.get(cv2.CAP_PROP_FPS) or 30
                fps = fps if 1 < fps < 121 else 30
                self.clip = os.path.basename(path)
                self.skip = False
                nxt = time.time()
                while self.running and not self.skip:
                    ok, f = cap.read()
                    if not ok:
                        break
                    h, w = f.shape[:2]
                    if w > 1280:
                        f = cv2.resize(f, (1280, int(h * 1280 / w)))
                    self.publish(cv2.cvtColor(f, cv2.COLOR_BGR2RGBA))
                    nxt += 1.0 / fps
                    time.sleep(max(0.0, nxt - time.time()))
                cap.release()


# ---------------------------------------------------------------- discovery
def _read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def video_nodes():
    """Every /dev/videoN with its name, driver and whether it hangs off USB."""
    nodes = []
    for node in glob.glob("/sys/class/video4linux/video*"):
        try:
            num = int(node.rsplit("video", 1)[1])
        except ValueError:
            continue
        real = os.path.realpath(os.path.join(node, "device"))
        driver = os.path.basename(os.path.realpath(os.path.join(node, "device", "driver")))
        nodes.append({"dev": f"/dev/video{num}", "num": num, "name": _read(os.path.join(node, "name")),
                      "index": _read(os.path.join(node, "index"), "0"), "driver": driver,
                      "usb": "usb" in real.lower() or driver == "uvcvideo"})
    return sorted(nodes, key=lambda n: n["num"])


def usb_video_devices():
    """V4L2 capture nodes of USB cameras and capture sticks (skips the Pi's internal
    ISP/codec nodes, and the extra metadata node each USB camera adds)."""
    return [n["dev"] for n in video_nodes() if n["usb"] and n["index"] == "0"]


def picams():
    try:
        from picamera2 import Picamera2
        # libcamera also lists USB webcams; those are opened through V4L2 instead (faster,
        # and two programs can't share one camera), so only keep the Pi's own cameras.
        out = []
        for i, info in enumerate(Picamera2.global_camera_info()):
            ident = str(info.get("Id", "")).lower()
            if "usb" in ident:
                print(f"camera {i}: {info.get('Model', '?')} is a USB webcam, using it through V4L2", flush=True)
                continue
            out.append(i)
        return out
    except Exception:
        return []


def find_clips(folders):
    found = []
    for base in folders:
        for root in glob.glob(base):
            for dirpath, _, files in os.walk(root):
                if dirpath[len(root):].count(os.sep) > 2:
                    continue
                found += [os.path.join(dirpath, f) for f in files
                          if f.lower().endswith(CLIP_EXT) and not f.startswith(".")]
    return sorted(found)


def _size(cfg, key, default):
    try:
        w, h = cfg.get(key, default)
        return int(w), int(h)
    except (TypeError, ValueError):
        return default


def make_source(spec, cfg, used):
    """spec: auto | picam | picam1 | usb | usb2 | /dev/videoN | clips | test | test2 | none"""
    clip_dirs = cfg.get("clip_folders", ["/media/*/*"])
    if spec == "none":
        return None
    if spec == "auto":
        for cand in [f"picam{i}" for i in picams()] + usb_video_devices():
            if cand not in used:
                return make_source(cand, cfg, used)
        if cv2 is not None and "clips" not in used and find_clips(clip_dirs):
            return make_source("clips", cfg, used)
        return make_source("test2" if "test" in used else "test", cfg, used)
    used.add(spec)
    if spec.startswith("picam"):
        return PiCamSource(int(spec[5:] or 0), size=_size(cfg, "picam_size", (1280, 720)))
    if spec.startswith("usb"):
        devs = usb_video_devices()
        i = int(spec[3:] or 1) - 1
        return V4L2Source(devs[i] if i < len(devs) else f"/dev/video{i}", label=spec,
                          size=_size(cfg, "webcam_size", (640, 360)), fps=int(cfg.get("webcam_fps", 30)))
    if spec.startswith("/dev/"):
        return V4L2Source(spec, size=_size(cfg, "webcam_size", (640, 360)), fps=int(cfg.get("webcam_fps", 30)))
    if spec == "clips":
        return ClipSource(clip_dirs)
    return TestPattern(spec, variant=1 if spec == "test2" else 0)


def open_sources(cfg):
    # USB cameras can take a few seconds to appear after boot: wait for them (up to
    # camera_wait seconds) when an input is set to look for a camera.
    want = [str(cfg.get(k, "auto")) for k in ("input_a", "input_b")]
    if any(w == "auto" or w.startswith(("usb", "/dev/")) for w in want):
        t_end = time.time() + float(cfg.get("camera_wait", 5))
        while not usb_video_devices() and time.time() < t_end:
            time.sleep(0.5)
    print("video devices on USB:", usb_video_devices() or "none", flush=True)
    for n in video_nodes():
        print(f"  {n['dev']}: {n['name']} (driver {n['driver']}, index {n['index']}, "
              f"{'USB' if n['usb'] else 'internal'})", flush=True)
    used = set()
    srcs = []
    for key in ("input_a", "input_b"):
        s = make_source(str(cfg.get(key, "auto")), cfg, used)
        if s is not None and cv2 is None and s.kind in ("usb", "clips"):
            s = TestPattern("test (no opencv)")
        if s is not None:
            s.start()
        srcs.append(s)
    print("inputs: A =", srcs[0].label if srcs[0] else "none", " B =", srcs[1].label if srcs[1] else "none",
          flush=True)
    return srcs
