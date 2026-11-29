"""
Frontiers: 1650 tree generator (Blender 5.x, run as plain Python with the `bpy` module or via
`blender -b -P gen_trees.py -- [species ...]`).

For each species it builds, from one deterministic skeleton:
  LOD0  bark tubes (trunk 7 sides, limbs 5, branches 3) + alpha-masked leaf cards
  LOD1  fewer ring sides, no small branches, ~40% of the cards at ~1.55x size
  LOD2  trunk + main limbs, ~15% of the cards at ~2.5x size
  LOD3  two crossed billboard quads (4 tris) showing pre-rendered front/side impostors
Every LOD uses at most two material slots (bark + leaf; LOD3 uses the impostor material).

Mesh data contract (consumed by the UE wind material and import script):
  UV0      bark: strip of T_TreeBark_* ; cards: cell of T_TreeLeaf_D ; LOD3: cell of T_TreeImpostor_D
  UV1      non-overlapping lightmap UVs (grid packed per quad, 0..1 with padding)
  Color    R = sway weight (0 at the ground -> 1 at the outer crown)
           G = leaf flutter weight (0 on wood, 0 at card base -> 1 at card tip)
           B = phase (random per main limb, so limbs don't sway in lockstep)
           A = 1
  Normals  wood: analytic smooth radial normals; cards: crown-spherical normals blended with the
           card normal (soft, volumetric lighting with single-plane cards)
  Collision UCX_<mesh>_00: 6-sided convex prism around the lower trunk (LOD0 file only)

Outputs: ../FBX/SM_Tree_<Species>_LOD{0..3}.fbx, ../Textures/T_TreeImpostor_D.png,
         ../Previews/<species>.jpg, ../FBX/tree_stats.json
"""
import json
import math
import os
import random
import sys

import bpy
import bmesh  # noqa: F401  (kept for interactive use)
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
TEX = os.path.join(ROOT, "Textures")
FBX = os.path.join(ROOT, "FBX")
PREV = os.path.join(ROOT, "Previews")
for d in (FBX, PREV):
    os.makedirs(d, exist_ok=True)

LAYOUT = json.load(open(os.path.join(TEX, "atlas_layout.json")))

