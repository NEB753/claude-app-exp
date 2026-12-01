"""
Long guns and musket kit for Frontiers: 1650, from neb's 2026-11-30 reference sheet (SourceArt/Weapons/Ref/) and
textured from neb's texture atlas (SourceArt/Weapons/Textures/T_NebAtlas_4K.png, the 2K copy for Quest).

neb: "model the things I sent you with their texture atlases and 2 UV channels for simplicity. UV channel 0 for
textures and UV channel 1 for light maps."

  UV0  the atlas: every part samples one cell of neb's atlas (walnut board, dark iron, steel, brass, horn, leather, rope,
       linen), with the wood grain running along the stock and the rope twist along the match cord.
  UV1  lightmap: one island per part, true-to-size, shelf-packed with padding, no overlaps.

Meshes are built in the actor frame AFrontiersFirearm uses (UE cm: X toward the muzzle, Y to the right, where the lock
is, Z up; bore axis at Z = 3, muzzle at X = 128), so the stock imports with an identity transform:

  SM_Gun_Matchlock_Stock       stock, barrel, lock plate, pan, trigger and guard, bands, butt plate, ramrod (static)
  SM_Gun_Matchlock_Serpentine  the S-shaped serpentine with its jaws and a length of match cord; pivot at the origin.
                               At pitch 0 it stands back (match held clear of the pan); at pitch -50 the match end is
                               in the pan. The match end (glow) is at MATCH_TIP in its own space.
  SM_Gun_Matchlock_PanCover    the swivelling pan cover; hinge at the origin, swings out (yaw -80) to open.
  SM_Gun_Flintlock_Stock       a slimmer English-lock flintlock (doglock era), same frame
  SM_Gun_Flintlock_Cock        the cock with its flint in the jaws; pitch 0 = cocked back, -45 = struck
  SM_Gun_Flintlock_Frizzen     the steel and pan cover in one; hinge at the origin, tips forward (pitch -70) to open
  SM_Gun_Wheellock_Stock       horseman's wheellock pistol (ball pommel, wheel outside the lock), centred on the actor
                               origin (natural frame shifted by WL_OFF; guns_meta.json "wheellock" has muzzle/pan/pivot)
  SM_Gun_Wheellock_Dog         the dog with pyrite, pivoted in front of the pan: pitch 0 = down on the pan, -60 = safe
  SM_Gun_Wheellock_PanCover    the sliding pan cover (shown as a swivel, like the matchlock's)
  SM_Kit_Ramrod                wooden scouring stick with an iron tip, 112 cm, along +Z (as ARamrodTool's tip)
  SM_Kit_PowderHorn            priming horn with a brass spout, spout along +Z
  SM_Kit_ApostleCharge         one bandolier charger ("apostle"): turned wooden bottle with a cap on a cord, +Z up
  SM_Kit_Bandolier             the shoulder belt with twelve chargers (static prop)
  SM_Kit_ShotBag               leather ball bag (static prop)
  SM_Prop_Billet               quarter-split firewood billet, 45 cm (the woodpiles; was a 2 m deadfall log)

Every mesh has UCX convex hulls (the stock: butt, wrist, fore-end and barrel). Positions that the C++ needs are written
to FBX/guns_meta.json.

Run (Blender 5.x bpy):  python3 gen_guns.py
"""
import json
import math
import os

import bpy  # noqa: I001  (bpy first: it provides bmesh)
import bmesh

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT = os.path.join(ROOT, "FBX")

# ---------------------------------------------------------------------------------------------------- atlas cells
# Normalised atlas rectangles (u0, v0, u1, v1), origin top-left, measured on neb's atlas (same layout at 2K and 4K).
# Insets keep clear of the nails and seams round each cell.
CELLS = {
    "walnut": (0.0220, 0.2427, 0.2120, 0.2476),      # a thin crack-free sliver of the warm board, grain ACROSS the cell:
                                                     # parts stretch it along their length into long streaks (a wide
                                                     # slice put the board's cracks round the stock as zebra stripes)
    "walnut_end": (0.5926, 0.0052, 0.7039, 0.1967),  # dark rough board: end grain, butt, caps
    "iron": (0.8023, 0.9032, 0.9886, 0.9912),        # dark mottled iron: barrel, serpentine, bands
    "steel": (0.4348, 0.9058, 0.6315, 0.9912),       # greyer iron: lock plates, frizzen, trigger
    "brass": (0.7272, 0.0233, 0.8100, 0.1760),
    "horn": (0.6159, 0.3908, 0.8282, 0.5590),
    "leather": (0.1035, 0.3934, 0.3106, 0.5280),
    "rope": (0.0026, 0.7376, 0.2070, 0.8799),        # twist runs across the cell: cord length goes along U
    "linen": (0.4348, 0.5745, 0.6962, 0.7402),
}

# ---------------------------------------------------------------------------------------------------- mesh builder


GRAIN_U = {"walnut"}   # cells whose grain runs along U: the length of a part maps across them


def v3(p):
    """UE cm (X fwd, Y right, Z up) -> Blender metres (project convention: Blender Y = -UE Y)."""
    return (p[0] / 100.0, -p[1] / 100.0, p[2] / 100.0)


