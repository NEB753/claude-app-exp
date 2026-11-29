"""
Pack the downloaded Poly Haven sets for mobile: two textures per layer.
  <id>_DR.png : RGB = albedo, A = roughness                  (import sRGB on, Default compression)
  <id>_NH.png : RG = normal XY (OpenGL +Y), B = height, A = 1 (import sRGB off, Masks compression;
                the material rebuilds Z, flipping G for UE's DirectX convention)
Also writes T_Water_N.png: a tileable water-ripple normal map generated here (sum of integer-frequency sine waves on a
torus, so it tiles exactly). No CC0 water normal was available on Poly Haven or ambientCG; this one is our own work.

    python SourceArt/PBR/pack_pbr.py
"""
import glob
import math
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "_packed")
LAYERS = ["forest_leaves_04", "coast_sand_01", "brown_mud_02", "sparse_grass",
          "forest_leaves_02", "damp_beach_sand", "mud_forest", "mossy_rock", "pine_bark",
          "old_planks_02", "clay_plaster", "metal_plate"]


def load(path, mode):
    return Image.open(path).convert(mode)


def one(folder, key):
    hits = glob.glob(os.path.join(HERE, folder, "%s_%s_*" % (folder, key)))
    if not hits:
        raise FileNotFoundError("%s %s" % (folder, key))
    # highest resolution present (4k > 2k > 1k): the terrain layers are fetched at 4k for PC/Link (Quest caps at 2048)
    rank = lambda p: next((i for i, r in enumerate(("_8k", "_4k", "_2k", "_1k")) if r in os.path.basename(p)), 9)
    return sorted(hits, key=rank)[0]


def pack(aid):
    d = load(one(aid, "diff"), "RGB")
    size = d.size
    r = load(one(aid, "rough"), "L").resize(size, Image.LANCZOS)
    n = load(one(aid, "nor_gl"), "RGB").resize(size, Image.LANCZOS)
    h = load(one(aid, "disp"), "L").resize(size, Image.LANCZOS)
    # Stretch height to the full range so height-blend contrast is consistent between layers.
    ha = np.asarray(h, dtype=np.float32)
    lo, hi = np.percentile(ha, 1), np.percentile(ha, 99)
    ha = np.clip((ha - lo) / max(hi - lo, 1.0), 0, 1) * 255.0
    dr = Image.merge("RGBA", (*d.split(), r))
    nr, ng, _ = n.split()
    nh = Image.merge("RGBA", (nr, ng, Image.fromarray(ha.astype(np.uint8)), Image.new("L", size, 255)))
    dr.save(os.path.join(OUT, "T_%s_DR.png" % aid), optimize=True)
    nh.save(os.path.join(OUT, "T_%s_NH.png" % aid), optimize=True)
    return size


def water_normal(n=512, seed=1650):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n * 2 * math.pi
    hgt = np.zeros((n, n), np.float32)
    for _ in range(48):
        kx, ky = rng.integers(-14, 15, size=2)
        if kx == 0 and ky == 0:
            continue
        k = math.hypot(kx, ky)
        amp = 1.0 / (k ** 1.6)  # gentle falloff: long swells plus fine chop
        hgt += amp * np.sin(kx * x + ky * y + rng.uniform(0, 2 * math.pi))
    hgt /= np.abs(hgt).max()
    gy, gx = np.gradient(hgt)
    strength = 18.0
    nx, ny, nz = -gx * strength, -gy * strength, np.ones_like(hgt)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([nx / l, -ny / l, nz / l], -1)  # OpenGL-style (+Y up), same convention as the PBR sets
    img = ((rgb * 0.5 + 0.5) * 255).clip(0, 255).astype(np.uint8)
    Image.fromarray(img, "RGB").save(os.path.join(OUT, "T_Water_N.png"), optimize=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    for aid in LAYERS:
        print(aid, pack(aid))
    water_normal()
    print("T_Water_N 512")


if __name__ == "__main__":
    main()
