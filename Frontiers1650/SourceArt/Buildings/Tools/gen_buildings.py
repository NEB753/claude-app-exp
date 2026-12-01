"""
Frontiers: 1650 colonial buildings, modelled procedurally in Blender (bpy 5.x) from neb's reference sheets
(Ref/neb_building_reference_sheet.png, Ref/neb_colonial_texture_atlas_ref.png).

Every building is ONE mesh with ONE material slot (M_Buildings -> MI_Buildings_Atlas, the trim-sheet atlas from
gen_building_atlas.py), so each costs one draw call (+ its shadow pass). UV0 = atlas (world-scale trim mapping,
256 px/m on the 4096 atlas), UV1 = non-overlapping lightmap layout. LOD0-2, UCX collision, sockets.
Doors are separate meshes with their pivot on the hinge, for AConstrainedInteractable (SOCKET_DoorHinge marks the spot).

  python gen_buildings.py                 # all
  python gen_buildings.py SmallHouse Tent # some
  options: --no-preview, --no-fbx

Historical notes (see HISTORICAL_REFERENCES.md): English houses here are earthfast timber frames with clapboard or
wattle-and-daub walls, thatch or riven-shingle roofs and fieldstone chimneys. No log cabins (horizontal log building
in the 1650s belongs to New Sweden on the Delaware, not English settlers). Glass was scarce: small leaded casements or
shutters only.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import building_atlas_layout as L  # noqa: E402

FBX = os.path.join(ROOT, "FBX")
PREV = os.path.join(ROOT, "Previews")
TEX = os.path.join(ROOT, "Textures")
AW = L.ATLAS_WORLD_M
SH = L.STRIP_WORLD_M
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
LOD = 0          # current LOD while building (0 full, 1 reduced, 2 shell)


# ============================================================================================ mesh building

class MB:
    def __init__(self):
        self.verts, self.faces, self.uv0, self.nrm, self.lm = [], [], [], [], []
        self.hulls = []          # collision: list of point lists (convex)
        self.sockets = {}        # name -> (location, rotation_z)
        self.tris = 0

    def face(self, pts, uvs, nrms, lm):
        b = len(self.verts)
        self.verts.extend(pts)
        self.faces.append(tuple(range(b, b + len(pts))))
        self.uv0.append(list(uvs))
        self.nrm.append(list(nrms))
        self.lm.append(list(lm))
        self.tris += len(pts) - 2


M = None   # current builder


def _clip(poly, s_of, lo, hi):
    """Clip polygon (list of Vector) to lo <= s <= hi (s = s_of(p)); Sutherland-Hodgman on two planes."""
    def clip_side(pts, keep):
        out = []
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            ka, kb = keep(a), keep(b)
            if ka:
                out.append(a)
            if ka != kb:
                sa, sb = s_of(a), s_of(b)
                lim = lo if (sa < lo) != (sb < lo) and (keep is k_lo) else hi
                t = (lim - sa) / (sb - sa)
                out.append(a + (b - a) * t)
        return out
    k_lo = lambda p: s_of(p) >= lo - 1e-6  # noqa: E731
    k_hi = lambda p: s_of(p) <= hi + 1e-6  # noqa: E731
    p = clip_side(poly, k_lo)
    if len(p) >= 3:
        p = clip_side(p, k_hi)
    return p if len(p) >= 3 else []


def planar(pts, tU, tV, strip, u_off=0.0, v_off=0.0, nrm=None):
    """Planar polygon mapped onto a trim strip at world scale. tU x tV must point out of the face.
    Polygons taller than a strip (1.5 m along tV) are split into bands so the strip repeats without stretching."""
    tU, tV = tU.normalized(), tV.normalized()
    n = (nrm or tU.cross(tV)).normalized()
    # winding: CCW seen from n
    area = 0.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        area += a.dot(tU) * b.dot(tV) - b.dot(tU) * a.dot(tV)
    if area < 0:
        pts = list(reversed(pts))
    vb, vt = L.strip_v(strip)
    s_of = lambda p: p.dot(tV) + v_off  # noqa: E731
    smin = min(s_of(p) for p in pts)
    smax = max(s_of(p) for p in pts)
    k0, k1 = math.floor(smin / SH + 1e-6), math.ceil(smax / SH - 1e-6)
    for k in range(k0, max(k1, k0 + 1)):
        band = _clip(pts, s_of, k * SH, (k + 1) * SH) if (k1 - k0) > 1 else list(pts)
        if not band:
            continue
        uvs = [((p.dot(tU) + u_off) / AW, vb + (s_of(p) - k * SH) / SH * (vt - vb)) for p in band]
        lm = [(p.dot(tU), p.dot(tV)) for p in band]
        M.face(band, uvs, [n] * len(band), lm)


def cell_planar(pts, tU, tV, cell, origin, su, sv, span=1, nrm=None):
    """Planar polygon mapped onto a bottom-row cell, stretched: su x sv metres -> whole cell."""
    tU, tV = tU.normalized(), tV.normalized()
    n = (nrm or tU.cross(tV)).normalized()
    area = 0.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        area += a.dot(tU) * b.dot(tV) - b.dot(tU) * a.dot(tV)
    if area < 0:
        pts = list(reversed(pts))
    u0, v0, u1, v1 = L.cell_uv(cell, span=span)
    uvs = [(u0 + min(max((p - origin).dot(tU) / su, 0), 1) * (u1 - u0),
            v0 + min(max((p - origin).dot(tV) / sv, 0), 1) * (v1 - v0)) for p in pts]
    M.face(pts, uvs, [n] * len(pts), [(p.dot(tU), p.dot(tV)) for p in pts])


def rect(o, tU, tV, w, h, strip, **kw):
    planar([o, o + tU * w, o + tU * w + tV * h, o + tV * h], tU, tV, strip, **kw)


def frame_of(a):
    a = a.normalized()
    hint = X if abs(a.dot(Z)) > 0.9 else Z
    b = a.cross(hint).normalized()
    c = a.cross(b).normalized()      # (b, c, a) right-handed, so rings run counter-clockwise about a
    return a, b, c


def beam(p0, p1, w, h, strip="timber", grain="U", ends="endgrain", up=None, hull=False):
    """Rectangular member from p0 to p1 (centre line), w across (b), h across (c). Grain along its length."""
    a = (p1 - p0)
    ln = a.length
    a = a.normalized()
    if up is not None:
        c = (up - a * up.dot(a)).normalized()
        b = a.cross(c).normalized()
        c = b.cross(a).normalized()
    else:
        a, b, c = frame_of(a)
    hw, hh = w / 2, h / 2
    corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    ring0 = [p0 + b * x + c * y for x, y in corners]
    ring1 = [p1 + b * x + c * y for x, y in corners]
    off = random.random() * AW
    for i in range(4):
        j = (i + 1) % 4
        q = [ring0[i], ring0[j], ring1[j], ring1[i]]
        mid = (ring0[i] + ring0[j]) * 0.5 - p0
        outward = (mid - a * mid.dot(a)).normalized()
        if grain == "U":
            tU, tV = a, outward.cross(a)
        else:
            tV, tU = a, a.cross(outward)
        planar(q, tU, tV, strip, u_off=off, v_off=off * 0.37)
    if ends and LOD < 2:
        for ring, sgn, p in ((ring0, -1, p0), (ring1, 1, p1)):
            n = a * sgn
            tU = b if sgn > 0 else -b
            tV = n.cross(tU)
            o = p - tU * hw - tV * hh
            if ends == "endgrain":
                cell_planar(list(ring), tU, tV, "endgrain", o, w, h, nrm=n)
            else:
                planar(list(ring), tU, tV, ends, nrm=n)
    if hull:
        M.hulls.append(ring0 + ring1)


def box(center, size, strip="timber", top=None, rotz=0.0, hull=True, grain_u_axis=None, skip=()):
    """Axis-aligned (then rotated about Z) box; side faces map the strip with V up, top/bottom map `top` strip.
    skip: side faces to leave open, any of "-y", "+y", "-x", "+x", "bottom" (local axes before rotz)."""
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    cr, sr = math.cos(rotz), math.sin(rotz)
    ax = Vector((cr, sr, 0))
    ay = Vector((-sr, cr, 0))
    c = Vector(center)

    def P(i, j, k):
        return c + ax * (i * sx) + ay * (j * sy) + Z * (k * sz)
    # sides: normal, tU
    for key, tU, quad in (("-y", ax, [P(-1, -1, -1), P(1, -1, -1), P(1, -1, 1), P(-1, -1, 1)]),
                          ("+y", -ax, [P(1, 1, -1), P(-1, 1, -1), P(-1, 1, 1), P(1, 1, 1)]),
                          ("-x", -ay, [P(-1, 1, -1), P(-1, -1, -1), P(-1, -1, 1), P(-1, 1, 1)]),
                          ("+x", ay, [P(1, -1, -1), P(1, 1, -1), P(1, 1, 1), P(1, -1, 1)])):
        if key not in skip:
            planar(quad, tU, Z, strip)
    t = top or strip
    planar([P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1)], ax, ay, t)
    if LOD < 2 and "bottom" not in skip:
        planar([P(-1, 1, -1), P(1, 1, -1), P(1, -1, -1), P(-1, -1, -1)], ax, -ay, t)
    if hull:
        M.hulls.append([P(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)])


def cyl(p0, p1, r, sides, strip="bark", cap0=None, cap1="endgrain", point=0.0, r1=None, hull=False, u_off=None):
    """Round member (log, pole, pile). V wraps the circumference (<= 1.5 m), U runs along the length.
    cap: None | 'endgrain' (flat disc) ; point > 0 sharpens the p1 end into a cone of that length."""
    a = (p1 - p0)
    ln = a.length
    a, b, c = frame_of(a)
    r1 = r if r1 is None else r1
    vb, vt = L.strip_v(strip)
    circ = 2 * math.pi * max(r, r1)
    vspan = min(circ / SH, 1.0) * (vt - vb)
    off = random.random() * AW if u_off is None else u_off
    dirs = [b * math.cos(2 * math.pi * i / sides) + c * math.sin(2 * math.pi * i / sides) for i in range(sides + 1)]
    slope = (r - r1) / max(ln, 1e-6)
    for i in range(sides):
        d0, d1 = dirs[i], dirs[i + 1]
        q = [p0 + d0 * r, p0 + d1 * r, p1 + d1 * r1, p1 + d0 * r1]
        n0 = (d0 + a * slope).normalized()
        n1 = (d1 + a * slope).normalized()
        uvs = [(off / AW, vb + vspan * i / sides), (off / AW, vb + vspan * (i + 1) / sides),
               ((off + ln) / AW, vb + vspan * (i + 1) / sides), ((off + ln) / AW, vb + vspan * i / sides)]
        M.face(q, uvs, [n0, n1, n1, n0], [(0, 2 * math.pi * r * i / sides), (0, 2 * math.pi * r * (i + 1) / sides),
                                          (ln, 2 * math.pi * r * (i + 1) / sides), (ln, 2 * math.pi * r * i / sides)])
    u0, v0, u1, v1 = L.cell_uv("endgrain")
    cu, cv, hu, hv = (u0 + u1) / 2, (v0 + v1) / 2, (u1 - u0) / 2, (v1 - v0) / 2
    if point > 0:
        apex = p1 + a * point
        for i in range(sides):
            d0, d1 = dirs[i], dirs[i + 1]
            tri = [p1 + d0 * r1, p1 + d1 * r1, apex]
            fn = (d1 * r1 - d0 * r1).cross(apex - (p1 + d0 * r1)).normalized()
            uvs = [(cu + hu * math.cos(2 * math.pi * i / sides), cv + hv * math.sin(2 * math.pi * i / sides)),
                   (cu + hu * math.cos(2 * math.pi * (i + 1) / sides), cv + hv * math.sin(2 * math.pi * (i + 1) / sides)),
                   (cu, cv)]
            M.face(tri, uvs, [fn] * 3, [(0, 0), (r1, 0), (r1 / 2, point)])
    for cap, p, rr, sgn in ((cap0, p0, r, -1), (None if point > 0 else cap1, p1, r1, 1)):
        if not cap or LOD >= 2:
            continue
        idx = range(sides) if sgn > 0 else range(sides - 1, -1, -1)
        pts = [p + dirs[i] * rr for i in idx]
        uvs = [(cu + hu * math.cos(2 * math.pi * i / sides), cv + hv * math.sin(2 * math.pi * i / sides)) for i in idx]
        M.face(pts, uvs, [a * sgn] * sides, [(math.cos(2 * math.pi * i / sides) * rr, math.sin(2 * math.pi * i / sides) * rr) for i in idx])
    if hull:
        M.hulls.append([p0 + d * r for d in dirs[:sides]] + [p1 + d * r1 for d in dirs[:sides]] + ([p1 + a * point] if point else []))


def sides_for(r):
    base = 8 if r > 0.12 else 6
    return max(4, base - 2 * LOD)


# ============================================================================================ building parts

def wall(o, tU, W, H, strip, openings=(), t=0.12, inner="vplanks", z0=-0.3, reveal="timber", hull=True):
    """Straight wall: outer face starts at o (bottom-left, outside), runs W along tU, H up from z0 (o.z is z0).
    The wall is thick t toward -n (n = tU x Z). openings: (x0, x1, y0, y1) in wall coords (y from z0)."""
    n = tU.cross(Z).normalized()
    xs = sorted(set([0.0, W] + [v for op in openings for v in op[:2]]))
    ys = sorted(set([0.0, H] + [v for op in openings for v in op[2:]]))
    inside = o - n * t
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cxm, cym = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if any(op[0] < cxm < op[1] and op[2] < cym < op[3] for op in openings):
                continue
            w, h = xs[i + 1] - xs[i], ys[j + 1] - ys[j]
            rect(o + tU * xs[i] + Z * ys[j], tU, Z, w, h, strip)
            if LOD < 2:
                rect(inside + tU * (xs[i] + w) + Z * ys[j], -tU, Z, w, h, inner)
    if LOD < 2:
        for x0, x1, y0, y1 in openings:
            a = o + tU * x0 + Z * y0
            # reveals: left, right, top, (sill)
            rect(a, -n, Z, t, y1 - y0, reveal)                                          # left jamb faces +tU
            rect(o + tU * x1 + Z * y0 - n * t, n, Z, t, y1 - y0, reveal)                   # right jamb faces -tU
            planar([o + tU * x0 + Z * y1, o + tU * x1 + Z * y1, o + tU * x1 + Z * y1 - n * t, o + tU * x0 + Z * y1 - n * t],
                   tU, n, reveal, nrm=-Z)                                                  # head faces down
            if y0 > 0.05:
                planar([o + tU * x0 + Z * y0 - n * t, o + tU * x1 + Z * y0 - n * t, o + tU * x1 + Z * y0, o + tU * x0 + Z * y0],
                       tU, -n, reveal, nrm=Z)                                              # sill faces up
    if hull:
        # one convex piece per solid column between openings (so doors stay walk-through)
        cut = sorted(set([0.0, W] + [v for op in openings if op[2] < 0.5 for v in op[:2]]))
        for i in range(len(cut) - 1):
            cxm = (cut[i] + cut[i + 1]) / 2
            door = [op for op in openings if op[0] < cxm < op[1] and op[2] < 0.5]
            ylo = door[0][3] if door else 0.0
            a, b = o + tU * cut[i], o + tU * cut[i + 1]
            M.hulls.append([p + Z * y + dn for p in (a, b) for y in (ylo, H) for dn in (Vector(), -n * t)])


def gable(o, tU, W, base_h, ridge_h, strip, t=0.12, inner="vplanks", z0=-0.3):
    """Triangular gable on top of a wall (o = outer bottom-left of the wall at z0)."""
    n = tU.cross(Z).normalized()
    a = o + Z * base_h
    pts = [a, a + tU * W, a + tU * (W / 2) + Z * (ridge_h - base_h)]
    planar(pts, tU, Z, strip)
    if LOD < 2:
        planar([p - n * t for p in reversed(pts)], -tU, Z, inner)


def roof(W, D, eave_z, pitch, cover, oh_eave=0.45, oh_gable=0.3, thick=0.3, ridge=True, x_off=0.0, y_off=0.0, hull=True):
    """Gable roof over a W (x) by D (y) footprint centred at (x_off, y_off); ridge along X.
    cover: 'thatch' (thick, rounded ridge) or 'shingles' (thin, ridge boards)."""
    tp = math.tan(math.radians(pitch))
    half = D / 2 + oh_eave
    rise = (D / 2) * tp
    ridge_z = eave_z + rise
    eave_low = eave_z - oh_eave * tp
    x0, x1 = -W / 2 - oh_gable + x_off, W / 2 + oh_gable + x_off
    c, s = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    for side in (-1, 1):
        # top surface from eave (y = side*half) up to ridge (y = 0)
        e_y = y_off + side * half
        r_y = y_off
        up = Vector((0, -side * c, s))                  # up-slope direction
        nrm = Vector((0, side * s, c))
        tU = X if side < 0 else -X
        top = [Vector((x0, e_y, eave_low)), Vector((x1, e_y, eave_low)), Vector((x1, r_y, ridge_z)), Vector((x0, r_y, ridge_z))]
        # nudge the ridge line up by the thickness so the two slopes meet on top
        lift = thick / c * 0.5
        top = [p + nrm * (thick * 0.5) for p in top[:2]] + [top[2] + Z * lift, top[3] + Z * lift]
        planar(top, tU, up, cover)
        bot = [p - nrm * (thick * 0.5) for p in (top[0] - nrm * (thick * 0.5), top[1] - nrm * (thick * 0.5))]
        bot = [Vector((x0, e_y, eave_low)) - nrm * (thick * 0.5), Vector((x1, e_y, eave_low)) - nrm * (thick * 0.5),
               Vector((x1, r_y, ridge_z - lift)), Vector((x0, r_y, ridge_z - lift))]
        if LOD < 2:
            planar(list(reversed(bot)), -tU, up, "timber" if cover == "shingles" else cover)
            # eave edge (faces outward)
            en = Vector((0, side, 0))
            planar([bot[1], bot[0], top[0], top[1]], Z.cross(en), Z, cover, nrm=en)
            # verge edges (gable ends)
            for gx, gn in ((x0, -X), (x1, X)):
                ids = (0, 3) if gx == x0 else (1, 2)
                q = [bot[ids[0]], bot[ids[1]], top[ids[1]], top[ids[0]]]
                planar(q, Z.cross(gn), Z, cover, nrm=gn)
        if hull:
            M.hulls.append(top + bot)
    if ridge and LOD < 2:
        if cover == "thatch":
            cyl(Vector((x0 - 0.05, y_off, ridge_z + thick * 0.35)), Vector((x1 + 0.05, y_off, ridge_z + thick * 0.35)),
                thick * 0.75, sides_for(0.2), strip="thatch", cap0="endgrain", cap1="endgrain")
        else:
            for side in (-1, 1):
                p0 = Vector((x0, y_off + side * 0.06, ridge_z + thick * 0.9))
                p1 = Vector((x1, y_off + side * 0.06, ridge_z + thick * 0.9))
                beam(p0, p1, 0.03, 0.16, "timber", up=Vector((0, -side * 0.5, 1)))
    return ridge_z


def chimney_end(x_face, D_center_y, side, base_z, eave_z, ridge_z, w=1.5, d=0.85, stack=(0.85, 0.7), hearth=False):
    """Fieldstone chimney on a gable end: wide firebox up to the eave, tapered shoulder, stack above the ridge.
    hearth: the face toward the house is left open; firebox() lines the recess behind the wall opening."""
    xc = x_face + side * d / 2
    box((xc, D_center_y, (base_z + eave_z) / 2), (d, w, eave_z - base_z), "fieldstone", top="fieldstone",
        skip=(("+x" if side < 0 else "-x"),) if hearth else ())
    sw, sd = stack
    top_z = ridge_z + 0.8
    sh_z = eave_z + 0.7
    # shoulder: a short taper from firebox to stack
    xs = x_face + side * sd / 2
    box((xs, D_center_y, (eave_z + sh_z) / 2), (sd + 0.1, (w + sw) / 2, sh_z - eave_z), "fieldstone", top="fieldstone")
    box((xs, D_center_y, (sh_z + top_z) / 2), (sd, sw, top_z - sh_z), "fieldstone", top="fieldstone")
    # dark flue mouth on top
    if LOD < 2:
        cell_planar([Vector((xs - sd * 0.3, D_center_y - sw * 0.3, top_z + 0.005)), Vector((xs + sd * 0.3, D_center_y - sw * 0.3, top_z + 0.005)),
                     Vector((xs + sd * 0.3, D_center_y + sw * 0.3, top_z + 0.005)), Vector((xs - sd * 0.3, D_center_y + sw * 0.3, top_z + 0.005))],
                    X, Y, "hearth", Vector((xs - sd * 0.3, D_center_y - sw * 0.3, 0)), sd * 0.6, sw * 0.6)


def window(o, tU, x0, x1, y0, y1, t, kind="leaded"):
    """Fill a wall opening: inset leaded casement (cell) with a timber frame, or closed plank shutters."""
    if LOD >= 2:
        return
    n = tU.cross(Z).normalized()
    inset = t * 0.6
    a = o + tU * x0 + Z * y0 - n * inset
    w, h = x1 - x0, y1 - y0
    if kind == "leaded":
        cell_planar([a, a + tU * w, a + tU * w + Z * h, a + Z * h], tU, Z, "window", a, w, h)
    else:
        rect(a, tU, Z, w, h, "vplanks")
    if LOD == 0:
        fr = 0.05
        for p0, p1 in (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))):
            q0 = o + tU * p0[0] + Z * p0[1] + n * 0.015
            q1 = o + tU * p1[0] + Z * p1[1] + n * 0.015
            beam(q0, q1, fr, 0.04 if p0[1] == p1[1] else fr, "timber", up=n if p0[1] == p1[1] else None, ends=None)


def door_leaf(w, h, t=0.05, battens=True):
    """Plank door leaf, hinge edge at x = 0, opening toward +x, outside face at -y. Returns nothing (builds into M)."""
    box((w / 2, 0, h / 2), (w, t, h), "vplanks", top="timber", hull=True)
    if battens and LOD < 2:
        for zb in (0.25, h - 0.3):
            box((w / 2, t / 2 + 0.015, zb), (w - 0.08, 0.03, 0.14), "timber", hull=False)
        # diagonal brace
        p0 = Vector((0.1, t / 2 + 0.015, 0.33))
        p1 = Vector((w - 0.1, t / 2 + 0.015, h - 0.38))
        beam(p0, p1, 0.12, 0.03, "timber", up=Vector((0, 1, 0)), ends=None)
    if LOD == 0:
        for zb in (0.25, h - 0.3):       # strap hinges outside
            box((0.22, -t / 2 - 0.004, zb), (0.42, 0.008, 0.05), "timber", hull=False)
            cell_planar([Vector((0.01, -t / 2 - 0.009, zb - 0.025)), Vector((0.43, -t / 2 - 0.009, zb - 0.025)),
                         Vector((0.43, -t / 2 - 0.009, zb + 0.025)), Vector((0.01, -t / 2 - 0.009, zb + 0.025))],
                        X, Z, "iron", Vector((0.01, 0, zb - 0.025)), 0.42, 0.05, nrm=-Y)


# ============================================================================================ interiors
# Furnishing after period inventories of small English households (c. 1630-60): one main room ("hall") with the
# hearth for cooking and heat, a joined or trestle table with forms (benches), a stool, a bedstead with a straw or
# flock tick, a lidded chest for linen and valuables, casks for meal, beer or salt meat. Kept to plain boxes on the
# one atlas so a furnished house is still one mesh and one draw call. LOD0/1 only; LOD2 (far) stays a shell.

HEARTH_W, HEARTH_H, HEARTH_D = 1.1, 1.1, 0.6     # firebox mouth width/height and depth into the chimney (m)
CUTAWAY = False                                  # preview only: no roof, gables or loft, to look inside


def firebox(x_face, side, t):
    """Line the recess behind the hearth opening in a gable-end chimney and lay the hearthstone in front."""
    n = X * (-side)                                  # toward the room
    xb = x_face + side * HEARTH_D
    hw, zt = HEARTH_W / 2, HEARTH_H
    tU = Z.cross(n)
    back = [Vector((xb, -hw, 0.0)), Vector((xb, hw, 0.0)), Vector((xb, hw, zt)), Vector((xb, -hw, zt))]
    cell_planar(back, tU, Z, "iron", Vector((xb, 0, 0)) - tU * hw, HEARTH_W, zt)          # sooty fireback
    for sy in (-1, 1):
        sn = Y * (-sy)
        planar([Vector((xb, sy * hw, 0.0)), Vector((x_face, sy * hw, 0.0)), Vector((x_face, sy * hw, zt)),
                Vector((xb, sy * hw, zt))], Z.cross(sn), Z, "fieldstone")
    planar([Vector((xb, -hw, zt)), Vector((x_face, -hw, zt)), Vector((x_face, hw, zt)), Vector((xb, hw, zt))],
           X, -Y, "fieldstone")
    inner = x_face - side * t
    # hearthstone: cobbled floor in the firebox and a slab out into the room
    fl = [Vector((xb, -hw, 0.03)), Vector((inner - side * 0.55, -hw - 0.25, 0.03)),
          Vector((inner - side * 0.55, hw + 0.25, 0.03)), Vector((xb, hw, 0.03))]
    xs = [p.x for p in fl]
    cell_planar(fl, X, Y, "hearth", Vector((min(xs), -hw - 0.25, 0)), max(xs) - min(xs), HEARTH_W + 0.5, nrm=Z)
    # oak lintel over the mouth, proud of the wall
    beam(Vector((inner - side * 0.05, -hw - 0.22, zt + 0.1)), Vector((inner - side * 0.05, hw + 0.22, zt + 0.1)),
         0.1, 0.2, "timber", up=Z)
    if LOD == 0:
        xc = x_face + side * HEARTH_D * 0.45
        for dx, z in ((-0.09, 0.09), (0.09, 0.09), (0.0, 0.2)):
            cyl(Vector((xc + dx, -0.32, z)), Vector((xc + dx * 0.6, 0.3, z + 0.02)), 0.06, 5, "bark",
                cap0="endgrain", cap1="endgrain")
        # pot crane: iron arm on the side of the firebox
        beam(Vector((xc, hw - 0.03, 0.85)), Vector((xc, 0.0, 0.85)), 0.03, 0.03, "timber", ends=None)


def center_stack(top_z):
    """Central chimney mass on the ground floor with back-to-back fireboxes facing the hall (-x) and parlour (+x)."""
    sx, sy = 1.0, 0.8        # half sizes
    hw, zt, d = 0.55, HEARTH_H, 0.6
    spine = sx - d
    box((0, 0, (-0.3 + top_z) / 2), (2 * spine, 2 * sy, top_z + 0.3), "fieldstone", top="fieldstone", skip=("bottom",))
    for side in (-1, 1):
        xm = side * (spine + d / 2)
        for jy in (-1, 1):
            box((xm, jy * (hw + (sy - hw) / 2), (-0.3 + zt) / 2), (d, sy - hw, zt + 0.3), "fieldstone",
                top="fieldstone", skip=("bottom",))
        box((xm, 0, (zt + top_z) / 2), (d, 2 * sy, top_z - zt), "fieldstone", top="fieldstone")
        n = X * side
        tU = Z.cross(n)
        xb = side * spine
        xf = xb + side * 0.005       # just proud of the spine face
        cell_planar([Vector((xf, -hw, 0)), Vector((xf, hw, 0)), Vector((xf, hw, zt)), Vector((xf, -hw, zt))],
                    tU, Z, "iron", Vector((xf, 0, 0)) - tU * hw, 2 * hw, zt, nrm=n)
        x0, x1 = sorted((xb, side * (sx + 0.55)))
        cell_planar([Vector((x0, -hw - 0.2, 0.03)), Vector((x1, -hw - 0.2, 0.03)), Vector((x1, hw + 0.2, 0.03)),
                     Vector((x0, hw + 0.2, 0.03))], X, Y, "hearth", Vector((x0, -hw - 0.2, 0)), x1 - x0, 2 * hw + 0.4, nrm=Z)
        beam(Vector((side * (sx + 0.04), -hw - 0.2, zt + 0.1)), Vector((side * (sx + 0.04), hw + 0.2, zt + 0.1)),
             0.08, 0.2, "timber", up=Z)
        if LOD == 0:
            xc = side * (spine + d * 0.5)
            for dx, z in ((-0.08, 0.09), (0.08, 0.09)):
                cyl(Vector((xc + dx, -0.3, z)), Vector((xc + dx, 0.3, z)), 0.06, 5, "bark", cap0="endgrain")


class Room:
    """Interior bounds, the door's swing and the hearth; records each piece's footprint and checks the layout."""

    def __init__(self, W, D, t, door_x, door_w):
        self.x0, self.x1, self.y0, self.y1 = -W / 2 + t, W / 2 - t, -D / 2 + t, D / 2 - t
        self.hinge = (door_x - door_w / 2, -D / 2)
        self.swing = door_w + 0.1
        self.items = []

    def add(self, name, cx, cy, sx, sy):
        self.items.append((name, cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2))

    def check(self):
        if LOD != 0:
            return
        hx, hy = self.hinge
        for i, (nm, a0, a1, b0, b1) in enumerate(self.items):
            if a0 < self.x0 - 0.02 or a1 > self.x1 + 0.02 or b0 < self.y0 - 0.02 or b1 > self.y1 + 0.02:
                print("  !! %s pokes through a wall" % nm)
            px, py = min(max(hx, a0), a1), min(max(hy, b0), b1)
            if px >= hx - 0.01 and math.hypot(px - hx, py - hy) < self.swing:
                print("  !! %s is in the door swing" % nm)
            for nm2, c0, c1, d0, d1 in self.items[i + 1:]:
                if a0 < c1 - 0.01 and c0 < a1 - 0.01 and b0 < d1 - 0.01 and d0 < b1 - 0.01:
                    print("  !! %s overlaps %s" % (nm, nm2))


class Piece:
    """Local frame for a piece of furniture: origin on the floor, rot in quarter turns; +x is its length."""

    def __init__(self, room, name, cx, cy, rot, sx, sy, hull_h):
        self.o = Vector((cx, cy, 0.0))
        self.rot = math.radians(90 * rot)
        c, s_ = math.cos(self.rot), math.sin(self.rot)
        self.ax, self.ay = Vector((c, s_, 0)), Vector((-s_, c, 0))
        fx, fy = (sx, sy) if rot % 2 == 0 else (sy, sx)
        if room is not None:
            room.add(name, cx, cy, fx, fy)
        if hull_h:
            M.hulls.append([self.o + Vector((i * fx / 2, j * fy / 2, k)) for i in (-1, 1) for j in (-1, 1) for k in (0.0, hull_h)])

    def P(self, x, y, z):
        return self.o + self.ax * x + self.ay * y + Z * z

    def box(self, x, y, z, sx, sy, sz, strip="timber", top=None, skip=()):
        box(tuple(self.P(x, y, z)), (sx, sy, sz), strip, top=top, rotz=self.rot, hull=False, skip=skip)


def f_table(room, cx, cy, rot=0, ln=1.8, w=0.75):
    """Trestle table: plank board on two trestles with a foot and a stretcher."""
    p = Piece(room, "table", cx, cy, rot, ln, w, 0.76)
    p.box(0, 0, 0.745, ln, w, 0.05, "vplanks", top="vplanks", skip=("bottom",) if LOD else ())
    for sx in (-1, 1):
        x = sx * (ln / 2 - 0.3)
        p.box(x, 0, 0.36, 0.08, 0.12, 0.68, "timber", skip=("bottom",))
        p.box(x, 0, 0.035, 0.09, w - 0.1, 0.07, "timber", skip=("bottom",))
    if LOD == 0:
        p.box(0, 0, 0.32, ln - 0.68, 0.05, 0.08, "timber")


def f_bench(room, cx, cy, rot=0, ln=1.6):
    """Plank form (bench) on two slab ends."""
    p = Piece(room, "bench", cx, cy, rot, ln, 0.3, 0.45)
    p.box(0, 0, 0.43, ln, 0.28, 0.05, "vplanks", top="vplanks")
    for sx in (-1, 1):
        p.box(sx * (ln / 2 - 0.15), 0, 0.2, 0.05, 0.26, 0.4, "vplanks", skip=("bottom",))


def f_stool(room, cx, cy):
    p = Piece(room, "stool", cx, cy, 0, 0.36, 0.36, 0.48)
    p.box(0, 0, 0.46, 0.34, 0.34, 0.04, "vplanks", top="vplanks")
    for sx in (-1, 1):
        for sy in (-1, 1):
            if LOD == 0 or sx == sy:
                p.box(sx * 0.12, sy * 0.12, 0.22, 0.04, 0.04, 0.44, "timber", skip=("bottom",))


def f_bed(room, cx, cy, rot=0):
    """Low post bedstead with a canvas straw tick, bolster, wool coverlet and a headboard (head at +x)."""
    ln, w = 1.95, 1.3
    p = Piece(room, "bed", cx, cy, rot, ln, w, 0.62)
    for sx, h in ((-1, 0.6), (1, 1.0)):
        for sy in (-1, 1):
            p.box(sx * (ln / 2 - 0.04), sy * (w / 2 - 0.04), h / 2, 0.08, 0.08, h, "timber", skip=("bottom",))
    for sy in (-1, 1):
        p.box(0, sy * (w / 2 - 0.04), 0.33, ln - 0.16, 0.05, 0.18, "timber")
    p.box(-(ln / 2 - 0.04), 0, 0.33, 0.05, w - 0.16, 0.18, "timber")
    p.box(ln / 2 - 0.04, 0, 0.72, 0.04, w - 0.16, 0.56, "vplanks", top="timber")
    p.box(0, 0, 0.43, ln - 0.16, w - 0.16, 0.03, "vplanks", skip=("bottom",) if LOD else ())
    p.box(-0.02, 0, 0.51, ln - 0.22, w - 0.22, 0.13, "canvas", top="canvas", skip=("bottom",))
    p.box(-0.3, 0, 0.59, ln - 0.82, w - 0.16, 0.04, "daub", top="daub", skip=("bottom",))      # wool coverlet
    if LOD == 0:      # bolster
        p.box(ln / 2 - 0.27, 0, 0.64, 0.3, w - 0.3, 0.12, "canvas", top="canvas", skip=("bottom",))


def f_chest(room, cx, cy, rot=0):
    """Six-board chest with a lid and wrought-iron straps (front at local -y)."""
    p = Piece(room, "chest", cx, cy, rot, 0.95, 0.55, 0.52)
    p.box(0, 0, 0.235, 0.9, 0.5, 0.47, "vplanks", top="timber", skip=("bottom",))
    p.box(0, 0, 0.495, 0.95, 0.55, 0.05, "timber", top="timber")
    if LOD == 0:
        f = -0.252
        for x in (-0.3, 0.3):
            pts = [p.P(x - 0.025, f, 0.04), p.P(x + 0.025, f, 0.04), p.P(x + 0.025, f, 0.52), p.P(x - 0.025, f, 0.52)]
            cell_planar(pts, p.ax, Z, "iron", p.P(x - 0.025, f, 0.04), 0.05, 0.48, nrm=-p.ay)
        pts = [p.P(-0.04, f - 0.028, 0.3), p.P(0.04, f - 0.028, 0.3), p.P(0.04, f - 0.028, 0.5), p.P(-0.04, f - 0.028, 0.5)]
        cell_planar(pts, p.ax, Z, "iron", p.P(-0.04, f, 0.3), 0.08, 0.2, nrm=-p.ay)        # hasp


def f_barrel(room, cx, cy, h=0.8, r=0.27):
    """Cask: staves (clapboard strip run along the length reads as staves), bulged belly, wooden hoops."""
    Piece(room, "cask", cx, cy, 0, 2 * r + 0.04, 2 * r + 0.04, h)
    o = Vector((cx, cy, 0))
    sides = 8 if LOD == 0 else 6
    ro = r * 0.86
    cyl(o, o + Z * (h / 2), ro, sides, "clapboard", cap0=None, cap1=None, r1=r)
    cyl(o + Z * (h / 2), o + Z * h, r, sides, "clapboard", cap0=None, cap1="endgrain", r1=ro)
    if LOD == 0:
        for z, rr in ((0.1, ro + 0.02), (h - 0.14, ro + 0.02)):
            cyl(o + Z * z, o + Z * (z + 0.05), rr, sides, "timber", cap0=None, cap1=None)


def f_woodpile(room, cx, cy, rot=0):
    """Split firewood stacked beside the hearth."""
    p = Piece(room, "firewood", cx, cy, rot, 0.6, 0.4, 0)
    if LOD > 0:
        p.box(0, 0, 0.17, 0.55, 0.4, 0.34, "bark", top="bark")
        return
    rng = random.Random(7)
    for row, n in enumerate((4, 3, 2)):
        for i in range(n):
            y = (i - (n - 1) / 2) * 0.12
            z = 0.06 + row * 0.1
            jx = rng.uniform(-0.04, 0.04)
            cyl(p.P(-0.27 + jx, y, z), p.P(0.27 + jx, y, z), 0.055, 5, "bark", cap0="endgrain", cap1="endgrain")


def f_shelf(room, x, y_c, wall_side, ln=1.2, z=1.45):
    """Plank shelf on two brackets against a side wall (wall_side -1 left, +1 right), with a few treen bowls."""
    xw = room.x0 if wall_side < 0 else room.x1
    xc = xw - wall_side * 0.13
    box((xc, y_c, z), (0.26, ln, 0.03), "vplanks", top="vplanks", hull=False)
    if LOD == 0:
        for dy in (-ln / 2 + 0.15, ln / 2 - 0.15):
            box((xw - wall_side * 0.1, y_c + dy, z - 0.12), (0.2, 0.04, 0.2), "timber", hull=False)
        for dy, r in ((-0.3, 0.1), (0.05, 0.08), (0.32, 0.12)):
            o = Vector((xc, y_c + dy, z + 0.015))
            cyl(o, o + Z * 0.07, r * 0.6, 6, "timber", cap0=None, cap1="endgrain", r1=r)


def loft(room, z):
    """Boarded loft floor over the whole house on joists, with a hatch at the back for the ladder (SM_Bld_Ladder)."""
    hx0, hx1, hy0, hy1 = 1.15, 1.95, room.y1 - 0.85, room.y1
    th = 0.05
    x0, x1, y0, y1 = room.x0, room.x1, room.y0, room.y1
    for a0, a1, b0, b1 in ((x0, hx0, y0, y1), (hx1, x1, y0, y1), (hx0, hx1, y0, hy0)):
        box(((a0 + a1) / 2, (b0 + b1) / 2, z - th / 2), (a1 - a0, b1 - b0, th), "vplanks", top="vplanks", hull=True)
    n = max(2, round((x1 - x0) / 0.9))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        if hx0 - 0.08 < x < hx1 + 0.08:
            continue
        beam(Vector((x, y0, z - th - 0.09)), Vector((x, y1, z - th - 0.09)), 0.1, 0.18, "timber", up=Z)
    for x in (hx0, hx1):
        beam(Vector((x, y0, z - th - 0.09)), Vector((x, y1, z - th - 0.09)), 0.1, 0.18, "timber", up=Z)
    # ladder foot: socket for the separate climbable ladder, leaning up into the hatch from the room side
    M.sockets["Ladder"] = (Vector(((hx0 + hx1) / 2, hy0 - 0.95, 0.0)), 0.0)


def ladder(h=2.55, w=0.45, lean=0.95):
    """Pole ladder: two split rails and round rungs, foot at the origin, leaning toward +y by `lean` metres."""
    top = Vector((0, lean, h))
    for sx in (-1, 1):
        cyl(Vector((sx * w / 2, 0, 0)), Vector((sx * w / 2, 0, 0)) + top, 0.035, sides_for(0.035), "bark",
            cap0="endgrain", cap1="endgrain", hull=True)
    n = int(h / 0.3)
    for i in range(1, n + 1):
        f = i / (n + 0.6)
        c = top * f
        cyl(c + Vector((-w / 2, 0, 0)), c + Vector((w / 2, 0, 0)), 0.018, max(4, 5 - LOD), "timber", cap0=None, cap1=None)


# --- house layouts --------------------------------------------------------------------------------------------

def furnish_hall(r, extra_bed=False):
    """End-chimney house: hearth on the left wall, bed in the back-right corner, table between."""
    f_woodpile(r, r.x0 + 0.35, -HEARTH_W / 2 - 0.5, 1)
    f_stool(r, r.x0 + 1.05, -0.85)
    f_barrel(r, r.x0 + 0.31, r.y0 + 0.31)
    f_shelf(r, 0, r.y1 - 0.85 if r.y1 > 2.2 else HEARTH_W / 2 + 0.9, -1, ln=0.9)
    f_bed(r, r.x1 - 1.0, r.y1 - 0.67, 0)
    tx0 = r.x0 + 1.4
    tx1 = r.x1 - 2.15
    ln = max(1.2, min(1.9, tx1 - tx0))
    tx = (tx0 + tx1) / 2
    ty = 0.25 if r.y1 > 2.0 else 0.15
    f_table(r, tx, ty, 0, ln)
    f_bench(r, tx, ty - 0.55, 0, ln - 0.2)
    f_bench(r, tx, ty + 0.55, 0, ln - 0.2)
    if r.x1 - r.hinge[0] < 2.2:           # door near the right wall: chest goes along that wall, clear of the swing
        f_chest(r, r.x1 - 0.3, r.y0 + 1.6, 1)
    else:
        f_chest(r, r.x1 - 0.55, r.y0 + 0.32, 0)
    if extra_bed:
        f_bed(r, r.x1 - 0.67, -0.2, 1)
        f_barrel(r, r.hinge[0] + r.swing + 0.6, r.y0 + 0.3, h=0.65, r=0.22)


def i_small_house(r):
    furnish_hall(r)


def i_cottage(r):
    furnish_hall(r)


def i_farmhouse(r):
    furnish_hall(r, extra_bed=True)


def i_governors_house(r):
    """Hall (cooking, table) left of the stack; parlour (best bed, chest) right of it; lobby entry at the door."""
    f_table(r, -2.9, 1.2, 0, 1.9)
    f_bench(r, -2.9, 0.65, 0, 1.7)
    f_bench(r, -2.9, 1.75, 0, 1.7)
    f_woodpile(r, -1.95, -1.35, 1)
    f_stool(r, -2.0, -0.5)
    f_barrel(r, r.x0 + 0.33, r.y0 + 0.33)
    f_barrel(r, r.x0 + 0.9, r.y0 + 0.3, h=0.65, r=0.22)
    f_shelf(r, 0, 0.6, -1, ln=1.2)
    f_bed(r, r.x1 - 1.0, r.y1 - 0.67, 0)
    f_chest(r, r.x1 - 0.3, -0.6, 1)
    f_stool(r, 2.3, -1.6)
    f_chest(r, 2.6, r.y0 + 0.3, 2)
    r.add("chimney stack + hearths", 0, 0, 3.1, 2.0)
    r.add("ladder", 1.55, 1.55, 0.6, 1.0)


def i_meeting_house(r):
    """Forms in rows either side of a central aisle facing the communion table and a raised pulpit at the back."""
    for side in (-1, 1):
        for i in range(6):
            y = r.y0 + 1.35 + i * 0.82
            f_bench(r, side * 2.55, y, 0, 3.2)
    p = Piece(r, "pulpit", 0, r.y1 - 0.55, 0, 1.6, 1.0, 0.45)
    p.box(0, 0, 0.225, 1.6, 1.0, 0.45, "vplanks", top="vplanks", skip=("bottom",))
    p.box(0, -0.45, 0.45 + 0.55, 1.0, 0.08, 1.1, "vplanks", top="timber")
    f_table(r, 0, r.y1 - 1.75, 0, 1.6)


# ============================================================================================ buildings

def house(W, D, H, walls="clapboard", cover="thatch", pitch=52, chimney="end", door_x=None, windows=(),
          upper_windows=(), frame=False, floor=True, gable_vents=False, door_w=0.95, door_h=1.9, sill=True,
          interior=None, loft_z=None):
    """Generic earthfast English house, footprint W (x) by D (y), wall height H, origin at ground centre.
    Front wall faces -Y and carries the door. windows: list of (wall, x_centre, width, height, sill_height)."""
    t = 0.12
    z0 = -0.3
    HH = H - z0
    door_x = 0.0 if door_x is None else door_x
    ops = {"front": [], "back": [], "left": [], "right": []}
    ops["front"].append((W / 2 + door_x - door_w / 2, W / 2 + door_x + door_w / 2, -z0 + 0.0, -z0 + door_h))
    hearth = chimney == "end" and interior is not None and LOD < 2
    if hearth:      # firebox mouth in the left (chimney) wall; wall coords run from y = +D/2 toward -Y
        ops["left"].append((D / 2 - HEARTH_W / 2, D / 2 + HEARTH_W / 2, -z0, -z0 + HEARTH_H))
    for wl, xc, ww, wh, sh in list(windows) + list(upper_windows):
        L_ = W if wl in ("front", "back") else D
        ops[wl].append((L_ / 2 + xc - ww / 2, L_ / 2 + xc + ww / 2, -z0 + sh, -z0 + sh + wh))
    origins = {"front": (Vector((-W / 2, -D / 2, z0)), X, W), "back": (Vector((W / 2, D / 2, z0)), -X, W),
               "left": (Vector((-W / 2, D / 2, z0)), -Y, D), "right": (Vector((W / 2, -D / 2, z0)), Y, D)}
    wall_strip = "daub" if frame else walls
    for k, (o, tU, ln) in origins.items():
        wall(o, tU, ln, HH, wall_strip, openings=ops[k] if LOD < 2 else [op for op in ops[k] if op[2] <= -z0 + 0.01],
             t=t, inner="daub" if frame else "vplanks", z0=z0)
        for x0, x1, y0, y1 in ops[k]:
            if y0 > -z0 + 0.05:
                window(o, tU, x0, x1, y0, y1, t, kind="leaded" if (y1 - y0) < 0.9 else "shutter")
    eave_z = H
    tp = math.tan(math.radians(pitch))
    ridge_z = eave_z + (D / 2) * tp
    for k in (() if CUTAWAY else ("left", "right")):
        o, tU, ln = origins[k]
        gable(o, tU, ln, HH, ridge_z - z0, "daub" if frame else ("vplanks" if walls == "vplanks" else walls), t=t,
              inner="daub" if frame else "vplanks")
    # corner posts and wall plates (proud of the cladding)
    if LOD < 2:
        ps = 0.2
        for sx in (-1, 1):
            for sy in (-1, 1):
                box((sx * (W / 2 - ps / 2 + 0.04), sy * (D / 2 - ps / 2 + 0.04), (z0 + H) / 2), (ps, ps, H - z0), "timber",
                    top="timber", hull=False)
        for sy in (-1, 1):
            beam(Vector((-W / 2 - 0.02, sy * (D / 2 - 0.06), H - 0.08)), Vector((W / 2 + 0.02, sy * (D / 2 - 0.06), H - 0.08)),
                 0.22, 0.18, "timber")
        if sill:
            for sy in (-1, 1):
                beam(Vector((-W / 2, sy * (D / 2 + 0.01), 0.12)), Vector((W / 2, sy * (D / 2 + 0.01), 0.12)), 0.18, 0.2, "timber")
    if frame and LOD < 2:
        # exposed timber frame over the daub: studs, a mid rail, braces in the end bays
        for k, (o, tU, ln) in origins.items():
            n = tU.cross(Z).normalized()
            out = n * 0.035
            bays = max(2, round(ln / 1.3))
            for i in range(1, bays):
                xs = ln * i / bays
                if any(op[0] - 0.12 < xs < op[1] + 0.12 for op in ops[k]):
                    continue
                beam(o + tU * xs + Z * (-z0) + out, o + tU * xs + Z * (H - z0) + out, 0.16, 0.08, "timber", up=n)
            rail_y = -z0 + 1.05
            segs = sorted(set([0.0, ln] + [v for op in ops[k] if op[2] < rail_y < op[3] for v in (op[0], op[1])]))
            for i in range(0, len(segs) - 1):
                a_, b_ = segs[i], segs[i + 1]
                if any(op[0] <= (a_ + b_) / 2 <= op[1] and op[2] < rail_y < op[3] for op in ops[k]):
                    continue
                beam(o + tU * a_ + Z * rail_y + out, o + tU * b_ + Z * rail_y + out, 0.14, 0.08, "timber", up=n)
            if LOD == 0:
                for i0, i1 in ((0, 1), (bays, bays - 1)):
                    xa, xb = ln * i0 / bays, ln * i1 / bays
                    if any(op[0] - 0.1 < min(xa, xb) + 0.5 < op[1] + 0.1 for op in ops[k]):
                        continue
                    beam(o + tU * xa + Z * (rail_y + 0.1) + out, o + tU * xb + Z * (H - z0 - 0.15) + out, 0.12, 0.07, "timber", up=n)
    if not CUTAWAY:
        roof(W + 0.1, D + 0.1, eave_z, pitch, cover, thick=0.32 if cover == "thatch" else 0.07,
             oh_eave=0.45 if cover == "thatch" else 0.35, oh_gable=0.25 if cover == "thatch" else 0.2)
    if chimney == "end":
        chimney_end(-W / 2, 0.0, -1, z0, eave_z + 0.1, ridge_z, hearth=hearth)
        if hearth:
            firebox(-W / 2, -1, t)
    elif chimney == "center":
        if not CUTAWAY:
            box((0, 0, (ridge_z - 1.0 + ridge_z + 0.9) / 2), (1.0, 1.0, 1.9), "fieldstone", top="fieldstone")
        if interior is not None and LOD < 2:
            center_stack(H if CUTAWAY else ridge_z - 1.0)
    if floor and LOD < 2:
        planar([Vector((-W / 2 + t, -D / 2 + t, 0.02)), Vector((W / 2 - t, -D / 2 + t, 0.02)),
                Vector((W / 2 - t, D / 2 - t, 0.02)), Vector((-W / 2 + t, D / 2 - t, 0.02))], Y, -X, "vplanks", nrm=Z)
    if LOD < 2:
        # threshold step stone
        box((door_x, -D / 2 - 0.25, 0.03), (door_w + 0.3, 0.45, 0.12), "fieldstone", top="fieldstone", hull=False)
    M.sockets["DoorHinge"] = (Vector((door_x - door_w / 2, -D / 2 - 0.02, 0.0)), 0.0)
    if interior is not None and LOD < 2:
        room = Room(W, D, t, door_x, door_w)
        if loft_z and not CUTAWAY:
            loft(room, loft_z)
        interior(room)
        room.check()
    return ridge_z


def b_small_house():
    """#11 Small colonial house: clapboard, steep thatch, fieldstone end chimney."""
    house(6.0, 4.5, 2.4, "clapboard", "thatch", 52, "end", door_x=0.6,
          windows=[("front", -1.6, 0.6, 0.5, 1.0), ("back", 0.8, 0.6, 0.5, 1.0), ("right", 0.0, 0.55, 0.5, 1.0)],
          interior=i_small_house)