class MB:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.uv0 = []          # per face: list of (u, v) Blender convention (v up)
        self.islands = []      # list of (face index list, per-face-corner lightmap coords in cm)

    def _cell_uv(self, cell, s, t):
        u0, v0, u1, v1 = CELLS[cell]
        return (u0 + (u1 - u0) * s, 1.0 - (v0 + (v1 - v0) * t))

    def grid(self, rows, cell, closed=True, along_u=False, cap0=None, cap1=None, tiles=1, vtiles=1):
        """rows: list of rings (lists of UE points, same count). Quads between rings; UV0 maps the ring perimeter and
        the length along the rows into the cell (grain along the rows unless along_u); one lightmap island."""
        n = len(rows[0])
        base = len(self.verts)
        if cell in GRAIN_U:
            along_u = not along_u
        for r in rows:
            for p in r:
                self.verts.append(v3(p))
        # perimeter (per ring) and length (along rows) parameters
        lens = [0.0]
        for i in range(1, len(rows)):
            c0 = [sum(p[k] for p in rows[i - 1]) / n for k in range(3)]
            c1 = [sum(p[k] for p in rows[i]) / n for k in range(3)]
            lens.append(lens[-1] + math.dist(c0, c1))
        total = max(lens[-1], 1e-6)
        per = []
        for r in rows:
            seg = [math.dist(r[j], r[(j + 1) % n]) for j in range(n if closed else n - 1)]
            acc = [0.0]
            for s_ in seg:
                acc.append(acc[-1] + s_)
            per.append(acc)
        mean_per = sum(p[-1] for p in per) / len(per)
        island = []
        m = n if closed else n - 1
        for i in range(len(rows) - 1):
            for j in range(m):
                j1 = (j + 1) % n
                a, b, c, d = base + i * n + j, base + i * n + j1, base + (i + 1) * n + j1, base + (i + 1) * n + j
                fi = len(self.faces)
                self.faces.append((a, b, c, d))
                sa = per[i][j] / per[i][-1]
                sb = per[i][j + 1] / per[i][-1]
                sc = per[i + 1][j + 1] / per[i + 1][-1]
                sd = per[i + 1][j] / per[i + 1][-1]
                ta, tc = lens[i] / total, lens[i + 1] / total
                if tiles > 1:   # repeat the cell round the ring (big surfaces: keeps the texture at its real scale)
                    k = math.floor(sa * tiles + 1e-6)
                    sa, sb, sc, sd = (sa * tiles - k, sb * tiles - k, sc * tiles - k, sd * tiles - k)
                if vtiles > 1:
                    k = math.floor(ta * vtiles + 1e-6)
                    ta, tc = ta * vtiles - k, tc * vtiles - k
                if along_u:
                    uv = [self._cell_uv(cell, ta, sa), self._cell_uv(cell, ta, sb), self._cell_uv(cell, tc, sc), self._cell_uv(cell, tc, sd)]
                else:
                    uv = [self._cell_uv(cell, sa, ta), self._cell_uv(cell, sb, ta), self._cell_uv(cell, sc, tc), self._cell_uv(cell, sd, tc)]
                self.uv0.append(uv)
                island.append((fi, [(sa * mean_per, lens[i]), (sb * mean_per, lens[i]), (sc * mean_per, lens[i + 1]),
                                    (sd * mean_per, lens[i + 1])]))
        self.islands.append(island)
        for cap, ring, flip in ((cap0, rows[0], True), (cap1, rows[-1], False)):
            if cap:
                self.cap(ring, cap, flip)

    def cap(self, ring, cell, flip):
        """Planar fan cap over a closed ring (separate verts: hard edge), UV and lightmap by planar projection."""
        n = len(ring)
        c = [sum(p[k] for p in ring) / n for k in range(3)]
        # projection axes in the ring's plane
        ax = [ring[0][k] - c[k] for k in range(3)]
        la = math.sqrt(sum(a * a for a in ax)) or 1.0
        ax = [a / la for a in ax]
        nn = [0.0, 0.0, 0.0]
        for j in range(n):
            p, q = ring[j], ring[(j + 1) % n]
            nn[0] += (p[1] - q[1]) * (p[2] + q[2])
            nn[1] += (p[2] - q[2]) * (p[0] + q[0])
            nn[2] += (p[0] - q[0]) * (p[1] + q[1])
        ln = math.sqrt(sum(a * a for a in nn)) or 1.0
        nn = [a / ln for a in nn]
        ay = [nn[1] * ax[2] - nn[2] * ax[1], nn[2] * ax[0] - nn[0] * ax[2], nn[0] * ax[1] - nn[1] * ax[0]]
        pts2 = [(sum((p[k] - c[k]) * ax[k] for k in range(3)), sum((p[k] - c[k]) * ay[k] for k in range(3))) for p in ring]
        R = max(max(abs(a), abs(b)) for a, b in pts2) or 1.0
        base = len(self.verts)
        self.verts.append(v3(c))
        for p in ring:
            self.verts.append(v3(p))
        island = []
        for j in range(n):
            j1 = (j + 1) % n
            tri = (base, base + 1 + j, base + 1 + j1)
            loc = [(0.0, 0.0), pts2[j], pts2[j1]]
            if flip:
                tri = (tri[0], tri[2], tri[1])
                loc = [loc[0], loc[2], loc[1]]
            fi = len(self.faces)
            self.faces.append(tri)
            self.uv0.append([self._cell_uv(cell, 0.5 + 0.45 * x / R, 0.5 + 0.45 * y / R) for x, y in loc])
            island.append((fi, [(x + R, y + R) for x, y in loc]))
        self.islands.append(island)

    def box(self, centre, size, cell, rot_y_deg=0.0, rot_z_deg=0.0, bevel=None):
        """Box (UE cm), optional pitch about Y then yaw about Z through its centre. Edges are chamfered (bevel cm; by
        default 12% of the smallest side, at most 1.2 cm, none under 1.5 cm) so they catch light like worked wood and
        iron instead of reading as cut cardboard. Every face is flat, with its own UV fit in the cell and lightmap island."""
        cx, cy, cz = centre
        h = (size[0] / 2.0, size[1] / 2.0, size[2] / 2.0)
        m = min(size)
        c = (min(0.12 * m, 1.2) if m >= 1.5 else 0.0) if bevel is None else min(bevel, 0.45 * m)
        a = math.radians(rot_y_deg)
        yw = math.radians(rot_z_deg)

        def P(q):
            x, y, z = q
            xr, zr = x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)
            xr, yr = xr * math.cos(yw) - y * math.sin(yw), xr * math.sin(yw) + y * math.cos(yw)
            return (cx + xr, cy + yr, cz + zr)

        def emit(local, uvs):
            # wind outward: the face normal must point away from the box centre
            ctr = [sum(q[k] for q in local) / len(local) for k in range(3)]
            e1 = [local[1][k] - local[0][k] for k in range(3)]
            e2 = [local[2][k] - local[0][k] for k in range(3)]
            nrm = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
            if sum(nrm[k] * ctr[k] for k in range(3)) < 0:
                local, uvs = list(reversed(local)), list(reversed(uvs))
            pts = [P(q) for q in local]
            base = len(self.verts)
            for p_ in pts:
                self.verts.append(v3(p_))
            fi = len(self.faces)
            self.faces.append(tuple(base + i for i in range(len(pts))))
            self.uv0.append([self._cell_uv(cell, u, v) for u, v in uvs])
            w = math.dist(pts[0], pts[1])
            ht = math.dist(pts[1], pts[2])
            if len(pts) == 4:
                self.islands.append([(fi, [(0, 0), (w, 0), (w, ht), (0, ht)])])
            else:
                self.islands.append([(fi, [(0, 0), (w, 0), (w * 0.5, max(ht, 0.05))])])

        def pt(axis_vals):
            return tuple(axis_vals)
        inner = [max(h[k] - c, 0.0) for k in range(3)]
        # the six main faces
        for ax in range(3):
            o1, o2 = [k for k in range(3) if k != ax]
            for sgn in (-1, 1):
                quad = []
                for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    q = [0.0, 0.0, 0.0]
                    q[ax], q[o1], q[o2] = sgn * h[ax], s1 * inner[o1], s2 * inner[o2]
                    quad.append(pt(q))
                emit(quad, [(0.1, 0.9), (0.9, 0.9), (0.9, 0.1), (0.1, 0.1)])
        if c <= 0.0:
            return
        # twelve chamfer strips and eight corner triangles
        for ax_a, ax_b in ((0, 1), (0, 2), (1, 2)):
            t = 3 - ax_a - ax_b
            for sa in (-1, 1):
                for sb in (-1, 1):
                    quad = []
                    for st, on_a in ((-1, True), (1, True), (1, False), (-1, False)):
                        q = [0.0, 0.0, 0.0]
                        q[t] = st * inner[t]
                        q[ax_a] = sa * (h[ax_a] if on_a else inner[ax_a])
                        q[ax_b] = sb * (inner[ax_b] if on_a else h[ax_b])
                        quad.append(pt(q))
                    emit(quad, [(0.1, 0.9), (0.9, 0.9), (0.9, 0.86), (0.1, 0.86)])
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    tri = [(sx * h[0], sy * inner[1], sz * inner[2]), (sx * inner[0], sy * h[1], sz * inner[2]),
                           (sx * inner[0], sy * inner[1], sz * h[2])]
                    emit(tri, [(0.1, 0.9), (0.14, 0.9), (0.12, 0.86)])

    def tube(self, path, radius, sides, cell, cap0=None, cap1=None, along_u=False):
        """Sweep a circle (radius float or per-point list) along a polyline (UE cm), parallel-transport frames."""
        if not isinstance(radius, (list, tuple)):
            radius = [radius] * len(path)
        rings = []
        prev_n = None
        for i, p in enumerate(path):
            if i == 0:
                t = [path[1][k] - p[k] for k in range(3)]
            elif i == len(path) - 1:
                t = [p[k] - path[i - 1][k] for k in range(3)]
            else:
                t = [path[i + 1][k] - path[i - 1][k] for k in range(3)]
            lt = math.sqrt(sum(a * a for a in t)) or 1.0
            t = [a / lt for a in t]
            if prev_n is None:
                ref = [0, 0, 1] if abs(t[2]) < 0.9 else [1, 0, 0]
                nrm = [ref[k] - t[k] * sum(ref[j] * t[j] for j in range(3)) for k in range(3)]
            else:
                nrm = [prev_n[k] - t[k] * sum(prev_n[j] * t[j] for j in range(3)) for k in range(3)]
            ln = math.sqrt(sum(a * a for a in nrm)) or 1.0
            nrm = [a / ln for a in nrm]
            prev_n = nrm
            b = [t[1] * nrm[2] - t[2] * nrm[1], t[2] * nrm[0] - t[0] * nrm[2], t[0] * nrm[1] - t[1] * nrm[0]]
            ring = []
            for j in range(sides):
                a = 2 * math.pi * j / sides
                ring.append(tuple(p[k] + radius[i] * (math.cos(a) * nrm[k] + math.sin(a) * b[k]) for k in range(3)))
            rings.append(ring)
        self.grid(rings, cell, True, along_u, cap0, cap1)


