"""
Procedural texture atlases for the Frontiers: 1650 tree set.

Everything here is generated from code (no photos, no third-party textures), so the
outputs are original work and need no attribution. Reference photos from
carolinanature.com were used only to guide shapes and colours by eye.

Outputs (in ../Textures):
  T_TreeBark_D.png   2048x2048 RGB   8 vertical strips, each tileable horizontally and vertically
  T_TreeBark_N.png   2048x2048 RGB   tangent-space normal (OpenGL +Y; set "Flip Green" off in UE? see README)
  T_TreeLeaf_D.png   2048x2048 RGBA  4x4 cells of leaf sprays; alpha = opacity mask
  atlas_layout.json  cell / strip map consumed by gen_trees.py

Run:  python3 gen_textures.py
"""
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "Textures"))
os.makedirs(OUT, exist_ok=True)

ATLAS = 2048
STRIP_W = 256          # 8 bark strips
STRIP_H = ATLAS

BARK_STRIPS = [
    "pine",      # 0 eastern white pine: dark, deep furrows, blocky plates
    "hemlock",   # 1 eastern hemlock: red-brown scaly ridges
    "redoak",    # 2 northern red oak: long flat-topped ridges, reddish furrows
    "whiteoak",  # 3 white oak: pale ash-grey scaly blocks
    "chestnut",  # 4 american chestnut: interlacing ridges, slight twist
    "shaggy",    # 5 sugar maple / shagbark hickory: long irregular plates
    "smooth",    # 6 beech / small understory stems: smooth mottled grey
    "birch",     # 7 yellow birch: bronze with lenticels and curls
]

COAST_CELLS = [
    "loblolly", "longleaf", "liveoak", "redcedar",
    "sweetgum", "wateroak", "baldcypress", "blackgum",
    "redbay", "waxmyrtle", "yaupon", "fern",
    "spartina", "needlerush", "beachgrass", "meadowgrass",
]

LEAF_CELLS = [
    "whitepine", "hemlock", "redoak", "whiteoak",
    "chestnut", "sugarmaple", "redmaple", "beech",
    "yellowbirch", "hickory", "stripedmaple", "witchhazel",
    "serviceberry", "laurel", "sumac", "fern",
]


# ----------------------------------------------------------------------------- noise helpers

def periodic_noise(h, w, fy, fx, rng, power=2.0):
    """Band-limited noise that tiles in both axes (built in the frequency domain).
    fy/fx: characteristic frequency in cycles per image along each axis (anisotropy)."""
    ky = np.fft.fftfreq(h)[:, None] * h / max(fy, 1e-3)
    kx = np.fft.fftfreq(w)[None, :] * w / max(fx, 1e-3)
    k = np.sqrt(kx * kx + ky * ky)
    amp = 1.0 / (1.0 + k ** power)
    amp[0, 0] = 0.0
    phase = rng.uniform(0, 2 * np.pi, (h, w))
    spec = amp * np.exp(1j * phase)
    n = np.real(np.fft.ifft2(spec))
    n -= n.mean()
    n /= (np.abs(n).max() + 1e-9)
    return n


def periodic_worley(h, w, cells_y, cells_x, rng, jitter=0.9, aspect=1.0):
    """F1/F2 distances of a jittered grid that wraps. aspect > 1 stretches cells vertically."""
    gy, gx = np.mgrid[0:cells_y, 0:cells_x]
    pts = np.stack([(gy + 0.5 + rng.uniform(-jitter / 2, jitter / 2, gy.shape)) / cells_y,
                    (gx + 0.5 + rng.uniform(-jitter / 2, jitter / 2, gx.shape)) / cells_x], -1).reshape(-1, 2)
    pts %= 1.0
    # Work in a space where cells are roughly square so distances are isotropic.
    sy, sx = cells_y / aspect, cells_x
    tree = cKDTree(pts * [sy, sx], boxsize=[sy, sx])
    yy, xx = np.mgrid[0:h, 0:w]
    q = np.stack([(yy + 0.5) / h * sy, (xx + 0.5) / w * sx], -1).reshape(-1, 2)
    d, idx = tree.query(q, k=2)
    f1 = d[:, 0].reshape(h, w)
    f2 = d[:, 1].reshape(h, w)
    return f1, f2, idx[:, 0].reshape(h, w)


def norm01(a):
    a = a - a.min()
    return a / (a.max() + 1e-9)


def ramp(t, stops):
    """t in [0,1] -> RGB from [(pos, (r,g,b)), ...]."""
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,))
    ps = [s[0] for s in stops]
    for c in range(3):
        out[..., c] = np.interp(t, ps, [s[1][c] for s in stops])
    return out


# ----------------------------------------------------------------------------- bark

