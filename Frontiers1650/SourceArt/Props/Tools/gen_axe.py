"""
Roanoke axe (1650s) for Frontiers: 1650, from neb's 2026-12-01 concept sheet (SourceArt/Props/Ref/RoanokeAxe_Sheet.png).

  55 cm overall. Curved hickory haft with a swelled knob (fawn foot), forged iron head: square poll, eye, cheeks that
  taper to a flared, slightly bearded bit with a honed edge band. The haft end shows 5 mm above the head with its wedge.

Sheet specs:
  LOD0 <= 1200 tris, LOD1 <= 600, LOD2 <= 240 (exact counts in FBX/axe_meta.json)
  one material, one 1024 atlas: T_RoanokeAxe_BC (sRGB), T_RoanokeAxe_N (OpenGL +Y: Flip Green in UE),
  T_RoanokeAxe_ORM (R AO, G roughness, B metallic; linear)
  UV0 = atlas (haft strip on top, both head cheeks in the middle, head rim strips at the bottom, end grain caps)
  UV1 = lightmap (one padded island per part, no overlaps)
  UCX_ convex hulls: one around the haft, one around the head.

Frame (UE cm, the AMeleeTool frame): haft along +Z, bit toward +Y, pivot at the middle of the 55 cm (butt at Z -27.5,
haft top at Z +27.5). Blender metres with Blender Y = -UE Y (project convention), FBX axis_forward -Y, up Z.

How the maps are made: the game mesh (LOD0) is baked in Cycles from a high-resolution copy (48-sided haft, bevelled
head) whose procedural shaders model oiled hickory (growth rings around an off-centre pith, pores, hand-polish and grime)
and forged iron (mill scale, hammer dents, rust in the pits, worn rims and a honed steel edge band).
All faces of every mesh are checked to point outward (each closed part has positive volume and no flipped faces).

Run (Blender 5.x bpy, Python 3.13):  python3 gen_axe.py      (~3 min on 4 cores)
Then: python3 render_axe.py for the 2K studio previews.
"""
import json
import math
import os
import sys

import bpy  # noqa: I001
import bmesh
import numpy as np
from mathutils import Vector
from scipy.interpolate import PchipInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
PROPS = os.path.dirname(HERE)
OUT_FBX = os.path.join(PROPS, "FBX")
OUT_TEX = os.path.join(PROPS, "Textures")
NAME = "SM_Tool_RoanokeAxe"
TEX = 1024
CM = 0.01

# ----------------------------------------------------------------------------------------------------------- shape
Z0, Z1 = -27.5, 27.5            # butt, haft top (55 cm overall)
HEAD_TOP = 27.0                 # haft end grain shows 5 mm above the head
EYE_HALF = 3.8                  # eye half height
ZC = HEAD_TOP - EYE_HALF        # head centre
EYE_BOT = ZC - EYE_HALF

# section half-depths (ry, toward the bit) and half-widths (rx) along the haft, plus the knob's forward flare
_K = np.array([
    # z      ry    rx    flare
    (-27.5, 1.80, 1.28, 0.30),
    (-26.7, 1.98, 1.38, 0.38),
    (-25.6, 1.84, 1.30, 0.30),
    (-24.0, 1.56, 1.14, 0.10),
    (-21.5, 1.50, 1.10, 0.00),
    (-14.0, 1.58, 1.14, 0.00),
    (-4.0, 1.52, 1.10, 0.00),
    (6.0, 1.46, 1.05, 0.00),
    (13.0, 1.52, 1.08, 0.00),
    (17.5, 1.66, 1.12, 0.00),
    (19.5, 1.72, 1.13, 0.00),
    (27.5, 1.70, 1.12, 0.00),
])
_ry = PchipInterpolator(_K[:, 0], _K[:, 1])
_rx = PchipInterpolator(_K[:, 0], _K[:, 2])
_fl = PchipInterpolator(_K[:, 0], _K[:, 3])


def haft_y(z):
    """Centre line in the plane of the swing: the butt swings 15 mm toward the bit, a slight S in the belly."""
    s = min(1.0, max(0.0, (z - Z0) / (Z1 - Z0)))
    return 1.5 * (1 - s) ** 2.2 - 0.45 * math.sin(math.pi * s) + float(_fl(z))


HEAD_Y = haft_y(ZC)

# head outline (head-local y toward the bit, z up; the eye is centred on the haft)
POLL, EYE_FRONT = -2.6, 2.6
A_EYE = 0.34                    # Coons-patch parameter of the eye front column
_top = PchipInterpolator([-2.6, 2.6, 5.2, 8.0, 10.8], [3.8, 3.8, 3.25, 3.6, 4.7])
_bot = PchipInterpolator([-2.6, 2.6, 4.8, 6.8, 8.6, 10.0], [-3.8, -3.8, -3.75, -4.9, -6.8, -8.7])
EDGE_TOP, EDGE_BOT = 10.8, 10.0


def _amap(a, y_end):
    return POLL + (EYE_FRONT - POLL) * a / A_EYE if a <= A_EYE else EYE_FRONT + (y_end - EYE_FRONT) * (a - A_EYE) / (1 - A_EYE)


def top_c(a):
    y = _amap(a, EDGE_TOP)
    return np.array([y, float(_top(y))])


def bot_c(a):
    y = _amap(a, EDGE_BOT)
    return np.array([y, float(_bot(y))])


def left_c(b):
    p = bot_c(0) * (1 - b) + top_c(0) * b
    return p + np.array([-0.25 * math.sin(math.pi * b), 0.0])


