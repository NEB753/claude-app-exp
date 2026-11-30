"""
A small blackwater creek ("branch") for the Roanoke Island level: a seep spring ~190 m south-south-east of the camp,
in the head of the real drainage gut the lidar shows there, meandering ~450 m south-west down to the west-shore salt
marsh, where it becomes a tidal creek.

Why a separate mesh: the terrain grid is 6.4 m, far too coarse for a 1-3 m wide channel. The creek corridor (the
6.4 m terrain cells the channel touches, plus one ring) is cut out of the LOD0 terrain tiles and replaced by its own
mesh at 0.4 m (LOD0) / 0.8 / 1.6 / 3.2 m, split into ~40 m chunks so LOD and culling work per chunk.
  - The corridor's outer edges lie on terrain cell edges and the ring cells are uncarved, so the creek mesh meets the
    terrain exactly (heights along a cell edge are linear in both meshes). Normals and ground-layer weights at the
    seam are taken from the terrain (its vertex normals and Masks/ground_layers.png), so shading matches too.
  - Terrain LOD1-3 keep the corridor cells but their interior vertices are lowered below the channel, so a coarse
    LOD never pokes through the creek mesh from below.
Channel: water surface falls monotonically from the seep (0.35 m below the ground) to 6 cm above mean sea level at the
marsh; width 1.1 m at the head to ~3.3 m at the mouth; depth 0.12-0.57 m; banks steeper on the outside of bends
(cut banks) and gentle on the inside (point bars). Smooth-min joins the banks to the original ground.

Outputs (all UE-ready, same axis/units convention as gen_island.py):
  FBX/Creek/SM_Creek_<nn>_LOD<n>.fbx   creek ground chunks (material slot M_Terrain, vertex colours = layer weights)
  FBX/Creek/SM_Creek_Water.fbx         water ribbon (material slot M_CreekWater; UV0 U across / V downstream in
                                       metres / 4; vertex colour R = water depth (1 = 0.5 m or more; M_Water's mobile depth input), G = flow speed 0-1,
                                       B = 0 at the banks .. 1 mid-channel)
  FBX/SM_Isl_<x>_<y>_LOD<n>.fbx       re-exported terrain tiles the corridor touches (LOD0 with the hole)
  Masks/creek.json                     path, profile, chunk list, touched tiles, drink spots, crossing logs
  Masks/Scatter/*.csv                  vegetation and deadfall removed from the channel and banks (idempotent)
  Masks/Scatter/Creek/<Species>.csv    bank vegetation and two fallen logs across the creek
  Previews/creek_*.jpg

Run: python gen_creek.py   (needs bpy 5.x, numpy, scipy, pillow; Masks/fields.npz from gen_island.py)
Historical note: no named stream is recorded at the fort site; small seep-fed branches draining the island's flats
into the marshes are typical of the Outer Banks maritime forest. Placement is invented (see HISTORICAL_REFERENCES.md).
"""
import csv
import glob
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_island as gi  # noqa: E402

OUT_CREEK = os.path.join(gi.OUT_FBX, "Creek")
SCATTER = os.path.join(gi.OUT_MASK, "Scatter")
SCATTER_CREEK = os.path.join(SCATTER, "Creek")
for d_ in (OUT_CREEK, SCATTER_CREEK):
    os.makedirs(d_, exist_ok=True)

# Course (Blender metres, +Y north, camp = origin); the last point is in the marsh. Since 0.3.24 it follows the real
# drainage gut in the USGS 3DEP lidar south of the camp (least-cost path through the low ground from its head to the
# west-shore marsh, smoothed, every ~32 m), not an invented line.
CONTROL = [(64, -178), (58, -209), (48, -240), (29, -266), (10, -291), (1, -322), (0, -354), (0, -386), (-3, -418),
           (-22, -444), (-45, -467), (-67, -490), (-90, -513), (-113, -535), (-136, -558)]
SUB = [16, 8, 4, 2]          # creek mesh subdivisions per 6.4 m terrain cell for LOD0..3 (0.4 / 0.8 / 1.6 / 3.2 m)
CHUNK_M = 40.0               # chunk length along the creek
SEED = 1650
MOUTH_WATER = 0.06           # water surface at the mouth, metres above mean sea level
SMIN_K = 0.3                 # bank-top rounding (metres)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def catmull(points, n_per=60):
    P = np.array(points, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n_per, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    return np.array(out)


def resample(P, ds):
    seg = np.hypot(*np.diff(P, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = int(s[-1] / ds) + 1
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])], -1), t


def frames(P):
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.stack([-T[:, 1], T[:, 0]], -1)           # left of the flow direction
    return T, N


def value_noise_1d(n, wavelength_samples, rng):
    k = int(n / wavelength_samples) + 3
    g = rng.uniform(-1, 1, k)
    return np.interp(np.arange(n) / wavelength_samples, np.arange(k), g)