# ----------------------------------------------------------------------------- species table
# H: height (m); R: trunk radius at breast height (m); bole: fraction of H that is clear trunk.
# limbs: level-1 branch count; angle: limb angle from the trunk (deg); spread: crown radius (m);
# cards: LOD0 leaf card count; card: card size (m); form: conifer | broad | shrub | fern.
SPECIES = {
    # ---------------- canopy
    "WhitePine":   dict(form="conifer", H=24, R=0.36, bole=0.32, limbs=26, angle=84, spread=5.0, droop=-0.05,
                        upturn=0.25, irregular=0.5, cards=300, card=1.8, bark="pine", leaf="whitepine", sub=2),
    "Hemlock":     dict(form="conifer", H=18, R=0.30, bole=0.10, limbs=42, angle=98, spread=4.2, droop=0.35,
                        upturn=0.0, irregular=0.15, cards=260, card=1.7, bark="hemlock", leaf="hemlock", sub=3),
    "RedOak":      dict(form="broad", H=22, R=0.40, bole=0.42, limbs=8, angle=55, spread=7.0, cards=480, card=1.9,
                        bark="redoak", leaf="redoak", sub=4),
    "WhiteOak":    dict(form="broad", H=20, R=0.45, bole=0.35, limbs=9, angle=65, spread=8.0, cards=510, card=1.9,
                        bark="whiteoak", leaf="whiteoak", sub=4),
    "Chestnut":    dict(form="broad", H=24, R=0.46, bole=0.38, limbs=8, angle=55, spread=7.0, cards=495, card=1.95,
                        bark="chestnut", leaf="chestnut", sub=4),
    "SugarMaple":  dict(form="broad", H=21, R=0.36, bole=0.36, limbs=8, angle=42, spread=5.5, cards=480, card=1.8,
                        bark="shaggy", leaf="sugarmaple", sub=4),
    "RedMaple":    dict(form="broad", H=18, R=0.30, bole=0.34, limbs=7, angle=45, spread=4.8, cards=390, card=1.7,
                        bark="smooth", leaf="redmaple", sub=4),
    "Beech":       dict(form="broad", H=20, R=0.36, bole=0.28, limbs=9, angle=62, spread=6.5, cards=510, card=1.75,
                        bark="smooth", leaf="beech", sub=4),
    "YellowBirch": dict(form="broad", H=18, R=0.30, bole=0.35, limbs=7, angle=50, spread=5.0, cards=390, card=1.7,
                        bark="birch", leaf="yellowbirch", sub=4),
    "Hickory":     dict(form="broad", H=22, R=0.32, bole=0.45, limbs=7, angle=38, spread=4.2, cards=375, card=1.8,
                        bark="shaggy", leaf="hickory", sub=4),
    # ---------------- understory
    "StripedMaple": dict(form="shrub", H=6, R=0.07, stems=1, lean=8, limbs=4, angle=40, spread=2.2, cards=60, card=0.9,
                         bark="smooth", leaf="stripedmaple", sub=3),
    "WitchHazel":  dict(form="shrub", H=4.5, R=0.05, stems=4, lean=22, limbs=3, angle=40, spread=2.0, cards=70, card=0.8,
                        bark="smooth", leaf="witchhazel", sub=3),
    "Serviceberry": dict(form="shrub", H=6.5, R=0.06, stems=3, lean=12, limbs=3, angle=35, spread=2.0, cards=70, card=0.85,
                         bark="smooth", leaf="serviceberry", sub=3),
    "Laurel":      dict(form="shrub", H=2.2, R=0.035, stems=5, lean=30, limbs=3, angle=50, spread=1.3, cards=60, card=0.6,
                        bark="smooth", leaf="laurel", sub=3),
    "Sumac":       dict(form="shrub", H=3.8, R=0.05, stems=3, lean=15, limbs=3, angle=55, spread=1.8, cards=40, card=0.8,
                        bark="smooth", leaf="sumac", sub=3),
    "Fern":        dict(form="fern", H=0.8, R=0.0, fronds=9, card=0.85, leaf="fern", bark="smooth", cards=9, sub=0),
}
# ---------------- coastal set: Roanoke Island's real maritime forest, swamp and marsh (all in the
# carolinanature.com index). Trees stay real size even though the island is half scale.
SPECIES_COAST = {
    "LoblollyPine": dict(form="conifer", H=26, R=0.38, bole=0.55, limbs=20, angle=72, spread=4.6, droop=-0.05,
                         upturn=0.35, irregular=0.55, cards=260, card=1.9, bark="pine", leaf="loblolly", sub=2),
    "LongleafPine": dict(form="conifer", H=25, R=0.34, bole=0.62, limbs=13, angle=70, spread=4.2, droop=-0.1,
                         upturn=0.5, irregular=0.7, cards=180, card=2.2, bark="pine", leaf="longleaf", sub=2),
    "LiveOak":      dict(form="broad", H=14, R=0.62, bole=0.18, limbs=9, angle=74, spread=10.0, cards=620, card=2.1,
                         bark="redoak", leaf="liveoak", sub=4, limb_bend=-0.02, trunk_frac=0.45, twigs=8),
    "RedCedar":     dict(form="conifer", H=12, R=0.26, bole=0.06, limbs=40, angle=55, spread=2.6, droop=0.0,
                         upturn=0.2, irregular=0.25, cards=300, card=1.25, bark="hemlock", leaf="redcedar", sub=3),
    "Sweetgum":     dict(form="broad", H=24, R=0.36, bole=0.40, limbs=9, angle=48, spread=5.0, cards=440, card=1.8,
                         bark="chestnut", leaf="sweetgum", sub=4),
    "WaterOak":     dict(form="broad", H=20, R=0.40, bole=0.34, limbs=8, angle=52, spread=6.5, cards=470, card=1.8,
                         bark="whiteoak", leaf="wateroak", sub=4),
    "BaldCypress":  dict(form="conifer", H=22, R=0.45, bole=0.45, limbs=18, angle=82, spread=3.8, droop=0.1,
                         upturn=0.1, irregular=0.5, cards=230, card=1.8, bark="hemlock", leaf="baldcypress", sub=2,
                         flare=1.4),
    "BlackGum":     dict(form="broad", H=18, R=0.32, bole=0.38, limbs=9, angle=78, spread=5.0, cards=380, card=1.7,
                         bark="whiteoak", leaf="blackgum", sub=4, limb_bend=0.0),
    "RedBay":       dict(form="shrub", H=7, R=0.09, stems=2, lean=10, limbs=4, angle=40, spread=2.4, cards=230, card=1.2,
                         bark="smooth", leaf="redbay", sub=3),
    "WaxMyrtle":    dict(form="shrub", H=4.0, R=0.05, stems=5, lean=20, limbs=3, angle=40, spread=1.8, cards=260, card=1.0,
                         bark="smooth", leaf="waxmyrtle", sub=3),
    "Yaupon":       dict(form="shrub", H=3.5, R=0.04, stems=6, lean=18, limbs=3, angle=45, spread=1.5, cards=260, card=0.85,
                         bark="smooth", leaf="yaupon", sub=3),
    # cinnamon / royal fern: an upright vase of 12 fronds ~1 m long (was 9 low, arching fronds that read as flat)
    "Fern":         dict(form="fern", H=1.0, R=0.0, fronds=12, card=1.05, leaf="fern", bark="smooth", cards=12, sub=0,
                         tilt=(64, 80), arch=42, w_ratio=0.5),
    # grass=True: tussock of randomly facing blade cards (add_grass). lean: degrees from vertical at the base;
    # arch: extra bend toward the tip; tuft: root spread as a fraction of blade length.
    "Spartina":     dict(form="fern", grass=True, H=1.2, R=0.0, fronds=9, card=1.1, leaf="spartina", bark="smooth",
                         cards=9, sub=0, lean=(4, 16), arch=22, w_ratio=0.55, tuft=0.14),
    "Needlerush":   dict(form="fern", grass=True, H=1.1, R=0.0, fronds=8, card=1.0, leaf="needlerush", bark="smooth",
                         cards=8, sub=0, lean=(2, 10), arch=6, w_ratio=0.5, tuft=0.12),
    "SeaOats":      dict(form="fern", grass=True, H=1.3, R=0.0, fronds=8, card=1.2, leaf="beachgrass", bark="smooth",
                         cards=8, sub=0, lean=(8, 24), arch=35, w_ratio=0.55, tuft=0.16),
    "MeadowGrass":  dict(form="fern", grass=True, H=0.6, R=0.0, fronds=8, card=0.55, leaf="meadowgrass", bark="smooth",
                         cards=8, sub=0, lean=(10, 30), arch=30, w_ratio=0.7, tuft=0.2),
}

COASTAL = "--coastal" in sys.argv
if COASTAL:
    SPECIES = SPECIES_COAST
LEAF_KEY = "coast_cells" if COASTAL else "leaf_cells"
LEAF_TEX = "T_CoastLeaf_D.png" if COASTAL else "T_TreeLeaf_D.png"
IMP_TEX = "T_CoastImpostor_D.png" if COASTAL else "T_TreeImpostor_D.png"
STATS_NAME = "tree_stats_coastal.json" if COASTAL else "tree_stats.json"
ORDER = list(SPECIES.keys())

# Impostor atlas: 8 x 4 cells of 256 x 512 px in a 2048 x 2048 texture, two views per species.
IMP_COLS, IMP_ROWS, IMP_W, IMP_H = 8, 4, 256, 512


def impostor_cell(species, view):
    i = ORDER.index(species) * 2 + view
    cx, cy = i % IMP_COLS, i // IMP_COLS
    u0, u1 = cx / IMP_COLS, (cx + 1) / IMP_COLS
    v0top, v1top = cy / IMP_ROWS, (cy + 1) / IMP_ROWS
    return u0, 1 - v1top, u1, 1 - v0top  # Blender UV space (v up)


