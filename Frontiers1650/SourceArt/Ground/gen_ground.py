"""
Self-made, tileable ground textures for the Frontiers: 1650 forest floor (no photos, no third-party data).

Outputs (1024 x 1024, tile in both axes):
  T_Ground_LeafLitter_D.png / _N.png
  T_Ground_DirtPath_D.png  / _N.png
  T_Ground_GrassMoss_D.png / _N.png
_D: RGB base colour, A = roughness.  _N: tangent-space normal (OpenGL / +Y; tick "Flip Green Channel" in UE).
Run: python3 gen_ground.py   (needs numpy, pillow, scipy; reuses helpers from ../Trees/Tools/gen_textures.py)
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Trees", "Tools"))
from gen_textures import height_to_normal, norm01, periodic_noise, periodic_worley, ramp  # noqa: E402

N = 1024


def wrap_draw(draw_fn, size, oversample=2):
    """Draw with wrap-around: everything is drawn 9 times offset by the tile size."""
    S = size * oversample
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def poly(pts, fill):
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                d.polygon([(x * S + ox, y * S + oy) for x, y in pts], fill=fill)

    def line(pts, fill, width):
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                d.line([(x * S + ox, y * S + oy) for x, y in pts], fill=fill, width=width)
    draw_fn(poly, line)
    return img.resize((size, size), Image.LANCZOS)


def leaf_litter():
    rng = np.random.default_rng(1)
    r = random.Random(1)
    soil = norm01(periodic_noise(N, N, 40, 40, rng, 2.0))
    base = ramp(soil, [(0, (0.07, 0.05, 0.035)), (1, (0.16, 0.11, 0.07))])
    hgt = soil * 0.2
    cols = [(0.30, 0.19, 0.09), (0.36, 0.25, 0.12), (0.26, 0.16, 0.08), (0.34, 0.29, 0.16),
            (0.24, 0.18, 0.11), (0.40, 0.30, 0.15), (0.28, 0.13, 0.07), (0.20, 0.16, 0.10)]
    layers = []
    for layer in range(3):
        def draw(poly, line, layer=layer):
            for _ in range(260):
                cx, cy = r.random(), r.random()
                a = r.uniform(0, 2 * math.pi)
                L = r.uniform(0.025, 0.06)
                w = L * r.uniform(0.3, 0.55)
                kind = r.random()
                pts = []
                for i in range(24):
                    t = i / 23
                    ww = w * math.sin(math.pi * t) ** 0.8
                    if kind < 0.4:  # lobed (oak)
                        ww *= 0.6 + 0.4 * abs(math.sin(4.5 * math.pi * t))
                    pts.append((ww, t * L))
                pts = pts + [(-x, y) for x, y in pts[::-1]]
                ca, sa = math.cos(a), math.sin(a)
                c = r.choice(cols)
                k = r.uniform(0.75, 1.15) * (0.7 + 0.15 * layer)
                poly([(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts],
                     tuple(int(min(1, v * k) * 255) for v in c) + (255,))
                line([(cx, cy), (cx - sa * L, cy + ca * L)], tuple(int(min(1, v * k * 0.7) * 255) for v in c) + (255,), 2)
        layers.append(np.asarray(wrap_draw(draw, N), dtype=np.float64) / 255.0)
    alb = base.copy()
    for i, lay in enumerate(layers):
        a = lay[..., 3:4]
        alb = alb * (1 - a) + lay[..., :3] * a
        hgt = np.maximum(hgt, lay[..., 3] * (0.4 + 0.2 * i))
    # twigs
    def twigs(poly, line):
        for _ in range(40):
            x, y = r.random(), r.random()
            a = r.uniform(0, 2 * math.pi)
            L = r.uniform(0.05, 0.15)
            line([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], (60, 42, 28, 255), r.choice([3, 4, 5]))
    tw = np.asarray(wrap_draw(twigs, N), dtype=np.float64) / 255.0
    alb = alb * (1 - tw[..., 3:4]) + tw[..., :3] * tw[..., 3:4]
    hgt = np.maximum(hgt, tw[..., 3] * 0.9)
    rough = 0.85 - 0.1 * norm01(hgt)
    return alb, hgt, rough


def dirt_path():
    rng = np.random.default_rng(2)
    n1 = periodic_noise(N, N, 12, 12, rng, 2.0)
    n2 = periodic_noise(N, N, 60, 60, rng, 2.2)
    f1, f2, idx = periodic_worley(N, N, 22, 22, rng)
    pebbles = np.clip((0.32 - f1) * 3.0, 0, 1) ** 0.7 * (rng.uniform(0, 1, idx.max() + 1)[idx] > 0.8)
    hgt = 0.4 + 0.25 * n1 + 0.1 * n2 + 0.5 * pebbles
    alb = ramp(norm01(n1 * 0.6 + n2 * 0.4), [(0, (0.17, 0.12, 0.08)), (0.5, (0.27, 0.20, 0.13)), (1, (0.36, 0.28, 0.19))])
    peb_col = ramp(norm01(periodic_noise(N, N, 80, 80, rng, 1.5)), [(0, (0.22, 0.20, 0.17)), (1, (0.36, 0.33, 0.29))])
    alb = alb * (1 - pebbles[..., None]) + peb_col * pebbles[..., None]
    alb *= (0.8 + 0.2 * norm01(hgt))[..., None]
    rough = 0.9 - 0.25 * pebbles
    return alb, norm01(hgt), rough


def grass_moss():
    rng = np.random.default_rng(3)
    r = random.Random(3)
    moss = norm01(periodic_noise(N, N, 30, 30, rng, 1.8))
    alb = ramp(moss, [(0, (0.10, 0.12, 0.04)), (0.5, (0.18, 0.24, 0.07)), (1, (0.28, 0.33, 0.10))])
    hgt = moss * 0.3 + 0.1 * periodic_noise(N, N, 200, 200, rng, 2.0)

    def blades(poly, line):
        for _ in range(5000):
            x, y = r.random(), r.random()
            a = r.uniform(0, 2 * math.pi)
            L = r.uniform(0.008, 0.022)
            g = r.uniform(0.6, 1.2)
            c = (int(70 * g), int(95 * g), int(30 * g), 255) if r.random() < 0.8 else (int(110 * g), int(95 * g), int(50 * g), 255)
            line([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], c, 2)
    bl = np.asarray(wrap_draw(blades, N), dtype=np.float64) / 255.0
    alb = alb * (1 - bl[..., 3:4]) + bl[..., :3] * bl[..., 3:4]
    hgt = np.maximum(norm01(hgt) * 0.6, bl[..., 3] * 0.9)
    rough = 0.8 + 0.1 * moss
    return alb, hgt, rough


def save(name, alb, hgt, rough, strength):
    d = np.concatenate([np.clip(alb, 0, 1), np.clip(rough, 0, 1)[..., None]], -1)
    Image.fromarray((d * 255).astype(np.uint8), "RGBA").save(os.path.join(HERE, "T_Ground_%s_D.png" % name))
    Image.fromarray((height_to_normal(hgt, strength) * 255).astype(np.uint8)).save(os.path.join(HERE, "T_Ground_%s_N.png" % name))
    print("ground", name)


if __name__ == "__main__":
    save("LeafLitter", *leaf_litter(), 6)
    save("DirtPath", *dirt_path(), 5)
    save("GrassMoss", *grass_moss(), 4)
