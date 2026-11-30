"""
Vegetation placement for the Roanoke Island level, from the terrain fields (Masks/fields.npz).

Plant communities (coastal North Carolina, 17th c.; see HISTORICAL_REFERENCES.md):
  maritime forest  (forest layer, within ~120 m of open water): live oak, loblolly pine, red cedar, water oak, sweetgum;
                   understory yaupon, wax myrtle
  upland forest    (forest layer, interior): loblolly pine, longleaf pine on the higher sandy ridges, sweetgum, water oak,
                   live oak, black gum; understory yaupon, red bay, wax myrtle, fern
  swamp forest     (wet interior): bald cypress, black gum, sweetgum, red bay; wax myrtle and ferns beneath
  salt marsh       smooth cordgrass (Spartina) low, black needlerush higher; wax myrtle at the upland edge
  sandy shore      sea oats in patches; stunted red cedar / live oak at the back of the beach
  open ground      meadow grass (the camp clearing and small natural openings)

Densities are real-world (canopy trees ~7 m apart) even though the island is half scale.
Canopy trees cover the whole island (cull at ~450 m; SM_Canopy takes over beyond). Understory, ferns and grasses
are placed within DETAIL_RADIUS of the camp for now (Quest memory); extending them needs streamed foliage cells.

Output: Masks/Scatter/<Species>.csv  (x_cm, y_cm, z_cm, yaw_deg, scale) in UE space (Y flipped from Blender).
"""
import csv
import math
import os
import sys

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_island as gi  # noqa: E402
import natural_scatter as ns  # noqa: E402

OUT = os.path.join(gi.OUT_MASK, "Scatter")
os.makedirs(OUT, exist_ok=True)

DETAIL_RADIUS = 1300.0     # metres from the camp for understory / ground cover
CAMP_CLEAR = 40.0          # no canopy trees inside this radius
CAMP_SPARSE = 85.0         # canopy thins from CAMP_CLEAR to here
CAMP_GROUND_CLEAR = 22.0   # no shrubs/ferns/grass clumps inside this radius (the camp itself)