def leaf_cell(name):
    u0, v0top, u1, v1top = LAYOUT[LEAF_KEY][name]
    return u0, 1 - v1top, u1, 1 - v0top


def bark_strip(name):
    return LAYOUT["bark_strips"][name]


# ----------------------------------------------------------------------------- skeleton

class Branch:
    def __init__(self, pts, radii, level, phase, sway0, parent=None):
        self.pts = pts            # list[Vector]
        self.radii = radii        # list[float]
        self.level = level
        self.phase = phase
        self.sway0 = sway0        # sway weight at the attachment point
        self.parent = parent
        self.children = []
        self.length = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))

    def at(self, t):
        """Point, direction and radius at normalized length t."""
        n = len(self.pts) - 1
        f = max(0.0, min(0.9999, t)) * n
        i = int(f)
        k = f - i
        p = self.pts[i].lerp(self.pts[i + 1], k)
        d = (self.pts[i + 1] - self.pts[i]).normalized()
        r = self.radii[i] * (1 - k) + self.radii[i + 1] * k
        return p, d, r


def perpendicular(d):
    a = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    return d.cross(a).normalized()


def grow(rng, start, direction, length, r0, r1, segs, level, phase, sway0, bend, noise, parent=None):
    pts, radii = [start.copy()], [r0]
    d = direction.normalized()
    p = start.copy()
    step = length / segs
    for i in range(segs):
        d = (d + bend + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * noise).normalized()
        p = p + d * step
        pts.append(p.copy())
        t = (i + 1) / segs
        radii.append(r0 + (r1 - r0) * t)
    return Branch(pts, radii, level, phase, sway0, parent)


def crown_envelope(form, h_rel):
    """Relative limb length at relative height within the crown (0 = crown base, 1 = top)."""
    if form == "conifer":
        return max(0.08, (1 - h_rel) ** 0.85)
    return max(0.15, math.sin(math.pi * (0.25 + 0.75 * h_rel)) ** 0.7)


def _child_dir(d, az, ang):
    side = (Quaternion(d, az) @ perpendicular(d)).normalized()
    return (d * math.cos(ang) + side * math.sin(ang)).normalized()


def build_skeleton(name, sp, seed):
    rng = random.Random(seed)
    form = sp["form"]
    H, R = sp["H"], sp["R"]
    branches = []
    golden = math.radians(137.5)

    def add(b):
        branches.append(b)
        if b.parent:
            b.parent.children.append(b)
        return b

    if form == "fern":
        return branches

    def twigs(limb, n2, len_frac, up_bias, a_lo, a_hi, t_lo=0.2):
        for j in range(n2):
            t2 = t_lo + (1 - t_lo) * (j + rng.uniform(0.1, 0.9)) / n2
            p2, d2, r2 = limb.at(t2)
            ld2 = _child_dir(d2, j * golden * 1.3 + rng.uniform(-0.6, 0.6), math.radians(rng.uniform(a_lo, a_hi)))
            ld2 = (ld2 + Vector((0, 0, up_bias))).normalized()
            L2 = max(0.5, limb.length * len_frac * (1 - 0.45 * t2) * rng.uniform(0.75, 1.15))
            add(grow(rng, p2, ld2, L2, max(0.008, r2 * 0.6), 0.006, 2, 2,
                     (limb.phase + rng.uniform(-0.1, 0.1)) % 1, min(1.0, limb.sway0 + 0.35 * t2),
                     Vector((0, 0, 0.06 if form != "conifer" else -0.05)), 0.12, parent=limb))

    if form == "conifer":
        trunk = add(grow(rng, Vector((0, 0, -0.3)), Vector((0, 0, 1)), H + 0.3, R * 1.05, R * 0.1, 10, 0,
                         rng.random(), 0.0, Vector((0, 0, 0)), 0.025))
        bole = sp["bole"]
        n = sp["limbs"]
        for i in range(n):
            t = bole + (0.985 - bole) * (i / max(1, n - 1)) ** 0.9
            p, d, r = trunk.at(t)
            h_rel = (t - bole) / (1 - bole + 1e-6)
            env = crown_envelope("conifer", h_rel)
            ld = _child_dir(d, i * golden + rng.uniform(-0.35, 0.35),
                            math.radians(sp["angle"] + rng.uniform(-8, 8) - 25 * h_rel))
            L = sp["spread"] * env * rng.uniform(0.8, 1.1) * (1 + sp["irregular"] * rng.uniform(-0.6, 0.4))
            limb = add(grow(rng, p - ld * r * 0.5, ld, max(0.4, L), max(0.015, r * 0.3), 0.01, 4, 1, rng.random(),
                            0.2 + 0.4 * t, Vector((0, 0, sp["upturn"] * 0.25 - sp["droop"] * 0.25)), 0.08,
                            parent=trunk))
            twigs(limb, 2 + int(3 * env), 0.45, -0.1, 40, 70, 0.25)
        return branches

    if form == "broad":
        trunk_len = H * sp.get("trunk_frac", 0.66)
        trunk = add(grow(rng, Vector((0, 0, -0.3)), Vector((0, 0, 1)), trunk_len + 0.3, R * 1.05, R * 0.45, 8, 0,
                         rng.random(), 0.0, Vector((0, 0, 0)), 0.045))
        bole = sp["bole"] / sp.get("trunk_frac", 0.66)
        n = sp["limbs"]
        crown_base = H * sp["bole"]
        crown_mid = (crown_base + H) * 0.5
        for i in range(n):
            top = i >= n - 2
            t = 1.0 if top else bole + (0.97 - bole) * (i + rng.uniform(0.0, 0.6)) / max(1, n - 2)
            p, d, r = trunk.at(min(t, 0.999))
            ang = math.radians(rng.uniform(12, 24) if top else sp["angle"] + rng.uniform(-8, 8))
            ld = _child_dir(d, i * golden + rng.uniform(-0.3, 0.3), ang)
            # length so the limb tip lands near the crown ellipsoid
            reach = sp["spread"] * rng.uniform(0.75, 1.0)
            if top:
                L = (H - p.z) * rng.uniform(0.9, 1.0)
            else:
                horiz = math.sin(ang) + 1e-3
                L = min(reach / horiz, (H - p.z) * 1.05)
            limb_r = max(0.02, r * (0.62 if top else 0.5))
            limb = add(grow(rng, p - ld * r * 0.3, ld, L, limb_r, limb_r * 0.2, 6, 1, rng.random(),
                            0.25 + 0.2 * (p.z / H), Vector((0, 0, sp.get("limb_bend", 0.05))), 0.09, parent=trunk))
            twigs(limb, sp.get("twigs", 6), 0.5, 0.15, 35, 65, 0.2)
        return branches

    # shrub / understory: several leaning stems, a few limbs each
    for s in range(sp["stems"]):
        a = 2 * math.pi * s / sp["stems"] + rng.uniform(-0.4, 0.4)
        lean = math.radians(sp["lean"] * (0.5 + rng.random() if sp["stems"] > 1 else 1))
        d = Vector((math.sin(lean) * math.cos(a), math.sin(lean) * math.sin(a), math.cos(lean)))
        h = sp["H"] * rng.uniform(0.75, 1.0)
        stem = add(grow(rng, Vector((rng.uniform(-.05, .05), rng.uniform(-.05, .05), 0)), d, h,
                        R * (1.0 if s == 0 else 0.8), R * 0.2, 6, 0, rng.random(), 0.0, Vector((0, 0, 0.03)), 0.08))
        for i in range(sp["limbs"]):
            t = 0.4 + 0.55 * (i + rng.uniform(0, 0.8)) / sp["limbs"]
            p, dd, r = stem.at(t)
            ld = _child_dir(dd, i * golden + rng.uniform(-0.4, 0.4), math.radians(sp["angle"] + rng.uniform(-10, 10)))
            L = sp["spread"] * rng.uniform(0.6, 1.0) * (1.1 - 0.4 * t)
            limb = add(grow(rng, p, ld, L, max(0.008, r * 0.6), 0.005, 3, 1, rng.random(), 0.3 + 0.3 * t,
                            Vector((0, 0, 0.05)), 0.1, parent=stem))
            twigs(limb, 3, 0.55, 0.15, 35, 60, 0.3)
    return branches