def bark_strip(kind, seed):
    rng = np.random.default_rng(seed)
    h, w = STRIP_H, STRIP_W
    # Vertical texel density: the strip covers one trunk circumference across its width
    # and repeats vertically every ~1.6 m for a 0.5 m-wide trunk, so features are stretched
    # in y by about h/w / (1.6/1.57) ~ 8x in pixel terms. Frequencies below are per strip.
    fine = periodic_noise(h, w, 120, 60, rng, 2.2)
    med = periodic_noise(h, w, 30, 14, rng, 2.0)

    if kind == "pine":
        f1, f2, _ = periodic_worley(h, w, 14, 5, rng, aspect=4.0)
        plates = norm01(f2 - f1)
        hgt = np.clip(plates * 3.0, 0, 1) ** 0.6 * 0.8 + 0.12 * fine + 0.1 * med
        alb = ramp(norm01(hgt), [(0, (0.10, 0.07, 0.05)), (0.45, (0.25, 0.19, 0.14)),
                                 (0.8, (0.38, 0.31, 0.26)), (1, (0.45, 0.40, 0.36))])
    elif kind == "hemlock":
        f1, f2, _ = periodic_worley(h, w, 26, 7, rng, aspect=3.0)
        hgt = np.clip(norm01(f2 - f1) * 2.5, 0, 1) ** 0.7 * 0.7 + 0.2 * fine + 0.1 * med
        alb = ramp(norm01(hgt), [(0, (0.14, 0.06, 0.04)), (0.5, (0.33, 0.17, 0.11)),
                                 (1, (0.48, 0.32, 0.25))])
    elif kind == "redoak":
        ridge = 1 - np.abs(periodic_noise(h, w, 3, 9, rng, 2.4))
        hgt = np.clip((ridge - 0.55) * 3.0, 0, 1)
        hgt = np.minimum(hgt, 0.75) / 0.75  # flat-topped "ski track" ridges
        hgt = hgt * 0.8 + 0.12 * fine + 0.08 * med
        base = ramp(norm01(hgt), [(0, (0.20, 0.09, 0.07)), (0.35, (0.24, 0.17, 0.14)),
                                  (0.7, (0.36, 0.33, 0.31)), (1, (0.47, 0.45, 0.43))])
        alb = base
    elif kind == "whiteoak":
        f1, f2, _ = periodic_worley(h, w, 30, 9, rng, aspect=2.2)
        hgt = np.clip(norm01(f2 - f1) * 3.0, 0, 1) ** 0.5 * 0.7 + 0.2 * fine + 0.1 * med
        alb = ramp(norm01(hgt), [(0, (0.22, 0.21, 0.19)), (0.4, (0.44, 0.42, 0.39)),
                                 (1, (0.66, 0.64, 0.60))])
    elif kind == "chestnut":
        yy, xx = np.mgrid[0:h, 0:w]
        # Interlacing diagonal ridges: two crossing low-frequency ridge fields.
        a = 1 - np.abs(periodic_noise(h, w, 4, 8, rng, 2.4))
        b = 1 - np.abs(periodic_noise(h, w, 4, 8, rng, 2.4))
        # shear one of them by rolling rows so the ridges twist slightly (keeps tiling)
        sh = ((yy[:, 0] / h) * w * 1.0).astype(int)
        b = np.stack([np.roll(b[i], sh[i]) for i in range(h)])
        ridge = np.maximum(a, b)
        hgt = np.clip((ridge - 0.5) * 2.6, 0, 1) * 0.8 + 0.12 * fine + 0.08 * med
        alb = ramp(norm01(hgt), [(0, (0.14, 0.10, 0.08)), (0.45, (0.30, 0.25, 0.21)),
                                 (1, (0.50, 0.46, 0.42))])
    elif kind == "shaggy":
        f1, f2, idx = periodic_worley(h, w, 9, 6, rng, aspect=6.0)
        plates = np.clip(norm01(f2 - f1) * 2.2, 0, 1)
        lift = rng.uniform(0.4, 1.0, idx.max() + 1)[idx]  # each plate sits at its own depth
        hgt = plates ** 0.5 * lift * 0.8 + 0.12 * fine + 0.08 * med
        alb = ramp(norm01(hgt), [(0, (0.12, 0.10, 0.08)), (0.4, (0.32, 0.29, 0.25)),
                                 (1, (0.55, 0.52, 0.47))])
    elif kind == "smooth":
        mott = periodic_noise(h, w, 10, 6, rng, 1.6)
        hgt = 0.5 + 0.06 * fine + 0.04 * med
        alb = ramp(norm01(mott * 0.6 + fine * 0.2), [(0, (0.33, 0.34, 0.33)), (0.5, (0.50, 0.51, 0.50)),
                                                     (1, (0.62, 0.62, 0.60))])
        # sparse dark "eyes" where branches dropped
        eyes = np.clip(periodic_noise(h, w, 20, 3, rng, 3.0) - 0.75, 0, 1) * 4
        alb *= (1 - 0.5 * eyes)[..., None]
    elif kind == "birch":
        base = periodic_noise(h, w, 8, 5, rng, 1.6)
        alb = ramp(norm01(base + 0.2 * fine), [(0, (0.42, 0.33, 0.20)), (0.5, (0.62, 0.52, 0.36)),
                                               (1, (0.75, 0.68, 0.53))])
        hgt = 0.5 + 0.05 * fine
        # horizontal lenticels: short dark dashes
        img = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(img)
        r = random.Random(seed)
        for _ in range(900):
            x, y = r.uniform(0, w), r.uniform(0, h)
            ln = r.uniform(6, 22)
            for ox in (-w, 0, w):
                for oy in (-h, 0, h):
                    d.line([(x + ox, y + oy), (x + ln + ox, y + oy)], fill=255, width=r.choice([1, 2, 2, 3]))
        lent = np.asarray(img, dtype=np.float64) / 255.0
        # peeling curls: horizontal bright/dark bands
        curls = np.clip(periodic_noise(h, w, 60, 2, rng, 3.0) - 0.55, 0, 1) * 3
        alb = alb * (1 - 0.55 * lent[..., None]) + 0.12 * curls[..., None]
        hgt = hgt - 0.15 * lent + 0.2 * curls
    else:
        raise ValueError(kind)

    # Furrow darkening (cheap AO) and slight per-strip colour noise.
    ao = 0.55 + 0.45 * norm01(hgt)
    alb = alb * ao[..., None] * (1 + 0.06 * med[..., None])
    return np.clip(alb, 0, 1), norm01(hgt)