class Field:
    """Terrain fields and the bilinear samplers on the 6.4 m grid."""

    def __init__(self):
        d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
        self.h = d["h"].astype(np.float64)
        self.layers = d["layers"].astype(np.float64) / 255.0
        self.camp_h = float(d["camp_h"])
        self.x0, self.y0, self.step = float(d["x0"]), float(d["y0"]), float(d["step"])
        self.rows, self.cols = self.h.shape
        self.normals = gi.grad_normals(self.h, self.step)
        meta = json.load(open(os.path.join(gi.OUT_MASK, "island_meta.json")))["ground_layers"]
        self.gl_meta = meta
        self.gl = np.asarray(Image.open(os.path.join(gi.OUT_MASK, meta["file"])).convert("RGBA"), np.float64) / 255.0

    def rc(self, X, Y):
        return (np.asarray(Y) - self.y0) / self.step, (np.asarray(X) - self.x0) / self.step

    def sample(self, a, X, Y):
        r, c = self.rc(X, Y)
        shp = np.shape(r)
        if a.ndim == 2:
            return ndimage.map_coordinates(a, [np.ravel(r), np.ravel(c)], order=1, mode="nearest").reshape(shp)
        return np.stack([ndimage.map_coordinates(a[..., k], [np.ravel(r), np.ravel(c)], order=1, mode="nearest").reshape(shp)
                         for k in range(a.shape[-1])], -1)

    def ground_layers(self, X, Y):
        """What the terrain material shows near the player: T_GroundLayers, bilinear, texel centres at +0.5."""
        m = self.gl_meta
        ux = (np.asarray(X) * 100.0 - m["ue_x0_cm"]) / m["size_x_cm"] * m["width_px"] - 0.5
        vy = (-np.asarray(Y) * 100.0 - m["ue_y0_cm"]) / m["size_y_cm"] * m["height_px"] - 0.5
        shp = np.shape(ux)
        return np.stack([ndimage.map_coordinates(self.gl[..., k], [np.ravel(vy), np.ravel(ux)], order=1, mode="nearest").reshape(shp)
                         for k in range(4)], -1)


class Creek:
    def __init__(self, F):
        self.F = F
        rng = np.random.default_rng(SEED)
        base = catmull(CONTROL)
        P, s = resample(base, 0.5)
        T, N = frames(P)
        n = len(P)
        L = s[-1]
        t = s / L
        # meanders: the heading swings about the base course with a drifting wavelength (~11-15 channel widths) plus
        # a slower wander, so bends come irregular and asymmetric; the lateral offset is high-passed so the creek
        # keeps to its valley. Quiet at the seep, freer downstream.
        lam = 20.0 + 12.0 * t + 6.0 * value_noise_1d(n, 50, rng)
        phase = np.cumsum(2 * np.pi * 0.5 / lam) + rng.uniform(0, 6.28)
        ang = np.radians(30.0 + 34.0 * t) * smoothstep(0.0, 0.06, t) * (
            np.sin(phase) + 0.8 * value_noise_1d(n, 70, rng) + 0.35 * value_noise_1d(n, 23, rng))
        off = np.cumsum(np.sin(ang)) * 0.5
        off = off - ndimage.gaussian_filter1d(off, 120, mode="nearest")
        off *= smoothstep(1.0, 0.93, t) * 0.6 + 0.4
        P = P + N * off[:, None]
        P = ndimage.gaussian_filter1d(P, 3, axis=0, mode="nearest")
        self.P, self.s = resample(P, 0.25)
        self.T, self.N = frames(self.P)
        self.L = self.s[-1]
        n = len(self.P)
        tt = self.s / self.L
        self.t = tt
        # signed curvature (+ = turning left), smoothed over ~5 m
        dT = np.gradient(self.T, axis=0) / 0.25
        k = self.T[:, 0] * dT[:, 1] - self.T[:, 1] * dT[:, 0]
        self.kappa = ndimage.gaussian_filter1d(k, 10)
        rng2 = np.random.default_rng(SEED + 1)
        self.half_w = 0.55 + 1.1 * tt ** 0.8 + 0.12 * value_noise_1d(n, 40, rng2)
        self.depth = 0.12 + 0.45 * tt + 0.05 * value_noise_1d(n, 24, rng2)
        self.bank_slope = 0.8 + 0.25 * value_noise_1d(n, 50, rng2)
        # water surface: incise ~0.35 m at the seep, ~1 m+ downstream, never rising, 6 cm above sea at the mouth
        g = F.sample(F.h, self.P[:, 0], self.P[:, 1])
        g = ndimage.gaussian_filter1d(g, 32, mode="nearest")
        self.ground_c = g
        inc = 0.35 + 0.75 * smoothstep(0.0, 0.35, tt)
        zw = np.minimum(g - inc, g[0] - 0.35 - (g[0] - 0.35 - MOUTH_WATER) * tt ** 1.15)
        zw = np.minimum.accumulate(zw)
        zw = ndimage.gaussian_filter1d(zw, 12, mode="nearest")
        zw = np.minimum.accumulate(zw)
        # no dead-flat reaches: walk up from the mouth keeping at least a 0.2 % fall, never closer than 0.3 m to the ground
        for i in range(len(zw) - 2, -1, -1):
            zw[i] = min(max(zw[i], zw[i + 1] + 0.002 * 0.25), g[i] - 0.3)
        zw = np.minimum.accumulate(zw)
        self.zw = np.maximum(zw, MOUTH_WATER)
        grad = -np.gradient(self.zw) / 0.25
        self.flow = np.clip(grad / max(1e-6, np.percentile(grad, 95)), 0, 1)
        self.tree = cKDTree(self.P)
        # fine bed / bank texture
        self.rng = np.random.default_rng(SEED + 2)
        self.noise_lo = self.rng.uniform(-1, 1, (64, 64))
        self.noise_hi = self.rng.uniform(-1, 1, (128, 128))

    def _noise(self, X, Y):
        a = ndimage.map_coordinates(self.noise_lo, [np.ravel(Y) / 2.3 % 63, np.ravel(X) / 2.3 % 63], order=3, mode="wrap")
        b = ndimage.map_coordinates(self.noise_hi, [np.ravel(Y) / 0.6 % 127, np.ravel(X) / 0.6 % 127], order=3, mode="wrap")
        return (0.7 * a + 0.3 * b).reshape(np.shape(X))

    def query(self, X, Y):
        """Distance to the course, side (+1 left of the flow), index of the nearest course sample."""
        pts = np.stack([np.ravel(X), np.ravel(Y)], -1)
        dist, i = self.tree.query(pts)
        rel = pts - self.P[i]
        side = np.sign(np.einsum("ij,ij->i", rel, self.N[i]) + 1e-9)
        shp = np.shape(X)
        return dist.reshape(shp), side.reshape(shp), i.reshape(shp)

    def surface(self, X, Y):
        """Carved ground height (m above MSL) and helpers at world points."""
        F = self.F
        orig = F.sample(F.h, X, Y)
        d, side, i = self.query(X, Y)
        w = self.half_w[i]
        dep = self.depth[i]
        zw = self.zw[i]
        # cut bank on the outside of a bend, point bar on the inside
        slope = self.bank_slope[i] * (1.0 - 0.55 * np.tanh(15.0 * self.kappa[i] * side))
        nz = self._noise(X, Y)
        u = np.clip(d / w, 0, 1)
        bed = zw - dep * (1.0 - u * u) ** 0.8 + 0.035 * nz
        over = np.clip(d - w, 0, None)
        bank = zw + over * slope + 0.05 * over * over + 0.06 * nz * np.clip(over, 0, 1)
        zc = np.where(d < w, bed, bank)
        # smooth min with the original ground
        hh = np.clip(0.5 + 0.5 * (zc - orig) / SMIN_K, 0, 1)
        z = zc * (1 - hh) + orig * hh - SMIN_K * hh * (1 - hh)
        z = np.minimum(z, orig)
        return z, orig, d, i, zw


