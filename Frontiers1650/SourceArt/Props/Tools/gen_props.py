"""
Camp, yard and settlement props from neb's 2026-11-30 prop reference sheet (SourceArt/Weapons/Ref/neb_props_sheet_*),
textured from neb's atlas (SourceArt/Weapons/Textures/T_NebAtlas_*) exactly like the guns: UV0 = one atlas cell per
part, UV1 = authored lightmap (shelf-packed, no overlaps), UCX hulls. Reuses gen_guns.py's mesh builder.

  python3 gen_props.py          -> ../FBX/SM_Prop_*.fbx + props_meta.json, then preview_props.py for a contact sheet

Units UE cm, origin at the centre of the footprint on the ground (Z = 0), long axis along X.
Left out on purpose: the furniture the house interiors already have (tables, forms, bedsteads, stools, chests: in
gen_buildings.py), stones and rock outcrops (Roanoke has no native rock), and the Union flag (the 1650 Commonwealth
flags differ from the sheet's; see HISTORICAL_REFERENCES.md).
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "Weapons", "Tools")))
import gen_guns as gg  # noqa: E402  (imports bpy)
from gen_guns import arc, bezier  # noqa: E402

gg.OUT = os.path.normpath(os.path.join(HERE, "..", "FBX"))
# more cells of neb's atlas (normalised, origin top-left), alongside gen_guns.CELLS
gg.CELLS.update({
    "oldboard": (0.4300, 0.0080, 0.5830, 0.2120),   # weathered grey-brown horizontal boards
    "burlap": (0.6480, 0.7520, 0.8320, 0.8650),
    "ticking": (0.7080, 0.5720, 0.8480, 0.7420),    # blue-striped ticking
    "redcloth": (0.8620, 0.5780, 0.9950, 0.7420),
    "staves": (0.4300, 0.2380, 0.5820, 0.3640),     # neb's narrow upright boards (thin joints, nails cropped off), grain up
})
gg.GRAIN_U.add("oldboard")


def sq(mb, a, b, w, cell, caps=True):
    """Hewn beam from a to b: an octagon, i.e. a square beam with its arrises taken off (reads as worked timber)."""
    mb.tube([a, b], w * 0.56, 8, cell, cap0=cell if caps else None, cap1=cell if caps else None)


def ball(mb, c, r, cell, n=10, sides=12):
    path = [(c[0] - r + 2 * r * i / (n - 1), c[1], c[2]) for i in range(n)]
    rad = [max(r * math.sin(math.pi * i / (n - 1)), r * 0.08) for i in range(n)]
    mb.tube(path, rad, sides, cell, cap0=cell, cap1=cell)


def wheel(mb, c, r, cell="walnut_end", rim=2.2, spokes=8, hub_len=12.0):
    """Spoked wheel in the XZ plane at c, axle along Y."""
    loop = arc(c[0], c[2], r, 0, 360, 25, c[1])
    mb.tube(loop, rim, 6, cell)
    mb.tube([(c[0], c[1] - hub_len / 2, c[2]), (c[0], c[1] + hub_len / 2, c[2])], r * 0.16, 10, cell, cap0=cell, cap1=cell)
    for k in range(spokes):
        a = 2 * math.pi * k / spokes
        mb.tube([(c[0] + r * 0.15 * math.cos(a), c[1], c[2] + r * 0.15 * math.sin(a)),
                 (c[0] + (r - rim) * math.cos(a), c[1], c[2] + (r - rim) * math.sin(a))], 1.2, 5, cell)
    mb.tube(arc(c[0], c[2], r + rim * 0.9, 0, 360, 25, c[1]), 0.7, 5, "iron")   # iron tyre


def staved(mb, h, r0, rmid, r1, hoops, n=8, open_top=False, cell="staves"):
    """Barrel / tub / keg standing on Z = 0: bulged walls, iron hoops, end-grain heads."""
    zs = [h * i / (n - 1) for i in range(n)]
    rad = [r0 + (r1 - r0) * t + (rmid - (r0 + r1) / 2) * math.sin(math.pi * t) for t in (z / h for z in zs)]
    mb.tube([(0, 0, z) for z in zs], rad, 24, cell, cap0="walnut_end", cap1=None if open_top else "walnut_end",
            along_u=False)  # perimeter across the boards, height up their grain
    if open_top:
        inner = [(0, 0, z) for z in reversed(zs[1:])]
        mb.tube(inner, [x - 1.6 for x in reversed(rad[1:])], 24, cell, cap1="walnut_end", along_u=False)
        mb.grid([[(rad[-1] * math.cos(2 * math.pi * j / 24), rad[-1] * math.sin(2 * math.pi * j / 24), h) for j in range(24)],
                 [((rad[-1] - 1.6) * math.cos(2 * math.pi * j / 24), (rad[-1] - 1.6) * math.sin(2 * math.pi * j / 24), h)
                  for j in range(24)]], "walnut_end")
    for t in hoops:
        z = h * t
        i = min(range(n), key=lambda k: abs(zs[k] - z))
        rr = rad[i] + 0.35
        mb.tube([(0, 0, z - 1.5), (0, 0, z + 1.5)], rr, 24, "iron")
    rm = max(rad)
    return [[(x, y, zz) for x in (-rm, rm) for y in (-rm, rm) for zz in (0.0, h)]]


def box_hull(x0, x1, y0, y1, z0, z1):
    return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


# ---------------------------------------------------------------------------------------------------- utilities
def workbench(mb):
    L, W, H = 180.0, 55.0, 82.0
    mb.box((0, 0, H - 4), (L, W, 8), "walnut")                                    # thick plank top
    for sx in (-1, 1):
        for sy in (-1, 1):
            sq(mb, (sx * (L / 2 - 14), sy * (W / 2 - 6), H - 8), (sx * (L / 2 - 8), sy * (W / 2 - 2), 0), 7.5, "walnut")
    mb.box((0, 0, 20), (L - 30, 5, 6), "walnut")                                   # stretcher
    mb.box((0, W / 2 - 8, 18), (L - 30, 30, 2.5), "oldboard")                      # low shelf
    mb.box((-L / 2 + 10, -W / 2 - 4, H - 10), (14, 8, 20), "walnut")              # vise chop
    mb.tube([(-L / 2 + 10, -W / 2 - 18, H - 10), (-L / 2 + 10, -W / 2 + 6, H - 10)], 2.2, 8, "walnut", cap0="walnut_end")
    mb.tube([(-L / 2 + 4, -W / 2 - 18, H - 10), (-L / 2 + 16, -W / 2 - 18, H - 10)], 1.1, 6, "walnut", cap0="walnut_end",
            cap1="walnut_end")                                                     # vise handle
    mb.box((30, -10, H + 0.6), (32, 4, 1.2), "steel", 0, 20)                       # a chisel / drawknife laid on top
    mb.box((60, 8, H + 2), (24, 9, 4), "walnut")                                   # a jack plane
    mb.box((60, 8, H + 4.5), (6, 2, 3), "steel")
    return [box_hull(-L / 2, L / 2, -W / 2 - 18, W / 2, 0, H + 6)]


def sawhorse(mb):
    L, H = 100.0, 68.0
    mb.box((0, 0, H - 5), (L, 10, 10), "walnut")
    for sx in (-1, 1):
        for sy in (-1, 1):
            sq(mb, (sx * (L / 2 - 10), sy * 3, H - 6), (sx * (L / 2 - 4), sy * 22, 0), 6.0, "walnut")
        mb.box((sx * (L / 2 - 8), 0, 22), (4, 36, 6), "oldboard")
    mb.box((-10, 0, H + 3.0), (40, 18, 6), "oldboard", 0, 30)                      # a sawn offcut left on it
    return [box_hull(-L / 2, L / 2, -24, 24, 0, H)]


def wash_tub(mb):
    h = staved(mb, 34.0, 30.0, 33.0, 35.0, (0.18, 0.82), open_top=True)
    for sx in (-1, 1):                                                              # two lug staves with hand holes
        mb.box((sx * 35.5, 0, 38), (3, 12, 12), "walnut")
    return h


def crate(mb, L=62.0, W=44.0, H=40.0):
    mb.box((0, 0, H / 2), (L, W, H), "oldboard")
    for sy in (-1, 1):                                                              # battens and a diagonal brace
        for sx in (-1, 1):
            mb.box((sx * (L / 2 - 3), sy * (W / 2 + 0.9), H / 2), (5, 1.8, H), "walnut")
        mb.box((0, sy * (W / 2 + 0.9), H / 2), (L - 8, 1.6, 5), "walnut", math.degrees(math.atan2(H - 6, L - 10)) * sy)
    mb.box((0, 0, H + 0.8), (L - 6, 6, 1.6), "walnut")
    return [box_hull(-L / 2, L / 2, -W / 2 - 1.8, W / 2 + 1.8, 0, H + 1.6)]


def powder_keg(mb):
    h = staved(mb, 46.0, 18.0, 21.5, 18.0, (0.08, 0.22, 0.78, 0.92))
    mb.tube([(0, 0, 46.0), (0, 0, 47.5)], 2.4, 10, "walnut", cap1="walnut_end")    # bung
    return h


def lantern(mb):
    """Horn lantern: tin frame, horn panes, conical top with a smoke hood and ring."""
    s, H = 15.0, 26.0
    mb.box((0, 0, 1.0), (s + 1, s + 1, 2.0), "steel")
    for sx in (-1, 1):
        for sy in (-1, 1):
            sq(mb, (sx * s / 2, sy * s / 2, 2), (sx * s / 2, sy * s / 2, H - 6), 1.0, "steel")
    for k in range(4):
        a = math.pi / 2 * k
        mb.box((math.cos(a) * (s / 2 - 0.2), math.sin(a) * (s / 2 - 0.2), H / 2 - 2), (s - 2, 0.4, H - 10), "horn", 0,
               math.degrees(a) + 90)
    mb.box((0, 0, H - 5.5), (s + 1, s + 1, 1.2), "steel")
    mb.tube([(0, 0, H - 5), (0, 0, H)], [s * 0.62, 2.2], 8, "steel")
    mb.tube([(0, 0, H), (0, 0, H + 1.6)], 2.2, 8, "steel", cap1="steel")
    mb.tube(arc(0, H + 4.0, 2.6, -60, 240, 10, 0.0), 0.35, 6, "steel")
    mb.tube([(0, 0, 3.0), (0, 0, 9.0)], 1.3, 8, "linen", cap1="iron")              # tallow candle with a wick
    return [box_hull(-s / 2 - 0.5, s / 2 + 0.5, -s / 2 - 0.5, s / 2 + 0.5, 0, H + 7)]


def tanning_rack(mb):
    W, H = 170.0, 175.0
    for sx in (-1, 1):                                                              # A-frame ends of poles
        sq(mb, (sx * W / 2, -30, 0), (sx * W / 2, 0, H), 6.5, "walnut_end")
        sq(mb, (sx * W / 2, 30, 0), (sx * W / 2, 0, H), 6.5, "walnut_end")
    mb.tube([(-W / 2 - 8, 0, H - 6), (W / 2 + 8, 0, H - 6)], 3.5, 8, "walnut_end", cap0="walnut_end", cap1="walnut_end")
    mb.tube([(-W / 2 + 6, 0, 42), (W / 2 - 6, 0, 42)], 3.0, 8, "walnut_end", cap0="walnut_end", cap1="walnut_end")
    # the hide, stretched in a slightly sagging frame, laced to the poles with cord
    rows = []
    for i in range(6):
        z = 52 + (H - 72) * i / 5
        rows.append([(-W / 2 + 18 + 4 * math.sin(i), 1.0 + 3 * math.sin(math.pi * t), z) for t in (0.0, 0.25, 0.5, 0.75, 1.0)])
    rows = [[(r[0][0] + (W - 36) * k / 4, p[1], p[2]) for k, p in enumerate(r)] for r in rows]
    mb.grid([list(c) for c in zip(*rows)], "leather", closed=False, along_u=True)
    for i in range(5):
        z = 56 + (H - 80) * i / 4
        for sx in (-1, 1):
            mb.tube([(sx * (W / 2 - 18), 1, z), (sx * (W / 2 - 2), 0, z + 6)], 0.35, 4, "rope")
    return [box_hull(-W / 2 - 8, W / 2 + 8, -33, 33, 0, H)]


def chopping_block(mb):
    """Stump-section block with an axe sunk in the top."""
    mb.tube([(0, 0, 0), (0, 0, 52)], [26, 25, 24.5], 14, "walnut_end", cap0="walnut_end", cap1="walnut")
    a = math.radians(-35)
    head = (6.0, 0.0, 52.0)
    head = (6.0, 0.0, 56.0)
    mb.box(head, (16, 2.6, 10), "iron", -35)                                        # head, bit sunk in the wood
    hx, hz = head[0] - 9 * math.cos(a), head[2] - 9 * math.sin(a)
    mb.tube([(head[0] - 3, 0, head[2] + 2), (head[0] - 3 - 48 * math.sin(-a), 0, head[2] + 2 + 48 * math.cos(-a))],
            [2.0, 1.7], 8, "walnut", cap1="walnut_end")                             # haft
    return [box_hull(-26, 26, -26, 26, 0, 52)]


def hand_tools(mb):
    """Bow saw, framing hammer, auger and pincers laid out together (one static prop for a bench or wall)."""
    # bow / frame saw
    mb.tube([(-40, 0, 1.2), (40, 0, 1.2)], 0.25, 4, "steel")
    mb.box((0, 0, 0.6), (80, 6, 0.4), "steel")
    for sx in (-1, 1):
        sq(mb, (sx * 40, 0, 1.5), (sx * 40, 30, 1.5), 3.0, "walnut")
    sq(mb, (-40, 18, 1.5), (40, 18, 1.5), 2.6, "walnut")
    mb.tube([(-40, 30, 1.5), (40, 30, 1.5)], 0.3, 4, "rope")
    # hammer
    mb.tube([(55, -10, 1.6), (55, 20, 1.6)], 1.4, 8, "walnut", cap0="walnut_end", cap1="walnut_end")
    mb.box((55, 22, 2.2), (12, 3.4, 3.4), "iron")
    # auger: T-handle and twisted bit
    mb.tube([(-55, -20, 1.6), (-55, 20, 1.6)], 0.7, 6, "steel")
    mb.tube([(-63, 20, 1.8), (-47, 20, 1.8)], 1.6, 8, "walnut", cap0="walnut_end", cap1="walnut_end")
    # pincers
    for s_ in (-1, 1):
        mb.tube(bezier((0, -25, 0.8), (8, -25 + 2 * s_, 0.8), (20, -25 + 4 * s_, 0.8), (28, -25 + 3 * s_, 0.8), 5), 0.5, 5, "iron")
    return [box_hull(-65, 65, -30, 33, 0, 4)]


# ---------------------------------------------------------------------------------------------------- camp / military
def bedroll(mb):
    L, R = 72.0, 12.0
    prof = [R * 0.85, R, R, R, R * 0.85]
    mb.tube([(-L / 2 + L * i / 4, 0, R) for i in range(5)], prof, 14, "redcloth", cap0="ticking", cap1="ticking")
    for x in (-L / 4, L / 4):
        mb.tube(arc(x, R, R + 0.6, 0, 360, 15, 0.0), 0.9, 4, "leather")
    return [box_hull(-L / 2, L / 2, -R, R, 0, 2 * R)]


def pike(mb):
    """16 ft pike, lying along X: ash shaft, steel leaf head with langets, butt cap."""
    L, r = 480.0, 1.8
    mb.tube([(0, 0, r), (L - 25, 0, r)], [r * 1.05, r * 0.9], 8, "walnut", cap0="iron")
    head = [(L - 25, 0, r), (L - 18, 0, r), (L - 6, 0, r), (L, 0, r)]
    mb.tube(head, [r * 1.05, 1.9, 1.2, 0.1], 4, "steel")
    for sy in (-1, 1):                                                              # langets down the shaft
        mb.box((L - 45, sy * r * 0.95, r), (40, 0.4, 1.2), "steel")
    return [box_hull(0, L, -r * 1.2, r * 1.2, 0, 2 * r + 0.4)]


def cannon(mb):
    """Saker-sized gun (about 8 ft) on a two-wheeled field carriage."""
    tube_l, wr = 240.0, 62.0
    axle_z = wr
    bore_z = axle_z + 28.0
    pth = [(-tube_l * 0.35 + tube_l * i / 10, 0, bore_z) for i in range(11)]
    rad = [10.5 - 4.0 * i / 10 for i in range(11)]
    rad[0] = 8.0
    mb.tube(pth, rad, 16, "iron", cap0="iron")
    ball(mb, (-tube_l * 0.35 - 6, 0, bore_z), 5.0, "iron")                          # cascabel knob
    for t in (0.18, 0.42, 0.95):                                                    # reinforce rings and muzzle swell
        i = int(t * 10)
        mb.tube([(pth[i][0] - 1.5, 0, bore_z), (pth[i][0] + 1.5, 0, bore_z)], rad[i] + 1.4, 16, "iron")
    mb.tube([(0, -14, bore_z), (0, 14, bore_z)], 3.2, 8, "iron", cap0="iron", cap1="iron")   # trunnions
    mb.tube([(pth[-1][0], 0, bore_z), (pth[-1][0] - 4, 0, bore_z)], 3.4, 10, "iron", cap1="iron")  # bore
    for sy in (-1, 1):                                                              # cheeks running down to the trail
        mb.box((-55, sy * 14, axle_z + 2), (190, 7, 26), "walnut", 15)
        wheel(mb, (0, sy * 46, wr), wr)
    mb.tube([(0, -52, axle_z), (0, 52, axle_z)], 4.5, 8, "walnut_end", cap0="iron", cap1="iron")
    mb.box((-150, 0, 14), (30, 28, 8), "walnut", 15)                                # trail transom
    mb.box((-40, 0, axle_z + 16), (50, 22, 4), "walnut", 8)                         # quoin bed
    return [box_hull(-165, 170, -60, 60, 0, bore_z + 12)]


def cannonball_stack(mb):
    r = 4.5
    pts = [(-2 * r, -r * 1.15, r), (0, -r * 1.15, r), (2 * r, -r * 1.15, r), (-r, r * 0.6, r), (r, r * 0.6, r),
           (0, -r * 0.4, r * 2.55), (0, r * 1.95 - r * 1.15, r)]
    for p in pts:
        ball(mb, p, r, "iron", 10, 12)
    return [box_hull(-3 * r, 3 * r, -2.2 * r, 2.2 * r, 0, 3.6 * r)]


def supply_bales(mb):
    """Two burlap-wrapped trade bales, roped, one on the other."""
    for (cx, cz, yaw) in ((0, 21, 0), (6, 63, 12)):
        mb.box((cx, 0, cz), (72, 46, 42), "burlap", 0, yaw)
        for k in (-1, 1):
            x = k * 18
            c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            loop = [(cx + x * c - 23.6 * s_ * sy, x * s_ + 23.6 * c * sy, cz + 21.6 * sz) for sy, sz in
                    ((1, 1), (1, -1), (-1, -1), (-1, 1), (1, 1))]
            mb.tube(loop, 0.6, 4, "rope")
    return [box_hull(-40, 44, -30, 30, 0, 84)]


# ---------------------------------------------------------------------------------------------------- settlement
def fence_post_rail(mb):
    """One 3 m bay: a post at X = 0 and rails mortised to the next bay's post (chain them at 300 cm)."""
    mb.tube([(0, 0, -20), (0, 0, 125)], 7.5, 10, "walnut_end", cap1="walnut_end")
    for z in (45.0, 95.0):
        sq(mb, (-4, 0, z), (300 - 4, 0, z + 2.5 * math.sin(z)), 7.0, "oldboard")
    return [box_hull(-8, 300, -8, 8, 0, 125)]


