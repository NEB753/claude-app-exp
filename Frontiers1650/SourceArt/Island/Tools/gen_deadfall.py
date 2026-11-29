"""
Forest-floor deadfall placement: fallen logs, rotten logs, dead branches, twig piles and old stumps, from the terrain
fields. Meshes come from SourceArt/Buildings (gen_buildings.py: SM_Bld_DeadfallLog, ...), all on the building atlas,
so the whole set is 5 extra HISMs on one material.

Densities follow a mature coastal pine/oak forest floor: deadfall is common under canopy, absent in marsh, beach and
the camp. Like the understory, it is placed within DETAIL_RADIUS of the camp for now. Twig piles stay close to camp
(they'll become grabbable kindling later).

Output: Masks/Scatter/Deadfall<Name>.csv (x_cm, y_cm, z_cm, yaw_deg, scale), same format as gen_scatter.py.
Run after gen_island.py:  python gen_deadfall.py
"""
import csv
import os
import sys

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_island as gi  # noqa: E402

OUT = os.path.join(gi.OUT_MASK, "Scatter")
DETAIL_RADIUS = 1300.0
CAMP_CLEAR = 22.0

# name: (mean spacing m, max radius m, min radius m, scale lo, scale hi, sink m)
SETS = {
    "DeadfallLog":      (32.0, DETAIL_RADIUS, 45.0, 0.75, 1.25, 0.08),
    "DeadfallLogSmall": (26.0, DETAIL_RADIUS, 30.0, 0.8, 1.2, 0.05),
    "DeadfallBranch":   (13.0, DETAIL_RADIUS, CAMP_CLEAR, 0.7, 1.3, 0.02),
    "DeadfallTwigs":    (9.0, 400.0, 10.0, 0.8, 1.3, 0.0),
    "Stump":            (55.0, DETAIL_RADIUS, 30.0, 0.8, 1.2, 0.05),
}


def main():
    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    h = d["h"].astype(np.float64)
    L = d["layers"].astype(np.float32) / 255.0
    sd = d["sd"].astype(np.float64)
    camp_h = float(d["camp_h"])
    x0, y0, step = float(d["x0"]), float(d["y0"]), float(d["step"])
    rows, cols = h.shape
    rng = np.random.default_rng(1650)

    def sample(a, X, Y):
        return ndimage.map_coordinates(a, [(Y - y0) / step, (X - x0) / step], order=1, mode="nearest")

    total = 0
    for name, (sp, rmax, rmin, slo, shi, sink) in SETS.items():
        xs = np.arange(-rmax, rmax, sp)
        X, Y = np.meshgrid(xs, xs)
        X = X.ravel() + rng.uniform(-0.5, 0.5, X.size) * sp
        Y = Y.ravel() + rng.uniform(-0.5, 0.5, Y.size) * sp
        r = np.hypot(X, Y)
        m = (r < rmax) & (r > rmin)
        X, Y, r = X[m], Y[m], r[m]
        forest = sample(L[..., 2], X, Y)
        marsh = sample(L[..., 1], X, Y)
        hh = sample(h, X, Y)
        s = sample(sd, X, Y)
        p = np.clip(forest * 1.2 - 0.2, 0, 1) * (marsh < 0.2) * (s > 6) * (hh > 0.4)
        if name == "Stump":
            p *= 1.0 - 0.6 * np.clip((r - 40) / 400, 0, 1)        # more old cuts near the camp
        keep = rng.random(len(X)) < p
        X, Y = X[keep], Y[keep]
        Z = sample(h, X, Y) - camp_h - sink
        yaw = rng.uniform(0, 360, len(X))
        sc = rng.uniform(slo, shi, len(X))
        path = os.path.join(OUT, name + ".csv")
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["x_cm", "y_cm", "z_cm", "yaw_deg", "scale"])
            for row in np.stack([X * 100, -Y * 100, Z * 100, yaw, sc], -1):
                w.writerow(["%.0f" % row[0], "%.0f" % row[1], "%.0f" % row[2], "%.0f" % row[3], "%.2f" % row[4]])
        total += len(X)
        print("%-17s %6d" % (name, len(X)))
    print("deadfall total", total)


if __name__ == "__main__":
    main()