# ----------------------------------------------------------------------------- mesh assembly

class MeshBuilder:
    def __init__(self):
        self.verts = []
        self.faces = []      # list of (vertex indices tuple, material index)
        self.loop_uv0 = []   # per face: list of (u,v)
        self.loop_col = []   # per face: list of (r,g,b,a)
        self.loop_nrm = []   # per face: list of Vector
        self.tris = 0

    def quad(self, vi, uvs, cols, nrms, mat):
        self.faces.append((tuple(vi), mat))
        self.loop_uv0.append(uvs)
        self.loop_col.append(cols)
        self.loop_nrm.append(nrms)
        self.tris += len(vi) - 2

    def add_verts(self, pts):
        base = len(self.verts)
        self.verts.extend(pts)
        return base


def add_tube(mb, br, sides, strip, H, ring_skip=1, flare=0.0):
    u0, u1 = bark_strip(strip)
    idx = list(range(0, len(br.pts), ring_skip))
    if idx[-1] != len(br.pts) - 1:
        idx.append(len(br.pts) - 1)
    rings = []
    dist = 0.0
    prev = None
    circ = 2 * math.pi * max(br.radii[0], 0.02)
    up_ref = None
    for k, i in enumerate(idx):
        p = br.pts[i]
        if prev is not None:
            dist += (p - prev).length
        prev = p
        # tangent: average of neighbouring segments
        a = br.pts[max(0, i - 1)]
        b = br.pts[min(len(br.pts) - 1, i + 1)]
        d = (b - a).normalized()
        if up_ref is None:
            up_ref = perpendicular(d)
        # parallel-transport the reference so the seam does not twist
        side = (up_ref - d * up_ref.dot(d)).normalized()
        up_ref = side
        fwd = d.cross(side).normalized()
        r = br.radii[i]
        ring = []
        for s in range(sides + 1):
            th = 2 * math.pi * s / sides
            n = side * math.cos(th) + fwd * math.sin(th)
            rr = r
            if flare > 0 and p.z < 1.2:
                # root flare with buttress lobes
                f = math.exp(-max(0.0, p.z + 0.3) / 0.45)
                rr = r * (1 + flare * f * (0.75 + 0.25 * math.cos(5 * th)))
            ring.append((p + n * rr, n, s / sides))
        rings.append((ring, dist))
    # texel density: strip width covers the circumference; strip is 8x taller than wide
    v_scale = 1.0 / (circ * 8.0)
    sway_len = max(br.length, 0.01)
    for k in range(len(rings) - 1):
        (ra, da), (rb, db) = rings[k], rings[k + 1]
        base_a = mb.add_verts([v[0] for v in ra])
        base_b = mb.add_verts([v[0] for v in rb])
        for s in range(sides):
            vi = [base_a + s, base_a + s + 1, base_b + s + 1, base_b + s]
            uvs = [(u0 + (u1 - u0) * ra[s][2], da * v_scale), (u0 + (u1 - u0) * ra[s + 1][2], da * v_scale),
                   (u0 + (u1 - u0) * rb[s + 1][2], db * v_scale), (u0 + (u1 - u0) * rb[s][2], db * v_scale)]
            cols = []
            for (pt, dd) in ((ra[s][0], da), (ra[s + 1][0], da), (rb[s + 1][0], db), (rb[s][0], db)):
                if br.level == 0:
                    sw = 0.45 * max(0.0, pt.z / H) ** 2
                else:
                    sw = br.sway0 + (1 - br.sway0) * 0.6 * (dd / sway_len) * (0.6 if br.level == 1 else 1.0)
                cols.append((min(1.0, sw), 0.0, br.phase, 1.0))
            nrms = [ra[s][1], ra[s + 1][1], rb[s + 1][1], rb[s][1]]
            mb.quad(vi, uvs, cols, nrms, 0)