def right_c(b):
    p = bot_c(1) * (1 - b) + top_c(1) * b
    return p + np.array([0.95 * math.sin(math.pi * b ** 0.9), 0.0])


def head_yz(a, b):
    """Coons patch over the four outline curves."""
    p = (1 - b) * bot_c(a) + b * top_c(a) + (1 - a) * left_c(b) + a * right_c(b)
    p -= (1 - a) * (1 - b) * bot_c(0) + a * (1 - b) * bot_c(1) + (1 - a) * b * top_c(0) + a * b * top_c(1)
    return p


def head_t(a, b):
    """Full thickness (X) of the head: eye walls round the 22 mm haft, cheeks falling to a honed bit."""
    if a <= A_EYE:
        return 3.25 + 0.25 * min(1.0, a / 0.12)
    u = (a - A_EYE) / (1 - A_EYE)
    t = 0.10 + 3.4 * (1 - u) ** 1.9
    if u > 0.9:                                   # the honed bevel
        t = min(t, 0.10 + (1 - u) * 1.6)
    return t


# --------------------------------------------------------------------------------------------- uv layout (UV0)
# rows from the bottom: rim strips B (edge+bottom) and A (poll+top), head cheeks, caps, haft
RIM_B = (0.012, 0.010)
RIM_A = (0.012, 0.132)
CHEEK_V = (0.256, 0.676)
CAPS_V = (0.688, 0.790)
HAFT_V = (0.800, 0.988)
HAFT_U = (0.012, 0.988)
K_HEAD = None                   # head texels per cm in UV units, fitted below


def _fit_head_scale():
    ys, zs = [], []
    for a in np.linspace(0, 1, 60):
        for b in np.linspace(0, 1, 40):
            y, z = head_yz(a, b)
            ys.append(y)
            zs.append(z)
    ymin, ymax, zmin, zmax = min(ys), max(ys), min(zs), max(zs)
    k = min(0.482 / (ymax - ymin), (CHEEK_V[1] - CHEEK_V[0]) / (zmax - zmin), 0.110 / 3.6)
    return k, ymin, ymax, zmin, zmax


K_HEAD, HY0, HY1, HZ0, HZ1 = _fit_head_scale()


# ------------------------------------------------------------------------------------------------ mesh builder
class MB:
    def __init__(self):
        self.v, self.faces, self.uv, self.attr = [], [], [], []   # attr: per-vertex dict for the bake shaders

    def vert(self, p, **attr):
        self.v.append(tuple(p))
        self.attr.append(attr)
        return len(self.v) - 1

    def face(self, idx, uvs, mat=0):
        self.faces.append((tuple(idx), [tuple(u) for u in uvs], mat))


def haft_rings(lod):
    """z positions of the haft rings and the butt rounding (scale) for each LOD."""
    if lod == "hi":
        butt = [(-27.5, 0.80), (-27.46, 0.88), (-27.38, 0.93), (-27.25, 0.97), (-27.1, 0.99)]
        mid = list(np.arange(-26.9, 19.0, 0.25)) + [19.0, 19.5, 20.0, 27.0, 27.5]
        return butt + [(z, 1.0) for z in mid], 48
    if lod == 0:
        butt = [(-27.5, 0.82), (-27.38, 0.94), (-27.12, 0.99)]
        rest = [-26.6, -25.6, -24.3] + list(np.linspace(-22.4, 17.4, 22)) + [19.0, 27.5]
        return butt + [(z, 1.0) for z in rest], 14
    if lod == 1:
        butt = [(-27.5, 0.86), (-27.2, 0.98)]
        rest = [-26.4, -24.6] + list(np.linspace(-21.5, 17.0, 16)) + [19.0, 27.5]
        return butt + [(z, 1.0) for z in rest], 10
    butt = [(-27.5, 0.9)]
    rest = [-26.5, -24.4] + list(np.linspace(-19.0, 16.0, 9)) + [19.0, 27.5]
    return butt + [(z, 1.0) for z in rest], 6


def build_haft(mb, lod, mat=0):
    rings, n = haft_rings(lod)
    grid = []
    for z, sc in rings:
        ry, rx = float(_ry(z)) * sc, float(_rx(z)) * sc
        cy = haft_y(z)
        # tangent of the centre line in the YZ plane, the section lies across it
        dz = 0.05
        t = Vector((0.0, haft_y(z + dz) - haft_y(z - dz), 2 * dz)).normalized()
        nrm = Vector((0.0, t.z, -t.y))           # in-plane normal (toward +Y)
        row = []
        for i in range(n):
            th = 2 * math.pi * i / n             # 0 = toward -Y (the back of the haft: the UV seam), CCW seen from +Z
            cx_, cy_ = -rx * math.sin(th), -ry * math.cos(th)
            p = Vector((0.0, cy, z)) + Vector((cx_, 0, 0)) + nrm * cy_
            row.append(mb.vert(p, grain=(cx_, cy_, z), wood=1.0, cap=0.0, rim=1.0, edge=99.0, grip=z))
        grid.append(row)
    u0, u1 = HAFT_U
    v0, v1 = HAFT_V
    for r in range(len(rings) - 1):
        ua = u0 + (u1 - u0) * (rings[r][0] - Z0) / (Z1 - Z0)
        ub = u0 + (u1 - u0) * (rings[r + 1][0] - Z0) / (Z1 - Z0)
        for i in range(n):
            j = (i + 1) % n
            va, vb = v0 + (v1 - v0) * i / n, v0 + (v1 - v0) * (i + 1) / n
            mb.face((grid[r][i], grid[r][j], grid[r + 1][j], grid[r + 1][i]),
                    [(ua, va), (ua, vb), (ub, vb), (ub, va)], mat)
    # end grain caps. Butt cap faces -Z, top cap +Z.
    for ring_i, (cu0, cv0), down in ((0, (0.012, CAPS_V[0]), True), (len(rings) - 1, (0.124, CAPS_V[0]), False)):
        z, sc = rings[ring_i]
        ks = (CAPS_V[1] - CAPS_V[0]) / 4.2
        idx, uvs = [], []
        for i in range(n):
            vi = grid[ring_i][i]
            p = mb.v[vi]
            g = mb.attr[vi]["grain"]
            idx.append(vi)                       # shared ring verts (closed mesh); the hard edge comes from set_sharp
            uvs.append((cu0 + 0.05 + g[0] * ks, cv0 + 0.051 + g[1] * ks))
        if down:
            idx, uvs = idx[::-1], uvs[::-1]
        mb.face(tuple(idx), uvs, mat)