def fence_wattle(mb):
    """2.4 m hurdle of split rods woven through stakes."""
    L, H = 240.0, 105.0
    xs = [L * i / 8 - L / 2 for i in range(9)]
    for x in xs:
        mb.tube([(x, 0, -15), (x, 0, H + 6)], 2.4, 6, "walnut_end", cap1="walnut_end")
    for k in range(9):
        z = 14 + k * (H - 22) / 8
        path = [(x, (3.0 if (i + k) % 2 else -3.0), z + 1.5 * math.sin(i)) for i, x in enumerate(xs)]
        path = [(xs[0] - 6, path[0][1], z)] + path + [(xs[-1] + 6, path[-1][1], z)]
        mb.tube(path, 1.5, 5, "walnut_end")
    return [box_hull(-L / 2 - 6, L / 2 + 6, -5, 5, 0, H)]


def fence_split_rail(mb):
    """One zig-zag (worm) fence panel, 5 split rails stacked; chain panels end to end, alternating the Y offset."""
    L = 330.0
    for k in range(5):
        z = 9 + k * 17
        mb.tube([(0, 0, z), (L, 50, z + 2)], 7.5, 3, "oldboard", cap0="walnut_end", cap1="walnut_end", along_u=False)
    return [box_hull(0, L, -8, 58, 0, 98)]