def b_wattle_daub_cottage():
    """#13 Wattle & daub cottage: exposed timber frame over lime daub, thatch, chimney."""
    house(5.6, 4.2, 2.3, "daub", "thatch", 52, "end", door_x=0.7, frame=True,
          windows=[("front", -1.3, 0.6, 0.5, 1.0), ("right", 0.0, 0.55, 0.5, 1.0)], interior=i_cottage)


def b_farmhouse():
    """#19 Farmhouse: longer clapboard house, thatch, big fieldstone chimney, plus a split-rail fence run."""
    house(8.4, 5.2, 2.5, "clapboard", "thatch", 50, "end", door_x=0.0,
          windows=[("front", -2.4, 0.7, 0.55, 1.0), ("front", 2.4, 0.7, 0.55, 1.0), ("back", 0.0, 0.7, 0.55, 1.0),
                   ("right", 0.0, 0.6, 0.5, 1.0)], interior=i_farmhouse)
    if LOD < 2:
        rail_fence(Vector((4.6, -3.2, 0)), Vector((4.6, -9.0, 0)))


def b_governors_house():
    """#5 Governor's house: 1.5 storeys, clapboard, riven shingles, central stone chimney, stone step."""
    house(9.6, 6.0, 4.4, "clapboard", "shingles", 47, "center", door_x=0.0, door_w=1.05, door_h=2.0,
          windows=[("front", -2.6, 0.75, 0.6, 1.0), ("front", 2.6, 0.75, 0.6, 1.0), ("back", -2.4, 0.75, 0.6, 1.0),
                   ("back", 2.4, 0.75, 0.6, 1.0)],
          upper_windows=[("front", -2.6, 0.7, 0.55, 3.0), ("front", 2.6, 0.7, 0.55, 3.0), ("left", 0.0, 0.6, 0.5, 3.6),
                         ("right", 0.0, 0.6, 0.5, 3.6)], interior=i_governors_house, loft_z=2.4)


