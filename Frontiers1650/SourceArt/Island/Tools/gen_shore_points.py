"""
Shoreline samples for the ambience system (AFrontiersAmbience: surf fades in near the water and plays from the nearest
shore point). Water = terrain below sea level (h < 0) connected to the map edge, so inland ponds are left out.

Output: Masks/shore_points.csv (x_cm, y_cm) in UE world space (camp = origin, same convention as the scatter CSVs).
Run after gen_island.py:  python gen_shore_points.py
"""
import csv
import os
import sys

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_island as gi  # noqa: E402

SPACING_M = 40.0


def main():
    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    h = d["h"].astype(np.float64)
    x0, y0, step = float(d["x0"]), float(d["y0"]), float(d["step"])
    water = h < 0.0
    lab, _ = ndimage.label(water)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    sea = np.isin(lab, list(edge))
    land = ~sea
    shore = land & ndimage.binary_dilation(sea)          # land cells touching the sea
    rows, cols = np.nonzero(shore)
    X = x0 + cols * step
    Y = y0 + rows * step
    # thin to ~SPACING_M by keeping one sample per grid cell
    key = np.stack([np.floor(X / SPACING_M), np.floor(Y / SPACING_M)], 1)
    _, keep = np.unique(key, axis=0, return_index=True)
    X, Y = X[keep], Y[keep]
    out = os.path.join(gi.OUT_MASK, "shore_points.csv")
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_cm", "y_cm"])
        for x, y in zip(X, Y):
            w.writerow(["%.0f" % (x * 100), "%.0f" % (-y * 100)])
    print("shore points:", len(X), "->", out)


if __name__ == "__main__":
    main()