def leaf_candidates(name, sp, branches, rng):
    """Positions/orientations where leaf cards may go, in random priority order."""
    form = sp["form"]
    cands = []
    for br in branches:
        if br.level == 0:
            continue
        if form == "conifer":
            ts = [0.2, 0.4, 0.6, 0.8, 1.0] if br.level == 1 else [0.35, 0.7, 1.0]
            per, jit = 1, 0.25
        else:
            ts = [0.5, 0.7, 0.85, 1.0] if br.level == 1 else [0.25, 0.45, 0.65, 0.85, 1.0]
            per, jit = (3, 0.7) if form == "broad" else (2, 0.3)
        for t in ts:
            p, d, r = br.at(min(t, 0.999))
            for k in range(per):
                off = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1))) * jit
                cands.append((rng.random(), p + off, d.copy(), br))
    if form in ("broad", "shrub"):
        # Crown fill (shrubs too since 2026-11-29: with twig cards only they read as bare stems): sample the outer shell of the crown ellipsoid and hang a card from the nearest
        # twig within reach, so the silhouette is full without adding branches.
        pts = [(p, br) for br in branches if br.level >= 1 for p in br.pts[1:]]
        lo = Vector((min(p.x for p, _ in pts), min(p.y for p, _ in pts), min(p.z for p, _ in pts)))
        hi = Vector((max(p.x for p, _ in pts), max(p.y for p, _ in pts), max(p.z for p, _ in pts)))
        c = (lo + hi) * 0.5
        rad = (hi - lo) * 0.5
        for _ in range(len(cands)):
            v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * rng.uniform(0.65, 1.0)
            q = Vector((c.x + v.x * rad.x, c.y + v.y * rad.y, c.z + v.z * rad.z))
            best, bd = None, 1e9
            for p, br in pts:
                dd = (p - q).length_squared
                if dd < bd:
                    best, bd = (p, br), dd
            if best and bd < 2.0 ** 2:
                p, br = best
                d = (q - p).normalized() if bd > 1e-6 else Vector((0, 0, 1))
                cands.append((rng.random(), q.lerp(p, 0.35), d, br))
    cands.sort(key=lambda c: c[0])
    return cands


def add_cards(mb, name, sp, cands, count, size, crown_c, crown_r, rng, H):
    form = sp["form"]
    u0, v0, u1, v1 = leaf_cell(sp["leaf"])
    used = 0
    for c in cands[:count]:
        _, p, d, br = c
        outward = Vector((p.x - crown_c.x, p.y - crown_c.y, 0.0))
        if outward.length < 1e-3:
            outward = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0))
        outward.normalize()
        if form == "conifer":
            up = (d + outward * 0.4 + Vector((0, 0, -0.15 * sp.get("droop", 0)))).normalized()
            up = Vector((up.x, up.y, up.z * 0.35)).normalized()
            # needle sprays lie in loose layers: roll each card between flat and ~65 deg so the
            # crown reads from eye level as well as from below
            right = up.cross(Vector((0, 0, 1)))
            if right.length < 1e-3:
                right = perpendicular(up)
            right.normalize()
            right = (Quaternion(up, rng.choice([-1, 1]) * rng.uniform(0.0, 1.15)) @ right).normalized()
        else:
            up = (d * 0.5 + outward * 0.6 + Vector((0, 0, rng.uniform(0.0, 0.6)))).normalized()
            right = up.cross(outward)
            if right.length < 1e-3:
                right = perpendicular(up)
            right.normalize()
            right = (Quaternion(up, rng.uniform(-0.9, 0.9)) @ right).normalized()
        s = size * rng.uniform(0.85, 1.15)
        base = p - up * s * 0.08
        corners = [base - right * s * 0.5, base + right * s * 0.5,
                   base + right * s * 0.5 + up * s, base - right * s * 0.5 + up * s]
        card_n = right.cross(up).normalized()
        if card_n.dot(outward) < 0:
            card_n = -card_n
        nrms = []
        for v in corners:
            sv = v - crown_c
            sv = Vector((sv.x / crown_r.x, sv.y / crown_r.y, sv.z / crown_r.z))
            if sv.length < 1e-4:
                sv = Vector((0, 0, 1))
            nrms.append((sv.normalized() * 0.75 + card_n * 0.25).normalized())
        bi = mb.add_verts(corners)
        uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        sw0 = min(1.0, max(br.sway0 + 0.25, 0.35 * max(0.0, p.z / H)))
        sw1 = min(1.0, sw0 + 0.1)
        ph = (br.phase + rng.uniform(-0.05, 0.05)) % 1
        cols = [(sw0, 0.0, ph, 1.0), (sw0, 0.0, ph, 1.0), (sw1, 1.0, ph, 1.0), (sw1, 1.0, ph, 1.0)]
        mb.quad([bi, bi + 1, bi + 2, bi + 3], uvs, cols, nrms, 1)
        used += 1
    return used


def add_fern(mb, sp, rng, lod):
    """Ground fern: arched frond cards radiating from the centre (2 segments per frond)."""
    u0, v0, u1, v1 = leaf_cell(sp["leaf"])
    n = sp["fronds"] if lod == 0 else (6 if lod == 1 else 4)
    segs = 2 if lod < 2 else 1
    for i in range(n):
        az = 2 * math.pi * i / n + rng.uniform(-0.2, 0.2)
        out = Vector((math.cos(az), math.sin(az), 0))
        right = Vector((-out.y, out.x, 0))
        L = sp["card"] * rng.uniform(0.8, 1.1)
        w = L * sp.get("w_ratio", 0.55)
        tilt0 = math.radians(rng.uniform(*sp.get("tilt", (55, 70))))
        pts = []
        for k in range(segs + 1):
            t = k / segs
            ang = tilt0 - t * math.radians(sp.get("arch", 60))
            pts.append(Vector((0, 0, 0.02)) + out * (L * t * math.cos(tilt0 * 0.6) * 0.9) +
                       Vector((0, 0, L * t * math.sin(ang) * 0.75)))
        for k in range(segs):
            a, b = pts[k], pts[k + 1]
            ta, tb = k / segs, (k + 1) / segs
            corners = [a - right * w / 2, a + right * w / 2, b + right * w / 2, b - right * w / 2]
            bi = mb.add_verts(corners)
            uvs = [(u0, v0 + (v1 - v0) * ta), (u1, v0 + (v1 - v0) * ta), (u1, v0 + (v1 - v0) * tb), (u0, v0 + (v1 - v0) * tb)]
            n_up = (Vector((0, 0, 1)) * 0.7 + out * 0.3).normalized()
            ph = rng.random()
            cols = [(0.2 * ta, ta, ph, 1.0)] * 2 + [(0.2 * tb, tb, ph, 1.0)] * 2
            mb.quad([bi, bi + 1, bi + 2, bi + 3], uvs, cols, [n_up] * 4, 1)


