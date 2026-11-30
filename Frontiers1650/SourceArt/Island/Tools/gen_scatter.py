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

# The settlers' woodlot (0.3.24, neb: "the forest is still really dense"). A camp with a palisade, framed houses and a
# fire going all day has felled the woods around it: posts and frames want straight pine, cedar and oak, and a household
# burns tens of cords a year, from the nearest wood first. Within WOODCUT_FULL most trees are cut (stumps left,
# gen_deadfall.py), fading to untouched forest at WOODCUT_EDGE; the edge is irregular. Crooked live oaks are spared more
# often. Deadwood is gathered for the fire, and free-ranging hogs and cattle keep the sprouts down, so the cut-over
# ground is grass with scattered shrubs, not a thicket.
WOODCUT_FULL = 110.0
WOODCUT_EDGE = 175.0
WOODCUT_SHARE = 0.78       # share of trees cut where the cut is full
WOODCUT_SPECIES = {"LoblollyPine": 1.0, "RedCedar": 1.0, "BaldCypress": 0.9, "WaterOak": 0.85, "Sweetgum": 0.7,
                   "BlackGum": 0.5, "LiveOak": 0.4, "LongleafPine": 1.0}
WOODCUT_CSV = os.path.join(gi.OUT_MASK, "woodcut_stumps.csv")


def woodcut(X, Y):
    """0..1: how cut-over the woods are at (X, Y) (metres, camp origin, Blender axes)."""
    X = np.asarray(X, np.float64)
    Y = np.asarray(Y, np.float64)
    a = np.arctan2(Y, X)
    r = np.hypot(X, Y) * (1 + 0.13 * np.sin(3 * a + 1.1) + 0.08 * np.sin(5 * a + 2.3) + 0.05 * np.sin(9 * a + 0.4))
    t = np.clip((WOODCUT_EDGE - r) / (WOODCUT_EDGE - WOODCUT_FULL), 0, 1)
    return t * t * (3 - 2 * t)

# ----------------------------------------------------------------------------- real-data vegetation (0.3.24)
# Upland: Central Atlantic Coastal Plain Maritime Forest (LANDFIRE BpS 13610), in its five structure classes
# (fields "mclass", laid out by gen_island from real_data.MARITIME_CLASSES). Live oak dominant with laurel oak
# (WaterOak stands in), loblolly pine and red cedar; short, wind-shaped trees (the BpS gives 5-10 m for the old stands;
# Roanoke is a sheltered sound island, so the old stands here run ~8-13 m with the odd taller pine). Closed stands
# have almost no herbs and shrubs only at their edges; open stands and thickets carry the yaupon, wax myrtle and grass.
# Wetland: NWI freshwater forested/shrub = swamp forest (bald cypress, swamp tupelo = BlackGum).

CROWN_R = {"LiveOak": 10.0, "LoblollyPine": 4.6, "RedCedar": 2.6, "WaterOak": 6.5, "Sweetgum": 5.0,
           "LongleafPine": 4.2, "BlackGum": 5.0, "BaldCypress": 3.8}           # gen_trees.py "spread" at scale 1
#            A_early       B_mid_closed  C_mid_open    D_late_open   E_late_closed
CAN_KEEP = (0.06, 1.0, 0.22, 0.40, 1.0)
CAN_GAP = (1.0, 0.6, 1.0, 1.35, 0.62)       # trunk spacing as a fraction of the two crown radii (<1 = crowns meet)
SCALE = {
    "LiveOak":      ((0.18, 0.30), (0.30, 0.45), (0.28, 0.45), (0.60, 0.95), (0.55, 0.90)),
    "WaterOak":     ((0.15, 0.22), (0.22, 0.32), (0.22, 0.32), (0.42, 0.62), (0.40, 0.60)),
    "LoblollyPine": ((0.15, 0.25), (0.25, 0.40), (0.25, 0.40), (0.60, 0.90), (0.55, 0.85)),
    "RedCedar":     ((0.25, 0.40), (0.35, 0.55), (0.35, 0.60), (0.55, 0.85), (0.55, 0.85)),
    "Sweetgum":     ((0.15, 0.22), (0.22, 0.32), (0.22, 0.32), (0.40, 0.60), (0.40, 0.60)),
    "LongleafPine": ((0.15, 0.25), (0.25, 0.40), (0.25, 0.40), (0.55, 0.85), (0.55, 0.85)),
    "BlackGum":     ((0.3, 0.5),) * 5,
    "BaldCypress":  ((0.3, 0.5),) * 5,
}
SHRUB_P = (0.85, 0.06, 0.50, 0.28, 0.04)     # understory keep probability per class (closed stands: edges only)
GRASS_P = (0.40, 0.0, 0.40, 0.22, 0.0)