def b_meeting_house():
    """#8 Meeting house: clapboard and thatch like the houses round it (neb 2026-11-30: one consistent look across the
    settlement; the vertical-board walls read as huge dark planks), no chimney."""
    house(11.0, 7.2, 3.4, "clapboard", "thatch", 50, None, door_x=0.0, door_w=1.2, door_h=2.1,
          windows=[("front", -3.2, 0.8, 0.9, 1.1), ("front", 3.2, 0.8, 0.9, 1.1), ("back", -2.5, 0.8, 0.9, 1.1),
                   ("back", 2.5, 0.8, 0.9, 1.1), ("left", 0.0, 0.8, 0.9, 1.1), ("right", 0.0, 0.8, 0.9, 1.1)],
          interior=i_meeting_house)


def b_field_barn():
    """#20 Field barn: clapboard like the houses (consistent settlement look), thatch, wide plank double doors."""
    house(9.0, 6.0, 3.0, "clapboard", "thatch", 50, None, door_x=0.0, door_w=2.8, door_h=2.6, floor=False, sill=False)
    if LOD < 2:
        # two closed door leaves in the opening
        for sgn in (-1, 1):
            cx = sgn * 0.7
            box((cx, -3.0 + 0.06, 1.3), (1.38, 0.06, 2.58), "vplanks", top="timber", hull=True)
            if LOD == 0:
                beam(Vector((cx - 0.6, -3.0 + 0.0, 0.4)), Vector((cx + 0.6, -3.0 + 0.0, 2.2)), 0.14, 0.04, "timber",
                     up=Vector((0, -1, 0)), ends=None)
    M.sockets.pop("DoorHinge", None)