def section(x, top, bot, hw, n=14, power=3.0, yc=0.0):
    """Rounded-rectangle (superellipse) ring at X: top/bottom Z, half width; points go round from the right side."""
    zc, hh = (top + bot) / 2.0, (top - bot) / 2.0
    ring = []
    for j in range(n):
        a = 2 * math.pi * j / n
        c, s = math.cos(a), math.sin(a)
        y = hw * math.copysign(abs(c) ** (2.0 / power), c)
        z = hh * math.copysign(abs(s) ** (2.0 / power), s)
        ring.append((x, yc + y, zc + z))
    return ring


def lerp_stations(stations, x):
    for (x0, *a), (x1, *b) in zip(stations, stations[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            t = t * t * (3 - 2 * t) * 0.5 + t * 0.5
            return [p + (q - p) * t for p, q in zip(a, b)]
    return stations[-1][1:] if x > stations[-1][0] else stations[0][1:]


def arc(cx, cz, r, a0, a1, n, y=0.0):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))), y,
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1)))) for i in range(n)]


def bezier(p0, p1, p2, p3, n):
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append(tuple((1 - t) ** 3 * p0[k] + 3 * (1 - t) ** 2 * t * p1[k] + 3 * (1 - t) * t * t * p2[k] + t ** 3 * p3[k]
                         for k in range(3)))
    return out


# ---------------------------------------------------------------------------------------------------- the guns
BORE_Z = 3.0
MUZZLE_X = 128.0
PIVOT = (8.0, 2.7, 0.6)      # serpentine / cock pivot on the lock plate (actor space)
PAN = (14.5, 2.7, 3.4)       # priming pan (actor space)