def real_vegetation(d, sample, natural, emit, pick, F, N, rng, canopy=True):
    """canopy=False: understory and ground cover only (gen_outer uses it beyond the detail radius, through its own
    natural(), so the two passes join without a seam)."""
    mclass = d["mclass"].astype(np.int8)
    L = d["layers"].astype(np.float32) / 255.0
    swamp = d["swamp"].astype(np.float32)
    sd = d["sd"].astype(np.float64)
    h = d["h"].astype(np.float64)
    x0, y0, step = float(d["x0"]), float(d["y0"]), float(d["step"])

    def cls_at(X, Y):
        c = np.clip(np.round((X - x0) / step).astype(int), 0, mclass.shape[1] - 1)
        r = np.clip(np.round((Y - y0) / step).astype(int), 0, mclass.shape[0] - 1)
        return mclass[r, c]

    # distance (m) from inside a closed stand (B, E) to its edge: shrubs crowd the edges
    closed = (mclass == 1) | (mclass == 4)
    d_edge = ndimage.distance_transform_edt(closed) * step

    # ---------------- canopy
    if canopy:
        real_canopy(d, sample, natural, emit, pick, F, N, rng, cls_at)
    real_understory(d, sample, natural, emit, pick, F, N, rng, cls_at, d_edge)