def head_params(lod):
    if lod == "hi":
        return list(np.linspace(0, A_EYE, 18)) + list(A_EYE + (1 - A_EYE) * np.linspace(0, 1, 46)[1:]), list(np.linspace(0, 1, 44))
    if lod == 0:
        return [0, .09, .175, .26, A_EYE, .42, .50, .59, .68, .77, .86, .93, 1.0], [0, .17, .33, .5, .67, .83, 1]
    if lod == 1:
        return [0, .17, A_EYE, .5, .65, .8, .92, 1.0], [0, .33, .67, 1]
    return [0, A_EYE, .65, 1.0], [0, .5, 1]


def build_head(mb, lod, mat=0):
    A, B = head_params(lod)
    k = K_HEAD
    off = Vector((0.0, HEAD_Y, ZC))
    fr, bk = {}, {}
    for i, a in enumerate(A):
        for j, b in enumerate(B):
            y, z = head_yz(a, b)
            t = head_t(a, b)
            rim = min(b, 1 - b, a / 0.25 if a < 0.25 else 1.0) if lod == "hi" else 1.0
            edge = (1 - a) * (head_yz(1, b)[0] - EYE_FRONT) if a > A_EYE else 99.0
            at = dict(wood=0.0, cap=0.0, rim=rim, edge=edge, grip=0.0)
            fr[i, j] = mb.vert(off + Vector((t / 2, y, z)), grain=(t / 2, y, z), **at)
            bk[i, j] = mb.vert(off + Vector((-t / 2, y, z)), grain=(-t / 2, y, z), **at)

    def uv_side(i, j, front):
        y, z = head_yz(A[i], B[j])
        if front:
            return (0.012 + (y - HY0) * k, CHEEK_V[0] + (z - HZ0) * k)
        return (0.506 + (HY1 - y) * k, CHEEK_V[0] + (z - HZ0) * k)

    for i in range(len(A) - 1):
        for j in range(len(B) - 1):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            mb.face([fr[c] for c in q], [uv_side(*c, True) for c in q], mat)        # +X cheek
            qb = q[::-1]
            mb.face([bk[c] for c in qb], [uv_side(*c, False) for c in qb], mat)     # -X cheek
    # rim: poll (up), top (forward), edge (down), bottom (back) -- two UV strips
    ni, nj = len(A) - 1, len(B) - 1
    loopA = [(0, j) for j in range(nj + 1)] + [(i, nj) for i in range(1, ni + 1)]
    loopB = [(ni, j) for j in range(nj, -1, -1)] + [(i, 0) for i in range(ni - 1, -1, -1)]
    for loop, (u0, v0) in ((loopA, RIM_A), (loopB, RIM_B)):
        s = 0.0
        vmid = v0 + 0.055
        for c0, c1 in zip(loop[:-1], loop[1:]):
            p0, p1 = Vector(mb.v[fr[c0]]), Vector(mb.v[fr[c1]])
            s1 = s + (p1 - p0).yz.length
            t0, t1 = mb.v[fr[c0]][0], mb.v[fr[c1]][0]
            ua, ub = u0 + s * k, u0 + s1 * k
            # quad: front c0 -> front c1 -> back c1 -> back c0 ; orientation fixed by the outward pass
            mb.face((fr[c0], bk[c0], bk[c1], fr[c1]),
                    [(ua, vmid + t0 * k), (ua, vmid - t0 * k), (ub, vmid - t1 * k), (ub, vmid + t1 * k)], mat)
            s = s1
        assert u0 + s * k < 0.99, "rim strip overflows the atlas"


def make_object(name, mb, mats, smooth_angle=35.0):
    me = bpy.data.meshes.new(name)
    verts = [(p[0] * CM, -p[1] * CM, p[2] * CM) for p in mb.v]
    # Blender Y = -UE Y mirrors the mesh, so reverse every face to keep it wound outward
    faces = [f[0][::-1] for f in mb.faces]
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    li = 0
    for f in mb.faces:
        for u in f[1][::-1]:
            uv.data[li].uv = u
            li += 1
    for m in mats:
        me.materials.append(m)
    for p, f in zip(me.polygons, mb.faces):
        p.material_index = f[2]
    # per-vertex shader attributes (only used by the bake sources)
    if mb.attr and "grain" in mb.attr[0]:
        g = me.attributes.new("grain", "FLOAT_VECTOR", "POINT")
        g.data.foreach_set("vector", [c for a in mb.attr for c in a["grain"]])
        for key in ("wood", "cap", "rim", "edge", "grip"):
            at = me.attributes.new(key, "FLOAT", "POINT")
            at.data.foreach_set("value", [a[key] for a in mb.attr])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    outward(ob)
    set_sharp(ob, smooth_angle)
    return ob