def long_gun(mb, kind):
    """Stock, barrel and furniture of a long gun in actor space."""
    if kind == "matchlock":
        # heavy musket: deep fish-belly butt, straight wrist, full stock to near the muzzle
        st = [(-27, 0.2, -13.0, 2.3), (-20, 0.6, -11.5, 2.25), (-12, 1.0, -8.5, 2.1), (-5, 1.4, -4.6, 1.75),
              (1, 1.9, -3.2, 1.75), (5, 2.8, -2.6, 2.0), (21, 2.9, -1.8, 2.0), (30, 2.6, -0.9, 1.8),
              (70, 2.5, 0.2, 1.65), (112, 2.4, 0.9, 1.45)]
        barrel_r = (1.75, 1.3)
        bands = (52.0, 88.0)
        x_end = 112.0
    else:
        # lighter English-lock fowler-style musket: slimmer butt with a drop, rounded wrist
        st = [(-30, 0.4, -10.5, 2.0), (-22, 0.8, -9.5, 1.95), (-12, 1.2, -6.8, 1.85), (-4, 1.6, -4.0, 1.6),
              (2, 2.0, -3.0, 1.65), (6, 2.8, -2.4, 1.85), (21, 2.9, -1.6, 1.85), (30, 2.6, -0.8, 1.65),
              (70, 2.5, 0.3, 1.5), (118, 2.4, 1.0, 1.35)]
        barrel_r = (1.55, 1.15)
        bands = (60.0, 96.0)
        x_end = 118.0
    xs = [st[0][0] + (x_end - st[0][0]) * i / 40.0 for i in range(41)]
    rows = [section(x, *lerp_stations(st, x), 16, 2.6) for x in xs]
    mb.grid(rows, "walnut", cap0="walnut_end", cap1="walnut_end")
    # barrel: octagonal breech (8 sides) to 40 cm, then round, tapering; dark bore at the muzzle
    path = [(12.0 + (MUZZLE_X - 12.0) * i / 24.0, 0.0, BORE_Z) for i in range(25)]
    rad = [barrel_r[0] + (barrel_r[1] - barrel_r[0]) * (i / 24.0) ** 0.8 for i in range(25)]
    rad[-2] *= 1.06
    rad[-1] *= 1.08                               # slight muzzle swell
    mb.tube(path[:7], rad[:7], 8, "iron", cap0="iron")
    mb.tube(path[6:], rad[6:], 16, "iron")
    inner = [(MUZZLE_X, 0.0, BORE_Z), (MUZZLE_X - 6.0, 0.0, BORE_Z)]
    mb.tube(inner, 0.95, 12, "iron", cap1="iron")
    rim = section(MUZZLE_X, BORE_Z + rad[-1], BORE_Z - rad[-1], rad[-1], 16, 2.0)
    rim_in = section(MUZZLE_X, BORE_Z + 0.95, BORE_Z - 0.95, 0.95, 16, 2.0)
    mb.grid([rim, rim_in], "iron")
    # breech tang along the wrist
    mb.box((5.0, 0.0, 2.2), (14.0, 1.4, 0.4), "iron")
    # barrel bands
    for bx in bands:
        r = barrel_r[0] + (barrel_r[1] - barrel_r[0]) * ((bx - 12) / (MUZZLE_X - 12)) + 0.25
        ring_pts = [section(bx + d, BORE_Z + r, -0.2 + (bx / 400.0), r + 0.1, 16, 2.4) for d in (-0.8, 0.8)]
        mb.grid(ring_pts, "iron")
    # butt plate (iron) over the butt end
    b0 = st[0]
    mb.box((b0[0] - 0.25, 0.0, (b0[1] + b0[2]) / 2.0), (0.5, b0[3] * 2.05, b0[1] - b0[2] + 0.3), "iron")
    # lock plate (right side), pan with flash guard
    mb.box((12.5, 2.05, 1.0), (15.0, 0.3, 2.5), "iron")
    mb.tube([(5.0, 2.05, 1.0), (20.0, 2.05, 1.0)], [1.25] * 2, 10, "iron", cap0="iron", cap1="iron")
    mb.tube([(PAN[0] - 1.6, PAN[1], PAN[2] - 0.6), (PAN[0] + 1.6, PAN[1], PAN[2] - 0.6)], 0.9, 10, "steel",
            cap0="steel", cap1="steel")
    mb.box((PAN[0] + 0.0, PAN[1] - 1.0, PAN[2]), (3.4, 0.3, 1.6), "steel")      # fence between pan and barrel
    if kind == "flintlock":
        mb.box((PAN[0] + 2.4, PAN[1] + 0.2, PAN[2] - 1.4), (1.2, 1.0, 0.8), "steel")   # frizzen bridle
        mb.box((18.0, 2.3, 0.3), (5.0, 0.4, 0.45), "steel")                              # frizzen spring
    # trigger guard and trigger
    guard = arc(8.0, -2.6, 3.2, 200, 340, 9) + [(12.0, 0.0, -1.6)]
    guard = [(-0.5, 0.0, -2.2)] + guard
    mb.tube(guard, 0.32, 8, "steel")
    trig = bezier((7.5, 0, -2.2), (7.9, 0, -3.4), (7.0, 0, -4.4), (6.0, 0, -4.8), 6)
    mb.tube(trig, [0.35, 0.33, 0.31, 0.29, 0.27, 0.25], 6, "steel", cap1="steel")
    # ramrod pipes and the ramrod in the fore-end
    rr_z = BORE_Z - barrel_r[0] - 0.9
    for px in (40.0, bands[1] + 12.0):
        mb.tube([(px - 2.0, 0.0, rr_z), (px + 2.0, 0.0, rr_z)], 0.75, 10, "brass", cap0="brass", cap1="brass")
    mb.tube([(24.0, 0.0, rr_z), (MUZZLE_X - 1.5, 0.0, rr_z)], 0.55, 8, "walnut", cap0="walnut_end")
    mb.tube([(MUZZLE_X - 1.5, 0.0, rr_z), (MUZZLE_X, 0.0, rr_z)], 0.65, 8, "iron", cap1="iron")
    # sling swivel ring under the fore-end
    mb.tube(arc(bands[0], -0.9, 0.9, -200, 20, 10, 0.0), 0.16, 6, "steel")
    hulls = [
        [(x, y, z) for x in (st[0][0], -4.0) for y in (-st[0][3], st[0][3]) for z in (st[0][2], st[0][1] + 0.5)],
        [(x, y, z) for x in (-4.0, 30.0) for y in (-2.2, 3.6) for z in (-5.5, 4.6)],
        [(x, y, z) for x in (30.0, MUZZLE_X) for y in (-1.8, 1.8) for z in (rr_z - 0.7, BORE_Z + barrel_r[0])],
    ]
    return hulls


def serpentine(mb):
    """Matchlock serpentine in its own space (pivot = origin), standing back at pitch 0."""
    # S-arm: up and back from the pivot, then forward over the top into the jaws
    arm = bezier((0.0, 0.0, 0.0), (-2.4, 0.0, 2.2), (-2.6, 0.0, 5.6), (-0.2, 0.0, 7.3), 10)
    mb.tube(arm, [0.42 - 0.012 * i for i in range(10)], 8, "iron", cap0="iron")
    # lower tail (the trigger linkage) behind the pivot
    mb.tube(bezier((0.0, 0.0, 0.0), (0.6, 0.0, -1.2), (-0.4, 0.0, -2.2), (-1.6, 0.0, -2.8), 6), 0.32, 8, "iron",
            cap1="iron")
    # pivot boss and jaws with the screw
    mb.tube([(0.0, -0.4, 0.0), (0.0, 0.5, 0.0)], 0.75, 12, "iron", cap0="iron", cap1="iron")
    mb.box((-0.1, 0.0, 7.9), (1.4, 0.8, 1.15), "iron", 25.0)                 # jaws, the match clamped between
    mb.tube([(-0.3, 0.0, 8.4), (-0.45, 0.0, 9.0)], 0.32, 8, "iron", cap1="iron")  # jaw screw head
    # the match: from behind the jaws, clamped, its burning end pointing forward-down toward the pan
    tip = (1.65, 0.0, 7.0)
    match = [(-1.2, 0.0, 8.3), (-0.1, 0.0, 7.95), (0.9, 0.0, 7.45), tip]
    mb.tube(match, 0.33, 7, "rope", cap1="iron", along_u=True)
    tail = bezier((-1.2, 0.0, 8.3), (-3.6, 0.4, 8.7), (-4.6, 0.9, 4.2), (-3.8, 1.2, -1.2), 12)
    mb.tube(tail, 0.33, 7, "rope", cap1="rope", along_u=True)
    return [[(x, y, z) for x in (-2.9, 1.8) for y in (-0.6, 0.6) for z in (-3.0, 9.8)]], tip