def real_canopy(d, sample, natural, emit, pick, F, N, rng, cls_at):
    swamp = d["swamp"].astype(np.float32)
    sd = d["sd"].astype(np.float64)
    h = d["h"].astype(np.float64)
    X, Y = natural(3.6)
    c = cls_at(X, Y)
    sw = sample(swamp, X, Y)
    s = sample(sd, X, Y)
    hh = sample(h, X, Y)
    r = np.hypot(X, Y)
    is_sw = sw > 0.5
    ok = ((c >= 0) | is_sw) & (s > 4) & (hh > 0.3)
    ok &= r > CAMP_CLEAR
    p = np.where(is_sw, 0.9, np.array(CAN_KEEP)[np.clip(c, 0, 4)]) * ok
    p *= np.clip((r - CAMP_CLEAR) / (CAMP_SPARSE - CAMP_CLEAR), 0, 1) ** 1.5
    spray = np.clip(1 - s / 60.0, 0, 1)
    sw_f = is_sw.astype(np.float64)
    mar = 1 - sw_f
    table = [
        ("LiveOak", mar * (0.52 + 0.25 * spray)),
        ("LoblollyPine", mar * 0.17 * (1 - 0.7 * spray) + sw_f * 0.10),
        ("RedCedar", mar * (0.10 + 0.10 * spray)),
        ("WaterOak", mar * 0.13 * (1 - 0.6 * spray)),
        ("Sweetgum", mar * 0.03 + sw_f * 0.10),
        ("BlackGum", mar * 0.02 + sw_f * 0.40),
        ("BaldCypress", sw_f * 0.40),
    ]
    bias = ns.species_bias([N["sp_" + nm] for nm, _ in table], X, Y, F, strength=1.1)
    table = [(nm, w * bb) for (nm, w), bb in zip(table, bias)]
    Xk, Yk, idx = pick(X, Y, table, p)
    ck = cls_at(Xk, Yk)
    swk = sample(swamp, Xk, Yk) > 0.5
    ci = np.where(swk, 4, np.clip(ck, 0, 4))
    names = [nm for nm, _ in table]
    sc = np.empty(len(Xk))
    rad = np.empty(len(Xk))
    for i, nm in enumerate(names):
        m = idx == i
        lo = np.array([SCALE[nm][k][0] for k in range(5)])[ci[m]]
        hi = np.array([SCALE[nm][k][1] for k in range(5)])[ci[m]]
        sc[m] = rng.uniform(lo, hi)
        rad[m] = CROWN_R[nm] * sc[m]
    gap = np.where(swk, 0.8, np.array(CAN_GAP)[ci])
    # bigger trees first: they claim their space, the young fill in around them
    keep = fill_thin(Xk, Yk, np.maximum(2.0 * gap * rad, 2.4), sc + 0.2 * rng.random(len(sc)), rng)
    Xk, Yk, idx, sc = Xk[keep], Yk[keep], idx[keep], sc[keep]
    # the settlers' woodlot: fell trees by species preference; the felled ones become stumps (gen_deadfall.py)
    spf = np.array([WOODCUT_SPECIES.get(nm, 1.0) for nm in names])[idx]
    cut = rng.random(len(Xk)) < WOODCUT_SHARE * woodcut(Xk, Yk) * spf
    with open(WOODCUT_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_m", "y_m", "species", "tree_scale"])
        for j in np.flatnonzero(cut):
            w.writerow(["%.2f" % Xk[j], "%.2f" % Yk[j], names[idx[j]], "%.2f" % sc[j]])
    print("woodcut: %d trees felled around the camp, %d left standing in the woodlot"
          % (cut.sum(), ((woodcut(Xk, Yk) > 0) & ~cut).sum()))
    Xk, Yk, idx, sc = Xk[~cut], Yk[~cut], idx[~cut], sc[~cut]
    for i, nm in enumerate(names):
        m = idx == i
        if m.any():
            emit_scaled(emit, nm, Xk[m], Yk[m], sc[m], sink=0.15)



def real_understory(d, sample, natural, emit, pick, F, N, rng, cls_at, d_edge):
    L = d["layers"].astype(np.float32) / 255.0
    swamp = d["swamp"].astype(np.float32)
    sd = d["sd"].astype(np.float64)
    # ---------------- understory shrubs (detail radius)
    X, Y = natural(3.0, DETAIL_RADIUS)
    c = cls_at(X, Y)
    sw = sample(swamp, X, Y)
    s = sample(sd, X, Y)
    g = sample(L[..., 1], X, Y)
    de = sample(d_edge, X, Y)
    r = np.hypot(X, Y)
    base = np.where(c >= 0, np.array(SHRUB_P)[np.clip(c, 0, 4)], 0.0)
    edge = np.where((c == 1) | (c == 4), 0.45 * np.clip(1 - de / 10.0, 0, 1), 0.0)
    p = (base + edge + 0.35 * (sw > 0.5) + 0.04 * np.clip(g, 0, 1) * (s > 3)) * (s > 3)
    p *= np.clip((r - CAMP_GROUND_CLEAR) / 40.0, 0, 1)
    p *= 1 - 0.75 * woodcut(X, Y)                       # browsed and cut back around the camp
    p = np.clip(p * ns.clump(N["shrub_big"], N["shrub_small"], X, Y, F, strength=0.7, floor=0.2), 0, 0.95)
    spray = np.clip(1 - s / 60.0, 0, 1)
    table = [
        ("Yaupon", 0.50 + 0.2 * spray),
        ("WaxMyrtle", 0.35 + 0.3 * (sw > 0.5) + 0.5 * g),
        ("RedBay", 0.12 + 0.35 * (sw > 0.5)),
    ]
    bias = ns.species_bias([N["sp_" + nm] for nm, _ in table], X, Y, F, strength=1.0)
    table = [(nm, w * bb) for (nm, w), bb in zip(table, bias)]
    Xk, Yk, idx = pick(X, Y, table, p)
    keep = ns.thin_min_distance(Xk, Yk, 1.5, rng)
    Xk, Yk, idx = Xk[keep], Yk[keep], idx[keep]
    ck = cls_at(Xk, Yk)
    for i, (name, _) in enumerate(table):
        m = idx == i
        thicket = (ck[m] == 0) | (ck[m] == 2)
        sc = np.where(thicket, rng.uniform(0.8, 1.35, m.sum()), rng.uniform(0.55, 1.1, m.sum()))
        emit_scaled(emit, name, Xk[m], Yk[m], sc, sink=0.05)

    # ---------------- ground cover (detail radius)
    X, Y = natural(3.0, DETAIL_RADIUS)
    c = cls_at(X, Y)
    sw = sample(swamp, X, Y)
    s = sample(sd, X, Y)
    sa = sample(L[..., 0], X, Y)
    g = sample(L[..., 1], X, Y)
    op = sample(L[..., 3], X, Y)
    r = np.hypot(X, Y)
    fern_c = ns.clump(N["fern_big"], N["fern_small"], X, Y, F, strength=1.3, floor=0.0)
    grass_c = ns.clump(N["grass_big"], N["grass_small"], X, Y, F, strength=1.2, floor=0.0)
    away = np.clip((r - CAMP_GROUND_CLEAR) / 30.0, 0, 1)
    gc_keep = ns.thin_min_distance(X, Y, 0.9, rng)
    fern_p = (0.03 * (c >= 0) + 0.40 * (sw > 0.5)) * away * (s > 5) * (1 - 0.8 * woodcut(X, Y))
    m = (rng.random(len(X)) < fern_p * fern_c) & gc_keep
    emit("Fern", X[m], Y[m], 0.7, 1.3, sink=0.02)
    gp = np.where(c >= 0, np.array(GRASS_P)[np.clip(c, 0, 4)], 0.0)
    gp = np.maximum(gp, 0.40 * np.clip(op, 0, 1) * (c < 0) * (s > 2))          # dune grassland, camp surroundings
    gp = np.maximum(gp, 0.38 * woodcut(X, Y) * (c >= 0) * (s > 3))             # grass on the cut-over woodlot
    meadow_p = gp * np.clip((r - 12) / 25.0, 0, 1)
    m = (rng.random(len(X)) < meadow_p * grass_c) & gc_keep
    emit("MeadowGrass", X[m], Y[m], 0.7, 1.4, sink=0.02)
    seaoat_p = np.clip(sa, 0, 1) * (s > 0) * (s < 22) * 0.25 * (g < 0.3)
    m = (rng.random(len(X)) < seaoat_p * grass_c) & gc_keep
    emit("SeaOats", X[m], Y[m], 0.7, 1.2, sink=0.02)


def fill_thin(X, Y, r, priority, rng, rounds=4):
    """Poisson-disc thinning that fills back in: one thinning pass over-thins (a point beaten by a neighbour that is
    itself beaten is lost), so points with no kept neighbour within reach get further passes. r is per point; a pair
    conflicts when closer than the mean of their two r."""
    from scipy.spatial import cKDTree
    keep = ns.thin_min_distance(X, Y, r, rng, priority=priority)
    rmax = float(np.max(r)) if len(r) else 0.0
    for _ in range(rounds):
        cand = np.flatnonzero(~keep)
        if len(cand) == 0 or not keep.any():
            break
        kept = np.flatnonzero(keep)
        tree = cKDTree(np.stack([X[kept], Y[kept]], -1))
        free = np.ones(len(cand), bool)
        hits = tree.query_ball_point(np.stack([X[cand], Y[cand]], -1), rmax)
        for i, hs in enumerate(hits):
            if hs:
                j = kept[np.asarray(hs)]
                dd = np.hypot(X[j] - X[cand[i]], Y[j] - Y[cand[i]])
                if (dd < 0.5 * (r[j] + r[cand[i]])).any():
                    free[i] = False
        cand = cand[free]
        if len(cand) == 0:
            break
        sub = ns.thin_min_distance(X[cand], Y[cand], r[cand], rng, priority=priority[cand])
        keep[cand[sub]] = True
    return keep


def emit_scaled(emit, name, X, Y, scales, sink):
    """emit() with given per-instance scales (emit draws them uniformly between lo and hi)."""
    for lo in np.unique(np.round(scales, 2)):
        m = np.round(scales, 2) == lo
        emit(name, X[m], Y[m], float(lo), float(lo), sink=sink)


def main():
    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    REAL = "mclass" in d.files and str(d["source"]) == "real"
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

    if REAL:
        real_vegetation(d, sample, natural, emit, pick, F, N, rng)
    else:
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

    if REAL:
        # species the real-data planting doesn't use (longleaf pine: 18 LANDFIRE cells on the whole island) get an
        # empty file, so the importer clears their old instances instead of keeping a stale set
        for name in ns.CANOPY_SPECIES + ns.SHRUB_SPECIES:
            out.setdefault(name, [np.zeros((0, 5))])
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
