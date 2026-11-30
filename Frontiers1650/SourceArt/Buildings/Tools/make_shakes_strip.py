"""
Rebuild the "shingles" strip of the building atlas (T_Buildings_D / _N) as riven oak shakes, in place.

Why (2026-11-30, neb): the strip came from Poly Haven roof_planks, long, even grey boards with black gaps, and from a
few metres away the Governor's house, the meeting house and the gatehouse read as modern standing-seam metal roofs.
English roofs of 1585-1650 were thatch or riven (split) oak boards and shingles (HISTORICAL_REFERENCES.md).

What it makes, in the strip's 16 m x 1.5 m (4096 x 384 px at 256 px/m), tiling in U:
  6 courses of 25 cm exposure, butts toward the strip bottom (down the slope). Each course is a row of split shakes
  10-27 cm wide, staggered against the course above, grain running down the slope, cut from the hewn-timber photo
  (Poly Haven rough_wood, CC0, already in Photo/hewn_timber) with per-shake tone and a slight taper; a soft shadow under
  each butt, narrow dark (not black) gaps. Weathered oak colour, close to the old strip's average.
  A = height for the PC parallax (0.5 = surface): thick at the butt, thin at the head, gaps low.
  _N: OpenGL normal from that height plus the photo's grain normal.
Backs up the two PNGs as *_pre_shakes.png the first time.

    python SourceArt/Buildings/Tools/make_shakes_strip.py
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

TEX = os.path.join(ROOT, "Textures")
PHOTO = os.path.join(ROOT, "Photo", "hewn_timber")
SIZE = 4096
PX_PER_M = SIZE / L.ATLAS_WORLD_M          # 256
COURSES = 6
TARGET_RGB = np.array([92.0, 80.0, 68.0])  # sRGB mean: weathered oak, near the old strip (86, 75, 66) and the timber strip


def load(name):
    for f in os.listdir(PHOTO):
        if name in f:
            return np.asarray(Image.open(os.path.join(PHOTO, f)).convert("RGB" if name == "color" else "L")).astype(np.float32)
    raise FileNotFoundError(name)


def main():
    random.seed(1650)
    np.random.seed(1650)
    d_path, n_path = os.path.join(TEX, "T_Buildings_D.png"), os.path.join(TEX, "T_Buildings_N.png")
    for p in (d_path, n_path):
        b = p.replace(".png", "_pre_shakes.png")
        if not os.path.exists(b):
            shutil.copyfile(p, b)
    D = np.array(Image.open(d_path).convert("RGBA")).astype(np.float32)
    N = np.array(Image.open(n_path).convert("RGB")).astype(np.float32)
    r0, r1 = L.strip_rows("shingles", SIZE)
    H = r1 - r0
    course_h = H // COURSES

    # photo: rough_wood 2k covers ~2 m -> 1024 px/m; at 256 px/m a 2 m patch is 512 px. Its grain runs along the photo Y,
    # which is down the slope (V) here.
    col = load("color")
    hgt = load("height")
    # (the raw photo grain already runs vertically: down the slope as is)

    ph = Image.fromarray(col.clip(0, 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS)
    col = np.asarray(ph).astype(np.float32)
    hgt = np.asarray(Image.fromarray(hgt.clip(0, 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS)).astype(np.float32) / 255.0
    lum = col.mean(axis=2, keepdims=True)
    detail = lum / max(lum.mean(), 1.0)          # photo light/dark detail around 1.0

    out_rgb = np.zeros((H, SIZE, 3), np.float32)
    out_h = np.zeros((H, SIZE), np.float32)
    for c in range(COURSES):
        y0 = c * course_h
        y1 = H if c == COURSES - 1 else y0 + course_h
        ch = y1 - y0
        x = random.randint(0, 40)
        widths = []
        while sum(widths) < SIZE:
            widths.append(random.randint(26, 70))
        widths[-1] -= sum(widths) - SIZE              # wrap exactly at 16 m so the strip tiles in U
        start = x
        for w in widths:
            if w < 8:
                continue
            gap = random.randint(2, 4)
            tone = np.array([random.uniform(0.85, 1.12)] * 3) * np.array([random.uniform(0.96, 1.04), 1.0, random.uniform(0.94, 1.03)])
            sx, sy = random.randint(0, 512 - 80), random.randint(0, 512 - ch - 1)
            patch = detail[sy:sy + ch, sx:sx + w] if w <= 80 else np.tile(detail[sy:sy + ch, sx:sx + 80], (1, w // 80 + 1, 1))[:, :w]
            hp = hgt[sy:sy + ch, sx:sx + min(w, 80)]
            if w > 80:
                hp = np.tile(hp, (1, w // 80 + 1))[:, :w]
            ys = np.arange(ch, dtype=np.float32)[:, None] / ch            # 0 at the head (top), 1 at the butt (bottom)
            taper = 0.30 + 0.45 * ys                                         # thicker toward the butt
            shade = 1.0 - 0.35 * np.clip(1.0 - ys / 0.16, 0, 1)             # shadow under the butt of the course above
            rgb = TARGET_RGB * tone * patch * shade[..., None]
            hh = taper + (hp - 0.5) * 0.08
            for k in range(w):
                xx = (start + k) % SIZE
                if k >= w - gap:                                             # gap between shakes: dark, low
                    out_rgb[y0:y1, xx] = TARGET_RGB * 0.45 * shade[:, 0, None]
                    out_h[y0:y1, xx] = 0.18
                else:
                    out_rgb[y0:y1, xx] = rgb[:, k]
                    out_h[y0:y1, xx] = hh[:, k]
            start += w
    # re-centre the colour on the target (patches drift)
    out_rgb *= (TARGET_RGB / out_rgb.reshape(-1, 3).mean(0))[None, None, :]
    D[r0:r1, :, :3] = out_rgb.clip(0, 255)
    D[r0:r1, :, 3] = (0.5 + (out_h - out_h.mean()) * 0.9).clip(0, 1) * 255.0   # 0.5 = surface for the parallax
    # normal (OpenGL, +Y up in the image = toward the strip top): from the height, wrapping in U
    hs = out_h * 6.0
    dx = (np.roll(hs, -1, axis=1) - np.roll(hs, 1, axis=1)) * 0.5
    dy = np.zeros_like(hs)
    dy[1:-1] = (hs[2:] - hs[:-2]) * 0.5
    nx, ny = -dx, dy                       # OpenGL: green = +Y (up the image)
    nz = np.ones_like(hs)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    N[r0:r1] = np.stack([nx / ln, ny / ln, nz / ln], -1) * 127.5 + 127.5
    Image.fromarray(D.clip(0, 255).astype(np.uint8), "RGBA").save(d_path)
    Image.fromarray(N.clip(0, 255).astype(np.uint8), "RGB").save(n_path)
    prev = Image.fromarray(D[r0:r1, :1024, :3].clip(0, 255).astype(np.uint8))
    prev.save(os.path.join(TEX, "shakes_strip_preview.jpg"), quality=88)
    print("shingles strip rows %d-%d rebuilt as riven shakes: mean rgb %s" % (r0, r1, D[r0:r1, :, :3].reshape(-1, 3).mean(0).round(1)))


if __name__ == "__main__":
    main()