def add_grass(mb, sp, rng, lod):
    """Grass / rush clump: blade cards rooted at random spots in a small tuft, each facing a random direction and
    leaning a little outward, so the clump reads as a tussock from every side (not a ring/fan). Normals point up
    (slightly out) so every blade is lit like the ground under it; the leaf material un-flips back faces with
    TwoSidedSign, so neither side goes dark."""
    u0, v0, u1, v1 = leaf_cell(sp["leaf"])
    n = sp["fronds"] if lod == 0 else (max(4, sp["fronds"] * 2 // 3) if lod == 1 else 3)
    segs = 2 if lod < 2 else 1
    L0 = sp["card"]
    tuft_r = L0 * sp.get("tuft", 0.12)
    for i in range(n):
        lean_az = 2 * math.pi * (i + rng.uniform(0.0, 1.0)) / n
        lean_dir = Vector((math.cos(lean_az), math.sin(lean_az), 0))
        face_az = rng.uniform(0, math.pi)
        side = Vector((math.cos(face_az), math.sin(face_az), 0))
        # keep the card from being edge-on to its own lean so arching reads
        if abs(side.dot(lean_dir)) > 0.85:
            side = Vector((-lean_dir.y, lean_dir.x, 0))
        L = L0 * rng.uniform(0.7, 1.15) * (1.0 if i % 3 else 0.8)
        w = L * sp.get("w_ratio", 0.8)
        lean = math.radians(rng.uniform(*sp.get("lean", (6, 22))))
        arch = math.radians(sp.get("arch", 20)) * rng.uniform(0.6, 1.2)
        base = Vector((0, 0, 0.0)) + lean_dir * rng.uniform(0, tuft_r) + side * rng.uniform(-tuft_r, tuft_r) * 0.5
        base.z = -0.03
        pts = [base]
        for k in range(1, segs + 1):
            t = k / segs
            a = lean + arch * t
            d = Vector((0, 0, 1)) * math.cos(a) + lean_dir * math.sin(a)
            pts.append(pts[-1] + d * (L / segs))
        nrm = (Vector((0, 0, 1)) * 0.88 + lean_dir * 0.12 + Vector((rng.uniform(-.05, .05), rng.uniform(-.05, .05), 0))).normalized()
        ph = rng.random()
        for k in range(segs):
            a, b = pts[k], pts[k + 1]
            ta, tb = k / segs, (k + 1) / segs
            wa = w * (0.55 + 0.45 * ta)
            wb = w * (0.55 + 0.45 * tb)
            corners = [a - side * wa / 2, a + side * wa / 2, b + side * wb / 2, b - side * wb / 2]
            bi = mb.add_verts(corners)
            uvs = [(u0, v0 + (v1 - v0) * ta), (u1, v0 + (v1 - v0) * ta), (u1, v0 + (v1 - v0) * tb), (u0, v0 + (v1 - v0) * tb)]
            cols = [(0.2 * ta, ta, ph, 1.0)] * 2 + [(0.2 * tb, tb, ph, 1.0)] * 2
            mb.quad([bi, bi + 1, bi + 2, bi + 3], uvs, cols, [nrm] * 4, 1)


def lightmap_uvs(mb, padding=0.5):
    """UV1: every quad gets its own square cell in a grid (non-overlapping, valid for lightmaps)."""
    n = len(mb.faces)
    g = max(1, math.ceil(math.sqrt(n)))
    cell = 1.0 / g
    pad = cell * 0.08 * padding * 2
    out = []
    for i in range(n):
        cx, cy = i % g, i // g
        a0, b0 = cx * cell + pad, cy * cell + pad
        a1, b1 = (cx + 1) * cell - pad, (cy + 1) * cell - pad
        out.append([(a0, b0), (a1, b0), (a1, b1), (a0, b1)])
    return out


def make_object(name, mb, materials):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in mb.verts], [], [f[0] for f in mb.faces])
    for poly, (_, mi) in zip(me.polygons, mb.faces):
        poly.material_index = mi
        poly.use_smooth = True
    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="Lightmap")
    col = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    lm = lightmap_uvs(mb)
    loop_normals = []
    for pi, poly in enumerate(me.polygons):
        for k, li in enumerate(poly.loop_indices):
            uv0.data[li].uv = mb.loop_uv0[pi][k]
            uv1.data[li].uv = lm[pi][k]
            col.data[li].color = mb.loop_col[pi][k]
            loop_normals.append(tuple(mb.loop_nrm[pi][k]))
    me.normals_split_custom_set(loop_normals)
    for m in materials:
        me.materials.append(m)
    me.validate(clean_customdata=False)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def make_collision(name, sp, H):
    r = sp["R"] * 0.95
    h = min(H * 0.5, 7.0)
    verts, faces = [], []
    for z in (0.0, h):
        for s in range(6):
            a = 2 * math.pi * s / 6
            verts.append((r * math.cos(a), r * math.sin(a), z))
    faces.append(tuple(range(5, -1, -1)))
    faces.append(tuple(range(6, 12)))
    for s in range(6):
        a, b = s, (s + 1) % 6
        faces.append((a, b, b + 6, a + 6))
    me = bpy.data.meshes.new("UCX_" + name + "_00")
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new("UCX_" + name + "_00", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------------------- materials (Blender side, for renders)

def image(name):
    path = os.path.join(TEX, name)
    for im in bpy.data.images:
        if im.filepath == path:
            return im
    return bpy.data.images.load(path)


def make_materials():
    def mat(name, tex, alpha=False, normal=None):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image(tex)
        if alpha:
            t.image.alpha_mode = "STRAIGHT"
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.8 if not alpha else 0.55
        if alpha:
            # hard alpha clip like the UE masked material
            mth = nt.nodes.new("ShaderNodeMath")
            mth.operation = "GREATER_THAN"
            mth.inputs[1].default_value = 0.5
            nt.links.new(t.outputs["Alpha"], mth.inputs[0])
            nt.links.new(mth.outputs[0], bsdf.inputs["Alpha"])
            # cheap subsurface-like translucency for sunlit leaves
            try:
                bsdf.inputs["Subsurface Weight"].default_value = 0.0
            except KeyError:
                pass
        if normal:
            nt_ = nt.nodes.new("ShaderNodeTexImage")
            nt_.image = image(normal)
            nt_.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(nt_.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m

    bark = mat("M_TreeBark", "T_TreeBark_D.png", normal="T_TreeBark_N.png")
    leaf = mat("M_TreeLeaf", LEAF_TEX, alpha=True)
    return bark, leaf


def make_impostor_material():
    m = bpy.data.materials.get("M_TreeImpostor") or bpy.data.materials.new("M_TreeImpostor")
    return m


# ----------------------------------------------------------------------------- build

def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)


LOD_SETTINGS = [
    # sides (trunk, limb, branch), keep levels, card fraction, card scale, ring skip (limbs)
    dict(sides=(7, 5, 3), levels=2, frac=1.00, scale=1.00, skip=1),
    dict(sides=(6, 4, 3), levels=1, frac=0.40, scale=1.55, skip=1),
    dict(sides=(5, 3, 3), levels=1, frac=0.15, scale=2.50, skip=2),
]


def build_lod(name, sp, lod, branches, cands, crown_c, crown_r, H, bark_m, leaf_m, seed):
    st = LOD_SETTINGS[lod]
    mb = MeshBuilder()
    rng = random.Random(seed + 77 * lod)
    if sp["form"] == "fern" and sp.get("grass"):
        add_grass(mb, sp, rng, lod)
    elif sp["form"] == "fern":
        add_fern(mb, sp, rng, lod)
    else:
        for br in branches:
            if br.level > st["levels"]:
                continue
            if lod == 2 and br.level == 1 and br.length < sp.get("spread", 3) * 0.45:
                continue
            sides = st["sides"][min(br.level, 2)]
            if sp["form"] == "shrub":
                sides = max(3, sides - 2)
            add_tube(mb, br, sides, sp["bark"], H, ring_skip=(st["skip"] if br.level > 0 else (1 if lod == 0 else 2)),
                     flare=(sp.get("flare", 0.55) if (br.level == 0 and sp["form"] != "shrub") else 0.0))
        count = max(4, int(sp["cards"] * st["frac"]))
        add_cards(mb, name, sp, cands, count, sp["card"] * st["scale"], crown_c, crown_r, rng, H)
    ob = make_object("SM_Tree_%s" % name if lod == 0 else "SM_Tree_%s_LOD%d" % (name, lod), mb, [bark_m, leaf_m])
    return ob, mb.tris


def crown_bounds(branches, sp):
    if sp["form"] == "fern":
        return Vector((0, 0, 0.4)), Vector((0.8, 0.8, 0.5))
    pts = [p for b in branches if b.level >= 1 for p in b.pts] or [p for b in branches for p in b.pts]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (mn + mx) * 0.5
    c.x, c.y = 0.0, 0.0
    r = (mx - mn) * 0.5 + Vector((0.8, 0.8, 0.8))
    return c, r


def object_bounds(obs):
    xs, ys, zs = [], [], []
    for ob in obs:
        for v in ob.data.vertices:
            xs.append(v.co.x); ys.append(v.co.y); zs.append(v.co.z)
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def setup_cycles(samples, w, h, transparent):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = not transparent
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.view_settings.view_transform = "Standard"
    sc.cycles.max_bounces = 4
    sc.cycles.transparent_max_bounces = 16


def world(strength, color=(1, 1, 1)):
    w = bpy.data.worlds.get("W") or bpy.data.worlds.new("W")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = strength
    bpy.context.scene.world = w


def sun(rot, energy):
    ld = bpy.data.lights.get("Sun") or bpy.data.lights.new("Sun", "SUN")
    ld.energy = energy
    ld.angle = math.radians(3)
    ob = bpy.data.objects.get("Sun") or bpy.data.objects.new("Sun", ld)
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = rot
    return ob


def camera(name, ortho, loc, rot, scale=None, lens=50):
    cd = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cd.type = "ORTHO" if ortho else "PERSP"
    if ortho:
        cd.ortho_scale = scale
    cd.lens = lens
    cd.clip_end = 500
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, cd)
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    bpy.context.scene.camera = ob
    return ob