def pan_cover(mb):
    """Swivel pan cover: hinge pin at the origin (front of the pan), lid over the pan behind it."""
    mb.tube([(0.0, 0.0, -0.3), (0.0, 0.0, 0.5)], 0.32, 8, "steel", cap0="steel", cap1="steel")
    mb.box((-1.6, 0.0, 0.2), (3.4, 2.0, 0.28), "steel")
    mb.box((-3.4, 0.0, 0.55), (0.5, 0.5, 0.9), "steel")                      # thumb tab
    return [[(x, y, z) for x in (-3.7, 0.4) for y in (-1.0, 1.0) for z in (-0.3, 1.0)]]


def cock(mb):
    """Flintlock cock (pivot at the origin), drawn back at pitch 0; the flint edge lands on the frizzen at -45."""
    arm = bezier((0.0, 0.0, 0.0), (-2.6, 0.0, 1.6), (-2.4, 0.0, 5.2), (-0.4, 0.0, 6.9), 10)
    mb.tube(arm, [0.55 - 0.02 * i for i in range(10)], 8, "steel", cap0="steel")
    mb.tube([(0.0, -0.4, 0.0), (0.0, 0.5, 0.0)], 0.85, 12, "steel", cap0="steel", cap1="steel")
    mb.box((0.1, 0.0, 7.15), (2.0, 0.85, 0.5), "steel", 35.0)               # lower jaw
    mb.box((0.1, 0.0, 8.35), (1.8, 0.85, 0.45), "steel", 35.0)              # upper jaw
    mb.tube([(-0.15, 0.0, 6.8), (-0.45, 0.0, 9.0)], 0.22, 6, "steel")               # jaw screw through both jaws
    mb.tube([(-0.45, 0.0, 9.0), (-0.5, 0.0, 9.5)], 0.38, 8, "steel", cap0="steel", cap1="steel")  # its head
    # flint wrapped in leather, clamped between the jaws, edge forward
    mb.box((1.55, 0.0, 7.75), (1.6, 1.0, 0.75), "leather", 35.0)
    mb.box((2.1, 0.0, 7.4), (1.3, 0.95, 0.55), "horn", 35.0)
    # the dog catch (doglock) behind the cock
    mb.box((-2.3, 0.0, -0.3), (1.6, 0.4, 0.5), "steel")
    return [[(x, y, z) for x in (-3.2, 2.9) for y in (-0.6, 0.6) for z in (-1.0, 10.4)]], (2.4, 0.0, 7.2)


def frizzen(mb):
    """Frizzen (steel + pan cover): hinge at the origin (in front of the pan, low); face standing up over the pan."""
    mb.tube([(0.0, -0.8, 0.0), (0.0, 0.8, 0.0)], 0.35, 8, "steel", cap0="steel", cap1="steel")
    mb.box((-1.7, 0.0, 0.85), (3.4, 1.9, 0.3), "steel")                       # pan cover foot
    mb.box((-1.6, 0.0, 3.3), (0.45, 1.6, 4.8), "steel", -12.0)               # the steel face, leaning back
    mb.box((-0.7, 0.0, 0.4), (0.9, 1.0, 0.7), "steel")                        # hinge lug
    return [[(x, y, z) for x in (-3.4, 0.5) for y in (-0.95, 0.95) for z in (-0.4, 5.8)]]


# ---------------------------------------------------------------------------------------------------- wheellock pistol
# A 1640s-50s horseman's wheellock pistol (neb's guns sheet, 3rd row): ball pommel, wheel on the outside of the lock,
# the dog (holding pyrite) pivoted in FRONT of the pan and lowered back onto it. Built in a natural frame (breech at
# X 0, bore at Z 2.5) and shifted by WL_OFF so the actor origin sits mid-gun (the physics box is centred on it).
WL_OFF = (-4.5, 0.0, 3.0)
WL_BORE = 2.5
WL_MUZZLE = 30.0
WL_PAN = (6.5, 2.2, 3.3)
WL_PIVOT = (13.0, 2.4, 0.4)


def wl(p):
    return (p[0] + WL_OFF[0], p[1] + WL_OFF[1], p[2] + WL_OFF[2])