def rail_fence(p0, p1, post_every=2.6, h=1.15):
    """Post-and-rail fence of split rails (bark strip)."""
    ln = (p1 - p0).length
    d = (p1 - p0).normalized()
    n = max(1, round(ln / post_every))
    for i in range(n + 1):
        p = p0 + d * (ln * i / n)
        cyl(p + Z * -0.4, p + Z * h, 0.07, sides_for(0.07), "bark", cap1="endgrain")
    for zr in (0.45, 0.95):
        for i in range(n):
            a = p0 + d * (ln * i / n) + Z * zr
            b = p0 + d * (ln * (i + 1) / n) + Z * zr
            cyl(a, b, 0.05, max(4, 5 - LOD), "bark", cap0=None, cap1=None)


def b_palisade_log():
    """One palisade log for APalisadeSection's instanced component: 26 cm, 2.6 m above ground, 0.6 m set in the
    trench, sharpened top. Origin at ground centre."""
    random.seed(7)
    cyl(Vector((0, 0, -0.6)), Vector((0, 0, 2.6 - 0.32)), 0.13, sides_for(0.13), "bark", cap0="endgrain",
        point=0.32, r1=0.125, hull=True)


def palisade_run(p0, p1, h=2.6, d=0.26, rng=None):
    rng = rng or random.Random(3)
    ln = (p1 - p0).length
    a = (p1 - p0).normalized()
    n = max(1, int(ln / (d * 0.98)))
    for i in range(n):
        p = p0 + a * ((i + 0.5) * ln / n)
        hh = h + rng.uniform(-0.18, 0.12)
        lean = Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 0))
        r = d / 2 * rng.uniform(0.85, 1.1)
        cyl(p + Z * -0.6, p + Z * (hh - 0.3) + lean, r, sides_for(r), "bark", cap0=None, point=0.3, r1=r * 0.95)
    if LOD < 2:
        n_ = a.cross(Z).normalized()
        for zr in (0.7, 1.9):
            beam(p0 + Z * zr + n_ * (d / 2 + 0.07), p1 + Z * zr + n_ * (d / 2 + 0.07), 0.12, 0.16, "timber", up=Z)
    M.hulls.append([p0 + Z * -0.2 + n_s for n_s in (a.cross(Z) * d * 0.6, -a.cross(Z) * d * 0.6)] +
                   [p1 + Z * -0.2 + n_s for n_s in (a.cross(Z) * d * 0.6, -a.cross(Z) * d * 0.6)] +
                   [p0 + Z * h + n_s for n_s in (a.cross(Z) * d * 0.6, -a.cross(Z) * d * 0.6)] +
                   [p1 + Z * h + n_s for n_s in (a.cross(Z) * d * 0.6, -a.cross(Z) * d * 0.6)])