def signpost(mb):
    mb.tube([(0, 0, -30), (0, 0, 230)], 6.5, 10, "walnut_end", cap1="walnut_end")
    mb.box((0, 0, 233), (16, 16, 6), "oldboard")
    for z, yaw, d in ((200.0, 0.0, 1), (172.0, 135.0, 1)):
        c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        mb.box((c * 40, s_ * 40, z), (78, 3, 17), "oldboard", 0, yaw)
        mb.box((c * 82, s_ * 82, z), (12, 3, 12), "oldboard", 0, yaw + 45)        # arrow point
    return [box_hull(-8, 8, -8, 8, 0, 238)]


def well(mb):
    """Board-cribbed well curb (no stone on Roanoke), windlass with rope and bucket, small gable roof."""
    S, H = 120.0, 72.0
    for k in range(4):
        a = 90.0 * k
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        for z in range(0, int(H), 18):
            mb.box((c * S / 2, s_ * S / 2, z + 9), (S + 8 if k % 2 == 0 else S - 8, 6, 17), "oldboard", 0, a + 90)
    mb.box((0, 0, 8), (S - 14, S - 14, 1), "iron")                                  # dark water far below
    for sx in (-1, 1):
        sq(mb, (sx * (S / 2 + 6), 0, 0), (sx * (S / 2 + 6), 0, 210), 11.0, "walnut_end")
    mb.tube([(-S / 2, 0, 150), (S / 2, 0, 150)], 7.0, 10, "walnut_end", cap0="walnut_end", cap1="walnut_end")
    mb.tube([(S / 2 + 6, 0, 150), (S / 2 + 18, 0, 150), (S / 2 + 18, 0, 125), (S / 2 + 30, 0, 125)], 1.3, 6, "iron")
    mb.tube([(-8 + 16 * k / 9, 0, 150 + 7.4 * math.sin(k)) for k in range(10)], 1.0, 5, "rope")   # wound rope
    mb.tube([(8, 0, 143), (8, 0, 105)], 0.8, 5, "rope")
    mb.tube([(8, 0, 75), (8, 0, 103)], [13, 15], 12, "staves", cap0="walnut_end")  # bucket
    mb.tube(arc(8, 103, 14, 0, 180, 9, 0.0), 0.5, 5, "iron")
    for sy in (-1, 1):                                                              # gable roof, boards down the slope
        mb.box((0, sy * 32, 240), (80, S + 50, 4), "oldboard", -sy * 35.0, 90.0)
    mb.tube([(-S / 2 - 25, 0, 262), (S / 2 + 25, 0, 262)], 4.0, 6, "walnut_end", cap0="walnut_end", cap1="walnut_end")
    return [box_hull(-S / 2 - 8, S / 2 + 8, -S / 2 - 8, S / 2 + 8, 0, H), box_hull(-S / 2 - 25, S / 2 + 25, -70, 70, 205, 265)]