def wheellock_pistol(mb):
    """Stock, barrel, wheel, lock plate and furniture (pan cover and dog are separate)."""
    st = [(-17.0, -6.4, -10.8, 1.6), (-12.0, -3.4, -8.0, 1.5), (-6.0, -0.2, -4.6, 1.45), (-1.0, 1.6, -2.7, 1.7),
          (4.0, 2.2, -2.1, 1.95), (12.0, 2.3, -1.2, 1.7), (17.0, 2.3, -0.4, 1.45), (26.0, 2.2, 0.2, 1.3)]
    xs = [st[0][0] + (st[-1][0] - st[0][0]) * i / 28.0 for i in range(29)]
    rows = [[wl(q) for q in section(x, *lerp_stations(st, x), 16, 2.6)] for x in xs]
    mb.grid(rows, "walnut", cap0="walnut_end", cap1="walnut_end")
    # ball pommel (brass) with a hanging ring
    pc = (-18.6, 0.0, -9.4)
    prof = [0.4, 1.4, 2.1, 2.45, 2.5, 2.35, 1.9, 1.2]
    path = [(pc[0] - 2.4 + 4.8 * i / 7.0, 0.0, pc[2] - 0.0) for i in range(8)]
    mb.tube([wl(q) for q in path], prof, 14, "brass", cap0="brass", cap1="brass")
    mb.tube([wl(q) for q in arc(pc[0] - 2.9, pc[2], 0.9, 0, 360, 12)], 0.14, 6, "steel")
    # barrel: octagonal breech then round, with a muzzle ring and open bore
    bpath = [(0.0 + WL_MUZZLE * i / 12.0, 0.0, WL_BORE) for i in range(13)]
    brad = [1.35 - 0.33 * (i / 12.0) for i in range(13)]
    mb.tube([wl(q) for q in bpath[:4]], brad[:4], 8, "iron", cap0="iron")
    mb.tube([wl(q) for q in bpath[3:]], brad[3:], 14, "iron")
    mb.tube([wl((WL_MUZZLE - 1.0, 0.0, WL_BORE)), wl((WL_MUZZLE, 0.0, WL_BORE))], 1.15, 14, "iron")
    rim = [wl(q) for q in section(WL_MUZZLE, WL_BORE + 1.15, WL_BORE - 1.15, 1.15, 14, 2.0)]
    rim_in = [wl(q) for q in section(WL_MUZZLE, WL_BORE + 0.72, WL_BORE - 0.72, 0.72, 14, 2.0)]
    mb.grid([rim, rim_in], "iron")
    mb.tube([wl((WL_MUZZLE, 0.0, WL_BORE)), wl((WL_MUZZLE - 4.0, 0.0, WL_BORE))], 0.72, 10, "iron", cap1="iron")
    mb.box(wl((-3.5, 0.0, 2.0)), (8.0, 1.2, 0.35), "iron")                                # breech tang
    mb.box(wl((25.5, 0.0, 1.0)), (1.2, 2.7, 2.6), "brass")                                # fore-end cap
    # lock plate, the wheel outside it, the spindle for the spanner, and the wheel's bridle
    mb.box(wl((5.0, 1.95, 0.9)), (16.0, 0.3, 3.4), "iron")
    mb.tube([wl((WL_PAN[0], 2.1, 1.2)), wl((WL_PAN[0], 2.75, 1.2))], 2.05, 18, "steel", cap0="steel", cap1="steel")
    mb.tube([wl((WL_PAN[0], 2.75, 1.2)), wl((WL_PAN[0], 3.15, 1.2))], 0.75, 10, "iron", cap1="iron")   # hub
    mb.box(wl((WL_PAN[0], 3.35, 1.2)), (0.55, 0.4, 0.55), "iron")                                     # square spindle
    mb.tube([wl(q) for q in arc(WL_PAN[0], 1.2, 2.55, 200, 340, 8, 3.25)], 0.22, 6, "iron")           # bridle
    # pan on top of the wheel, with its fence
    mb.tube([wl((WL_PAN[0] - 1.4, WL_PAN[1], WL_PAN[2] - 0.5)), wl((WL_PAN[0] + 1.4, WL_PAN[1], WL_PAN[2] - 0.5))],
            0.8, 10, "steel", cap0="steel", cap1="steel")
    mb.box(wl((WL_PAN[0], WL_PAN[1] - 0.9, WL_PAN[2])), (3.0, 0.3, 1.3), "steel")
    # dog spring and the dog's pivot boss
    mb.box(wl((16.5, 2.15, 0.2)), (6.0, 0.35, 0.45), "steel")
    # trigger guard, trigger, belt hook on the left
    guard = [(-5.4, 0.0, -2.7)] + arc(-2.2, -3.6, 2.7, 200, 340, 9) + [(1.2, 0.0, -1.9)]
    mb.tube([wl(q) for q in guard], 0.28, 8, "steel")
    trig = bezier((-2.2, 0, -2.4), (-1.9, 0, -3.4), (-2.6, 0, -4.2), (-3.4, 0, -4.5), 6)
    mb.tube([wl(q) for q in trig], [0.32, 0.3, 0.28, 0.26, 0.24, 0.22], 6, "steel", cap1="steel")
    mb.box(wl((5.0, -2.05, 0.6)), (18.0, 0.25, 0.6), "steel")                              # belt hook bar
    mb.tube([wl(q) for q in arc(14.0, 1.0, 0.6, -90, 90, 6, -2.3)], 0.18, 6, "steel")      # its hooked end
    # ramrod under the barrel, brass pipe
    mb.tube([wl((3.0, 0.0, -0.1)), wl((WL_MUZZLE - 1.0, 0.0, -0.1))], 0.38, 8, "walnut", cap0="walnut_end")
    mb.tube([wl((WL_MUZZLE - 1.0, 0.0, -0.1)), wl((WL_MUZZLE - 0.2, 0.0, -0.1))], 0.46, 8, "iron", cap1="iron")
    mb.tube([wl((18.0, 0.0, -0.1)), wl((21.0, 0.0, -0.1))], 0.55, 10, "brass", cap0="brass", cap1="brass")
    hulls = [
        [wl((x, y, z)) for x in (-21.2, -6.0) for y in (-1.7, 1.7) for z in (-12.0, -0.5)],
        [wl((x, y, z)) for x in (-6.0, 20.0) for y in (-2.3, 3.5) for z in (-4.8, 4.0)],
        [wl((x, y, z)) for x in (20.0, WL_MUZZLE) for y in (-1.4, 1.4) for z in (-0.6, 3.8)],
    ]
    return hulls


def wheellock_dog(mb):
    """The dog (pivot at the origin, in front of the pan): at pitch 0 it lies back on the pan cover with the pyrite
    pressed to it (cocked / ready); at -60 it is swung up and forward, off the pan (safe)."""
    jaw = (WL_PAN[0] - WL_PIVOT[0], 0.0, WL_PAN[2] - WL_PIVOT[2] + 1.35)
    arm = bezier((0.0, 0.0, 0.0), (0.2, 0.0, 2.6), (-2.8, 0.0, 4.9), (jaw[0] + 0.8, 0.0, jaw[2] + 0.5), 10)
    mb.tube(arm, [0.5 - 0.015 * i for i in range(10)], 8, "steel", cap0="steel")
    mb.tube([(0.0, -0.4, 0.0), (0.0, 0.5, 0.0)], 0.8, 12, "steel", cap0="steel", cap1="steel")
    mb.box((jaw[0], 0.0, jaw[2] + 0.55), (1.7, 0.8, 0.45), "steel")              # upper jaw
    mb.box((jaw[0], 0.0, jaw[2] - 0.45), (1.7, 0.8, 0.4), "steel")               # lower jaw
    mb.tube([(jaw[0] + 0.2, 0.0, jaw[2] - 0.6), (jaw[0] + 0.2, 0.0, jaw[2] + 1.5)], 0.2, 6, "steel")
    mb.tube([(jaw[0] + 0.2, 0.0, jaw[2] + 1.5), (jaw[0] + 0.2, 0.0, jaw[2] + 1.9)], 0.38, 8, "steel", cap0="steel",
            cap1="steel")
    mb.box((jaw[0], 0.0, jaw[2] - 0.95), (1.1, 0.8, 0.6), "brass")              # the pyrite, gold-grey
    return [[(x, y, z) for x in (jaw[0] - 1.1, 1.0) for y in (-0.6, 0.6) for z in (-0.9, jaw[2] + 2.0)]], \
        (jaw[0], 0.0, jaw[2] - 1.25)


# ---------------------------------------------------------------------------------------------------- kit
def ramrod(mb):
    mb.tube([(0, 0, -56.0), (0, 0, 54.0)], 0.55, 8, "walnut", cap0="walnut_end")
    mb.tube([(0, 0, 54.0), (0, 0, 56.0)], 0.68, 8, "iron", cap1="iron")
    return [[(x, y, z) for x in (-0.7, 0.7) for y in (-0.7, 0.7) for z in (-56.0, 56.0)]], (0.0, 0.0, 55.0)