def outward(ob):
    """Make every closed part face outward and prove it: no face flips under recalc, positive volume per part."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    before = [f.normal.copy() for f in bm.faces]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    flipped = sum(1 for f, n in zip(bm.faces, before) if f.normal.dot(n) < 0)
    bm.to_mesh(ob.data)
    # volume per connected part
    parts, seen = [], set()
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, isl = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            isl.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        vol = 0.0
        for g in isl:
            vs = [l.vert.co for l in g.loops]
            for i in range(1, len(vs) - 1):
                vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
        nonman = sum(1 for g in isl for e in g.edges if len(e.link_faces) != 2)
        parts.append((len(isl), vol * 1e6, nonman))
    bm.free()
    ob["outward_report"] = json.dumps(dict(flipped_by_recalc=flipped, parts=parts))
    for n, vol, nm in parts:
        assert vol > 0, "%s: a part has negative volume (inside out)" % ob.name
        assert nm == 0, "%s: open edges" % ob.name
    return flipped, parts


def set_sharp(ob, angle):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(angle)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()


def triangulate(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(ob.data)
    bm.free()
    return len(ob.data.polygons)


def lightmap_uv(ob, margin=0.03):
    me = ob.data
    lm = me.uv_layers.new(name="Lightmap")
    me.uv_layers.active = lm
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    # overlap check on UV1 (rasterised island ids)
    return check_overlap(me, "Lightmap")


def check_overlap(me, layer, res=512):
    """Rasterise each island; returns the count of texels covered by two different islands."""
    uv = me.uv_layers[layer].data
    # islands by shared UV-connected verts
    import collections
    parent = list(range(len(me.polygons)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    key2poly = collections.defaultdict(list)
    for p in me.polygons:
        for li in p.loop_indices:
            k = (me.loops[li].vertex_index, round(uv[li].uv.x, 5), round(uv[li].uv.y, 5))
            key2poly[k].append(p.index)
    for ps in key2poly.values():
        for q in ps[1:]:
            parent[find(q)] = find(ps[0])
    owner = np.full((res, res), -1, dtype=np.int64)
    clash = 0
    for p in me.polygons:
        isl = find(p.index)
        pts = [uv[li].uv * res for li in p.loop_indices]
        xs = [q.x for q in pts]
        ys = [q.y for q in pts]
        x0, x1 = max(0, int(min(xs))), min(res - 1, int(max(xs)) + 1)
        y0, y1 = max(0, int(min(ys))), min(res - 1, int(max(ys)) + 1)
        a, b_, c = pts[0], pts[1], pts[2]
        for yy in range(y0, y1 + 1):
            for xx in range(x0, x1 + 1):
                P = Vector((xx + 0.5, yy + 0.5))
                d = (b_.y - c.y) * (a.x - c.x) + (c.x - b_.x) * (a.y - c.y)
                if abs(d) < 1e-12:
                    continue
                l1 = ((b_.y - c.y) * (P.x - c.x) + (c.x - b_.x) * (P.y - c.y)) / d
                l2 = ((c.y - a.y) * (P.x - c.x) + (a.x - c.x) * (P.y - c.y)) / d
                if min(l1, l2, 1 - l1 - l2) < 0.02:
                    continue
                o = owner[yy, xx]
                if o == -1:
                    owner[yy, xx] = isl
                elif o != isl:
                    clash += 1
    return clash


def build(lod, mats):
    mb = MB()
    build_haft(mb, lod, 0)
    build_head(mb, lod, 1 if len(mats) > 1 else 0)
    name = "AxeHigh" if lod == "hi" else (NAME if lod == 0 else "%s_LOD%d" % (NAME, lod))
    return make_object(name, mb, mats)


def hulls():
    """Two convex hulls: the haft (16 points along its curve) and the head outline."""
    obs = []
    pts_haft = []
    for z in np.linspace(Z0, EYE_BOT, 6):
        ry, rx, cy = float(_ry(z)), float(_rx(z)), haft_y(z)
        for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            pts_haft.append((sx * rx, cy + sy * ry, z))
    pts_head = []
    off = np.array([HEAD_Y, ZC])
    for a, b in ((0, 0), (0, 1), (A_EYE, 0), (A_EYE, 1), (0.7, 0), (0.7, 1), (1, 0), (1, 0.5), (1, 1)):
        y, z = head_yz(a, b) + off
        t = head_t(a, b)
        for sx in (1, -1):
            pts_head.append((sx * max(t, 0.4) / 2, y, z))
    pts_head += [(0, HEAD_Y, Z1), (1.1, HEAD_Y, Z1), (-1.1, HEAD_Y, Z1)]
    for i, pts in enumerate((pts_haft, pts_head)):
        bm = bmesh.new()
        vs = [bm.verts.new((p[0] * CM, -p[1] * CM, p[2] * CM)) for p in pts]
        bmesh.ops.convex_hull(bm, input=vs)
        for v in [v for v in bm.verts if not v.link_faces]:
            bm.verts.remove(v)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("UCX_%s_%02d" % (NAME, i))
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        outward(ob)
        obs.append(ob)
    return obs


# ----------------------------------------------------------------------------------------------- bake shaders
def _n(nt, typ, x, y, **kw):
    n = nt.nodes.new(typ)
    n.location = (x, y)
    for k, v in kw.items():
        if k.startswith("in_"):
            n.inputs[k[3:].replace("_", " ")].default_value = v
        else:
            setattr(n, k, v)
    return n


class Sh:
    """Small helper for building node graphs: math on sockets."""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.x = -1600
        self.y = 600

    def node(self, typ, **kw):
        self.y -= 40
        return _n(self.nt, typ, self.x, self.y, **kw)

    def link(self, a, b):
        self.nt.links.new(a, b)

    def attr(self, name, kind="Fac"):
        n = self.node("ShaderNodeAttribute", attribute_name=name)
        return n.outputs["Vector" if kind == "Vector" else "Fac"]

    def math(self, op, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def vmath(self, op, a, b=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (tuple, list)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0] if op not in ("LENGTH", "DOT_PRODUCT") else n.outputs[1]

    def sep(self, v):
        n = self.node("ShaderNodeSeparateXYZ")
        self.link(v, n.inputs[0])
        return n.outputs

    def comb(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.55, dim="3D", w=None):
        n = self.node("ShaderNodeTexNoise", noise_dimensions=dim)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        if vec is not None:
            self.link(vec, n.inputs["Vector"])
        return n.outputs["Fac"]

    def voronoi(self, vec, scale, feature="F1", rand=1.0):
        n = self.node("ShaderNodeTexVoronoi", feature=feature)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        self.link(vec, n.inputs["Vector"])
        return n.outputs["Distance"]

    def mix(self, fac, a, b):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
        for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (tuple, list)):
                sock.default_value = tuple(v) + ((1.0,) if len(v) == 3 else ())
            elif isinstance(v, (int, float)):
                sock.default_value = v
            else:
                self.link(v, sock)
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.node("ShaderNodeMix", data_type="FLOAT")
        for sock, v in ((n.inputs[0], fac), (n.inputs[2], a), (n.inputs[3], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            else:
                self.link(v, sock)
        return n.outputs[0]

    def smooth(self, v, e0, e1):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.link(v, n.inputs["Value"])
        n.inputs["From Min"].default_value = e0
        n.inputs["From Max"].default_value = e1
        return n.outputs["Result"]


def bake_material(name, kind):
    """Procedural source material. Outputs (by group of sockets) colour, roughness, metallic, height."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    s = Sh(m)
    out = _n(nt, "ShaderNodeOutputMaterial", 600, 0)
    bsdf = _n(nt, "ShaderNodeBsdfPrincipled", 300, 0)
    emit = _n(nt, "ShaderNodeEmission", 300, -400)
    bump = _n(nt, "ShaderNodeBump", 0, -300)
    s.link(bump.outputs[0], bsdf.inputs["Normal"])
    s.link(bsdf.outputs[0], out.inputs["Surface"])
    g = s.attr("grain", "Vector")
    gx, gy, gz = s.sep(g)

    if kind == "wood":
        # ------------------------------------------------------------------ oiled hickory
        geo = s.node("ShaderNodeNewGeometry")
        nz = s.sep(geo.outputs["True Normal"])[2]
        iscap = s.smooth(s.math("ABSOLUTE", nz), 0.82, 0.95)
        cap = s.math("ADD", iscap, s.math("MULTIPLY", iscap, s.smooth(nz, 0.0, 0.1)))  # 1 = butt, 2 = top
        grip = s.attr("grip")
        # growth rings around a pith off to one side: long flame figure on the faces, arcs on the end grain
        warp = s.math("MULTIPLY", s.noise(s.comb(s.math("MULTIPLY", gx, 0.4), s.math("MULTIPLY", gy, 0.4),
                                                    s.math("MULTIPLY", gz, 0.045)), 1.0, 3.0, 0.5), 2.4)
        px = s.math("SUBTRACT", gx, -0.7)
        py = s.math("SUBTRACT", gy, -5.5)
        dist = s.math("SQRT", s.math("ADD", s.math("MULTIPLY", px, px), s.math("MULTIPLY", py, py)))
        d = s.math("ADD", dist, warp)
        rings = s.math("FRACT", s.math("MULTIPLY", d, 1.7))
        ringvar = s.noise(s.comb(s.math("MULTIPLY", d, 0.9), s.math("MULTIPLY", gz, 0.03), 0.0), 1.0, 2.0, 0.5)
        late = s.math("MULTIPLY", s.smooth(rings, 0.58, 0.9),                  # dark latewood band, uneven
                      s.math("ADD", 0.35, s.math("MULTIPLY", ringvar, 0.9)), True)
        fiber = s.noise(s.comb(s.math("MULTIPLY", gx, 28.0), s.math("MULTIPLY", gy, 28.0), s.math("MULTIPLY", gz, 0.5)), 1.0, 8.0, 0.7)
        # fine pores and streaks (stretched along the haft)
        streak_v = s.comb(s.math("MULTIPLY", gx, 9.0), s.math("MULTIPLY", gy, 9.0), s.math("MULTIPLY", gz, 0.35))
        streak = s.noise(streak_v, 1.0, 6.0, 0.6)
        pores = s.smooth(s.noise(s.comb(s.math("MULTIPLY", gx, 40.0), s.math("MULTIPLY", gy, 40.0),
                                        s.math("MULTIPLY", gz, 1.6)), 1.0, 2.0, 0.5), 0.62, 0.72)
        # broad colour drift, hand polish/grime at the grip (the butt end) and below the head
        drift = s.noise(s.comb(gx, gy, s.math("MULTIPLY", gz, 0.08)), 0.8, 2.0, 0.5)
        handwear = s.math("MULTIPLY", s.smooth(grip, -27.5, -24.0), s.math("SUBTRACT", 1.0, s.smooth(grip, -10.0, -4.0)))
        headgrime = s.smooth(grip, 15.0, 19.4)
        c_early = (0.215, 0.10, 0.038)
        c_late = (0.105, 0.043, 0.014)
        col = s.mix(late, c_early, c_late)
        col = s.mix(s.math("MULTIPLY", s.math("SUBTRACT", streak, 0.45), 0.9, True), col, (0.13, 0.058, 0.018))
        col = s.mix(s.math("MULTIPLY", drift, 0.35), col, (0.27, 0.135, 0.05))
        col = s.mix(s.math("MULTIPLY", pores, 0.45), col, (0.12, 0.05, 0.015))
        col = s.mix(s.math("MULTIPLY", s.math("SUBTRACT", fiber, 0.5), 2.2, True), col, (0.10, 0.042, 0.013))
        col = s.mix(s.math("MULTIPLY", s.math("SUBTRACT", 0.5, fiber), 1.6, True), col, (0.25, 0.125, 0.05))
        col = s.mix(s.math("MULTIPLY", handwear, 0.45), col, (0.25, 0.12, 0.045))
        col = s.mix(s.math("MULTIPLY", headgrime, 0.55), col, (0.13, 0.065, 0.03))
        # end grain: darker, the rings read as arcs; top end has the wedge slot
        endc = s.mix(late, (0.20, 0.10, 0.04), (0.08, 0.035, 0.012))
        wedge = s.math("MULTIPLY", s.smooth(cap, 1.5, 2.0), s.math("SUBTRACT", 1.0, s.smooth(s.math("ABSOLUTE", gx), 0.08, 0.16)))
        endc = s.mix(wedge, endc, (0.05, 0.03, 0.015))
        col = s.mix(s.smooth(cap, 0.2, 0.8), col, endc)
        # small dents / scuffs
        dents = s.smooth(s.voronoi(s.comb(gx, gy, s.math("MULTIPLY", gz, 0.5)), 1.3), 0.0, 0.12)
        rough = s.math("ADD", 0.58, s.math("MULTIPLY", late, 0.08))
        rough = s.mixf(handwear, rough, 0.46)
        rough = s.mixf(s.smooth(cap, 0.2, 0.8), rough, 0.8)
        metal = s.math("MULTIPLY", late, 0.0)
        height = s.math("ADD", s.math("MULTIPLY", late, 0.25), s.math("MULTIPLY", pores, -0.35))
        height = s.math("ADD", height, s.math("MULTIPLY", fiber, 0.25))
        height = s.math("ADD", height, s.math("MULTIPLY", s.math("SUBTRACT", dents, 1.0), 0.5))
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.0004
    else:
        # ------------------------------------------------------------------ forged iron
        rim = s.attr("rim")
        edge = s.attr("edge")
        pos = s.comb(gx, gy, gz)
        big = s.noise(pos, 0.35, 3.0, 0.55)
        mid = s.noise(pos, 1.6, 5.0, 0.6)
        fine = s.noise(pos, 9.0, 4.0, 0.6)
        # hammer dents: soft voronoi cells
        ham = s.voronoi(pos, 0.9, "SMOOTH_F1")
        ham_h = s.smooth(ham, 0.0, 0.55)
        # pits (rust collects there)
        pit_n = s.noise(pos, 4.0, 3.0, 0.5)
        pits = s.math("MULTIPLY", s.smooth(pit_n, 0.64, 0.74), s.smooth(big, 0.42, 0.62))   # pitting in patches
        rustp = s.math("MULTIPLY", s.smooth(big, 0.50, 0.68), s.smooth(mid, 0.40, 0.66))
        rust = s.math("MAXIMUM", s.math("MULTIPLY", pits, 0.8), s.math("MULTIPLY", rustp, 0.55))
        scuff_n = s.noise(s.comb(s.math("MULTIPLY", gx, 1.0), s.math("MULTIPLY", gy, 1.2), s.math("MULTIPLY", gz, 7.0)), 1.0, 6.0, 0.65)
        scuff = s.math("MULTIPLY", s.smooth(scuff_n, 0.60, 0.70), s.smooth(mid, 0.35, 0.6))
        # worn rims: bare iron where hands and wood rub
        wear = s.math("MULTIPLY", s.math("SUBTRACT", 1.0, s.smooth(rim, 0.0, 0.07)),
                      s.math("MULTIPLY", s.smooth(mid, 0.48, 0.66), 0.8))
        # honed edge band with a ragged border
        band_w = s.math("ADD", 1.1, s.math("MULTIPLY", s.math("SUBTRACT", mid, 0.5), 0.8))
        hone = s.math("SUBTRACT", 1.0, s.smooth(s.math("DIVIDE", edge, band_w), 0.75, 1.0))
        scale_c = s.mix(s.smooth(big, 0.25, 0.75), (0.026, 0.026, 0.027), (0.080, 0.076, 0.071))
        scale_c = s.mix(s.math("MULTIPLY", s.smooth(mid, 0.35, 0.65), 0.6), scale_c, (0.045, 0.043, 0.042))
        scale_c = s.mix(s.math("MULTIPLY", fine, 0.25), scale_c, (0.10, 0.095, 0.09))
        col = s.mix(s.math("MULTIPLY", s.math("SUBTRACT", 1.0, ham_h), 0.35), scale_c, (0.030, 0.029, 0.028))
        col = s.mix(s.math("MULTIPLY", scuff, 0.55), col, (0.15, 0.145, 0.14))
        col = s.mix(wear, col, (0.20, 0.19, 0.18))
        rust_c = s.mix(s.smooth(fine, 0.35, 0.65), (0.075, 0.035, 0.016), (0.15, 0.065, 0.026))
        col = s.mix(rust, col, rust_c)
        steel = s.mix(s.noise(s.comb(s.math("MULTIPLY", gx, 2.0), s.math("MULTIPLY", gy, 30.0), s.math("MULTIPLY", gz, 2.0)), 1.0, 3.0, 0.5),
                      (0.30, 0.295, 0.29), (0.42, 0.41, 0.40))
        col = s.mix(hone, col, steel)
        col = s.mix(s.math("MULTIPLY", hone, s.math("MULTIPLY", pits, 0.5)), col, (0.15, 0.07, 0.03))
        rough = s.mixf(s.smooth(big, 0.3, 0.7), 0.72, 0.82)
        rough = s.mixf(wear, rough, 0.5)
        rough = s.mixf(scuff, rough, 0.55)
        rough = s.mixf(rust, rough, 0.92)
        rough = s.mixf(hone, rough, s.math("ADD", 0.34, s.math("MULTIPLY", fine, 0.12)))
        metal = s.mixf(s.math("MAXIMUM", wear, scuff), 0.55, 1.0)
        metal = s.mixf(rust, metal, 0.05)
        metal = s.mixf(hone, metal, 1.0)
        height = s.math("ADD", s.math("MULTIPLY", ham_h, 1.0), s.math("MULTIPLY", pits, -0.6))
        height = s.math("ADD", height, s.math("MULTIPLY", big, 0.8))
        height = s.math("ADD", height, s.math("MULTIPLY", fine, 0.12))
        height = s.mixf(hone, height, s.math("MULTIPLY", height, 0.3))
        bump.inputs["Strength"].default_value = 0.8
        bump.inputs["Distance"].default_value = 0.0007

    s.link(height, bump.inputs["Height"])
    s.link(col, bsdf.inputs["Base Color"])
    s.link(rough, bsdf.inputs["Roughness"])
    s.link(metal, bsdf.inputs["Metallic"])
    m["sock_col"] = 0
    # remember the sockets so bake passes can route them to the emission shader
    m["_col"], m["_rough"], m["_metal"] = col.node.name, rough.node.name, metal.node.name
    m["_col_i"] = list(col.node.outputs).index(col)
    m["_rough_i"] = list(rough.node.outputs).index(rough)
    m["_metal_i"] = list(metal.node.outputs).index(metal)
    return m


