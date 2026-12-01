"""
Island-wide detail: understory, ground cover, deadfall and leaf litter beyond the camp's detail radius.

gen_scatter.py / gen_deadfall.py put shrubs, ferns, grasses and deadfall only within 1.3 km of the camp, and
gen_litter.py the leaf litter within 350 m, so ~80 % of the island had canopy trees over bare ground (neb, 2026-11-29:
"finish the rest of the island"). This fills the rest with the same plant communities and rules, so there is no seam
at the old radius, and writes them in 800 m cells so the game can drop whole cells it cannot see:

  Masks/Scatter/Outer/<Set>__<cx>_<cy>.csv     x_cm, y_cm, z_cm, yaw_deg, scale [, sx, sy]
  Masks/Scatter/Outer/outer_summary.json       per-set and per-cell counts, cull distances for import_outer.py

Cell (cx, cy) covers Blender x in [cx*800, cx*800+800), y in [cy*800, ...). Each cell becomes its own instanced
component (import_outer.py adds one FFrontiersInstanceSet per set and cell). The field gives each component a max draw
distance of its set's cull end, so a cell is skipped whole (no draw, no GPU cull work) until the player is within that
distance of its bounds: the camp spawn sees none of these cells, so its draw count is unchanged.

The rules are copies of the ones in gen_scatter / gen_deadfall / gen_litter (keep in sync), applied only where the
originals did not place anything (outside their radii). Litter is sparser out here (6 m grid instead of 3.4 m) and marsh
grass clumps are bigger and further apart (3.6 m instead of 2.2 m, scale 1.0-1.6): at the near-camp densities the
island would hold ~760k instances (360k of them cordgrass in the southern marshes), too much instance memory for Quest.
"""
import csv
import json
import math
import os
import shutil
import sys

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_island as gi  # noqa: E402
import natural_scatter as ns  # noqa: E402

OUT = os.path.join(gi.OUT_MASK, "Scatter", "Outer")
CELL_M = 800.0
DETAIL_RADIUS = 1300.0      # gen_scatter / gen_deadfall inner radius
LITTER_INNER = 350.0        # gen_litter radius
MARSH_SPACING = 4.6         # gen_scatter uses 2.2 m; since 0.3.24 (real marsh, ~7.6 km2 of it) clumps are 4.6 m apart out here
LITTER_SPACING = 6.0
# set: (cull start, cull end) in cm, collision, the same values import_buildings / import_island / import_litter use
CULL = {
    "Yaupon": (6000, 8000, False), "WaxMyrtle": (6000, 8000, False), "RedBay": (6000, 8000, False),
    "Fern": (3500, 4500, False), "MeadowGrass": (3500, 4500, False), "SeaOats": (4500, 6000, False),
    "Spartina": (4500, 6000, False), "Needlerush": (4500, 6000, False),
    "DeadfallLog": (15000, 18000, True), "DeadfallLogSmall": (10000, 12000, True),
    "DeadfallBranch": (6000, 8000, False), "Stump": (12000, 15000, True),
    "Litter_Oak": (2200, 3000, False), "Litter_Pine": (2200, 3000, False),
    "Litter_Sweetgum": (2200, 3000, False), "Litter_Mixed": (2200, 3000, False),
}