def b_palisade_wall():
    """#15 Stockade wall, 4 m straight run with back rails; tiles end to end along X (origin at the centre)."""
    palisade_run(Vector((-2.0, 0, 0)), Vector((2.0, 0, 0)), rng=random.Random(11))


def b_palisade_gate():
    """#2 Palisade gatehouse: 3.2 m gate passage, heavy gate posts, upper guard room with shingle roof,
    two plank gate leaves (closed), palisade wings 2.5 m each side."""
    gw, gh = 3.2, 3.0
    for sx in (-1, 1):
        palisade_run(Vector((sx * (gw / 2 + 0.35), 0, 0)), Vector((sx * (gw / 2 + 0.35 + 2.5), 0, 0)), rng=random.Random(5 + sx))
        for sy in (-1, 1):   # four main posts carry the gate room
            box((sx * (gw / 2 + 0.17), sy * 1.1, 2.4), (0.34, 0.34, 6.0), "timber", top="timber")
    z_floor = gh + 0.25
    box((0, 0, z_floor), (gw + 1.2, 2.8, 0.2), "timber", top="vplanks")
    # gate room walls (vertical boards) with arrow slits
    Wr, Dr, Hr = gw + 1.0, 2.6, 2.0
    for k, (o, tU, ln) in {"front": (Vector((-Wr / 2, -Dr / 2, z_floor + 0.1)), X, Wr), "back": (Vector((Wr / 2, Dr / 2, z_floor + 0.1)), -X, Wr),
                           "left": (Vector((-Wr / 2, Dr / 2, z_floor + 0.1)), -Y, Dr), "right": (Vector((Wr / 2, -Dr / 2, z_floor + 0.1)), Y, Dr)}.items():
        slits = [(ln / 2 - 0.06, ln / 2 + 0.06, 0.9, 1.5)] if k in ("front", "back") else []
        wall(o, tU, ln, Hr, "vplanks", openings=slits, t=0.06, inner="vplanks", z0=z_floor + 0.1)
    roof(Wr + 0.1, Dr + 0.1, z_floor + 0.1 + Hr, 40, "shingles", oh_eave=0.4, oh_gable=0.3, thick=0.07)
    for k in (-1, 1):
        o = Vector((-Wr / 2, Dr / 2, z_floor + 0.1)) if k < 0 else Vector((Wr / 2, -Dr / 2, z_floor + 0.1))
        tU = -Y if k < 0 else Y
        gable(o, tU, Dr, Hr, Hr + (Dr / 2 + 0.05) * math.tan(math.radians(40)), "vplanks", t=0.06)
    # gate leaves
    for sx in (-1, 1):
        cx = sx * gw / 4
        box((cx, -0.05, 1.45), (gw / 2 - 0.04, 0.1, 2.9), "vplanks", top="timber")
        if LOD < 2:
            for zb in (0.5, 1.5, 2.5):
                box((cx, -0.12, zb), (gw / 2 - 0.12, 0.05, 0.16), "timber", hull=False)
            if LOD == 0:
                beam(Vector((cx - sx * 0.65, -0.12, 0.6)), Vector((cx + sx * 0.65, -0.12, 2.4)), 0.14, 0.05, "timber",
                     up=Vector((0, -1, 0)), ends=None)
    # head beam over the passage
    beam(Vector((-gw / 2 - 0.4, -1.1, gh + 0.05)), Vector((gw / 2 + 0.4, -1.1, gh + 0.05)), 0.3, 0.3, "timber")
    beam(Vector((-gw / 2 - 0.4, 1.1, gh + 0.05)), Vector((gw / 2 + 0.4, 1.1, gh + 0.05)), 0.3, 0.3, "timber")