def render_impostors(name, ob, H):
    """Two orthographic views (front, side) of LOD0 into 256x512 cells; returns ortho scale."""
    mn, mx = object_bounds([ob])
    half_w = max(abs(mn.x), abs(mx.x), abs(mn.y), abs(mx.y))
    top = mx.z
    scale = max(top, half_w * 4) * 1.02     # cell is 1:2 (w:h); ortho scale spans the 512 px height
    setup_cycles(48, IMP_W, IMP_H, True)
    world(1.0, (0.85, 0.9, 1.0))
    sun((math.radians(35), 0, math.radians(30)), 2.5)
    outs = []
    for view, (loc, rot) in enumerate([((0, -60, scale / 2), (math.radians(90), 0, 0)),
                                       ((60, 0, scale / 2), (math.radians(90), 0, math.radians(90)))]):
        camera("ImpCam", True, loc, rot, scale)
        path = os.path.join(PREV, "_imp_%s_%d.png" % (name, view))
        bpy.context.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        outs.append(path)
    return scale, outs


def build_lod3(name, scale, imp_m):
    mb = MeshBuilder()
    w, h = scale / 2, scale
    for view in (0, 1):
        u0, v0, u1, v1 = impostor_cell(name, view)
        if view == 0:   # faces -Y (front render was taken from -Y)
            c = [Vector((-w / 2, 0, 0)), Vector((w / 2, 0, 0)), Vector((w / 2, 0, h)), Vector((-w / 2, 0, h))]
            n = Vector((0, -1, 0))
        else:           # faces +X (side render was taken from +X)
            c = [Vector((0, -w / 2, 0)), Vector((0, w / 2, 0)), Vector((0, w / 2, h)), Vector((0, -w / 2, h))]
            n = Vector((1, 0, 0))
        bi = mb.add_verts(c)
        uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        cols = [(0.0, 0, 0.5, 1)] * 2 + [(0.5, 0, 0.5, 1)] * 2
        nr = [(n * 0.4 + Vector((0, 0, 0.6))).normalized()] * 4  # soft, mostly-up normals avoid dark backs
        mb.quad([bi, bi + 1, bi + 2, bi + 3], uvs, cols, nr, 0)
    ob = make_object("SM_Tree_%s_LOD3" % name, mb, [imp_m])
    return ob, mb.tris