def powder_horn(mb):
    """Curved cow horn, wide plugged base (wooden plug), brass spout along +Z at the narrow end."""
    pts, rads = [], []
    for i in range(18):
        t = i / 17.0
        a = math.radians(-70 + 85 * t)
        pts.append((9.0 * math.cos(a) - 3.0, 0.0, -9.0 + 16.0 * t + 4.0 * math.sin(a)))
        rads.append(3.4 * (1 - t) ** 0.9 + 0.6)
    mb.tube(pts, rads, 14, "horn", cap0="walnut_end")
    top = pts[-1]
    mb.tube([top, (top[0], 0.0, top[2] + 2.6)], [0.75, 0.5], 10, "brass", cap1="brass")
    mb.tube([(top[0], 0.0, top[2] + 2.6), (top[0], 0.0, top[2] + 3.6)], 0.62, 10, "brass", cap0="brass", cap1="brass")
    lo = [min(p[k] - 3.9 for p in pts) for k in range(3)]
    hi = [max(p[k] + 3.9 for p in pts) for k in range(3)]
    hull = [[(x, y, z) for x in (lo[0], hi[0]) for y in (-3.9, 3.9) for z in (lo[2], top[2] + 3.6)]]
    return hull, (top[0], 0.0, top[2] + 3.6)


def apostle(mb, at=(0.0, 0.0, 0.0), part="all"):
    """One charger: turned wooden bottle ~2.4 cm across, 7 cm tall, cap on top, cord loops.
    part "body" leaves the cap off (SM_Kit_ApostleBody); "cap" is the cap alone with its base at the origin
    (SM_Kit_ApostleCap), so the game can pull it up the cords when the charger is opened."""
    x0, y0, z0 = at
    if part == "cap":
        cap = [(0.0, 0.8), (0.2, 1.05), (1.6, 1.05), (1.9, 0.7)]
        rings = [[(r * math.cos(2 * math.pi * j / 12), r * math.sin(2 * math.pi * j / 12), z) for j in range(12)] for z, r in cap]
        mb.grid(rings, "walnut_end", cap0="walnut_end", cap1="walnut_end")
        return [[(x, y, z) for x in (-1.05, 1.05) for y in (-1.05, 1.05) for z in (0.0, 1.9)]]
    prof = [(0.0, 0.9), (0.4, 1.2), (5.2, 1.2), (5.6, 0.75), (5.9, 0.6)]
    rings = [section(0, 0, 0, 1, 12)]  # placeholder replaced below
    rings = []
    for z, r in prof:
        rings.append([(x0 + r * math.cos(2 * math.pi * j / 12), y0 + r * math.sin(2 * math.pi * j / 12), z0 + z) for j in range(12)])
    mb.grid(rings, "walnut", cap0="walnut_end", cap1="walnut_end")
    if part == "all":
        cap = [(0.0, 0.8), (0.2, 1.05), (1.6, 1.05), (1.9, 0.7)]
        rings = [[(x0 + r * math.cos(2 * math.pi * j / 12), y0 + r * math.sin(2 * math.pi * j / 12), z0 + 6.3 + z) for j in range(12)]
                 for z, r in cap]
        mb.grid(rings, "walnut_end", cap0="walnut_end", cap1="walnut_end")
    mb.tube([(x0 + 1.15, y0, z0 + 4.6), (x0 + 1.15, y0, z0 + 7.4)], 0.12, 5, "rope", along_u=True)
    mb.tube([(x0 - 1.15, y0, z0 + 4.6), (x0 - 1.15, y0, z0 + 7.4)], 0.12, 5, "rope", along_u=True)
    return [[(x0 + x, y0 + y, z0 + z) for x in (-1.25, 1.25) for y in (-1.25, 1.25) for z in (0.0, 8.2)]]


def bandolier(mb):
    """Shoulder belt laid flat-ish in a loop (as it hangs on a peg) with twelve chargers along the lower run."""
    hulls = []
    belt = []
    for i in range(40):
        a = 2 * math.pi * i / 40
        belt.append((16.0 * math.cos(a), 0.0, 30.0 + 30.0 * math.sin(a)))
    rows = []
    for p in belt:
        rows.append([(p[0], -2.4, p[2]), (p[0], 2.4, p[2])])
    # flat strap: two edge lines, offset by the strap thickness
    strap = [[(p[0] * 1.0, p[1], p[2]) for p in r] + [(p[0] * 0.985, p[1], p[2] * 0.995 + 0.15) for p in reversed(r)] for r in rows]
    mb.grid(strap + [strap[0]], "leather", closed=True)
    mb.box((0.0, 0.0, 59.6), (5.4, 5.4, 0.6), "brass")                      # buckle
    for k in range(12):
        a = math.radians(205 + 130 * k / 11.0)
        at = (16.0 * math.cos(a), 0.0, 30.0 + 30.0 * math.sin(a) - 8.5)
        hulls += apostle(mb, at)
    mb.box((0.0, 0.0, 0.5), (8.0, 4.0, 6.0), "leather")                      # bullet bag at the bottom
    hulls.append([(x, y, z) for x in (-23.0, 23.0) for y in (-2.6, 2.6) for z in (-10.0, 61.0)])
    return hulls[-1:]


def shot_bag(mb):
    rings = []
    prof = [(0.0, 0.5), (0.6, 4.2), (3.0, 5.6), (6.5, 5.4), (9.0, 3.6), (10.2, 1.6), (11.2, 2.2)]
    for z, r in prof:
        rings.append([(r * math.cos(2 * math.pi * j / 14) * (1.0 + 0.06 * math.sin(3 * j)), r * math.sin(2 * math.pi * j / 14),
                       z) for j in range(14)])
    mb.grid(rings, "leather", cap0="leather", cap1="leather")
    mb.tube([(0.0, -1.8, 10.2), (1.8, 0.0, 10.3), (0.0, 1.8, 10.2), (-1.8, 0.0, 10.3), (0.0, -1.8, 10.2)], 0.18, 5, "rope",
            along_u=True)
    return [[(x, y, z) for x in (-5.8, 5.8) for y in (-5.8, 5.8) for z in (0.0, 11.4)]]


def billet(mb):
    """Firewood billet: a quarter-split log 45 cm long, ~16 cm across the bark, lying along X. Bark on the round face
    (dark rough board cell), riven wood on the two split faces, end grain on the ends."""
    L, R = 45.0, 9.0
    arc_pts = [(R * math.cos(math.radians(a)), R * math.sin(math.radians(a))) for a in range(0, 91, 10)]
    for x0, x1 in ((-L / 2, L / 2),):
        rows = []
        for x in (x0, x1):
            rows.append([(x, y, z) for y, z in arc_pts])
        mb.grid(rows, "walnut_end", closed=False)                       # bark face
        mb.grid([[(x0, 0.0, 0.0), (x0, R, 0.0)], [(x1, 0.0, 0.0), (x1, R, 0.0)]], "walnut", closed=False)  # split face
        mb.grid([[(x0, 0.0, R), (x0, 0.0, 0.0)], [(x1, 0.0, R), (x1, 0.0, 0.0)]], "walnut", closed=False)  # split face
        for x, flip in ((x0, True), (x1, False)):
            ring = [(x, 0.0, 0.0)] + [(x, y, z) for y, z in arc_pts]
            mb.cap(ring if not flip else list(reversed(ring)), "walnut_end", False)
    return [[(x, y, z) for x in (-L / 2, L / 2) for y in (0.0, R) for z in (0.0, R)]]


