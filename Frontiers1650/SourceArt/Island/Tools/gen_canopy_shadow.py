"""
Canopy shadow / occlusion mask for the whole island, built from the canopy-tree scatter points.

Real dynamic (CSM) shadows on Quest only reach ~100 m. Beyond that the terrain material multiplies its colour by
this mask, so the forest floor under distant trees stays shaded instead of looking sunlit and bare.
It is direction-independent (soft occlusion, not a sun-angle shadow), which suits a moving sun.

Output: Masks/canopy_shadow.png (8-bit grey, 255 = open ground, darker = under canopy), north-up.
Mapping written to island_meta.json under "canopy_shadow":
  u = (X_cm - ue_x0_cm) / size_x_cm,  v = (Y_cm - ue_y0_cm) / size_y_cm   (UE world cm; row 0 = UE Y min = north)
Run after gen_scatter.py:  python gen_canopy_shadow.py
"""
import csv
import json
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
ISL = os.path.dirname(HERE)
MASKS = os.path.join(ISL, "Masks")
STATS = os.path.join(ISL, "..", "Trees", "FBX", "tree_stats_coastal.json")

CANOPY = ["LoblollyPine", "LongleafPine", "LiveOak", "RedCedar", "Sweetgum", "WaterOak", "BaldCypress", "BlackGum"]
M_PER_PX = 2.0
CROWN_FRAC = 0.75      # crown radius = billboard half-width * this
DENSITY_K = 1.6        # occlusion = 1 - exp(-k * overlap)
MAX_DARK = 0.62        # fully covered ground keeps 38 % of its light
BLUR_PX = 1.2


def main():
    meta_path = os.path.join(MASKS, "island_meta.json")
    meta = json.load(open(meta_path))
    stats = json.load(open(STATS))
    # Blender metres (+Y north) -> UE cm (+Y south)
    ue_x0 = meta["x0"] * 100.0
    ue_y0 = -meta["y1"] * 100.0
    w = int(round((meta["x1"] - meta["x0"]) / M_PER_PX))
    h = int(round((meta["y1"] - meta["y0"]) / M_PER_PX))
    cover = np.zeros((h, w), np.float32)

    total = 0
    for sp in CANOPY:
        path = os.path.join(MASKS, "Scatter", sp + ".csv")
        if not os.path.exists(path):
            print("missing", path)
            continue
        r_m = stats[sp]["billboard_size_m"][0] * 0.5 * CROWN_FRAC
        pts = []
        with open(path) as f:
            rd = csv.reader(f)
            next(rd)
            for row in rd:
                pts.append((float(row[0]), float(row[1]), float(row[4])))
        for x, y, s in pts:
            cx = (x - ue_x0) / 100.0 / M_PER_PX
            cy = (y - ue_y0) / 100.0 / M_PER_PX
            r = r_m * s / M_PER_PX
            x0, x1 = int(max(cx - r, 0)), int(min(cx + r + 1, w))
            y0, y1 = int(max(cy - r, 0)), int(min(cy + r + 1, h))
            if x0 >= x1 or y0 >= y1:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            d2 = ((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2) / max(r * r, 1e-6)
            # soft crown: dense in the middle, thin at the edge
            cover[y0:y1, x0:x1] += np.clip(1.0 - d2, 0.0, 1.0) ** 0.7
        total += len(pts)
        print("%-13s %6d trees, crown r %.1f m" % (sp, len(pts), r_m))

    occ = 1.0 - np.exp(-DENSITY_K * cover)
    occ = gaussian_filter(occ, BLUR_PX)
    light = 1.0 - MAX_DARK * occ
    img = np.clip(light * 255.0 + 0.5, 0, 255).astype(np.uint8)
    out = os.path.join(MASKS, "canopy_shadow.png")
    Image.fromarray(img, "L").save(out, optimize=True)

    meta["canopy_shadow"] = {
        "file": "canopy_shadow.png",
        "m_per_px": M_PER_PX,
        "width_px": w,
        "height_px": h,
        "ue_x0_cm": ue_x0,
        "ue_y0_cm": ue_y0,
        "size_x_cm": w * M_PER_PX * 100.0,
        "size_y_cm": h * M_PER_PX * 100.0,
        "uv": "u = (WorldX - ue_x0_cm) / size_x_cm ; v = (WorldY - ue_y0_cm) / size_y_cm (row 0 = north)",
        "value": "255 open ground .. ~97 full canopy; multiply into terrain BaseColor beyond the CSM distance",
    }
    json.dump(meta, open(meta_path, "w"), indent=1)
    print("trees %d, mask %dx%d -> %s (%.0f KB)" % (total, w, h, out, os.path.getsize(out) / 1024))
    print("mean light over map %.3f, min %d" % (light.mean(), img.min()))


if __name__ == "__main__":
    main()