def route(m, what):
    """Send colour / roughness / metallic to the emission shader (for EMIT bakes) or restore the BSDF."""
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    emit = next(n for n in nt.nodes if n.type == "EMISSION")
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if what == "bsdf":
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
        return
    node = nt.nodes[m["_" + what]]
    sock = node.outputs[m["_%s_i" % what]]
    for l in list(emit.inputs["Color"].links):
        nt.links.remove(l)
    if what == "col":
        nt.links.new(sock, emit.inputs["Color"])
    else:
        c = nt.nodes.get("_tocol") or nt.nodes.new("ShaderNodeCombineColor")
        c.name = "_tocol"
        for i in range(3):
            for l in list(c.inputs[i].links):
                nt.links.remove(l)
            nt.links.new(sock, c.inputs[i])
        nt.links.new(c.outputs[0], emit.inputs["Color"])
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs[0], out.inputs["Surface"])


def target_material(img):
    m = bpy.data.materials.new("MI_RoanokeAxe_bake")
    m.use_nodes = True
    nt = m.node_tree
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img
    nt.nodes.active = tn
    return m, tn


def bake(low, highs, kind, img, samples, extr=0.0035, dist=0.009):
    sc = bpy.context.scene
    sc.cycles.samples = samples
    bpy.ops.object.select_all(action="DESELECT")
    for h in highs:
        h.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    low.active_material.node_tree.nodes.active.image = img
    b = sc.render.bake
    b.use_selected_to_active = True
    b.cage_extrusion = extr
    b.max_ray_distance = dist
    b.margin = 10
    b.margin_type = "EXTEND"
    b.use_clear = True
    b.normal_space = "TANGENT"
    bpy.ops.object.bake(type=kind)