def b_watch_tower():
    """#7 Watch tower: four splayed posts with X-bracing, plank platform with railing, ladder, thatched pyramid roof."""
    base, top, ph = 1.7, 1.25, 5.2
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for sx, sy in corners:
        cyl(Vector((sx * base, sy * base, -0.6)), Vector((sx * top, sy * top, ph + 1.15)), 0.14, sides_for(0.14), "bark",
            cap1="endgrain", hull=True)
    def post_at(sx, sy, z):
        f = (z + 0.6) / (ph + 1.75)
        return Vector((sx * (base + (top - base) * f), sy * (base + (top - base) * f), z))
    levels = [(0.4, 2.6), (2.6, 4.9)]
    for i in range(4):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
        for z0_, z1_ in levels[:(2 if LOD < 2 else 1)]:
            beam(post_at(ax, ay, z0_), post_at(bx, by, z1_), 0.12, 0.08, "timber", ends=None)
            beam(post_at(bx, by, z0_), post_at(ax, ay, z1_), 0.12, 0.08, "timber", ends=None)
        beam(post_at(ax, ay, ph - 0.12), post_at(bx, by, ph - 0.12), 0.16, 0.2, "timber")
    pw = top + 0.35
    box((0, 0, ph), (pw * 2, pw * 2, 0.08), "timber", top="vplanks")
    # railing
    if LOD < 2:
        for i in range(4):
            (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
            for zr in (0.55, 1.05):
                beam(Vector((ax * pw, ay * pw, ph + zr)), Vector((bx * pw, by * pw, ph + zr)), 0.07, 0.09, "timber")
    # roof posts already run to ph+1.15; pyramid roof (four thatch triangles, thick eaves)
    rz, apex = ph + 1.15, ph + 1.15 + 1.6
    ov = pw + 0.45
    for i in range(4):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
        pa, pb = Vector((ax * ov, ay * ov, rz - 0.15)), Vector((bx * ov, by * ov, rz - 0.15))
        pc = Vector((0, 0, apex))
        mid = (pa + pb) * 0.5
        up = (pc - mid).normalized()
        tU = (pb - pa).normalized()
        planar([pa, pb, pc], tU, up, "thatch")
        if LOD < 2:
            planar([pb - Z * 0.25, pa - Z * 0.25, pc - Z * 0.3], -tU, up, "thatch")
            planar([pa - Z * 0.25, pb - Z * 0.25, pb, pa], tU, Z, "thatch", nrm=tU.cross(Z))
        M.hulls.append([pa, pb, pc, pa - Z * 0.25, pb - Z * 0.25])
    if LOD < 2:
        cyl(Vector((0, 0, apex - 0.2)), Vector((0, 0, apex + 0.25)), 0.12, sides_for(0.1), "thatch", cap1="endgrain")
    # ladder on the -Y side
    lx0, lx1 = -0.25, 0.25
    lb, lt = Vector((0, -base - 0.9, 0)), Vector((0, -pw - 0.02, ph + 0.9))
    for lx in (lx0, lx1):
        cyl(lb + X * lx + Z * -0.1, lt + X * lx, 0.04, max(4, 6 - 2 * LOD), "bark", cap1="endgrain")
    if LOD < 2:
        steps = 15
        for i in range(1, steps):
            p = lb + (lt - lb) * (i / steps)
            cyl(p + X * lx0, p + X * lx1, 0.025, 4, "timber", cap0=None, cap1=None)
    M.hulls.append([lb + X * -0.3, lb + X * 0.3, lt + X * -0.3, lt + X * 0.3, lb + X * -0.3 + Y * 0.08, lt + X * 0.3 + Y * 0.08])


def b_tent():
    """#14 Canvas wedge tent with ridge pole and uprights, front flaps tied back; canvas is double-sided geometry."""
    Lt, Wt, Ht = 3.0, 2.6, 2.1
    ridge0, ridge1 = Vector((-Lt / 2, 0, Ht)), Vector((Lt / 2, 0, Ht))
    for x in (-Lt / 2, Lt / 2):
        cyl(Vector((x, 0, -0.3)), Vector((x, 0, Ht + 0.12)), 0.035, max(4, 6 - 2 * LOD), "timber", cap1="endgrain")
    cyl(ridge0 - X * 0.15 + Z * 0.04, ridge1 + X * 0.15 + Z * 0.04, 0.035, max(4, 6 - 2 * LOD), "timber")
    for side in (-1, 1):
        e0 = Vector((-Lt / 2 - 0.05, side * Wt / 2, 0.02))
        e1 = Vector((Lt / 2 + 0.05, side * Wt / 2, 0.02))
        up = (ridge0 - e0)
        up = Vector((0, -side * Wt / 2, Ht)).normalized()
        tU = X if side < 0 else -X
        q = [e0, e1, ridge1 + Z * 0.06, ridge0 + Z * 0.06]
        planar(q, tU, up, "canvas")
        planar([p - tU.cross(up).normalized() * 0.01 for p in reversed(q)], -tU, up, "canvas")
        M.hulls.append(q + [p + Vector((0, -side * 0.05, 0)) for p in q])
    # back wall
    back = [Vector((Lt / 2 + 0.05, -Wt / 2, 0.02)), Vector((Lt / 2 + 0.05, Wt / 2, 0.02)), ridge1 + Z * 0.06]
    planar(back, Y, Z, "canvas")
    planar([p - X * 0.01 for p in reversed(back)], -Y, Z, "canvas")
    # front flaps tied back: two triangles folded outward
    if LOD < 2:
        for side in (-1, 1):
            f = [Vector((-Lt / 2 - 0.05, side * Wt / 2, 0.02)), Vector((-Lt / 2 - 0.35, side * Wt * 0.32, 0.02)),
                 ridge0 + Z * 0.06]
            tUf = (f[1] - f[0]).normalized()
            planar(f, tUf, Z, "canvas")
            planar(list(reversed(f)), -tUf, Z, "canvas")
    # pegs and guy ropes
    if LOD == 0:
        for x in (-Lt / 2, Lt / 2):
            for side in (-1, 1):
                peg = Vector((x * 1.25, side * (Wt / 2 + 0.9), 0))
                cyl(peg + Z * -0.15, peg + Z * 0.12, 0.025, 4, "timber", cap1="endgrain")
                cyl(peg + Z * 0.1, Vector((x, side * 0.1, Ht + 0.05)), 0.008, 3, "canvas", cap0=None, cap1=None)


def b_cook_tripod():
    """Camp cook tripod with an iron pot on a chain over a ring of log ends (Roanoke has no native rock)."""
    apex = Vector((0, 0, 1.55))
    for i in range(3):
        a = 2 * math.pi * i / 3
        foot = Vector((math.cos(a) * 0.85, math.sin(a) * 0.85, -0.05))
        cyl(foot, apex + (apex - foot).normalized() * 0.15, 0.03, max(4, 6 - 2 * LOD), "bark", cap1="endgrain")
    cyl(apex, Vector((0, 0, 0.75)), 0.008, 3, "timber", cap0=None, cap1=None)
    # pot: iron cylinder (uses the iron cell via a thin strip trick: map as timber strip would look wrong -> box faces)
    pot_r, z0p, z1p = 0.17, 0.42, 0.72
    sides = max(6, 10 - 2 * LOD)
    u0, v0, u1, v1 = L.cell_uv("iron")
    for i in range(sides):
        a0, a1 = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        d0, d1 = Vector((math.cos(a0), math.sin(a0), 0)), Vector((math.cos(a1), math.sin(a1), 0))
        q = [Vector((0, 0, z0p)) + d0 * pot_r * 0.85, Vector((0, 0, z0p)) + d1 * pot_r * 0.85,
             Vector((0, 0, z1p)) + d1 * pot_r, Vector((0, 0, z1p)) + d0 * pot_r]
        uvs = [(u0 + (u1 - u0) * i / sides, v0), (u0 + (u1 - u0) * (i + 1) / sides, v0),
               (u0 + (u1 - u0) * (i + 1) / sides, v1), (u0 + (u1 - u0) * i / sides, v1)]
        M.face(q, uvs, [d0, d1, d1, d0], [(i, 0), (i + 1, 0), (i + 1, 1), (i, 1)])
    if LOD < 2:
        ring = [Vector((math.cos(2 * math.pi * i / sides) * pot_r, math.sin(2 * math.pi * i / sides) * pot_r, z1p - 0.04)) for i in range(sides)]
        cell_planar(ring, X, Y, "hearth", Vector((-pot_r, -pot_r, 0)), 2 * pot_r, 2 * pot_r, nrm=Z)
        rng = random.Random(9)
        for i in range(9):
            a = 2 * math.pi * i / 9
            # half-burnt log ends laid round the hearth instead of stones (Roanoke has no native rock)
            box((math.cos(a) * 0.58, math.sin(a) * 0.58, 0.05), (0.13, 0.32 * rng.uniform(0.8, 1.2), 0.1), "bark",
                top="bark", rotz=a, hull=False)
        cell_planar([Vector((-0.45, -0.45, 0.02)), Vector((0.45, -0.45, 0.02)), Vector((0.45, 0.45, 0.02)), Vector((-0.45, 0.45, 0.02))],
                    X, Y, "hearth", Vector((-0.45, -0.45, 0)), 0.9, 0.9, nrm=Z)
    M.hulls.append([Vector((x, y, z)) for x in (-0.9, 0.9) for y in (-0.9, 0.9) for z in (0, 0.3)])


def b_wharf():
    """#16 Wooden wharf: 3 m wide, 12 m long plank deck on round piles and cross-beams, bollards, a small
    timber crane at the end. Origin at the shore end of the deck, deck top at Z = 0, runs along +Y."""
    Wd, Ld = 3.0, 12.0
    bays = 6
    for i in range(bays + 1):
        y = Ld * i / bays
        for sx in (-1, 1):
            cyl(Vector((sx * (Wd / 2 - 0.15), y, -3.5)), Vector((sx * (Wd / 2 - 0.15), y, 0.35 if i in (0, bays) else -0.12)),
                0.16, sides_for(0.16), "bark", cap1="endgrain")
        beam(Vector((-Wd / 2 - 0.1, y, -0.25)), Vector((Wd / 2 + 0.1, y, -0.25)), 0.22, 0.22, "timber")
    for sx in (-1, 1):
        beam(Vector((sx * (Wd / 2 - 0.3), -0.1, -0.15)), Vector((sx * (Wd / 2 - 0.3), Ld + 0.1, -0.15)), 0.18, 0.2, "timber")
    # deck: planks across the wharf (boards run along X -> vplanks with V along X)
    deck = [Vector((-Wd / 2, 0, 0)), Vector((Wd / 2, 0, 0)), Vector((Wd / 2, Ld, 0)), Vector((-Wd / 2, Ld, 0))]
    planar(deck, -Y, X, "vplanks", nrm=Z)
    if LOD < 2:
        planar(list(reversed([p - Z * 0.06 for p in deck])), Y, X, "vplanks", nrm=-Z)
        for sx in (-1, 1):
            rect(Vector((sx * Wd / 2, 0 if sx > 0 else Ld, -0.06)), Y * sx, Z, Ld, 0.06, "timber")
    M.hulls.append(deck + [p - Z * 0.3 for p in deck])
    # crane: post, jib, brace, rope
    if LOD < 2:
        base = Vector((Wd / 2 - 0.4, Ld - 0.6, 0))
        cyl(base, base + Z * 3.4, 0.12, sides_for(0.12), "bark", cap1="endgrain", hull=True)
        tip = base + Vector((1.6, 0, 3.2))
        beam(base + Z * 3.2, tip, 0.14, 0.16, "timber")
        beam(base + Z * 1.8, base + Vector((0.9, 0, 3.2)), 0.1, 0.12, "timber", ends=None)
        cyl(tip - Z * 0.05, tip - Z * 1.6, 0.012, 3, "canvas", cap0=None, cap1=None)
        box((tip.x, tip.y, tip.z - 1.7), (0.12, 0.12, 0.12), "timber", hull=False)


def b_boat_shed():
    """#17 Boat shed: open-fronted timber frame, clapboard back and sides (vertical boards inside), shingle roof."""
    W, D, H = 7.0, 4.5, 2.6
    for sx in (-1, 0, 1):
        box((sx * (W / 2 - 0.1), -D / 2 + 0.1, H / 2 - 0.15), (0.2, 0.2, H + 0.3), "timber")
    for k, (o, tU, ln) in {"back": (Vector((W / 2, D / 2, -0.3)), -X, W), "left": (Vector((-W / 2, D / 2, -0.3)), -Y, D),
                           "right": (Vector((W / 2, -D / 2, -0.3)), Y, D)}.items():
        wall(o, tU, ln, H + 0.3, "clapboard", t=0.06, inner="vplanks")
    beam(Vector((-W / 2 - 0.05, -D / 2 + 0.1, H - 0.1)), Vector((W / 2 + 0.05, -D / 2 + 0.1, H - 0.1)), 0.22, 0.24, "timber")
    tp = math.tan(math.radians(42))
    ridge_z = H + (D / 2) * tp
    for k in (-1, 1):
        o = Vector((-W / 2, D / 2, -0.3)) if k < 0 else Vector((W / 2, -D / 2, -0.3))
        tU = -Y if k < 0 else Y
        gable(o, tU, D, H + 0.3, ridge_z + 0.3, "vplanks", t=0.06)
    roof(W + 0.1, D + 0.1, H, 42, "shingles", oh_eave=0.4, oh_gable=0.3, thick=0.07)



# ============================================================================================ deadfall (forest floor)

def _branch(p0, d, length, r0, r1, rng, depth, droop=0.0):
    """Recursive dead branch lying on/near the ground: tapered bark cylinders with a few side twigs."""
    segs = 2 if length > 1.2 and LOD == 0 else 1
    pts = [p0]
    dd = d.normalized()
    for k in range(segs):
        dd = (dd + Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), -droop))).normalized()
        pts.append(pts[-1] + dd * (length / segs))
    for k in range(segs):
        ra = r0 + (r1 - r0) * k / segs
        rb = r0 + (r1 - r0) * (k + 1) / segs
        cyl(pts[k], pts[k + 1], ra, max(3, sides_for(ra) - 2), "bark", cap0="endgrain" if k == 0 else None,
            cap1="endgrain" if k == segs - 1 else None, r1=rb)
    if depth > 0 and LOD < 2:
        for j in range(rng.randint(1, 3)):
            t = rng.uniform(0.3, 0.85)
            base = pts[0] + (pts[-1] - pts[0]) * t
            side = d.cross(Z).normalized() * rng.choice((-1, 1))
            nd = (d.normalized() * 0.6 + side * rng.uniform(0.5, 1.0) + Z * rng.uniform(-0.05, 0.15)).normalized()
            _branch(base, nd, length * rng.uniform(0.3, 0.5), max(0.012, r1 * 0.9), 0.008, rng, depth - 1, droop=0.1)


