"""
Natural point placement for the island scatter (gen_scatter, gen_deadfall, gen_outer, gen_litter, gen_shore).

The first passes put plants on a jittered square grid (+-45 % of the spacing). From eye height that still reads as
rows and an even "orchard" spacing (PC survey 2026-11-30: "park-like ... very even tree spacing"). Here instead:
  - candidates are uniform random (no lattice at all),
  - a clump field (fBm at ~25-150 m) makes groves, thickets and small gaps; the caller multiplies it into the keep
    probability,
  - a minimum distance (Poisson-disc thinning) stops trunks and bushes from interpenetrating, without the regularity of
    a grid,
  - species fields (one smooth noise per species) make stands of the same tree instead of salt-and-pepper mixing.
All vectorised (scipy cKDTree), deterministic for a given seed.
"""
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree


def random_points(rng, x0, y0, x1, y1, mean_spacing, region=None, rmin=0.0):
    """Uniform random points at one per mean_spacing^2 over the box (or the disc/annulus rmin < r < region)."""
    if region is not None:
        x0, y0 = max(x0, -region), max(y0, -region)
        x1, y1 = min(x1, region), min(y1, region)
    n = int(rng.poisson((x1 - x0) * (y1 - y0) / (mean_spacing * mean_spacing)))
    X = rng.uniform(x0, x1, n)
    Y = rng.uniform(y0, y1, n)
    if region is not None or rmin > 0:
        r = np.hypot(X, Y)
        m = r > rmin
        if region is not None:
            m &= r < region
        X, Y = X[m], Y[m]
    return X, Y


def thin_min_distance(X, Y, r, rng, priority=None, *extra):
    """Drop points closer than r to a higher-priority point (one vectorised pass; slightly over-thins, which is fine).
    r may be a scalar or per-point (pairs use the mean of the two radii). Returns the kept mask."""
    n = len(X)
    if n < 2:
        return np.ones(n, bool)
    pr = rng.random(n) if priority is None else priority
    rr = np.broadcast_to(np.asarray(r, np.float64), (n,))
    tree = cKDTree(np.stack([X, Y], -1))
    pairs = tree.query_pairs(float(rr.max()), output_type="ndarray")
    if len(pairs) == 0:
        return np.ones(n, bool)
    a, b = pairs[:, 0], pairs[:, 1]
    d = np.hypot(X[a] - X[b], Y[a] - Y[b])
    close = d < 0.5 * (rr[a] + rr[b])
    a, b = a[close], b[close]
    loser = np.where(pr[a] < pr[b], a, b)
    keep = np.ones(n, bool)
    keep[loser] = False
    return keep


class Fields:
    """Smooth noise fields on the terrain grid, sampled at world metres (Blender axes, +Y north)."""

    def __init__(self, shape, x0, y0, step, seed):
        self.shape, self.x0, self.y0, self.step = shape, x0, y0, step
        self.rng = np.random.default_rng(seed)

    def noise(self, feature_m, octaves=3, gain=0.55):
        """fBm normalised to roughly -1..1 with the largest features ~feature_m across."""
        h, w = self.shape
        out = np.zeros(self.shape)
        amp = tot = 0.0
        amp = 1.0
        for o in range(octaves):
            cell_px = max(2.0, feature_m / self.step / (2 ** o))
            gh, gw = int(h / cell_px) + 3, int(w / cell_px) + 3
            g = self.rng.uniform(-1, 1, (gh, gw))
            z = ndimage.zoom(g, ((h + cell_px) / (gh - 1), (w + cell_px) / (gw - 1)), order=3)[:h, :w]
            out += amp * z
            tot += amp
            amp *= gain
        out /= tot
        return out / (np.std(out) * 2.2 + 1e-9)

    def sample(self, a, X, Y):
        return ndimage.map_coordinates(a, [(Y - self.y0) / self.step, (X - self.x0) / self.step], order=1, mode="nearest")


def clump(n_big, n_small, X, Y, F, strength=1.0, floor=0.08):
    """Density multiplier ~0.1..1.9 (mean ~1): groves and gaps from two noise fields."""
    v = 0.65 * F.sample(n_big, X, Y) + 0.35 * F.sample(n_small, X, Y)
    return np.clip(1.0 + strength * 1.6 * v, floor, 2.0)


def species_bias(fields, X, Y, F, strength=1.2):
    """Per-species multiplicative weights exp(strength * noise): stands of one species, not even mixing."""
    return [np.exp(strength * F.sample(f, X, Y)) for f in fields]


CANOPY_SPECIES = ("LiveOak", "LoblollyPine", "RedCedar", "WaterOak", "Sweetgum", "LongleafPine", "BlackGum", "BaldCypress")
SHRUB_SPECIES = ("Yaupon", "WaxMyrtle", "RedBay")


def island_fields(shape, x0, y0, step):
    """The shared noise fields, so gen_scatter (inside 1.3 km) and gen_outer (beyond) join without a seam."""
    F = Fields(shape, x0, y0, step, 1650)
    N = {}
    for name, m in (("can_big", 140.0), ("can_small", 35.0), ("shrub_big", 60.0), ("shrub_small", 18.0),
                    ("fern_big", 45.0), ("fern_small", 12.0), ("grass_big", 30.0), ("grass_small", 8.0),
                    ("marsh_zone", 25.0), ("dead_big", 50.0)):
        N[name] = F.noise(m)
    for sp in CANOPY_SPECIES:
        N["sp_" + sp] = F.noise(90.0)
    for sp in SHRUB_SPECIES:
        N["sp_" + sp] = F.noise(40.0)
    return F, N


def stack_layers(X, Y, overlap_r, step_m=0.003, max_layers=8):
    """Height offsets (m) for flat ground patches (litter, shell hash) so overlapping patches never share a plane.

    Two patches at the same height flicker against each other where they overlap (z-fighting). Greedy graph
    colouring over the overlap graph gives neighbours different layers, each step_m apart (3 mm is far above the
    depth precision at the patches' 30-40 m cull distance on both PC and Quest).
    """
    n = len(X)
    if n == 0:
        return np.zeros(0)
    tree = cKDTree(np.stack([X, Y], -1))
    pairs = tree.query_pairs(float(overlap_r), output_type="ndarray")
    nb = [[] for _ in range(n)]
    for a, b in pairs:
        nb[a].append(b)
        nb[b].append(a)
    layer = -np.ones(n, np.int64)
    for i in range(n):
        used = {layer[j] for j in nb[i] if layer[j] >= 0}
        k = 0
        while k in used and k < max_layers - 1:
            k += 1
        layer[i] = k
    return layer * step_m