def build_corridor(F, C):
    """Terrain cells (r, c) whose interior the carve touches, plus one ring of uncarved cells."""
    pad = 12.0
    xmin, ymin = C.P.min(0) - pad
    xmax, ymax = C.P.max(0) + pad
    c0, c1 = int((xmin - F.x0) // F.step), int((xmax - F.x0) // F.step) + 1
    r0, r1 = int((ymin - F.y0) // F.step), int((ymax - F.y0) // F.step) + 1
    sub = 16
    xs = F.x0 + (c0 + np.arange((c1 - c0) * sub + 1) / sub) * F.step
    ys = F.y0 + (r0 + np.arange((r1 - r0) * sub + 1) / sub) * F.step
    X, Y = np.meshgrid(xs, ys)
    z, orig, *_ = C.surface(X, Y)
    carve = orig - z
    core = np.zeros((F.rows - 1, F.cols - 1), bool)
    for r in range(r1 - r0):
        for c in range(c1 - c0):
            blk = carve[r * sub:(r + 1) * sub + 1, c * sub:(c + 1) * sub + 1]
            if blk.max() > 0.002:
                core[r0 + r, c0 + c] = True
    corridor = ndimage.binary_dilation(core, structure=np.ones((3, 3), bool))
    return core, corridor


def cell_surface(F, C, r, c, n):
    xs = F.x0 + (c + np.arange(n + 1) / n) * F.step
    ys = F.y0 + (r + np.arange(n + 1) / n) * F.step
    X, Y = np.meshgrid(xs, ys)
    return X, Y


def creek_layers(z, zw, carve, gl):
    """Layer weights (sand, marsh mud, forest floor, grass/dirt) on the creek mesh: wet sandy bed, dark mud at the
    waterline, exposed soil and litter on the bank face, and the terrain's own weights where nothing is carved."""
    hw = z - zw
    bed = np.array([0.55, 0.45, 0.0, 0.0])
    wet = np.array([0.15, 0.75, 0.10, 0.0])
    face = np.array([0.05, 0.30, 0.40, 0.25])
    a = smoothstep(-0.02, 0.08, hw)[..., None]
    b = smoothstep(0.25, 0.6, hw)[..., None]
    lay = bed * (1 - a) + (wet * (1 - b) + face * b) * a
    k = smoothstep(0.0, 0.12, carve)[..., None]
    out = gl * (1 - k) + lay * k
    return out / out.sum(-1, keepdims=True)


STEEP_MUD = np.array([0.08, 0.84, 0.08, 0.0])


def steep_bank(lay, nn, carve):
    """The terrain material projects its layers straight down, so leaf litter and grass smear on the cut banks
    (PC report 2026-11-29). Where the carved surface is steep, swap them for dark bank mud, which has no direction a
    stretch can show; real cut banks of a blackwater creek are bare wet mud and roots anyway."""
    s = smoothstep(0.88, 0.62, nn[..., 2]) * smoothstep(0.0, 0.08, carve)
    out = lay * (1 - s[..., None]) + STEEP_MUD * s[..., None]
    return out / out.sum(-1, keepdims=True)


def build_chunk_mesh(F, C, cells, n, name, lod, core=None):
    """Uncarved ring cells use a quarter of the subdivision (they are plain terrain); their shared edges with carved
    cells are straight lines, so the extra vertices there are exact T-junctions on a line."""
    import bpy
    verts, cols_, nrm, uv0, faces = [], [], [], [], []
    key = {}
    z_off = -F.camp_h
    cellset = set(cells)
    # evaluate per cell on a shared global fine grid
    for (r, c) in cells:
        nc_ = n if core is None or core[r, c] else max(1, n // 4)
        st = n // nc_
        X, Y = cell_surface(F, C, r, c, nc_)
        z, orig, d, i, zw = C.surface(X, Y)
        carve = orig - z
        gl = F.ground_layers(X, Y)
        lay = creek_layers(z, zw, carve, gl)
        # normals: fine finite differences where carved, the terrain's interpolated vertex normals where not
        e = 0.15
        zx1, *_ = C.surface(X + e, Y)
        zx0, *_ = C.surface(X - e, Y)
        zy1, *_ = C.surface(X, Y + e)
        zy0, *_ = C.surface(X, Y - e)
        nf = np.stack([-(zx1 - zx0) / (2 * e), -(zy1 - zy0) / (2 * e), np.ones_like(z)], -1)
        nf /= np.linalg.norm(nf, axis=-1, keepdims=True)
        nc = F.sample(F.normals, X, Y)
        nc /= np.linalg.norm(nc, axis=-1, keepdims=True)
        k = smoothstep(0.0, 0.05, carve)[..., None]
        nn = nf * k + nc * (1 - k)
        nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
        lay = steep_bank(lay, nn, carve)
        ids = np.zeros((nc_ + 1, nc_ + 1), int)
        for a_ in range(nc_ + 1):
            for b_ in range(nc_ + 1):
                kk = (r * n + a_ * st, c * n + b_ * st)
                if kk not in key:
                    key[kk] = len(verts)
                    verts.append((X[a_, b_], Y[a_, b_], z[a_, b_] + z_off))
                    cols_.append(tuple(float(v) for v in lay[a_, b_]))
                    nrm.append(tuple(float(v) for v in nn[a_, b_]))
                    uv0.append(((X[a_, b_] - F.x0) / 4.0, (Y[a_, b_] - F.y0) / 4.0))
                ids[a_, b_] = key[kk]
        for a_ in range(nc_):
            for b_ in range(nc_):
                faces.append((ids[a_, b_], ids[a_, b_ + 1], ids[a_ + 1, b_ + 1], ids[a_ + 1, b_]))
    # skirts on every chunk border edge (neighbouring chunk at another LOD, or the terrain seam)
    skirt_depth = 0.6

    def edge_ids(r, c, side):
        if side == "s":
            return [(r * n, c * n + j) for j in range(n + 1)]
        if side == "n":
            return [((r + 1) * n, c * n + j) for j in range(n, -1, -1)]
        if side == "w":
            return [(r * n + j, c * n) for j in range(n, -1, -1)]
        return [(r * n + j, (c + 1) * n) for j in range(n + 1)]
    skirt_n = 0
    for (r, c) in cells:
        for side, (dr, dc) in (("s", (-1, 0)), ("n", (1, 0)), ("w", (0, -1)), ("e", (0, 1))):
            if (r + dr, c + dc) in cellset:
                continue
            prev = None
            for kk in edge_ids(r, c, side):
                if kk not in key:
                    continue
                vi = key[kk]
                x, y, zz = verts[vi]
                verts.append((x, y, zz - skirt_depth))
                cols_.append(cols_[vi])
                nrm.append(nrm[vi])
                uv0.append(uv0[vi])
                si = len(verts) - 1
                if prev is not None:
                    faces.append((prev[0], vi, si, prev[1]))
                    skirt_n += 1
                prev = (vi, si)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    flip = [p.index for p in me.polygons if p.normal.z < -0.5]
    if flip:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=[bm.faces[i] for i in flip])
        bm.to_mesh(me)
        bm.free()
    l0 = me.uv_layers.new(name="UVMap")
    l1 = me.uv_layers.new(name="Lightmap")
    xs = np.array([v[0] for v in verts])
    ys = np.array([v[1] for v in verts])
    bx0, by0 = xs.min(), ys.min()
    bs = max(xs.max() - bx0, ys.max() - by0, 1e-3)
    col = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
    for i, v in enumerate(col.data):
        v.color = cols_[i]
    loop_n = []
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            l0.data[li].uv = uv0[vi]
            l1.data[li].uv = ((xs[vi] - bx0) / bs * 0.98 + 0.01, (ys[vi] - by0) / bs * 0.98 + 0.01)
            loop_n.append(nrm[vi])
    me.normals_split_custom_set(loop_n)
    mat = bpy.data.materials.get("M_Terrain") or bpy.data.materials.new("M_Terrain")
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, sum(2 for f in faces)


def build_water(F, C):
    import bpy
    z_off = -F.camp_h
    across = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
    idx = np.arange(2, len(C.P), 2)                  # every 0.5 m, starting just below the seep
    verts, cols_, uv, faces = [], [], [], []
    for k, i in enumerate(idx):
        hw = C.half_w[i] + 0.25
        for j, a in enumerate(across):
            x, y = C.P[i] + C.N[i] * a * hw
            verts.append((x, y, C.zw[i] + z_off))
            dd = abs(a) * hw
            u = np.clip(dd / C.half_w[i], 0, 1)
            depth = max(0.0, C.depth[i] * (1 - u * u) ** 0.8)
            cols_.append((float(np.clip(depth / 0.5, 0, 1)), float(C.flow[i]), float(1 - abs(a)), 1.0))
            uv.append((a * hw / 4.0, C.s[i] / 4.0))
        if k:
            b0 = (k - 1) * len(across)
            b1 = k * len(across)
            for j in range(len(across) - 1):
                faces.append((b0 + j, b0 + j + 1, b1 + j + 1, b1 + j))
    me = bpy.data.meshes.new("SM_Creek_Water")
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    flip = [p.index for p in me.polygons if p.normal.z < -0.5]
    if flip:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=[bm.faces[i] for i in flip])
        bm.to_mesh(me)
        bm.free()
    l0 = me.uv_layers.new(name="UVMap")
    col = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
    for i, v in enumerate(col.data):
        v.color = cols_[i]
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            l0.data[li].uv = uv[me.loops[li].vertex_index]
    mat = bpy.data.materials.get("M_CreekWater") or bpy.data.materials.new("M_CreekWater")
    me.materials.append(mat)
    ob = bpy.data.objects.new("SM_Creek_Water", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, len(faces) * 2


# ----------------------------------------------------------------------------- vegetation

SPECIES_TREES = {"LiveOak", "LoblollyPine", "RedCedar", "WaterOak", "Sweetgum", "LongleafPine", "BlackGum", "BaldCypress"}
SPECIES_SHRUBS = {"Yaupon", "WaxMyrtle", "RedBay"}
EXTRA_CLEAR = {"DeadfallLog": 3.6, "DeadfallLogSmall": 1.8, "DeadfallBranch": 1.5, "Stump": 0.8}


def clear_scatter(F, C):
    """Drop instances standing in the channel or on its banks. Idempotent (no z edits: anything left is on ground the
    carve did not touch)."""
    removed = {}
    for path in sorted(glob.glob(os.path.join(SCATTER, "*.csv"))):
        name = os.path.splitext(os.path.basename(path))[0]
        rows = list(csv.reader(open(path)))
        head, body = rows[0], rows[1:]
        if not body:
            continue
        a = np.array([[float(v) for v in r] for r in body])
        X, Y = a[:, 0] / 100.0, -a[:, 1] / 100.0
        d, _, i = C.query(X, Y)
        w = C.half_w[i]
        z, orig, *_ = C.surface(X, Y)
        carve = orig - z
        reach = w + (orig - C.zw[i] + SMIN_K) / np.maximum(C.bank_slope[i] * 0.45, 0.2)   # widest the banks get
        margin = 2.0 if name in SPECIES_TREES else 0.8 if name in SPECIES_SHRUBS else EXTRA_CLEAR.get(name, 0.3)
        kill = (carve > 0.02) | (d < w + margin) | ((d < reach + margin) & (name in EXTRA_CLEAR))
        if kill.any():
            removed[name] = int(kill.sum())
            with open(path, "w", newline="") as fh:
                wr = csv.writer(fh)
                wr.writerow(head)
                for r, k in zip(body, kill):
                    if not k:
                        wr.writerow(r)
    return removed


def bank_planting(F, C):
    """Bank vegetation and fallen logs, written to Masks/Scatter/Creek/<Species>.csv (UE cm, camp origin, Y flipped)."""
    rng = np.random.default_rng(SEED + 3)
    out = {}
    trees_xy = []
    for name in SPECIES_TREES:
        p = os.path.join(SCATTER, name + ".csv")
        if os.path.exists(p):
            a = np.loadtxt(p, delimiter=",", skiprows=1, ndmin=2)
            if len(a):
                trees_xy.append(np.stack([a[:, 0] / 100.0, -a[:, 1] / 100.0], -1))
    trees_xy = np.vstack(trees_xy) if trees_xy else np.zeros((0, 2))
    near = trees_xy[np.hypot(*(trees_xy - C.P.mean(0)).T) < C.L]
    ttree = cKDTree(near) if len(near) else None

    def emit(name, X, Y, sink, s_lo, s_hi):
        if len(X) == 0:
            return
        z, *_ = C.surface(X, Y)
        Z = (z - F.camp_h - sink) * 100.0
        out.setdefault(name, []).append(np.stack([X * 100, -Y * 100, Z, rng.uniform(0, 360, len(X)), rng.uniform(s_lo, s_hi, len(X))], -1))

    # sample both banks along the course
    def band(spacing, d_lo, d_hi, p_keep, t_lo=0.0, t_hi=1.0):
        pts = []
        for side in (-1, 1):
            s_ = rng.uniform(0, spacing)
            while s_ < C.L:
                i = min(int(s_ / 0.25), len(C.P) - 1)
                if t_lo <= C.t[i] <= t_hi and rng.random() < p_keep:
                    dd = C.half_w[i] + rng.uniform(d_lo, d_hi)
                    pts.append(C.P[i] + C.N[i] * side * dd + rng.normal(0, 0.3, 2))
                s_ += spacing * rng.uniform(0.6, 1.4)
        if not pts:
            return np.zeros(0), np.zeros(0)
        p = np.array(pts)
        # keep off the water and off the steep cut-bank face
        z, orig, d, i, zw = C.surface(p[:, 0], p[:, 1])
        ok = (z - zw > 0.18) & (d > C.half_w[i] + 0.35)
        return p[ok, 0], p[ok, 1]

    # cinnamon / royal fern thick along the water (the commonest streamside plants of the region)
    X, Y = band(1.3, 0.5, 4.5, 0.75, 0.0, 0.88)
    emit("Fern", X, Y, 0.02, 0.8, 1.35)
    X, Y = band(3.0, 3.0, 8.0, 0.55, 0.0, 0.88)
    emit("Fern", X, Y, 0.02, 0.7, 1.2)
    # wax myrtle and red bay thickets on the banks, needlerush where it reaches the marsh
    X, Y = band(7.0, 1.6, 6.0, 0.6, 0.05, 0.92)
    emit("WaxMyrtle", X, Y, 0.05, 0.75, 1.15)
    X, Y = band(11.0, 2.0, 7.0, 0.5, 0.0, 0.85)
    emit("RedBay", X, Y, 0.05, 0.8, 1.15)
    X, Y = band(1.6, 0.3, 5.0, 0.8, 0.86, 1.0)
    emit("Needlerush", X, Y, 0.02, 0.8, 1.2)
    # streamside trees (black gum, sweetgum, a bald cypress near the mouth) where the forest leaves room
    for name, sp, lo, hi, t0, t1 in (("BlackGum", 18.0, 3.0, 7.0, 0.1, 0.85), ("Sweetgum", 24.0, 3.5, 8.0, 0.0, 0.7),
                                     ("BaldCypress", 30.0, 2.6, 5.0, 0.6, 0.9)):
        X, Y = band(sp, lo, hi, 0.7, t0, t1)
        if ttree is not None and len(X):
            dmin, _ = ttree.query(np.stack([X, Y], -1))
            X, Y = X[dmin > 4.5], Y[dmin > 4.5]
        emit(name, X, Y, 0.15, 0.75, 1.1)
    # two fallen pines across the creek (6 m logs; they rest on both banks): narrow, even-banked spots
    logs = []
    cand = []
    for i in range(int(len(C.P) * 0.15), int(len(C.P) * 0.8), 8):
        w = C.half_w[i]
        if w > 2.2:
            continue
        a_ = C.P[i] + C.N[i] * 2.7
        b_ = C.P[i] - C.N[i] * 2.7
        za, *_ = C.surface(np.array([a_[0]]), np.array([a_[1]]))
        zb, *_ = C.surface(np.array([b_[0]]), np.array([b_[1]]))
        cand.append((abs(za[0] - zb[0]), i, 0.5 * (za[0] + zb[0])))
    cand.sort()
    for diff, i, ztop in cand:
        if len(logs) == 2:
            break
        if diff > 0.35 or any(abs(C.s[i] - C.s[j]) < 70 for j, _ in logs):
            continue
        logs.append((i, ztop))
    log_rows = []
    for i, ztop in logs:
        x, y = C.P[i]
        ang_b = math.degrees(math.atan2(C.N[i][1], C.N[i][0])) + rng.uniform(-14, 14)   # across the flow
        log_rows.append([x * 100, -y * 100, (ztop - F.camp_h - 0.06) * 100, -ang_b, 1.0])
    if log_rows:
        out.setdefault("DeadfallLog", []).append(np.array(log_rows))
    counts = {}
    for name, parts in out.items():
        a = np.vstack(parts)
        counts[name] = len(a)
        with open(os.path.join(SCATTER_CREEK, name + ".csv"), "w", newline="") as fh:
            wr = csv.writer(fh)
            wr.writerow(["x_cm", "y_cm", "z_cm", "yaw_deg", "scale"])
            for row in a:
                wr.writerow(["%.0f" % row[0], "%.0f" % row[1], "%.0f" % row[2], "%.0f" % row[3], "%.2f" % row[4]])
    for p in glob.glob(os.path.join(SCATTER_CREEK, "*.csv")):
        if os.path.splitext(os.path.basename(p))[0] not in out:
            os.remove(p)
    return counts, [(float(C.s[i]), float(C.P[i][0] * 100), float(-C.P[i][1] * 100)) for i, _ in logs]


# ----------------------------------------------------------------------------- previews

def preview(F, C, core, corridor, name):
    pad = 30.0
    xmin, ymin = C.P.min(0) - pad
    xmax, ymax = C.P.max(0) + pad
    res = 0.25
    xs = np.arange(xmin, xmax, res)
    ys = np.arange(ymax, ymin, -res)
    X, Y = np.meshgrid(xs, ys)
    z, orig, d, i, zw = C.surface(X, Y)
    gl = F.ground_layers(X, Y)
    lay = creek_layers(z, zw, orig - z, gl)
    pal = np.array([[0.62, 0.56, 0.42], [0.30, 0.27, 0.20], [0.30, 0.24, 0.15], [0.42, 0.44, 0.24]])
    col = lay @ pal
    gy, gx = np.gradient(z, res)
    n = np.stack([-gx, gy, np.ones_like(z)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    light = np.clip(n @ (np.array([-0.5, 0.6, 0.65]) / np.linalg.norm([-0.5, 0.6, 0.65])), 0, 1)
    col = col * (0.35 + 0.85 * light[..., None])
    water = z < zw - 0.005
    wcol = np.array([0.16, 0.11, 0.06])
    col = np.where(water[..., None], wcol * (0.8 + 0.4 * light[..., None]), col)
    img = Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8))
    dr = ImageDraw.Draw(img)
    for (r, c) in zip(*np.nonzero(corridor)):
        x = F.x0 + c * F.step
        y = F.y0 + r * F.step
        px0, py0 = (x - xmin) / res, (ymax - (y + F.step)) / res
        if 0 <= px0 < img.size[0] and 0 <= py0 < img.size[1]:
            dr.rectangle([px0, py0, px0 + F.step / res, py0 + F.step / res], outline=(255, 60, 60) if core[r, c] else (90, 90, 255))
    img.save(os.path.join(gi.OUT_PREV, name), quality=85)
    return img.size


def profile_plot(C, name):
    W, H = 1400, 360
    img = Image.new("RGB", (W, H), (240, 238, 232))
    dr = ImageDraw.Draw(img)
    lo, hi = -0.8, 3.6

    def P(s, z):
        return (40 + (W - 60) * s / C.L, H - 30 - (H - 50) * (z - lo) / (hi - lo))
    dr.line([P(s, z) for s, z in zip(C.s[::8], C.ground_c[::8])], fill=(120, 90, 50), width=2)
    dr.line([P(s, z) for s, z in zip(C.s[::8], (C.zw - C.depth)[::8])], fill=(80, 60, 40), width=1)
    dr.line([P(s, z) for s, z in zip(C.s[::8], C.zw[::8])], fill=(30, 80, 160), width=2)
    dr.line([P(0, 0), P(C.L, 0)], fill=(150, 150, 150))
    dr.text((44, 8), "creek long profile: ground (brown), water (blue), bed (dark); 0 = mean sea level; %.0f m long" % C.L, fill=(0, 0, 0))
    img.save(os.path.join(gi.OUT_PREV, name))


# ----------------------------------------------------------------------------- main

def main(export=True):
    F = Field()
    C = Creek(F)
    core, corridor = build_corridor(F, C)
    cells = list(zip(*np.nonzero(corridor)))
    print("creek %.0f m; corridor %d cells (%d carved); water %.2f -> %.2f m; half-width %.2f-%.2f m"
          % (C.L, len(cells), int(core.sum()), C.zw[0], C.zw[-1], C.half_w.min(), C.half_w.max()))
    # chunks by position along the course
    centres = np.array([[F.x0 + (c + 0.5) * F.step, F.y0 + (r + 0.5) * F.step] for r, c in cells])
    _, _, ci = C.query(centres[:, 0], centres[:, 1])
    chunk_of = (C.s[ci] // CHUNK_M).astype(int)
    chunks = {}
    for cell, k in zip(cells, chunk_of):
        chunks.setdefault(int(k), []).append((int(cell[0]), int(cell[1])))
    # lowered terrain for LOD1-3: interior corridor vertices go 0.5 m under the lowest creek ground around them
    h_low = F.h.copy()
    lowered = 0
    vr, vc = np.nonzero(corridor[:-1, :-1] & corridor[1:, :-1] & corridor[:-1, 1:] & corridor[1:, 1:])
    for r, c in zip(vr + 1, vc + 1):          # vertex (r, c) is shared by cells (r-1..r, c-1..c)
        X, Y = np.meshgrid(F.x0 + (c - 1 + np.arange(17) / 8.0) * F.step, F.y0 + (r - 1 + np.arange(17) / 8.0) * F.step)
        z, *_ = C.surface(X, Y)
        h_low[r, c] = min(F.h[r, c], float(z.min()) - 0.5)
        lowered += 1
    hole = np.zeros((F.rows - 1, F.cols - 1), bool)
    hole[corridor] = True
    touched = set()
    for r, c in cells:
        touched.add((c // gi.LOD_N[0], r // gi.LOD_N[0]))
    for r, c in zip(vr + 1, vc + 1):
        for rr in (r - 1, r):
            for cc in (c - 1, c):
                touched.add((cc // gi.LOD_N[0], rr // gi.LOD_N[0]))
                touched.add((min(cc + 1, F.cols - 2) // gi.LOD_N[0], min(rr + 1, F.rows - 2) // gi.LOD_N[0]))
    touched = sorted(touched)
    print("chunks %d, lowered terrain vertices %d, touched tiles %s" % (len(chunks), lowered, touched))

    removed = clear_scatter(F, C)
    if not removed:   # a re-run finds nothing left to clear; keep the first run's record
        try:
            removed = json.load(open(os.path.join(gi.OUT_MASK, "creek.json"))).get("scatter_removed", {})
        except (OSError, ValueError):
            pass
    planted, log_spots = bank_planting(F, C)
    print("scatter removed", removed)
    print("bank planting", planted, "logs", log_spots)

    # drink volumes (AWaterSource, 6 m boxes end to end along the water) and the menu waypoint on the bank by the first log
    drink = []
    for s_ in np.arange(3.0, C.L - 2.0, 6.0):
        i = int(s_ / 0.25)
        drink.append(dict(s_m=round(float(s_), 1), x_cm=round(float(C.P[i][0] * 100), 1), y_cm=round(float(-C.P[i][1] * 100), 1),
                          z_cm=round(float((C.zw[i] - F.camp_h) * 100), 1), half_width_cm=round(float(C.half_w[i] * 100), 1),
                          yaw_deg=round(-math.degrees(math.atan2(C.T[i][1], C.T[i][0])), 1)))
    i_wp = int(log_spots[0][0] / 0.25) if log_spots else len(C.P) // 3
    wp_side = C.P[i_wp] + C.N[i_wp] * (C.half_w[i_wp] + 3.0)
    zwp, *_ = C.surface(np.array([wp_side[0]]), np.array([wp_side[1]]))
    waypoint = dict(x_cm=round(float(wp_side[0] * 100), 1), y_cm=round(float(-wp_side[1] * 100), 1),
                    z_cm=round(float((zwp[0] - F.camp_h) * 100), 1),
                    yaw_deg=round(-math.degrees(math.atan2(-C.N[i_wp][1], -C.N[i_wp][0])), 1))

    meta = dict(
        length_m=round(float(C.L), 1), control_blender_m=CONTROL, sub_per_cell=SUB, chunk_m=CHUNK_M,
        water_m_above_msl=[round(float(C.zw[0]), 3), round(float(C.zw[-1]), 3)],
        half_width_m=[round(float(C.half_w.min()), 2), round(float(C.half_w.max()), 2)],
        chunks={"%02d" % k: len(v) for k, v in sorted(chunks.items())},
        touched_tiles=["%02d_%02d" % t for t in touched], drink_spots=drink, waypoint=waypoint,
        crossing_logs=[dict(s_m=round(s, 1), x_cm=round(x, 1), y_cm=round(y, 1)) for s, x, y in log_spots],
        scatter_removed=removed, bank_planting=planted,
        course_ue_cm=[[round(float(p[0] * 100), 1), round(float(-p[1] * 100), 1), round(float((z - F.camp_h) * 100), 1)]
                      for p, z in zip(C.P[::8], C.zw[::8])],
        note="UE cm, camp origin, Y flipped from Blender. Creek meshes are placed at the origin like the tiles.",
    )
    json.dump(meta, open(os.path.join(gi.OUT_MASK, "creek.json"), "w"), indent=1)
    profile_plot(C, "creek_profile.png")
    print("preview", preview(F, C, core, corridor, "creek_plan.jpg"))
    if not export:
        return meta

    import bpy  # noqa: F401
    stats = {}
    for k, cl in sorted(chunks.items()):
        tris = []
        for lod, n in enumerate(SUB):
            gi.clear()
            ob, t = build_chunk_mesh(F, C, cl, n, "SM_Creek_%02d" % k + ("" if lod == 0 else "_LOD%d" % lod), lod, core)
            gi.export(os.path.join(OUT_CREEK, "SM_Creek_%02d_LOD%d.fbx" % (k, lod)), [ob])
            tris.append(t)
        stats["%02d" % k] = tris
        print("chunk %02d: %d cells, tris per LOD %s" % (k, len(cl), tris))
    gi.clear()
    ob, wt = build_water(F, C)
    gi.export(os.path.join(OUT_CREEK, "SM_Creek_Water.fbx"), [ob])
    # re-export the touched terrain tiles with the LOD0 hole and the lowered interior
    WX, WY = np.meshgrid(F.x0 + np.arange(F.cols) * F.step, F.y0 + np.arange(F.rows) * F.step)
    f = dict(h=h_low, WX=WX, WY=WY, layers=F.layers, camp_h=F.camp_h, hole=hole)
    tstats = {}
    for (ix, iy) in touched:
        for lod in range(4):
            gi.clear()
            res = gi.build_tile_mesh(f, ix, iy, lod, None, F.normals)
            if res is None:
                break
            ob, tris = res
            gi.export(os.path.join(gi.OUT_FBX, "SM_Isl_%02d_%02d_LOD%d.fbx" % (ix, iy, lod)), [ob])
            tstats.setdefault("%02d_%02d" % (ix, iy), []).append(tris * 2)
    gi.clear()
    meta["chunk_tris"] = stats
    meta["water_tris"] = wt
    meta["tile_tris"] = tstats
    json.dump(meta, open(os.path.join(gi.OUT_MASK, "creek.json"), "w"), indent=1)
    print("water tris", wt, "tiles", tstats)
    return meta


if __name__ == "__main__":
    main(export="--no-fbx" not in sys.argv)