def main():
    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    h = d["h"].astype(np.float64)
    L = d["layers"].astype(np.float32) / 255.0
    sd = d["sd"].astype(np.float64)
    swamp = d["swamp"].astype(np.float32)
    camp_h = float(d["camp_h"])
    x0, y0, step = float(d["x0"]), float(d["y0"]), float(d["step"])
    rows, cols = h.shape
    xmax, ymax = x0 + (cols - 1) * step, y0 + (rows - 1) * step
    rng = np.random.default_rng(16501)

    def sample(a, X, Y, order=1):
        return ndimage.map_coordinates(a, [(Y - y0) / step, (X - x0) / step], order=order, mode="nearest")

    F, N = ns.island_fields(h.shape, x0, y0, step)       # the same clump/species fields as gen_scatter: no seam

    def grid(spacing, rmin):
        """Uniform random candidates (no lattice, see natural_scatter.py) on land and the marsh fringe."""
        X, Y = ns.random_points(rng, x0, y0, xmax, ymax, spacing * 0.95, None, rmin)
        m = sample(h, X, Y) > -0.3
        return X[m], Y[m]

    def clump(a, b, X, Y, strength, floor):
        return ns.clump(N[a], N[b], X, Y, F, strength=strength, floor=floor)

    out = {}

    def emit(name, X, Y, lo, hi, sink, stretch=False):
        if len(X) == 0:
            return
        Z = sample(h, X, Y) - camp_h - sink
        cols_ = [X * 100, -Y * 100, Z * 100, rng.uniform(0, 360, len(X)), rng.uniform(lo, hi, len(X))]
        if stretch:
            asp = np.exp(rng.uniform(-0.35, 0.35, len(X)))
            cols_ += [np.sqrt(asp), 1 / np.sqrt(asp)]
        out.setdefault(name, []).append(np.stack(cols_, -1))

    def pick(X, Y, table, p_keep):
        keep = rng.random(len(X)) < p_keep
        X, Y = X[keep], Y[keep]
        W = np.stack([w[keep] for _, w in table], -1) + 1e-9
        W /= W.sum(-1, keepdims=True)
        idx = (np.cumsum(W, -1) < rng.random(len(X))[:, None]).sum(-1)
        return X, Y, idx

    REAL = "mclass" in d.files and str(d["source"]) == "real"
    if REAL:
        # the real-data rules (gen_scatter.real_vegetation), understory and ground cover only, beyond the radius
        import gen_scatter as gs
        gs.real_vegetation(d, sample, lambda spacing, region=None: grid(spacing, DETAIL_RADIUS), emit, pick, F, N, rng,
                           canopy=False)
    # ---------------- understory (gen_scatter rules)
    X, Y = grid(4.5, DETAIL_RADIUS) if not REAL else (np.zeros(0), np.zeros(0))
    f, g, sw, s = sample(L[..., 2], X, Y), sample(L[..., 1], X, Y), sample(swamp, X, Y), sample(sd, X, Y)
    p = (np.clip(f, 0, 1) * 0.32 + np.clip(g, 0, 1) * 0.04 * (s > 3)) * (s > 3)
    p = np.clip(p * clump("shrub_big", "shrub_small", X, Y, 1.0, 0.05)
                * np.clip(1.35 - 0.35 * clump("can_big", "can_small", X, Y, 0.9, 0.08), 0.4, 1.6), 0, 0.95)
    mar = np.clip(1 - (s - 40) / 120, 0, 1)
    table = [("Yaupon", 0.55 * mar + 0.30 * (1 - mar) * (1 - sw)),
             ("WaxMyrtle", 0.30 * mar + 0.25 * (1 - mar) + 0.35 * sw + 0.5 * g),
             ("RedBay", 0.05 * mar + 0.20 * (1 - mar) + 0.30 * sw)]
    bias = ns.species_bias([N["sp_" + nm] for nm, _ in table], X, Y, F, strength=1.0)
    table = [(nm, w * bb) for (nm, w), bb in zip(table, bias)]
    Xk, Yk, idx = pick(X, Y, table, p)
    keep = ns.thin_min_distance(Xk, Yk, 1.6, rng)
    Xk, Yk, idx = Xk[keep], Yk[keep], idx[keep]
    for i, (name, _) in enumerate(table):
        emit(name, Xk[idx == i], Yk[idx == i], 0.7, 1.25, 0.05)

    # ---------------- ground cover
    X, Y = grid(3.0, DETAIL_RADIUS) if not REAL else (np.zeros(0), np.zeros(0))
    f, g, sa, op = (sample(L[..., k], X, Y) for k in range(4))
    sw, s = sample(swamp, X, Y), sample(sd, X, Y)
    fern_c = clump("fern_big", "fern_small", X, Y, 1.3, 0.0)
    grass_c = clump("grass_big", "grass_small", X, Y, 1.2, 0.0)
    gc_keep = ns.thin_min_distance(X, Y, 0.9, rng)
    m = (rng.random(len(X)) < np.clip(f, 0, 1) * (0.10 + 0.35 * sw) * (s > 5) * fern_c) & gc_keep
    emit("Fern", X[m], Y[m], 0.7, 1.3, 0.02)
    m = (rng.random(len(X)) < np.clip(op, 0, 1) * 0.45 * grass_c) & gc_keep
    emit("MeadowGrass", X[m], Y[m], 0.7, 1.4, 0.02)
    m = (rng.random(len(X)) < np.clip(sa, 0, 1) * (s > 0) * (s < 22) * 0.25 * (g < 0.3) * grass_c) & gc_keep
    emit("SeaOats", X[m], Y[m], 0.7, 1.2, 0.02)
    X, Y = grid(MARSH_SPACING, DETAIL_RADIUS)
    g, hh = sample(L[..., 1], X, Y), sample(h, X, Y)
    tus = clump("grass_big", "grass_small", X, Y, 0.6, 0.25)
    keep = rng.random(len(X)) < np.clip(np.clip(g * 1.2 - 0.2, 0, 1) * 0.55 * tus, 0, 0.95) * (hh > -0.15)
    X, Y, hh = X[keep], Y[keep], hh[keep]
    keep = ns.thin_min_distance(X, Y, 1.2, rng)
    X, Y, hh = X[keep], Y[keep], hh[keep]
    low = hh + 0.06 * F.sample(N["marsh_zone"], X, Y) < 0.37
    emit("Spartina", X[low], Y[low], 1.0, 1.6, 0.02)
    emit("Needlerush", X[~low], Y[~low], 1.0, 1.5, 0.02)

    # ---------------- deadfall (gen_deadfall rules; twig bundles stay near the camp)
    for name, (sp, slo, shi, sink) in {"DeadfallLog": (32.0, 0.75, 1.25, 0.08), "DeadfallLogSmall": (26.0, 0.8, 1.2, 0.05),
                                       "DeadfallBranch": (13.0, 0.7, 1.3, 0.02), "Stump": (55.0, 0.8, 1.2, 0.05)}.items():
        X, Y = grid(sp, DETAIL_RADIUS)
        forest, marsh, hh, s = sample(L[..., 2], X, Y), sample(L[..., 1], X, Y), sample(h, X, Y), sample(sd, X, Y)
        p = np.clip(forest * 1.2 - 0.2, 0, 1) * (marsh < 0.2) * (s > 6) * (hh > 0.4)
        if name == "Stump":
            p *= 0.4      # old cuts are a camp thing; out here they are storm snaps
        m = rng.random(len(X)) < np.clip(p * clump("can_big", "dead_big", X, Y, 1.1, 0.1), 0, 0.97)
        X, Y = X[m], Y[m]
        m = ns.thin_min_distance(X, Y, 2.5 if name.startswith("DeadfallLog") else 1.2, rng)
        emit(name, X[m], Y[m], slo, shi, sink)

    # ---------------- leaf litter (gen_litter rules, sparser grid)
    X, Y = grid(LITTER_SPACING, LITTER_INNER)
    forest = sample(L[..., 2], X, Y)
    gy, gx = np.gradient(h, step)
    slope = np.hypot(sample(gx, X, Y), sample(gy, X, Y))
    ok = (forest > 0.6) & (slope < 0.07) & (sample(h, X, Y) > 0.6)
    X, Y = X[ok], Y[ok]
    keep = ns.thin_min_distance(X, Y, 1.3, rng)
    X, Y = X[keep], Y[keep]
    try:     # off the creek and its banks
        import gen_creek as gc
        C = gc.Creek(gc.Field())
        z, orig, dd, ii, _ = C.surface(X, Y)
        ok = ~((orig - z > 0.005) | (dd < C.half_w[ii] + 2.0))
        X, Y = X[ok], Y[ok]
    except Exception as e:  # noqa: BLE001
        print("creek mask skipped:", e)
    groups = {"oak": ("LiveOak", "WaterOak"), "pine": ("LoblollyPine", "LongleafPine", "RedCedar", "BaldCypress"),
              "sweetgum": ("Sweetgum", "BlackGum")}
    pts, kinds = [], []
    for kind, names in groups.items():
        for nm in names:
            p_ = os.path.join(gi.OUT_MASK, "Scatter", nm + ".csv")
            a = np.loadtxt(p_, delimiter=",", skiprows=1, ndmin=2)
            if a.size == 0:
                continue
            pts.append(np.stack([a[:, 0] / 100.0, -a[:, 1] / 100.0], -1))
            kinds += [kind] * len(a)
    dist, idx = cKDTree(np.vstack(pts)).query(np.stack([X, Y], -1))
    sel = rng.random(len(X)) < np.where(dist < 6.0, 0.8, np.where(dist < 11.0, 0.45, 0.15))
    X, Y, dist, idx = X[sel], Y[sel], dist[sel], idx[sel]
    mixed = rng.random(len(X)) < np.where(dist < 5.0, 0.1, 0.45)
    kinds = np.array(kinds)
    kind = np.where(mixed, "mixed", kinds[idx])
    lift = ns.stack_layers(X, Y, 1.6 * 1.45 * 1.2)            # overlapping patches on different planes (no z-fight)
    for k in ("oak", "pine", "sweetgum", "mixed"):
        m = kind == k
        emit("Litter_" + k.capitalize(), X[m], Y[m], 0.6, 1.45, -lift[m], stretch=True)

    # ---------------- write per cell
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    summary = {"cell_m": CELL_M, "sets": {}, "cells": {}, "total": 0}
    for name, parts in sorted(out.items()):
        a = np.concatenate(parts)
        bx = np.floor((a[:, 0] / 100.0) / CELL_M).astype(int)
        by = np.floor((-a[:, 1] / 100.0) / CELL_M).astype(int)
        files = {}
        for cx, cy in sorted(set(zip(bx.tolist(), by.tolist()))):
            m = (bx == cx) & (by == cy)
            if m.sum() < 5:
                continue
            fn = "%s__%d_%d.csv" % (name, cx, cy)
            with open(os.path.join(OUT, fn), "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["x_cm", "y_cm", "z_cm", "yaw_deg", "scale"] + (["sx", "sy"] if a.shape[1] == 7 else []))
                for row in a[m]:
                    w.writerow(["%.0f" % row[0], "%.0f" % row[1], "%.1f" % row[2], "%.0f" % row[3], "%.2f" % row[4]]
                               + ["%.2f" % v for v in row[5:]])
            files[fn] = int(m.sum())
            summary["cells"].setdefault("%d_%d" % (cx, cy), 0)
            summary["cells"]["%d_%d" % (cx, cy)] += int(m.sum())
        cs, ce, coll = CULL[name]
        summary["sets"][name] = dict(count=int(sum(files.values())), files=files, cull_start=cs, cull_end=ce, collision=coll)
        summary["total"] += int(sum(files.values()))
        print("%-18s %7d in %d cells" % (name, sum(files.values()), len(files)))
    json.dump(summary, open(os.path.join(OUT, "outer_summary.json"), "w"), indent=1)
    print("outer total", summary["total"], "cells", len(summary["cells"]),
          "components", sum(len(v["files"]) for v in summary["sets"].values()))


if __name__ == "__main__":
    main()