def handcart(mb):
    L, W, z0 = 120.0, 70.0, 48.0
    mb.box((0, 0, z0), (L, W, 3), "oldboard")                                       # bed
    for sy in (-1, 1):
        mb.box((0, sy * (W / 2 - 1.5), z0 + 13), (L, 3, 24), "oldboard")           # sides
        sq(mb, (-L / 2 + 10, sy * (W / 2 - 8), z0 - 3), (-L / 2 - 95, sy * (W / 2 - 14), 62), 5.5, "walnut")   # shafts
        wheel(mb, (12, sy * (W / 2 + 9), 45), 45, spokes=8, hub_len=10)
    for sx in (-1, 1):
        mb.box((sx * (L / 2 - 1.5), 0, z0 + 13), (3, W, 24), "oldboard")
    mb.tube([(12, -W / 2 - 14, 45), (12, W / 2 + 14, 45)], 3.0, 8, "walnut_end", cap0="iron", cap1="iron")
    sq(mb, (L / 2 - 12, 0, z0 - 2), (L / 2 - 12, 0, 0), 6.0, "walnut")              # prop leg
    return [box_hull(-L / 2 - 95, L / 2, -W / 2 - 16, W / 2 + 16, 0, z0 + 26)]


# ---------------------------------------------------------------------------------------------------- woodland
def brush_pile(mb):
    rng = random.Random(7)
    for k in range(26):
        a = rng.uniform(0, math.pi)
        ln = rng.uniform(90, 190)
        x0, y0 = rng.uniform(-50, 50), rng.uniform(-40, 40)
        z0 = rng.uniform(4, 45) * (1 - (x0 * x0 + y0 * y0) / 6000.0) + 3
        dx, dy = math.cos(a) * ln / 2, math.sin(a) * ln / 2
        dz = rng.uniform(-14, 14)
        p0, p2 = (x0 - dx, y0 - dy, max(z0 - dz, 2.0)), (x0 + dx, y0 + dy, max(z0 + dz, 2.0))
        p1 = (x0 + rng.uniform(-8, 8), y0 + rng.uniform(-8, 8), z0 + rng.uniform(-3, 6))
        r = rng.uniform(1.2, 3.2)
        mb.tube([p0, p1, p2], [r, r * 0.8, r * 0.45], 5, "walnut_end", cap0="walnut")
        if k % 3 == 0:                                                              # a side twig
            mb.tube([p1, (p1[0] + rng.uniform(-30, 30), p1[1] + rng.uniform(-30, 30), p1[2] + rng.uniform(5, 20))],
                    [r * 0.5, 0.3], 4, "walnut_end")
    return [box_hull(-110, 110, -100, 100, 0, 70)]