def export_fbx(path, obs):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"},
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Y", axis_up="Z", use_custom_props=False,
                             colors_type="LINEAR", prioritize_active_color=True)


def render_preview(name, obs, H):
    """Perspective beauty shot for review: sky, sun, ground disc."""
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=max(H, 3) * 1.2, fill_type="NGON", location=(0, 0, 0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.get("Ground") or bpy.data.materials.new("Ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.13, 0.11, 0.07, 1)
    ground.data.materials.append(gm)
    setup_cycles(40, 720, 900, False)
    world(0.9, (0.55, 0.7, 1.0))
    sun((math.radians(50), 0, math.radians(-40)), 3.5)
    mn, mx = object_bounds(obs)
    hgt = mx.z
    dist = max(hgt, (mx.x - mn.x)) * 1.55 + 2
    camera("PrevCam", False, (dist * 0.75, -dist * 0.75, hgt * 0.45 + 1.0), (math.radians(86), 0, math.radians(45)), lens=40)
    bpy.context.scene.render.filepath = os.path.join(PREV, "%s.png" % name)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ground, do_unlink=True)


def build_species(name, bark_m, leaf_m, imp_m, preview=True, export=True):
    sp = SPECIES[name]
    seed = 1650 + ORDER.index(name) * 101
    clear_scene()
    rng = random.Random(seed)
    branches = build_skeleton(name, sp, seed)
    H = sp["H"]
    crown_c, crown_r = crown_bounds(branches, sp)
    cands = leaf_candidates(name, sp, branches, rng) if sp["form"] != "fern" else []
    stats = {"species": name}
    obs = []
    for lod in range(3):
        ob, tris = build_lod(name, sp, lod, branches, cands, crown_c, crown_r, H, bark_m, leaf_m, seed)
        stats["lod%d_tris" % lod] = tris
        obs.append(ob)
    for ob in obs[1:]:
        ob.hide_render = True
    scale, imp_paths = render_impostors(name, obs[0], H)
    lod3, t3 = build_lod3(name, scale, imp_m)
    lod3.hide_render = True
    stats["lod3_tris"] = t3
    stats["billboard_size_m"] = [round(scale / 2, 2), round(scale, 2)]
    if preview:
        render_preview(name, [obs[0]], H)
    if export:
        col = make_collision(obs[0].name, sp, H) if sp["form"] not in ("fern",) else None
        export_fbx(os.path.join(FBX, "SM_Tree_%s_LOD0.fbx" % name), [obs[0]] + ([col] if col else []))
        for lod in (1, 2):
            export_fbx(os.path.join(FBX, "SM_Tree_%s_LOD%d.fbx" % (name, lod)), [obs[lod]])
        export_fbx(os.path.join(FBX, "SM_Tree_%s_LOD3.fbx" % name), [lod3])
    stats["height_m"] = H
    return stats, imp_paths


def compose_impostor_atlas():
    from PIL import Image
    # Start from the existing atlas so species not rebuilt in this run keep their cells (the per-view renders are
    # scratch files and are not kept in the repo).
    old = os.path.join(TEX, IMP_TEX)
    atlas = Image.open(old).convert("RGBA") if os.path.exists(old) else \
        Image.new("RGBA", (IMP_COLS * IMP_W, IMP_ROWS * IMP_H), (0, 0, 0, 0))
    for name in ORDER:
        for view in (0, 1):
            p = os.path.join(PREV, "_imp_%s_%d.png" % (name, view))
            if not os.path.exists(p):
                continue
            i = ORDER.index(name) * 2 + view
            atlas.paste((0, 0, 0, 0), ((i % IMP_COLS) * IMP_W, (i // IMP_COLS) * IMP_H, (i % IMP_COLS + 1) * IMP_W, (i // IMP_COLS + 1) * IMP_H))
            atlas.paste(Image.open(p).convert("RGBA"), ((i % IMP_COLS) * IMP_W, (i // IMP_COLS) * IMP_H))
    import numpy as np
    from scipy import ndimage
    arr = np.array(atlas)
    a = arr[..., 3]
    mask = a < 8
    if (~mask).any():
        _, (iy, ix) = ndimage.distance_transform_edt(mask, return_indices=True)
        arr[..., :3] = np.where(mask[..., None], arr[iy, ix, :3], arr[..., :3])
    arr[..., 3] = np.where(a > 127, 255, 0).astype(np.uint8)
    Image.fromarray(arr).save(os.path.join(TEX, IMP_TEX))


def main(names, preview=True):
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    bark_m, leaf_m = make_materials()
    imp_m = make_impostor_material()
    stats_path = os.path.join(FBX, STATS_NAME)
    all_stats = json.load(open(stats_path)) if os.path.exists(stats_path) else {}
    for n in names:
        st, _ = build_species(n, bark_m, leaf_m, imp_m, preview=preview)
        all_stats[n] = st
        print("built", st)
        json.dump(all_stats, open(stats_path, "w"), indent=1)
    compose_impostor_atlas()


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    preview = "--no-preview" not in argv
    names = [a for a in argv if not a.startswith("--")] or ORDER
    main(names, preview)