def main():
    os.makedirs(OUT_FBX, exist_ok=True)
    os.makedirs(OUT_TEX, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.world = bpy.data.worlds.new("W")
    sc.world.light_settings.distance = 0.025     # AO reach 2.5 cm

    report = {}
    # ---------------------------------------------------------------- game meshes
    placeholder = bpy.data.materials.new("MI_RoanokeAxe")
    lods = {}
    for lod in (0, 1, 2):
        ob = build(lod, [placeholder])
        tris = triangulate(ob)
        set_sharp(ob, 35.0)
        rep = json.loads(ob["outward_report"])
        flipped, parts = outward(ob)                  # re-check after triangulation
        clash = lightmap_uv(ob)
        lods[lod] = ob
        report["LOD%d" % lod] = dict(tris=tris, parts=[dict(faces=p[0], volume_cm3=round(p[1], 1)) for p in parts],
                                     faces_flipped_when_recalculated=flipped, lightmap_overlap_texels=clash)
        print("LOD%d %d tris, parts %s, flipped %d, lightmap overlaps %d" % (lod, tris, parts, flipped, clash))
    assert report["LOD0"]["tris"] <= 1200 and report["LOD1"]["tris"] <= 600 and report["LOD2"]["tris"] <= 240
    ucx = hulls()
    report["collision"] = [dict(name=o.name, verts=len(o.data.vertices), tris=sum(len(p.vertices) - 2 for p in o.data.polygons))
                           for o in ucx]

    # ---------------------------------------------------------------- bake sources
    wood, iron = bake_material("Hickory", "wood"), bake_material("Iron", "iron")
    hi = build("hi", [wood, iron])
    bev = hi.modifiers.new("bevel", "BEVEL")
    bev.width = 0.0022
    bev.segments = 3
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(50)
    bev.use_clamp_overlap = True
    bev.harden_normals = False
    report["bake_source_tris"] = sum(len(p.vertices) - 2 for p in hi.data.polygons)

    low = lods[0]
    imgs = {}
    for key, cs in (("col", "sRGB"), ("rough", "Non-Color"), ("metal", "Non-Color"), ("ao", "Non-Color"), ("n", "Non-Color")):
        im = bpy.data.images.new("bake_" + key, TEX, TEX, alpha=False, float_buffer=(key != "col"))
        im.colorspace_settings.name = cs
        imgs[key] = im
    tmat, tnode = target_material(imgs["col"])
    low.data.materials.clear()
    low.data.materials.append(tmat)
    # the game mesh must not shadow its own bake source
    for attr in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter", "visible_shadow"):
        setattr(low, attr, False)
    for o in list(lods.values())[1:] + ucx:
        o.hide_render = True

    for m in (wood, iron):
        route(m, "col")
    bake(low, [hi], "EMIT", imgs["col"], 16)
    for m in (wood, iron):
        route(m, "rough")
    bake(low, [hi], "EMIT", imgs["rough"], 16)
    for m in (wood, iron):
        route(m, "metal")
    bake(low, [hi], "EMIT", imgs["metal"], 16)
    for m in (wood, iron):
        route(m, "bsdf")
    bake(low, [hi], "NORMAL", imgs["n"], 16)
    bake(low, [hi], "AO", imgs["ao"], 128)

    def arr(im):
        a = np.array(im.pixels[:], dtype=np.float32).reshape(TEX, TEX, 4)
        return a

    # save BaseColor (sRGB) and Normal straight from Blender, pack ORM with numpy
    for key, fn in (("col", "T_RoanokeAxe_BC.png"), ("n", "T_RoanokeAxe_N.png")):
        im = imgs[key]
        if key == "n":
            out = bpy.data.images.new("save_n", TEX, TEX, alpha=False)
            out.colorspace_settings.name = "Non-Color"
            out.pixels[:] = im.pixels[:]
            im = out
        im.filepath_raw = os.path.join(OUT_TEX, fn)
        im.file_format = "PNG"
        im.save()
    ao, rgh, mtl = arr(imgs["ao"]), arr(imgs["rough"]), arr(imgs["metal"])
    ao_c = np.clip(0.25 + 0.75 * ao[..., 0], 0, 1)          # keep AO gentle: UE applies it to indirect light only
    orm = np.stack([ao_c, np.clip(rgh[..., 0], 0, 1), np.clip(mtl[..., 0], 0, 1), np.ones_like(ao_c)], -1)
    oim = bpy.data.images.new("save_orm", TEX, TEX, alpha=False)
    oim.colorspace_settings.name = "Non-Color"
    oim.pixels[:] = orm.ravel()
    oim.filepath_raw = os.path.join(OUT_TEX, "T_RoanokeAxe_ORM.png")
    oim.file_format = "PNG"
    oim.save()

    # ---------------------------------------------------------------- export
    bpy.data.objects.remove(hi, do_unlink=True)
    for o in lods.values():
        o.data.materials.clear()
        o.data.materials.append(placeholder)
    for lod, ob in lods.items():
        sel = [ob] + (ucx if lod == 0 else [])
        bpy.ops.object.select_all(action="DESELECT")
        for o in sel:
            o.select_set(True)
        bpy.context.view_layer.objects.active = ob
        path = os.path.join(OUT_FBX, ob.name + ".fbx")
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                                 use_mesh_modifiers=False, add_leaf_bones=False, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Y", axis_up="Z",
                                 use_custom_props=False, use_tspace=True)
    report["frame"] = "UE cm: haft along +Z, bit toward +Y, origin at the middle of the 55 cm; butt Z -27.5, top Z +27.5"
    report["head_centre_ue"] = [0.0, round(HEAD_Y, 2), round(ZC, 2)]
    report["edge_centre_ue"] = [0.0, round(HEAD_Y + float(head_yz(1, 0.5)[0]), 2), round(ZC + float(head_yz(1, 0.5)[1]), 2)]
    report["grip_ue"] = [0.0, round(haft_y(-20.0), 2), -20.0]
    report["texel_density_px_per_cm"] = dict(head=round(K_HEAD * TEX, 1), haft_along=round((HAFT_U[1] - HAFT_U[0]) * TEX / 55, 1))
    with open(os.path.join(OUT_FBX, "axe_meta.json"), "w") as f:
        json.dump(report, f, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join("/tmp", "axe_bake.blend") if len(sys.argv) < 2 else sys.argv[1])
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