def log_stack(mb):
    """Cut logs stacked 4-3-2 between two stakes."""
    L, r = 160.0, 13.0
    rng = random.Random(3)
    for row, n in enumerate((4, 3, 2)):
        for i in range(n):
            y = (i - (n - 1) / 2) * 2 * r
            z = r + row * r * 1.73
            rr = r * rng.uniform(0.88, 1.05)
            mb.tube([(-L / 2 + rng.uniform(-5, 5), y, z), (L / 2 + rng.uniform(-5, 5), y, z)], rr, 14, "walnut_end",
                    cap0="walnut", cap1="walnut")
    for sy in (-1, 1):
        mb.tube([(0, sy * (4 * r + 3), -20), (0, sy * (4 * r + 6), 90)], 4.0, 6, "walnut_end", cap1="walnut_end")
    return [box_hull(-L / 2 - 5, L / 2 + 5, -4 * r - 8, 4 * r + 8, 0, 85)]


PROPS = {
    "SM_Prop_Workbench": workbench, "SM_Prop_Sawhorse": sawhorse, "SM_Prop_WashTub": wash_tub,
    "SM_Prop_Crate": crate, "SM_Prop_CrateSmall": lambda mb: crate(mb, 46.0, 34.0, 30.0),
    "SM_Prop_PowderKeg": powder_keg, "SM_Prop_Lantern": lantern, "SM_Prop_TanningRack": tanning_rack,
    "SM_Prop_ChoppingBlockAxe": chopping_block, "SM_Prop_HandTools": hand_tools,
    "SM_Prop_Bedroll": bedroll, "SM_Prop_Pike": pike, "SM_Prop_Cannon": cannon, "SM_Prop_Cannonballs": cannonball_stack,
    "SM_Prop_Bales": supply_bales,
    "SM_Prop_FencePostRail": fence_post_rail, "SM_Prop_FenceWattle": fence_wattle, "SM_Prop_FenceSplitRail": fence_split_rail,
    "SM_Prop_Signpost": signpost, "SM_Prop_Well": well, "SM_Prop_Handcart": handcart,
    "SM_Prop_BrushPile": brush_pile, "SM_Prop_LogStack": log_stack,
}


def main():
    import bpy
    os.makedirs(gg.OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    meta = {}
    for name, fn in PROPS.items():
        meta[name] = gg.export(name, fn)
    json.dump(meta, open(os.path.join(gg.OUT, "props_meta.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