def height_to_normal(hgt, strength):
    dx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 0.5
    dy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 0.5
    nx, ny, nz = -dx * strength, dy * strength, np.ones_like(hgt)  # OpenGL (+Y up in image space)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / l, ny / l, nz / l], -1)
    return n * 0.5 + 0.5


def build_bark():
    alb = np.zeros((ATLAS, ATLAS, 3))
    nrm = np.zeros((ATLAS, ATLAS, 3))
    strengths = {"pine": 18, "hemlock": 14, "redoak": 16, "whiteoak": 14, "chestnut": 16,
                 "shaggy": 16, "smooth": 5, "birch": 8}
    for i, kind in enumerate(BARK_STRIPS):
        a, hgt = bark_strip(kind, 1650 + i * 31)
        alb[:, i * STRIP_W:(i + 1) * STRIP_W] = a
        nrm[:, i * STRIP_W:(i + 1) * STRIP_W] = height_to_normal(hgt, strengths[kind])
        print("bark", kind, "done")
    Image.fromarray((alb ** (1 / 1.0) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_TreeBark_D.png"))
    Image.fromarray((nrm * 255).astype(np.uint8)).save(os.path.join(OUT, "T_TreeBark_N.png"))


# ----------------------------------------------------------------------------- leaves

def leaf_outline(kind, n=48, r=None):
    """Closed polygon for one leaf in leaf space: base (0,0), tip (0,1), width ~ +/-0.5."""
    r = r or random.Random()
    pts_r, pts_l = [], []
    for i in range(n + 1):
        t = i / n
        if kind == "ellipse":       # beech, birch, chestnut, witch-hazel, serviceberry, laurel
            w = 0.32 * math.sin(math.pi * t) ** 0.8 * (1 - 0.25 * t)
        elif kind == "lance":       # chestnut (long), sumac / hickory leaflets
            w = 0.18 * math.sin(math.pi * t) ** 0.9
        elif kind == "obovate":     # witch-hazel, hickory terminal leaflet
            w = 0.34 * math.sin(math.pi * t ** 0.8) ** 0.9
        elif kind == "redoak":
            env = 0.42 * math.sin(math.pi * t) ** 0.7
            lobe = abs(math.sin(4.5 * math.pi * t)) ** 0.35
            w = env * (0.35 + 0.65 * lobe) if 0.08 < t < 0.92 else env * 0.4
        elif kind == "whiteoak":
            env = 0.40 * math.sin(math.pi * t ** 0.9) ** 0.7
            lobe = abs(math.sin(3.5 * math.pi * t)) ** 1.1
            w = env * (0.45 + 0.55 * lobe)
        else:
            w = 0.3 * math.sin(math.pi * t)
        pts_r.append((w, t))
        pts_l.append((-w, t))
    return pts_r + pts_l[::-1]


def palmate_outline(lobes, depth, serr, n=220, lobe_w=0.42):
    """Palmate (maple) leaf around a centre at (0, 0.42); petiole attaches at (0,0).
    lobes: list of (angle_from_up_rad, length) ; depth: how deep the sinuses cut (0..1)."""
    cx, cy = 0.0, 0.42
    pts = []
    for i in range(n):
        th = -math.pi + 2 * math.pi * i / n
        rr = 0.5 * (1 - depth) * 0.6
        for a, ln in lobes:
            d = (th - a + math.pi) % (2 * math.pi) - math.pi
            rr = max(rr, ln * math.exp(-(d / lobe_w) ** 2))
        rr *= 1 - 0.8 * math.exp(-((abs(th) - math.pi) / 0.25) ** 2)  # notch at the petiole
        rr *= 1 + serr * (1 if i % 9 == 0 else 0)
        pts.append((cx + rr * math.sin(th), cy + rr * math.cos(th)))
    return pts


def clip_half(poly, keep_left):
    """Clip a polygon to x<=0 (keep_left) or x>=0 in leaf space (Sutherland-Hodgman)."""
    def inside(p):
        return p[0] <= 0 if keep_left else p[0] >= 0
    out = []
    m = len(poly)
    for i in range(m):
        a, b = poly[i], poly[(i + 1) % m]
        ia, ib = inside(a), inside(b)
        if ia:
            out.append(a)
        if ia != ib:
            t = a[0] / (a[0] - b[0] + 1e-12)
            out.append((0.0, a[1] + (b[1] - a[1]) * t))
    return out


def serrate(poly, amount, teeth):
    if amount <= 0:
        return poly
    out = []
    m = len(poly)
    for i, (x, y) in enumerate(poly):
        k = 1 + amount * (1 if (i % max(1, m // teeth)) == 0 else 0)
        out.append((x * k, y))
    return out


def jitter_color(base, r, hv=0.05, sv=0.12, lv=0.12):
    import colorsys
    h, l, s = colorsys.rgb_to_hls(*base)
    h = (h + r.uniform(-hv, hv)) % 1
    l = min(1, max(0, l * (1 + r.uniform(-lv, lv))))
    s = min(1, max(0, s * (1 + r.uniform(-sv, sv))))
    return colorsys.hls_to_rgb(h, l, s)


def to255(c):
    return tuple(int(max(0, min(1, v)) * 255) for v in c)


class Spray:
    """Draws one leaf spray into a square RGBA cell at 2x resolution."""

    def __init__(self, size, seed):
        self.S = size * 2
        self.img = Image.new("RGBA", (self.S, self.S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self.r = random.Random(seed)

    def px(self, x, y):
        # cell space: x in [-0.5, 0.5], y in [0, 1] (0 = bottom/attachment)
        return ((x + 0.5) * self.S, (1 - y) * self.S)

    def twig(self, pts, width, col):
        self.d.line([self.px(*p) for p in pts], fill=to255(col) + (255,), width=max(1, int(width * self.S)), joint="curve")

    def leaf(self, poly, at, ang, scale, col, midrib=True, veins=None):
        ca, sa = math.cos(ang), math.sin(ang)

        def tf(pts):
            return [self.px(at[0] + (x * ca - y * sa) * scale, at[1] + (x * sa + y * ca) * scale) for x, y in pts]
        # whole leaf, then the shadowed half: reads as a leaf folded along its midrib
        self.d.polygon(tf(poly), fill=to255(col) + (255,))
        half = clip_half(poly, keep_left=self.r.random() < 0.5)
        if len(half) >= 3:
            self.d.polygon(tf(half), fill=to255([c * 0.78 for c in col]) + (255,))
        # base-to-tip brightness: leaf tips catch more light
        tip = [(x * 0.55, 0.55 + (y - 0.55) * 0.55) for x, y in poly] if not veins else None
        if tip:
            self.d.polygon(tf(tip), fill=to255([min(1, c * 1.08) for c in col]) + (255,))
            if len(half) >= 3:
                th = clip_half(tip, keep_left=half[0][0] <= 0 if half else True)
                if len(th) >= 3:
                    self.d.polygon(tf(th), fill=to255([c * 0.84 for c in col]) + (255,))
        self.d.line(tf(poly) + [tf(poly)[0]], fill=to255([c * 0.6 for c in col]) + (255,), width=2)
        vc = to255([min(1, c * 1.3 + 0.05) for c in col]) + (255,)
        vw = max(1, int(self.S * 0.0025))
        if veins:
            for seg in veins:
                self.d.line(tf(seg), fill=vc, width=vw)
        elif midrib:
            ys = [p[1] for p in poly]
            top = max(ys)
            self.d.line(tf([(0, 0), (0, top * 0.95)]), fill=vc, width=max(1, int(self.S * 0.004)))
            # pinnate secondary veins
            for k in range(1, 7):
                t = top * (0.12 + 0.13 * k)
                w = max([abs(p[0]) for p in poly if abs(p[1] - t) < 0.06] or [0.1])
                for sd in (-1, 1):
                    self.d.line(tf([(0, t), (sd * w * 0.6, t + w * 0.4)]), fill=vc, width=vw)

    def needles(self, at, ang, length, count, spread, col, width=2):
        for k in range(count):
            a = ang + self.r.uniform(-spread, spread)
            ln = length * self.r.uniform(0.75, 1.0)
            end = (at[0] - math.sin(a) * ln, at[1] + math.cos(a) * ln)
            mid = ((at[0] + end[0]) / 2 + self.r.uniform(-0.01, 0.01), (at[1] + end[1]) / 2)
            c = jitter_color(col, self.r, 0.02, 0.1, 0.15)
            self.d.line([self.px(*at), self.px(*mid), self.px(*end)], fill=to255(c) + (255,), width=width, joint="curve")

    def result(self, size):
        im = self.img.resize((size, size), Image.LANCZOS)
        return im


def draw_cell(kind, size, seed):
    sp = Spray(size, seed)
    r = sp.r
    G = {  # base leaf colours (linear-ish sRGB)
        "dark": (0.13, 0.25, 0.08), "mid": (0.20, 0.36, 0.10), "light": (0.30, 0.45, 0.14),
        "blue": (0.14, 0.27, 0.15), "yellow": (0.32, 0.45, 0.12),
    }
    twig_col = (0.25, 0.18, 0.12)

    def alternate_spray(shape, n_leaves, leaf_scale, base_col, angle=0.9, curve=0.08, serr=0.0, outline=None, veins=None):
        stem = [(0, 0)]
        for i in range(1, 9):
            t = i / 8
            stem.append((curve * math.sin(t * 2.2) * (1 if r.random() < 0.5 else -1), 0.12 + 0.56 * t))
        sp.twig(stem, 0.008, twig_col)
        for i in range(n_leaves):
            t = 0.12 + 0.86 * i / max(1, n_leaves - 1)
            k = min(len(stem) - 2, int(t * (len(stem) - 1)))
            f = t * (len(stem) - 1) - k
            at = (stem[k][0] * (1 - f) + stem[k + 1][0] * f, stem[k][1] * (1 - f) + stem[k + 1][1] * f)
            side = 1 if i % 2 == 0 else -1
            ang = side * angle * r.uniform(0.7, 1.1) * (1 - 0.6 * t)
            sc = leaf_scale * r.uniform(0.8, 1.15) * (0.75 + 0.35 * math.sin(math.pi * min(1, t + 0.15)))
            poly = outline() if outline else serrate(leaf_outline(shape, r=r), serr, 26)
            sp.leaf(poly, at, ang, sc, jitter_color(base_col, r), veins=veins)

    if kind == "whitepine":
        # branched spray: leader + side shoots, each densely tufted with soft 5-needle bundles
        shoots = [((0, 0.0), (0.0, 0.93))]
        for k in range(5):
            t = 0.2 + 0.14 * k
            side = -1 if k % 2 else 1
            shoots.append(((0, t), (side * (0.30 - 0.04 * k), t + 0.22)))
        for (a0, a1) in shoots:
            sp.twig([a0, a1], 0.008, twig_col)
        for (a0, a1) in shoots:
            for i in range(26):
                u = 0.1 + 0.9 * i / 25
                at = (a0[0] + (a1[0] - a0[0]) * u, a0[1] + (a1[1] - a0[1]) * u)
                base_ang = math.atan2(-(a1[0] - a0[0]), (a1[1] - a0[1]))
                sp.needles(at, base_ang + r.uniform(-0.9, 0.9), 0.16 * r.uniform(0.8, 1.1), 5, 0.3,
                           jitter_color(G["blue"], r, 0.02, 0.1, 0.2), 5)
    elif kind == "hemlock":
        # flat, lacy spray: leader with alternate side shoots, short flat needles in two ranks
        sp.twig([(0, 0), (0.0, 0.95)], 0.008, twig_col)
        shoots = []
        for i in range(12):
            t = 0.1 + 0.8 * i / 11
            side = -1 if i % 2 else 1
            ln = 0.42 * (1 - 0.6 * t)
            a = side * 1.05
            shoots.append(((0, t), (-math.sin(a) * ln, t + math.cos(a) * ln)))
            # tertiary shoots
            for k in range(2):
                u = 0.4 + 0.3 * k
                q = (-math.sin(a) * ln * u, t + math.cos(a) * ln * u)
                a2 = a + side * 0.7
                l2 = ln * 0.35
                shoots.append((q, (q[0] - math.sin(a2) * l2, q[1] + math.cos(a2) * l2)))
        shoots.append(((0, 0.05), (0, 0.97)))
        for (a0, a1) in shoots:
            sp.twig([a0, a1], 0.004, twig_col)
            ang = math.atan2(-(a1[0] - a0[0]), (a1[1] - a0[1]))
            seg = math.hypot(a1[0] - a0[0], a1[1] - a0[1])
            for j in range(max(4, int(seg / 0.012))):
                u = j / max(1, int(seg / 0.012) - 1)
                q = (a0[0] + (a1[0] - a0[0]) * u, a0[1] + (a1[1] - a0[1]) * u)
                for s2 in (-1, 1):
                    sp.needles(q, ang + s2 * 1.35, 0.045, 1, 0.12, jitter_color(G["dark"], r, 0.02, 0.1, 0.2), 6)
    elif kind == "redoak":
        alternate_spray("redoak", 9, 0.40, G["mid"], 0.9)
    elif kind == "whiteoak":
        alternate_spray("whiteoak", 9, 0.38, (0.20, 0.33, 0.12), 0.9)
    elif kind == "chestnut":
        alternate_spray("lance", 11, 0.46, G["mid"], 0.8, serr=0.18)
    elif kind == "sugarmaple":
        L = [(0, 0.48), (0.85, 0.42), (-0.85, 0.42), (1.75, 0.26), (-1.75, 0.26)]

        def o():
            return palmate_outline(L, 0.6, 0.03, lobe_w=0.5)
        alternate_spray(None, 7, 0.52, G["mid"], 1.0, outline=o,
                        veins=[[(0, 0.42), (math.sin(a) * l * 0.9, 0.42 + math.cos(a) * l * 0.9)] for a, l in L])
    elif kind == "redmaple":
        L = [(0, 0.45), (0.95, 0.38), (-0.95, 0.38), (2.0, 0.16), (-2.0, 0.16)]

        def o():
            return palmate_outline(L, 0.4, 0.05, lobe_w=0.45)
        alternate_spray(None, 8, 0.46, (0.22, 0.35, 0.10), 1.0, outline=o,
                        veins=[[(0, 0.42), (math.sin(a) * l * 0.9, 0.42 + math.cos(a) * l * 0.9)] for a, l in L])
    elif kind == "beech":
        alternate_spray("ellipse", 13, 0.30, G["light"], 1.1, serr=0.08)
    elif kind == "yellowbirch":
        alternate_spray("ellipse", 13, 0.28, G["yellow"], 1.0, serr=0.10)
    elif kind == "hickory":
        # pinnately compound: 5 leaflets per leaf, two leaves per spray
        sp.twig([(0, 0), (0, 0.3)], 0.01, twig_col)
        for li, (ang0, ln) in enumerate([(-0.45, 0.75), (0.5, 0.65)]):
            ca, sa = math.cos(ang0), math.sin(ang0)
            base = (0, 0.25)
            tip = (base[0] - sa * ln, base[1] + ca * ln)
            sp.twig([base, tip], 0.005, (0.3, 0.32, 0.12))
            for k, u in enumerate([0.35, 0.35, 0.7, 0.7, 1.0]):
                p = (base[0] + (tip[0] - base[0]) * u, base[1] + (tip[1] - base[1]) * u)
                side = 0 if k == 4 else (1 if k % 2 == 0 else -1)
                sc = 0.30 if k >= 2 else 0.22
                sp.leaf(serrate(leaf_outline("obovate", r=r), 0.06, 30), p, ang0 + side * 0.9, sc, jitter_color(G["mid"], r))
    elif kind == "stripedmaple":
        L = [(0, 0.5), (0.6, 0.44), (-0.6, 0.44)]

        def o():
            return palmate_outline(L, 0.1, 0.02, lobe_w=0.55)
        alternate_spray(None, 6, 0.55, G["light"], 1.0, outline=o,
                        veins=[[(0, 0.42), (math.sin(a) * l * 0.9, 0.42 + math.cos(a) * l * 0.9)] for a, l in L])
    elif kind == "witchhazel":
        alternate_spray("obovate", 10, 0.32, (0.24, 0.38, 0.12), 1.0, serr=0.12)
    elif kind == "serviceberry":
        alternate_spray("ellipse", 14, 0.26, G["mid"], 1.0, serr=0.06)
    elif kind == "laurel":
        # whorls of glossy elliptic leaves at the twig ends
        sp.twig([(0, 0), (0, 0.45)], 0.012, twig_col)
        for i in range(12):
            a = -1.6 + 3.2 * i / 11 + r.uniform(-0.1, 0.1)
            sp.leaf(leaf_outline("lance", r=r), (0, 0.42), a, 0.42 * r.uniform(0.85, 1.1), jitter_color(G["dark"], r, lv=0.2))
    elif kind == "sumac":
        sp.twig([(0, 0), (0.0, 0.97)], 0.008, (0.45, 0.25, 0.18))
        for k in range(13):
            u = 0.1 + 0.85 * k / 12
            side = 1 if k % 2 == 0 else -1
            if k == 12:
                side = 0
            sp.leaf(serrate(leaf_outline("lance", r=r), 0.25, 30), (0, u), side * 1.15, 0.28, jitter_color(G["mid"], r))
    elif kind == "fern":
        stem = [(0, 0), (0.03, 0.5), (0, 0.98)]
        sp.twig(stem, 0.006, (0.25, 0.35, 0.10))
        for k in range(22):
            u = 0.08 + 0.9 * k / 21
            for side in (-1, 1):
                ln = 0.34 * math.sin(math.pi * min(1, u * 1.05)) ** 0.8
                at = (0.03 * math.sin(u * 3), u)
                a = side * 1.25
                end = (at[0] - math.sin(a) * ln, at[1] + math.cos(a) * ln)
                sp.twig([at, end], 0.004, (0.22, 0.40, 0.10))
                for j in range(8):
                    v = (j + 0.5) / 8
                    p = (at[0] + (end[0] - at[0]) * v, at[1] + (end[1] - at[1]) * v)
                    sp.leaf(leaf_outline("ellipse", 12, r), p, a + side * 0.7, 0.05 * (1 - 0.5 * v), jitter_color((0.22, 0.40, 0.10), r), midrib=False)
    # ------------------------------------------------------------------ coastal (Roanoke Island) set
    elif kind in ("loblolly", "longleaf"):
        long_ = kind == "longleaf"
        shoots = [((0, 0.0), (0.0, 0.9))]
        nside = 3 if long_ else 5
        for k in range(nside):
            t = 0.25 + (0.5 / nside) * k
            side = -1 if k % 2 else 1
            shoots.append(((0, t), (side * (0.26 - 0.03 * k), t + 0.2)))
        for (a0, a1) in shoots:
            sp.twig([a0, a1], 0.012 if long_ else 0.009, (0.35, 0.24, 0.15))
        for (a0, a1) in shoots:
            n = 9 if long_ else 18
            for i in range(n):
                u = 0.35 + 0.65 * i / max(1, n - 1)
                at = (a0[0] + (a1[0] - a0[0]) * u, a0[1] + (a1[1] - a0[1]) * u)
                base_ang = math.atan2(-(a1[0] - a0[0]), (a1[1] - a0[1]))
                ln = (0.42 if long_ else 0.2) * r.uniform(0.85, 1.1)
                sp.needles(at, base_ang + r.uniform(-1.3, 1.3), ln, 6 if long_ else 3, 0.35,
                           jitter_color((0.24, 0.34, 0.12), r, 0.02, 0.1, 0.2), 4 if long_ else 4)
    elif kind == "liveoak":
        alternate_spray("ellipse", 22, 0.13, (0.12, 0.22, 0.08), 1.1, curve=0.05)
        # a second twig gives the dense, small-leaved look
        alternate_spray("ellipse", 16, 0.12, (0.15, 0.25, 0.09), 1.0, curve=0.12)
    elif kind == "redcedar":
        # scale-leaved sprays: dense tufts of short, thick, dark blue-green branchlets
        sp.twig([(0, 0), (0.0, 0.9)], 0.01, (0.35, 0.22, 0.15))
        for i in range(60):
            t = 0.15 + 0.8 * r.random()
            at = (r.uniform(-0.03, 0.03), t)
            a = r.uniform(-1.3, 1.3)
            ln = 0.12 + 0.18 * (1 - abs(t - 0.55) * 1.4) * r.uniform(0.6, 1.0)
            end = (at[0] - math.sin(a) * ln, at[1] + math.cos(a) * ln)
            c = jitter_color((0.13, 0.22, 0.13), r, 0.02, 0.1, 0.25)
            sp.d.line([sp.px(*at), sp.px(*end)], fill=to255(c) + (255,), width=10)
            for j in range(5):
                u = 0.3 + 0.7 * j / 4
                q = (at[0] + (end[0] - at[0]) * u, at[1] + (end[1] - at[1]) * u)
                for s2 in (-1, 1):
                    sp.needles(q, a + s2 * 0.7, 0.05, 1, 0.1, c, 7)
    elif kind == "sweetgum":
        L = [(0, 0.48), (1.0, 0.46), (-1.0, 0.46), (2.0, 0.38), (-2.0, 0.38)]

        def o():
            return palmate_outline(L, 0.75, 0.03, lobe_w=0.33)
        alternate_spray(None, 7, 0.5, (0.18, 0.33, 0.10), 1.0, outline=o,
                        veins=[[(0, 0.42), (math.sin(a) * l * 0.9, 0.42 + math.cos(a) * l * 0.9)] for a, l in L])
    elif kind == "wateroak":
        alternate_spray("obovate", 14, 0.26, (0.18, 0.32, 0.10), 1.0)
    elif kind == "baldcypress":
        # flat feathery sprays, soft light green
        sp.twig([(0, 0), (0.0, 0.95)], 0.006, (0.38, 0.26, 0.17))
        for i in range(12):
            t = 0.1 + 0.8 * i / 11
            for side in (-1, 1):
                a = side * 1.2
                ln = 0.32 * (1 - 0.5 * t)
                at = (0, t + side * 0.01)
                end = (at[0] - math.sin(a) * ln, at[1] + math.cos(a) * ln)
                sp.twig([at, end], 0.003, (0.30, 0.40, 0.18))
                for j in range(16):
                    u = j / 15
                    q = (at[0] + (end[0] - at[0]) * u, at[1] + (end[1] - at[1]) * u)
                    for s2 in (-1, 1):
                        sp.needles(q, a + s2 * 1.45, 0.03, 1, 0.08, jitter_color((0.33, 0.47, 0.17), r, 0.02, 0.1, 0.15), 5)
    elif kind == "blackgum":
        alternate_spray("obovate", 12, 0.3, (0.14, 0.27, 0.08), 1.0)
    elif kind == "redbay":
        alternate_spray("lance", 12, 0.34, (0.16, 0.28, 0.10), 0.9)
    elif kind == "waxmyrtle":
        alternate_spray("lance", 18, 0.22, (0.26, 0.36, 0.14), 0.9, serr=0.08)
    elif kind == "yaupon":
        alternate_spray("ellipse", 26, 0.09, (0.16, 0.28, 0.10), 1.2, curve=0.1)
        alternate_spray("ellipse", 20, 0.09, (0.18, 0.30, 0.10), 1.1, curve=0.15)
    elif kind in ("spartina", "needlerush", "beachgrass", "meadowgrass"):
        cols = {"spartina": (0.42, 0.48, 0.20), "needlerush": (0.22, 0.27, 0.18),
                "beachgrass": (0.55, 0.52, 0.32), "meadowgrass": (0.30, 0.40, 0.14)}
        n = {"spartina": 70, "needlerush": 110, "beachgrass": 50, "meadowgrass": 120}[kind]
        for i in range(n):
            x0 = r.gauss(0, 0.06)
            lean = r.gauss(0, 0.35)
            ln = r.uniform(0.55, 0.98)
            bend = r.uniform(-0.15, 0.15) if kind != "needlerush" else r.uniform(-0.03, 0.03)
            pts = [(x0 + (math.sin(lean) * ln * t) + bend * t * t, t * ln * math.cos(lean * 0.6)) for t in (0, 0.33, 0.66, 1.0)]
            c = jitter_color(cols[kind], r, 0.03, 0.15, 0.25)
            w = 5 if kind == "spartina" else (4 if kind != "needlerush" else 3)
            # tapering blade: draw as two lines narrowing to the tip
            for k in range(3):
                sp.d.line([sp.px(*pts[k]), sp.px(*pts[k + 1])], fill=to255([cc * (0.85 + 0.1 * k) for cc in c]) + (255,), width=max(1, w - k))
        if kind == "beachgrass":
            for i in range(6):   # sea-oat seed heads
                x = r.uniform(-0.2, 0.2)
                y = r.uniform(0.75, 0.95)
                for j in range(8):
                    sp.leaf(leaf_outline("ellipse", 10, r), (x + r.uniform(-0.03, 0.03), y - j * 0.025), r.uniform(-1, 1), 0.04, (0.65, 0.58, 0.38), midrib=False)
    else:
        raise ValueError(kind)
    return sp.result(size)


def dilate_rgb(rgba):
    a = rgba[..., 3]
    mask = a < 8
    if not mask.any():
        return rgba
    _, (iy, ix) = ndimage.distance_transform_edt(mask, return_indices=True)
    out = rgba.copy()
    out[..., :3] = rgba[iy, ix, :3]
    # soften the filled area so mips don't show hard colour edges
    blur = ndimage.uniform_filter(out[..., :3].astype(np.float32), size=(9, 9, 1))
    out[..., :3] = np.where(mask[..., None], blur, out[..., :3]).astype(np.uint8)
    return out


def build_leaves(cells=None, out_name="T_TreeLeaf_D.png"):
    cells = cells or LEAF_CELLS
    cell = ATLAS // 4
    atlas = Image.new("RGBA", (ATLAS, ATLAS), (0, 0, 0, 0))
    for i, kind in enumerate(cells):
        im = draw_cell(kind, cell, 900 + i)
        cx, cy = i % 4, i // 4
        atlas.paste(im, (cx * cell, cy * cell))
        print("leaf", kind, "done")
    arr = np.array(atlas)
    # subtle low-frequency light/colour variation so repeated cards don't read as copies
    rng = np.random.default_rng(7)
    var = periodic_noise(ATLAS, ATLAS, 24, 24, rng, 1.8)
    arr[..., :3] = np.clip(arr[..., :3].astype(np.float32) * (0.92 + 0.16 * var[..., None]), 0, 255).astype(np.uint8)
    # Crisp alpha for alpha-test; keep a little gradient for alpha-to-coverage / dither.
    a = arr[..., 3].astype(np.float32) / 255.0
    arr[..., 3] = (np.clip((a - 0.5) * 3 + 0.5, 0, 1) * 255).astype(np.uint8)
    arr = dilate_rgb(arr)
    Image.fromarray(arr).save(os.path.join(OUT, out_name))


def write_layout():
    cell = 1.0 / 4
    layout = {
        "atlas_size": ATLAS,
        "bark_strips": {k: [i / 8, (i + 1) / 8] for i, k in enumerate(BARK_STRIPS)},
        # UV rect per leaf cell: [u0, v0, u1, v1] with v measured from the TOP of the image (UE/DirectX
        # convention). gen_trees.py converts to Blender's bottom-up V.
        "leaf_cells": {k: [(i % 4) * cell, (i // 4) * cell, (i % 4 + 1) * cell, (i // 4 + 1) * cell]
                       for i, k in enumerate(LEAF_CELLS)},
        "coast_cells": {k: [(i % 4) * cell, (i // 4) * cell, (i % 4 + 1) * cell, (i // 4 + 1) * cell]
                        for i, k in enumerate(COAST_CELLS)},
    }
    with open(os.path.join(OUT, "atlas_layout.json"), "w") as f:
        json.dump(layout, f, indent=1)


if __name__ == "__main__":
    import sys as _sys
    write_layout()
    if "--coast-only" not in _sys.argv:
        build_leaves()
        build_bark()
    build_leaves(COAST_CELLS, "T_CoastLeaf_D.png")
    print("wrote", OUT)