def b_deadfall_log():
    """Fallen pine log, 6 m, half sunk into the litter, broken top end, two snapped limbs."""
    rng = random.Random(21)
    a, b = Vector((-3.0, 0, 0.12)), Vector((3.0, 0.15, 0.05))
    cyl(a, b, 0.24, sides_for(0.24), "bark", cap0="endgrain", cap1=None, r1=0.17, hull=True)
    # jagged broken end: short cone
    cyl(b, b + Vector((0.18, 0.02, 0.02)), 0.17, sides_for(0.17), "bark", cap0=None, cap1=None, point=0.12, r1=0.12)
    if LOD < 2:
        for t, ang in ((0.35, 0.9), (0.7, -1.1)):
            p = a + (b - a) * t + Z * 0.15
            d = Vector((math.cos(ang), math.sin(ang), 0.55)).normalized()
            cyl(p, p + d * 0.45, 0.05, 5, "bark", cap0=None, cap1="endgrain", r1=0.035)
    M.hulls.append([a + Vector((0, y, z)) for y in (-0.24, 0.24) for z in (-0.1, 0.36)] +
                   [b + Vector((0, y, z)) for y in (-0.17, 0.17) for z in (-0.1, 0.3)])


def b_deadfall_log_small():
    """Short rotten log, 2.8 m, mossy bark, both ends broken."""
    a, b = Vector((-1.4, 0, 0.08)), Vector((1.4, -0.1, 0.06))
    cyl(a, b, 0.15, sides_for(0.15), "bark", cap0="endgrain", cap1="endgrain", r1=0.13, hull=True)


def b_deadfall_branch():
    """Dead forked branch, ~2.6 m with side twigs, resting on the ground."""
    rng = random.Random(33)
    _branch(Vector((-1.3, 0, 0.05)), Vector((1, 0.1, 0.02)), 2.6, 0.055, 0.015, rng, 2)
    M.hulls.append([Vector((x, y, z)) for x in (-1.3, 1.3) for y in (-0.3, 0.3) for z in (0, 0.15)])


def b_deadfall_twigs():
    """Small pile of twigs and sticks (later: grabbable kindling)."""
    rng = random.Random(44)
    for i in range(7 if LOD == 0 else 4):
        ang = rng.uniform(0, math.pi)
        ln = rng.uniform(0.35, 0.8)
        c = Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 0.02 + 0.015 * i))
        d = Vector((math.cos(ang), math.sin(ang), rng.uniform(-0.03, 0.03)))
        cyl(c - d * ln / 2, c + d * ln / 2, rng.uniform(0.008, 0.016), 3 if LOD else 4, "bark", cap0=None, cap1=None)
    M.hulls.append([Vector((x, y, z)) for x in (-0.4, 0.4) for y in (-0.4, 0.4) for z in (0, 0.12)])


def b_stump():
    """Old cut stump with flared roots (axe-cut top shows end grain)."""
    cyl(Vector((0, 0, -0.3)), Vector((0, 0, 0.55)), 0.3, sides_for(0.3), "bark", cap1="endgrain", r1=0.26, hull=True)
    if LOD < 2:
        for i in range(4):
            a = 2 * math.pi * i / 4 + 0.4
            d = Vector((math.cos(a), math.sin(a), 0))
            cyl(d * 0.2 + Z * 0.15, d * 0.75 - Z * 0.08, 0.1, 5, "bark", cap0=None, cap1=None, r1=0.03)