# ---------------------------------------------------------------------------------------------------- output
def lightmap(mb, pad_cm=0.6):
    """Shelf-pack the islands (cm) into 0..1 with padding; returns per-face corner coords."""
    boxes = []
    for isl in mb.islands:
        xs = [x for _, c in isl for x, _y in c]
        ys = [y for _, c in isl for _x, y in c]
        boxes.append((min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)))
    order = sorted(range(len(boxes)), key=lambda i: -boxes[i][3])
    area = sum((b[2] + 2 * pad_cm) * (b[3] + 2 * pad_cm) for b in boxes)
    width = max(math.sqrt(area) * 1.15, max(b[2] for b in boxes) + 2 * pad_cm)
    x = y = row_h = 0.0
    place = {}
    for i in order:
        w, h = boxes[i][2] + 2 * pad_cm, boxes[i][3] + 2 * pad_cm
        if x + w > width:
            x, y, row_h = 0.0, y + row_h, 0.0
        place[i] = (x + pad_cm, y + pad_cm)
        x += w
        row_h = max(row_h, h)
    side = max(width, y + row_h)
    out = [None] * len(mb.faces)
    for i, isl in enumerate(mb.islands):
        ox, oy = place[i]
        bx, by = boxes[i][0], boxes[i][1]
        for fi, corners in isl:
            out[fi] = [((ox + cx - bx) / side, (oy + cy - by) / side) for cx, cy in corners]
    return out


def outward_flips(me):
    """Indices of faces that point into their closed (welded) part."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bm.faces.ensure_lookup_table()
    seen, flips = set(), []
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
        if not all(e.is_manifold for g in isl for e in g.edges):
            continue  # open shell: no inside to point at, leave it as authored
        before = {g.index: g.normal.copy() for g in isl}
        bmesh.ops.recalc_face_normals(bm, faces=isl)
        flips += [g.index for g in isl if g.normal.dot(before[g.index]) < 0]
    bm.free()
    return flips


def make_object(name, mb, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(mb.verts, [], mb.faces)
    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="Lightmap")
    lm = lightmap(mb)
    for pi, poly in enumerate(me.polygons):
        poly.use_smooth = len(mb.faces[pi]) == 4
        for k, li in enumerate(poly.loop_indices):
            uv0.data[li].uv = mb.uv0[pi][k]
            uv1.data[li].uv = lm[pi][k]
    me.validate(clean_customdata=False)
    # neb saw inside-out faces in VR (2026-11-30). The builder doesn't weld faces, so weld a copy to find
    # each closed part, orient that part outward, and flip the same faces on the real mesh (keeps UVs)
    flip = outward_flips(me)
    if flip:
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=[bm.faces[i] for i in flip])
        bm.to_mesh(me)
        bm.free()
        print("  %s: turned %d inside-out faces outward" % (name, len(flip)))
    me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def make_hulls(name, hulls):
    obs = []
    for i, pts in enumerate(hulls):
        bm = bmesh.new()
        for p in pts:
            bm.verts.new(v3(p))
        bmesh.ops.convex_hull(bm, input=bm.verts)
        me = bpy.data.meshes.new("UCX_%s_%02d" % (name, i))
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        obs.append(ob)
    return obs


def material():
    m = bpy.data.materials.get("M_NebAtlas") or bpy.data.materials.new("M_NebAtlas")
    return m


def export(name, build):
    for ob in list(bpy.context.scene.collection.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    mb = MB()
    res = build(mb)
    hulls, extra = (res if isinstance(res, tuple) else (res, None))
    ob = make_object(name, mb, material())
    obs = [ob] + make_hulls(name, hulls)
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    path = os.path.join(OUT, name + ".fbx")
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                             use_mesh_modifiers=False, add_leaf_bones=False, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Y", axis_up="Z",
                             use_custom_props=False)
    tris = sum(len(f) - 2 for f in mb.faces)
    print("%-30s %6d tris  %d hulls" % (name, tris, len(hulls)))
    return dict(tris=tris, extra=extra)


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    meta = {"frame": "UE cm, X to the muzzle, Y right (lock side), Z up", "pivot": PIVOT, "pan": PAN, "muzzle": [MUZZLE_X, 0, BORE_Z]}
    meta["SM_Gun_Matchlock_Stock"] = export("SM_Gun_Matchlock_Stock", lambda mb: long_gun(mb, "matchlock"))
    r = export("SM_Gun_Matchlock_Serpentine", serpentine)
    meta["SM_Gun_Matchlock_Serpentine"] = r
    meta["match_tip"] = r["extra"]
    meta["SM_Gun_Matchlock_PanCover"] = export("SM_Gun_Matchlock_PanCover", pan_cover)
    meta["SM_Gun_Flintlock_Stock"] = export("SM_Gun_Flintlock_Stock", lambda mb: long_gun(mb, "flintlock"))
    meta["SM_Gun_Flintlock_Cock"] = export("SM_Gun_Flintlock_Cock", cock)
    meta["SM_Gun_Flintlock_Frizzen"] = export("SM_Gun_Flintlock_Frizzen", frizzen)
    meta["SM_Gun_Wheellock_Stock"] = export("SM_Gun_Wheellock_Stock", wheellock_pistol)
    meta["SM_Gun_Wheellock_Dog"] = export("SM_Gun_Wheellock_Dog", wheellock_dog)
    meta["SM_Gun_Wheellock_PanCover"] = export("SM_Gun_Wheellock_PanCover", pan_cover)
    meta["wheellock"] = {"offset": WL_OFF, "muzzle": wl((WL_MUZZLE, 0.0, WL_BORE)), "pan": wl(WL_PAN), "pivot": wl(WL_PIVOT),
                         "grip": wl((-8.0, 0.0, -4.0))}
    meta["SM_Kit_Ramrod"] = export("SM_Kit_Ramrod", ramrod)
    meta["SM_Kit_PowderHorn"] = export("SM_Kit_PowderHorn", powder_horn)
    meta["SM_Kit_ApostleCharge"] = export("SM_Kit_ApostleCharge", lambda mb: apostle(mb))
    meta["SM_Kit_ApostleBody"] = export("SM_Kit_ApostleBody", lambda mb: apostle(mb, part="body"))
    meta["SM_Kit_ApostleCap"] = export("SM_Kit_ApostleCap", lambda mb: apostle(mb, part="cap"))
    meta["SM_Kit_Bandolier"] = export("SM_Kit_Bandolier", bandolier)
    meta["SM_Kit_ShotBag"] = export("SM_Kit_ShotBag", shot_bag)
    meta["SM_Prop_Billet"] = export("SM_Prop_Billet", billet)
    json.dump(meta, open(os.path.join(OUT, "guns_meta.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
