"""
Rebuild the "vplanks" strip of the building atlas from neb's own wood atlas, and warm the shakes roof strip. In place.

Why (2026-11-30, neb, screenshot): the Governor's house walls (vplanks) read as vertical boards with black stripes
(a few near-black boards in the old photo strip repeated every 2 m), and the shake roof read as blue-grey slate.

vplanks: boards cut from the nailed vertical-plank cell of SourceArt/Ref/neb_2026-11-30/IMG_3843.png (4096 px; cell
x 970-1740, y 0-1570), each board 20-28 cm wide (51-72 px at 256 px/m), random board / crop / flip / tone, the whole
16 m of the strip filled with no 2 m repeat. Colour moved to a weathered warm grey-brown (45 % toward grey, mean
matched to the old strip). Seams 1-2 px darkened (about 0.5 cm), never black. A butt joint across the strip's top
row (walls taller than 1.5 m stack strips). _N from the board height (gen_building_atlas.height_to_normal).
shingles: x(1.10, 1.0, 0.84) colour shift toward brown oak, alpha kept.
Backs the two PNGs up as *_pre_nebplanks.png the first time.

    python SourceArt/Buildings/Tools/make_nebplanks_strip.py
"""
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import building_atlas_layout as L  # noqa: E402


def _blur(a, sigma):
    """Gaussian blur with wrap (FFT; no scipy on this PC)."""
    h, w = a.shape
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w)[None, :]
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


def height_to_normal(rgb, strength):
    """Same maths as gen_building_atlas.height_to_normal (high-pass luminance, Sobel, OpenGL +Y)."""
    lum = rgb[..., 0] * 0.3 + rgb[..., 1] * 0.59 + rgb[..., 2] * 0.11
    hgt = _blur(lum - _blur(lum, 12), 0.8)
    r = lambda a, dy, dx: np.roll(np.roll(a, dy, 0), dx, 1)
    dx = ((r(hgt, -1, -1) + 2 * r(hgt, 0, -1) + r(hgt, 1, -1)) - (r(hgt, -1, 1) + 2 * r(hgt, 0, 1) + r(hgt, 1, 1))) * strength
    dy = ((r(hgt, -1, -1) + 2 * r(hgt, -1, 0) + r(hgt, -1, 1)) - (r(hgt, 1, -1) + 2 * r(hgt, 1, 0) + r(hgt, 1, 1))) * strength
    n = np.dstack([-dx, dy, np.ones_like(dx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5

TEX = os.path.join(ROOT, "Textures")
REF = os.path.join(os.path.dirname(ROOT), "Ref", "neb_2026-11-30", "IMG_3843.png")
BOARDS = [(985, 1075), (1083, 1223), (1231, 1323), (1331, 1420), (1428, 1494), (1502, 1582), (1590, 1728)]
CELL_Y = (0, 1570)


def main():
    rng = random.Random(1650)
    dpath, npath = os.path.join(TEX, "T_Buildings_D.png"), os.path.join(TEX, "T_Buildings_N.png")
    for p in (dpath, npath):
        b = p.replace(".png", "_pre_nebplanks.png")
        if not os.path.exists(b):
            shutil.copy2(p, b)
    D = np.asarray(Image.open(dpath).convert("RGBA")).copy()
    N = np.asarray(Image.open(npath).convert("RGB")).copy()
    size = D.shape[0]
    ppm = size / L.ATLAS_WORLD_M                       # px per metre (256 at 4K)
    r0, r1 = L.strip_rows("vplanks", size)
    H = r1 - r0
    old_mean = D[r0:r1, :, :3].reshape(-1, 3).astype(float).mean(0)
    src = Image.open(REF).convert("RGB")

    strip = np.zeros((H, size, 3), float)
    x = 0
    while x < size:
        w = int(round(rng.uniform(0.20, 0.28) * ppm))
        if size - x - w < 0.18 * ppm:                   # last board fills the strip exactly (it wraps in U)
            w = size - x
        bx0, bx1 = rng.choice(BOARDS)
        s = w / float(bx1 - bx0)
        h_full = int((CELL_Y[1] - CELL_Y[0]) * s)
        board = src.crop((bx0, CELL_Y[0], bx1, CELL_Y[1])).resize((w, max(h_full, H + 1)), Image.LANCZOS)
        y = rng.randint(0, max(0, board.size[1] - H))
        a = np.asarray(board.crop((0, y, w, y + H))).astype(float) / 255.0
        if rng.random() < 0.5:
            a = a[::-1, :, :]                          # flip end for end
        a = a * rng.uniform(0.85, 1.12)                 # per-board tone
        a[:, :2] *= 0.55                                # seam: ~0.5 cm, darker, not black
        a[:, -1:] *= 0.65
        strip[:, x:x + w] = a
        x += w
    strip[:2, :] *= 0.6                                 # butt joint at the strip top
    lum = (strip * [0.3, 0.59, 0.11]).sum(2, keepdims=True)
    strip = strip * 0.55 + lum * 0.45                   # weathered: 45 % toward grey
    strip *= [1.0, 0.96, 0.9]                           # still warm
    strip *= (old_mean / 255.0) / strip.reshape(-1, 3).mean(0)   # same exposure as the old strip
    strip = np.clip(np.maximum(strip, 0.035), 0, 1)     # no pure black anywhere
    D[r0:r1, :, :3] = (strip * 255).astype(np.uint8)
    N[r0:r1] = (height_to_normal(strip, 0.7) * 255).astype(np.uint8)

    s0, s1 = L.strip_rows("shingles", size)
    sh = D[s0:s1, :, :3].astype(float) * [1.10, 1.0, 0.84]
    D[s0:s1, :, :3] = np.clip(sh, 0, 255).astype(np.uint8)

    Image.fromarray(D, "RGBA").save(dpath, optimize=True)
    Image.fromarray(N, "RGB").save(npath, optimize=True)
    prev = Image.fromarray(D[r0:r1, :1536, :3]).resize((768, 192))
    prev2 = Image.fromarray(D[s0:s1, :1536, :3]).resize((768, 192))
    pv = Image.new("RGB", (768, 384)); pv.paste(prev, (0, 0)); pv.paste(prev2, (0, 192))
    pv.save(os.path.join(TEX, "nebplanks_strip_preview.jpg"), quality=88)
    print("vplanks rebuilt (%d px tall), shingles warmed; old vplanks mean %s" % (H, old_mean.round(1)))


if __name__ == "__main__":
    main()