BUILDINGS = {
    "SmallHouse": (b_small_house, True),
    "WattleDaubCottage": (b_wattle_daub_cottage, True),
    "Farmhouse": (b_farmhouse, True),
    "GovernorsHouse": (b_governors_house, True),
    "MeetingHouse": (b_meeting_house, True),
    "FieldBarn": (b_field_barn, False),
    "PalisadeLog": (b_palisade_log, False),
    "PalisadeWall": (b_palisade_wall, False),
    "PalisadeGate": (b_palisade_gate, False),
    "WatchTower": (b_watch_tower, False),
    "Tent": (b_tent, False),
    "CookTripod": (b_cook_tripod, False),
    "Wharf": (b_wharf, False),
    "BoatShed": (b_boat_shed, False),
    "DeadfallLog": (b_deadfall_log, False),
    "DeadfallLogSmall": (b_deadfall_log_small, False),
    "DeadfallBranch": (b_deadfall_branch, False),
    "DeadfallTwigs": (b_deadfall_twigs, False),
    "Stump": (b_stump, False),
    "Ladder": (ladder, False),
}
INTERIORS = ("SmallHouse", "WattleDaubCottage", "Farmhouse", "GovernorsHouse", "MeetingHouse")
DOORS = {"SmallHouse": (0.95, 1.9), "WattleDaubCottage": (0.95, 1.9), "Farmhouse": (0.95, 1.9),
         "GovernorsHouse": (1.05, 2.0), "MeetingHouse": (1.2, 2.1)}


# ============================================================================================ Blender side

def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)


def image(name, non_color=False):
    p = os.path.join(TEX, name)
    img = bpy.data.images.get(name) or bpy.data.images.load(p)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def material():
    m = bpy.data.materials.get("M_Buildings")
    if m:
        return m
    m = bpy.data.materials.new("M_Buildings")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = image("T_Buildings_D.png")
    t.image.alpha_mode = "CHANNEL_PACKED"
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 1.0       # fully rough (atlas alpha now holds height, not roughness)
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = image("T_Buildings_N.png", True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def lightmap_uvs(mb, pad=0.06):
    n = len(mb.faces)
    g = max(1, math.ceil(math.sqrt(n)))
    cell = 1.0 / g
    out = []
    for i, lm in enumerate(mb.lm):
        cx, cy = i % g, i // g
        xs = [p[0] for p in lm]
        ys = [p[1] for p in lm]
        w = max(max(xs) - min(xs), 1e-6)
        h = max(max(ys) - min(ys), 1e-6)
        s = (1 - 2 * pad) * cell / max(w, h)
        out.append([(cx * cell + cell * pad + (x - min(xs)) * s, cy * cell + cell * pad + (y - min(ys)) * s) for x, y in lm])
    return out


def wind_outward(name, mb):
    """neb saw inside-out faces in VR (2026-11-30). Every face carries its authored outward normal (mb.nrm); a face
    whose winding points against it is drawn from the wrong side, so reverse its corners (UVs and normals with it)."""
    flipped = 0
    for pi, f in enumerate(mb.faces):
        pts = [mb.verts[i] for i in f]
        nx = ny = nz = 0.0
        for k in range(len(pts)):
            a, b = pts[k], pts[(k + 1) % len(pts)]
            nx += (a[1] - b[1]) * (a[2] + b[2])
            ny += (a[2] - b[2]) * (a[0] + b[0])
            nz += (a[0] - b[0]) * (a[1] + b[1])
        an = [sum(n[j] for n in mb.nrm[pi]) for j in range(3)]
        if nx * an[0] + ny * an[1] + nz * an[2] < 0:
            mb.faces[pi] = list(reversed(f))
            mb.uv0[pi] = list(reversed(mb.uv0[pi]))
            mb.nrm[pi] = list(reversed(mb.nrm[pi]))
            mb.lm[pi] = list(reversed(mb.lm[pi]))
            flipped += 1
    if flipped:
        print("  %s: turned %d inside-out faces outward" % (name, flipped))


def make_object(name, mb, mat):
    wind_outward(name, mb)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in mb.verts], [], list(mb.faces))
    for poly in me.polygons:
        poly.use_smooth = True
    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="Lightmap")
    lm = lightmap_uvs(mb)
    normals = []
    for pi, poly in enumerate(me.polygons):
        for k, li in enumerate(poly.loop_indices):
            uv0.data[li].uv = mb.uv0[pi][k]
            uv1.data[li].uv = lm[pi][k]
            normals.append(tuple(mb.nrm[pi][k]))
    me.normals_split_custom_set(normals)
    me.materials.append(mat)
    me.validate(clean_customdata=False)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def make_hulls(name, hulls):
    obs = []
    for i, pts in enumerate(hulls):
        bm = bmesh.new()
        for p in pts:
            bm.verts.new(p)
        try:
            bmesh.ops.convex_hull(bm, input=bm.verts)
        except Exception:  # noqa: BLE001
            bm.free()
            continue
        for v in [v for v in bm.verts if not v.link_faces]:
            bm.verts.remove(v)
        if len(bm.faces) < 4:
            bm.free()
            continue
        me = bpy.data.meshes.new("UCX_%s_%02d" % (name, i))
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        obs.append(ob)
    return obs


def make_sockets(sockets, parent):
    obs = []
    for nm, (loc, rz) in sockets.items():
        e = bpy.data.objects.new("SOCKET_" + nm, None)
        e.location = loc
        e.rotation_euler = (0, 0, rz)
        bpy.context.scene.collection.objects.link(e)
        e.parent = parent
        obs.append(e)
    return obs


def export_fbx(path, obs):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH", "EMPTY"},
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Y", axis_up="Z", use_custom_props=False)


def build(name, fn, lod, seed):
    global M, LOD
    LOD = lod
    random.seed(seed)
    M = MB()
    fn()
    return M


def door_mesh(name, w, h, lod):
    global M, LOD
    LOD = lod
    random.seed(99)
    M = MB()
    door_leaf(w, h)
    return M


def render_preview(name, ob, out_path, cutaway=False):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 800, 600
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Standard"
    w = bpy.data.worlds.get("W") or bpy.data.worlds.new("W")
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get("Background")
    try:
        sky = nt.nodes.get("Sky") or nt.nodes.new("ShaderNodeTexSky")
        sky.name = "Sky"
        try:
            sky.sky_type = "NISHITA"
        except Exception:  # noqa: BLE001
            pass
        sky.sun_elevation = math.radians(35)
        sky.sun_rotation = math.radians(-35)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs[1].default_value = 0.16
    except Exception:  # noqa: BLE001
        bg.inputs[0].default_value = (0.55, 0.7, 1.0, 1)
        bg.inputs[1].default_value = 0.9
    sc.world = w
    ld = bpy.data.lights.get("Sun") or bpy.data.lights.new("Sun", "SUN")
    ld.energy = 3.2
    ld.angle = math.radians(2)
    sun = bpy.data.objects.get("Sun") or bpy.data.objects.new("Sun", ld)
    if sun.name not in sc.collection.objects:
        sc.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(30 if cutaway else 55), 0, math.radians(-35 + 180))
    gm = bpy.data.materials.get("GroundPrev") or bpy.data.materials.new("GroundPrev")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.09, 0.075, 0.045, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -1.0 if name == "Wharf" else 0.0))
    ground = bpy.context.active_object
    ground.data.materials.append(gm)
    mn = Vector([min(v[i] for v in ob.bound_box) for i in range(3)])
    mx = Vector([max(v[i] for v in ob.bound_box) for i in range(3)])
    c = (mn + mx) * 0.5
    size = max((mx - mn).x, (mx - mn).y, mx.z)
    dist = size * 1.45 + 3.0
    cd = bpy.data.cameras.get("Cam") or bpy.data.cameras.new("Cam")
    cd.lens = 35
    cd.clip_end = 500
    cam = bpy.data.objects.get("Cam") or bpy.data.objects.new("Cam", cd)
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    if cutaway:     # roofless house seen steeply from above the front-left corner
        dist = max((mx - mn).x, (mx - mn).y) * 1.05 + 2.0
        cam.location = (c.x + dist * 0.3, c.y - dist * 0.55, dist * 1.0)    # from the front-right: hearth in view
        look = Vector((c.x, c.y + 0.3, 0.4)) - Vector(cam.location)
    else:
        cam.location = (c.x - dist * 0.62, c.y - dist * 0.78, max(1.6, c.z * 0.6 + dist * 0.22))
        look = Vector((c.x, c.y, max(c.z * 0.75, 1.0))) - Vector(cam.location)
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ground, do_unlink=True)


def main(names, preview=True, fbx=True):
    os.makedirs(FBX, exist_ok=True)
    os.makedirs(PREV, exist_ok=True)
    mat = material()
    stats = {}
    for i, name in enumerate(names):
        fn, _ = BUILDINGS[name]
        clear_scene()
        st = {}
        obs = []
        for lod in range(3):
            mb = build(name, fn, lod, 1650 + sum(map(ord, name)))
            ob = make_object("SM_Bld_%s" % name if lod == 0 else "SM_Bld_%s_LOD%d" % (name, lod), mb, mat)
            st["lod%d_tris" % lod] = mb.tris
            obs.append((ob, mb))
        lod0, mb0 = obs[0]
        hulls = make_hulls(lod0.name, mb0.hulls)
        socks = make_sockets(mb0.sockets, lod0)
        st["collision_hulls"] = len(hulls)
        if fbx:
            export_fbx(os.path.join(FBX, "SM_Bld_%s_LOD0.fbx" % name), [lod0] + hulls + socks)
            for lod in (1, 2):
                export_fbx(os.path.join(FBX, "SM_Bld_%s_LOD%d.fbx" % (name, lod)), [obs[lod][0]])
        if name in DOORS:
            dw, dh = DOORS[name]
            dobs = []
            for lod in range(2):
                dm = door_mesh(name, dw, dh, lod)
                dobs.append(make_object("SM_Bld_%s_Door" % name if lod == 0 else "SM_Bld_%s_Door_LOD1" % name, dm, mat))
                st["door_lod%d_tris" % lod] = dm.tris
            if fbx:
                export_fbx(os.path.join(FBX, "SM_Bld_%s_Door_LOD0.fbx" % name), [dobs[0]])
                export_fbx(os.path.join(FBX, "SM_Bld_%s_Door_LOD1.fbx" % name), [dobs[1]])
            # show the door in place, swung 70 degrees into the house as it opens in game (AFrontiersHingedDoor)
            hinge = mb0.sockets.get("DoorHinge")
            if hinge:
                dobs[0].location = hinge[0] + Vector((0, 0.08, 0))
                dobs[0].rotation_euler = (0, 0, math.radians(70))
            dobs[1].hide_render = True
        for ob, _ in obs[1:]:
            ob.hide_render = True
        for h in hulls:
            h.hide_render = True
        mn = [min(v[k] for v in lod0.bound_box) for k in range(3)]
        mx = [max(v[k] for v in lod0.bound_box) for k in range(3)]
        st["size_m"] = [round(mx[k] - mn[k], 2) for k in range(3)]
        if preview:
            render_preview(name, lod0, os.path.join(PREV, "%s.png" % name))
            if name in INTERIORS:
                global CUTAWAY
                CUTAWAY = True
                cut = make_object("Cutaway_%s" % name, build(name, fn, 0, 1650 + sum(map(ord, name))), mat)
                CUTAWAY = False
                lod0.hide_render = True
                if name in DOORS:
                    dobs[0].hide_render = False
                render_preview(name, cut, os.path.join(PREV, "%s_Interior.png" % name), cutaway=True)
        stats[name] = st
        print("built", name, st)
    import json
    sp = os.path.join(FBX, "building_stats.json")
    allst = json.load(open(sp)) if os.path.exists(sp) else {}
    allst.update(stats)
    json.dump(allst, open(sp, "w"), indent=1)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    names = [a for a in argv if not a.startswith("--")] or list(BUILDINGS)
    main(names, preview="--no-preview" not in argv, fbx="--no-fbx" not in argv)
