"""
Soft, natural ground-layer weights for the terrain material, as one world-space texture.

The vertex-colour layers on the terrain tiles sit on a 6.4 m grid, so layer edges follow triangle edges. This
texture holds the same four weights at 2 m/px with:
  - a domain warp (multi-octave noise, up to ~9 m) so edges wander irregularly instead of following the grid,
  - soft falloff (blur) so layers grade into each other over several metres,
  - a fine "scatter" term so needles/leaf litter thin out into grass and sand gradually.
The terrain material samples it by world XY (same mapping as canopy_shadow.png), then does a height-based blend
of the photo layers with these weights. One RGBA8 texture, ~3k x 4k: one extra sample per pixel.

Output: Masks/ground_layers.png (RGBA = sand, marsh mud, forest floor, grass/dirt; north-up, row 0 = north)
Mapping in island_meta.json under "ground_layers" (identical to canopy_shadow).
Needs Masks/fields.npz from gen_island.py.   Run: python gen_ground_layers.py
"""
import json
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates, zoom

HERE = os.path.dirname(os.path.abspath(__file__))
MASKS = os.path.join(os.path.dirname(HERE), "Masks")
M_PER_PX = 2.0
WARP_M = 9.0        # max edge displacement
SOFT_M = 3.0        # blur sigma (metres)


def noise(shape, scale_px, rng, octaves=4):
    out = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(2, int(scale_px / (2 ** o)))
        small = rng.standard_normal((shape[0] // s + 3, shape[1] // s + 3)).astype(np.float32)
        big = zoom(small, s, order=3)[:shape[0], :shape[1]]
        out += big * amp
        tot += amp
        amp *= 0.5
    out /= tot
    return out / (out.std() + 1e-6)


def main():
    f = np.load(os.path.join(MASKS, "fields.npz"))
    meta_path = os.path.join(MASKS, "island_meta.json")
    meta = json.load(open(meta_path))
    step = float(f["step"])
    lay = f["layers"].astype(np.float32) / 255.0          # rows = south -> north (world grid)
    lay = lay[::-1]                                         # north-up
    gh, gw = lay.shape[:2]
    w = int(round((meta["x1"] - meta["x0"]) / M_PER_PX))
    h = int(round((meta["y1"] - meta["y0"]) / M_PER_PX))
    rng = np.random.default_rng(1650)
    # output pixel centres in grid coordinates
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    gy = (yy + 0.5) * M_PER_PX / step - 0.5
    gx = (xx + 0.5) * M_PER_PX / step - 0.5
    warp = WARP_M / step
    gy += noise((h, w), 60, rng) * warp * 0.5
    gx += noise((h, w), 60, rng) * warp * 0.5
    out = np.empty((h, w, 4), np.float32)
    for c in range(4):
        out[..., c] = map_coordinates(lay[..., c], [gy, gx], order=1, mode="nearest")
        out[..., c] = gaussian_filter(out[..., c], SOFT_M / M_PER_PX)
    # fine scatter: litter thins into grass/sand with a speckled fringe instead of a line
    fine = noise((h, w), 6, rng, octaves=2)
    fringe = out[..., 2] * (1 - out[..., 2]) * 4            # 1 where forest floor is half-blended
    out[..., 2] = np.clip(out[..., 2] + fringe * fine * 0.18, 0, 1)
    out = np.clip(out, 0, None)
    out /= out.sum(-1, keepdims=True) + 1e-6
    img = np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(img, "RGBA").save(os.path.join(MASKS, "ground_layers.png"), optimize=True)
    cs = meta.get("canopy_shadow", {})
    meta["ground_layers"] = {
        "file": "ground_layers.png", "m_per_px": M_PER_PX, "width_px": w, "height_px": h,
        "ue_x0_cm": meta["x0"] * 100.0, "ue_y0_cm": -meta["y1"] * 100.0,
        "size_x_cm": w * M_PER_PX * 100.0, "size_y_cm": h * M_PER_PX * 100.0,
        "uv": cs.get("uv", "u = (WorldX - ue_x0_cm) / size_x_cm ; v = (WorldY - ue_y0_cm) / size_y_cm (row 0 = north)"),
        "channels": "R sand, G marsh mud, B forest floor (needles/leaf litter), A grass/dirt; sum = 1",
        "import": "linear (sRGB off), no compression artefacts: BC7 / ASTC 4x4, clamp, mips on",
    }
    json.dump(meta, open(meta_path, "w"), indent=1)
    print("ground_layers %dx%d (%.1f MB)" % (w, h, os.path.getsize(os.path.join(MASKS, "ground_layers.png")) / 1e6))


if __name__ == "__main__":
    main()