def main():
    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    h = d["h"].astype(np.float64)
    L = d["layers"].astype(np.float32) / 255.0
    sd = d["sd"].astype(np.float64)
    swamp = d["swamp"].astype(np.float32)
    camp_h = float(d["camp_h"])
    x0, y0, step = float(d["x0"]), float(d["y0"]), float(d["step"])
    rows, cols = h.shape
    rng = np.random.default_rng(1587)

    def sample(a, X, Y, order=1):
        c = (Y - y0) / step
        r = (X - x0) / step
        return ndimage.map_coordinates(a, [c, r], order=order, mode="nearest")

    xmax = x0 + (cols - 1) * step
    ymax = y0 + (rows - 1) * step

    # groves and gaps for the canopy; thickets in the understory, colonies of fern, tussocks of grass
    F, N = ns.island_fields(h.shape, x0, y0, step)
    can_big, can_small, shrub_big, shrub_small = N["can_big"], N["can_small"], N["shrub_big"], N["shrub_small"]
    fern_big, fern_small, grass_big, grass_small, marsh_zone = (N[k] for k in ("fern_big", "fern_small", "grass_big",
                                                                              "grass_small", "marsh_zone"))

    def natural(spacing, region=None):
        """Uniform random candidates (no lattice), slightly denser than spacing to make up for the thinning."""
        return ns.random_points(rng, x0, y0, xmax, ymax, spacing * 0.95, region)

    out = {}

    def emit(name, X, Y, scale_lo, scale_hi, sink=0.1):
        if len(X) == 0:
            return
        Z = sample(h, X, Y) - camp_h - sink
        yaw = rng.uniform(0, 360, len(X))
        sc = rng.uniform(scale_lo, scale_hi, len(X))
        out.setdefault(name, []).append(np.stack([X * 100, -Y * 100, Z * 100, yaw, sc], -1))

    def pick(X, Y, table, p_keep):
        """table: list of (species, weight-array)."""
        keep = rng.random(len(X)) < p_keep
        X, Y = X[keep], Y[keep]
        W = np.stack([w[keep] for _, w in table], -1) + 1e-9
        W /= W.sum(-1, keepdims=True)
        u = rng.random(len(X))[:, None]
        idx = (np.cumsum(W, -1) < u).sum(-1)
        return X, Y, idx

    # ---------------- canopy trees (whole island)
    X, Y = natural(7.2)
    can_c = ns.clump(can_big, can_small, X, Y, F, strength=0.9, floor=0.12)
    f = sample(L[..., 2], X, Y)
    sw = sample(swamp, X, Y)
    s = sample(sd, X, Y)
    hh = sample(h, X, Y)
    r = np.hypot(X, Y)
    p = np.clip(f * 1.15 - 0.15, 0, 1) * 0.88
    p *= np.clip((r - CAMP_CLEAR) / (CAMP_SPARSE - CAMP_CLEAR), 0, 1) ** 1.5
    p *= (s > 6) & (hh > 0.5)
    p = np.clip(p * can_c, 0, 0.97)
    mar = np.clip(1 - (s - 40) / 120, 0, 1) * (1 - sw)
    upl = (1 - mar) * (1 - sw)
    ridge = np.clip((hh - 3.5) / 2.5, 0, 1)
    table = [
        ("LiveOak", 0.32 * mar + 0.08 * upl),
        ("LoblollyPine", 0.22 * mar + 0.38 * upl * (1 - 0.5 * ridge)),
        ("RedCedar", 0.24 * mar + 0.02 * upl),
        ("WaterOak", 0.10 * mar + 0.14 * upl + 0.05 * sw),
        ("Sweetgum", 0.10 * mar + 0.16 * upl + 0.15 * sw),
        ("LongleafPine", 0.02 * mar + 0.22 * upl * ridge + 0.02 * upl),
        ("BlackGum", 0.05 * upl + 0.35 * sw),
        ("BaldCypress", 0.45 * sw),
    ]
    # stands: each species is favoured in its own ~90 m patches
    bias = ns.species_bias([N["sp_" + nm] for nm, _ in table], X, Y, F, strength=1.1)
    table = [(nm, w * bb) for (nm, w), bb in zip(table, bias)]
    Xk, Yk, idx = pick(X, Y, table, p)
    keep = ns.thin_min_distance(Xk, Yk, 3.4, rng)
    Xk, Yk, idx = Xk[keep], Yk[keep], idx[keep]
    for i, (name, _) in enumerate(table):
        m = idx == i
        emit(name, Xk[m], Yk[m], 0.75, 1.2, sink=0.15)

    # ---------------- understory shrubs (detail radius)
    X, Y = natural(4.5, DETAIL_RADIUS)
    # thickets, and more shrubs where the canopy opens up (light gaps), fewer under dense groves
    sh_c = ns.clump(shrub_big, shrub_small, X, Y, F, strength=1.0, floor=0.05) * \
        np.clip(1.35 - 0.35 * ns.clump(can_big, can_small, X, Y, F, strength=0.9), 0.4, 1.6)
    f = sample(L[..., 2], X, Y)
    g = sample(L[..., 1], X, Y)
    sw = sample(swamp, X, Y)
    s = sample(sd, X, Y)
    r = np.hypot(X, Y)
    p = (np.clip(f, 0, 1) * 0.32 + np.clip(g, 0, 1) * 0.04 * (s > 3)) * (r > CAMP_GROUND_CLEAR + 10) * (s > 3)
    p *= np.clip((r - CAMP_GROUND_CLEAR) / 40.0, 0, 1)
    p = np.clip(p * sh_c, 0, 0.95)
    mar = np.clip(1 - (s - 40) / 120, 0, 1)
    table = [
        ("Yaupon", 0.55 * mar + 0.30 * (1 - mar) * (1 - sw)),
        ("WaxMyrtle", 0.30 * mar + 0.25 * (1 - mar) + 0.35 * sw + 0.5 * g),
        ("RedBay", 0.05 * mar + 0.20 * (1 - mar) + 0.30 * sw),
    ]
    bias = ns.species_bias([N["sp_" + nm] for nm, _ in table], X, Y, F, strength=1.0)
    table = [(nm, w * bb) for (nm, w), bb in zip(table, bias)]
    Xk, Yk, idx = pick(X, Y, table, p)
    keep = ns.thin_min_distance(Xk, Yk, 1.6, rng)
    Xk, Yk, idx = Xk[keep], Yk[keep], idx[keep]
    for i, (name, _) in enumerate(table):
        m = idx == i
        emit(name, Xk[m], Yk[m], 0.7, 1.25, sink=0.05)

    # ---------------- ground cover (detail radius)
    X, Y = natural(3.0, DETAIL_RADIUS)
    f = sample(L[..., 2], X, Y)
    g = sample(L[..., 1], X, Y)
    sa = sample(L[..., 0], X, Y)
    fern_c = ns.clump(fern_big, fern_small, X, Y, F, strength=1.3, floor=0.0)
    grass_c = ns.clump(grass_big, grass_small, X, Y, F, strength=1.2, floor=0.0)
    op = sample(L[..., 3], X, Y)
    sw = sample(swamp, X, Y)
    s = sample(sd, X, Y)
    hh = sample(h, X, Y)
    r = np.hypot(X, Y)
    away = np.clip((r - CAMP_GROUND_CLEAR) / 30.0, 0, 1)
    fern_p = np.clip(f, 0, 1) * (0.10 + 0.35 * sw) * away * (s > 5)
    gc_keep = ns.thin_min_distance(X, Y, 0.9, rng)
    m = (rng.random(len(X)) < fern_p * fern_c) & gc_keep
    emit("Fern", X[m], Y[m], 0.7, 1.3, sink=0.02)
    meadow_p = np.clip(op, 0, 1) * 0.45 * np.clip((r - 12) / 25.0, 0, 1)
    m = (rng.random(len(X)) < meadow_p * grass_c) & gc_keep
    emit("MeadowGrass", X[m], Y[m], 0.7, 1.4, sink=0.02)
    seaoat_p = np.clip(sa, 0, 1) * (s > 0) * (s < 22) * 0.25 * (g < 0.3)
    m = (rng.random(len(X)) < seaoat_p * grass_c) & gc_keep
    emit("SeaOats", X[m], Y[m], 0.7, 1.2, sink=0.02)

    # marsh grasses: denser grid
    X, Y = natural(2.2, DETAIL_RADIUS)
    g = sample(L[..., 1], X, Y)
    hh = sample(h, X, Y)
    s = sample(sd, X, Y)
    tus = ns.clump(grass_big, grass_small, X, Y, F, strength=0.6, floor=0.25)
    p = np.clip(np.clip(g * 1.2 - 0.2, 0, 1) * 0.55 * tus, 0, 0.95) * (hh > -0.15)
    keep = (rng.random(len(X)) < p)
    X, Y, hh = X[keep], Y[keep], hh[keep]
    keep = ns.thin_min_distance(X, Y, 0.9, rng)
    X, Y, hh = X[keep], Y[keep], hh[keep]
    # low marsh (Spartina) vs high marsh (needlerush) by elevation, with a wandering boundary instead of a contour
    low = hh + 0.06 * F.sample(marsh_zone, X, Y) < 0.37
    emit("Spartina", X[low], Y[low], 0.8, 1.3, sink=0.02)
    emit("Needlerush", X[~low], Y[~low], 0.8, 1.25, sink=0.02)

    total = 0
    summary = {}
    for name, parts in out.items():
        a = np.concatenate(parts)
        total += len(a)
        summary[name] = len(a)
        with open(os.path.join(OUT, name + ".csv"), "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["x_cm", "y_cm", "z_cm", "yaw_deg", "scale"])
            for row in a:
                w.writerow(["%.0f" % row[0], "%.0f" % row[1], "%.0f" % row[2], "%.0f" % row[3], "%.2f" % row[4]])
    import json
    json.dump(dict(counts=summary, total=total, detail_radius_m=DETAIL_RADIUS, camp_clear_m=CAMP_CLEAR,
                   coords="UE centimetres, camp at origin, Y flipped from Blender/north-up (UE -Y = north)"),
              open(os.path.join(OUT, "scatter_summary.json"), "w"), indent=1)
    print(summary, "total", total)


if __name__ == "__main__":
    main()
