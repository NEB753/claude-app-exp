"""
The player's visible body (neb 2026-11-30: "a clear and visible body ... holsters and inventory slots on my chest").

SM_Body_Torso: a 1650s militia musketeer seen from his own eyes. Buff coat (thick oxhide, the period's protective coat)
from the hips to the collar, linen shirt collar, leather waist belt with a brass buckle, a bandolier over the left
shoulder with six chargers ("apostles") hanging on the left chest where the bandolier pick-up zone is, a leather shot bag
on the right hip (shot-bag zone), a linen snapsack on the left back hip (satchel zone), and leather frogs at both hips
where the hip holsters are. No arms: the hands float, as in most VR games.

Frame = AFrontiersVRCharacter::BodyRoot (UE cm, X forward, Y right, Z up, origin at the waist, 60 cm below the eyes).
Kept behind and below the eyes so looking down shows the chest and belt without clipping the near plane.
On neb's atlas (M_NebAtlas cells), fully rough.   Run (Blender 5.x bpy): python3 gen_body.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "Props", "Tools")))
import gen_props as gp  # noqa: E402  (imports gen_guns, bpy; adds burlap etc.)
import gen_guns as gg  # noqa: E402

gg.OUT = os.path.normpath(os.path.join(HERE, "..", "FBX"))
CX = -4.0   # torso centre sits a little behind the eyes


def ellipse(z, a, b, n=20, cx=CX, flare=0.0):
    return [(cx + a * math.cos(2 * math.pi * j / n) + (flare if math.cos(2 * math.pi * j / n) > 0 else 0.0),
             b * math.sin(2 * math.pi * j / n), z) for j in range(n)]


# (z, half-depth X, half-width Y): buff coat skirt flare -> waist -> chest -> shoulders -> collar
PROFILE = [(-30, 15.5, 22.5), (-20, 13.5, 20.0), (-8, 12.0, 17.0), (0, 11.8, 16.6), (12, 12.8, 18.0), (24, 13.2, 19.5),
           (33, 12.6, 21.0), (39, 10.5, 19.5), (43, 7.5, 13.0), (45, 6.2, 7.6)]


def coat_surface(z):
    """(half-depth, half-width) of the coat at height z, interpolated from PROFILE."""
    for (z0, a0, b0), (z1, a1, b1) in zip(PROFILE, PROFILE[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return a0 + (a1 - a0) * t, b0 + (b1 - b0) * t
    return PROFILE[-1][1], PROFILE[-1][2]


def on_coat(y, z, out=1.0, front=True):
    """Point on the coat's front (or back) surface at width y and height z, pushed out by `out` cm."""
    a, b = coat_surface(z)
    s = max(0.0, 1.0 - (y / (b + 0.01)) ** 2)
    x = (a + out) * math.sqrt(s)
    return (CX + (x if front else -x), y, z)


def torso(mb):
    # buff coat (closed shell: leather bottom cap, linen collar cap)
    # the leather cell tiles 5x round and 3x up the coat, so the hide keeps its real grain size (one stretch was blotchy)
    mb.grid([ellipse(z, a, b) for z, a, b in PROFILE], "leather", cap0="leather", cap1="leather", tiles=5, vtiles=3)
    # waist belt and brass buckle
    a, b = coat_surface(-2.0)
    belt = [ellipse(z, a + 1.0, b + 1.0, 24) for z in (-5.0, 1.0)]
    mb.grid(belt, "leather", cap0="leather", cap1="leather", tiles=8)
    mb.box((CX + a + 1.6, 0.0, -2.0), (1.2, 5.0, 5.2), "brass")
    # bandolier: over the left shoulder, across the chest to the right hip
    strap = [on_coat(-15.0, 39.0, 1.4), on_coat(-11.0, 33.0, 1.6), on_coat(-5.0, 24.0, 1.6), on_coat(2.0, 14.0, 1.6),
             on_coat(9.0, 5.0, 1.8), on_coat(15.0, -4.0, 2.2), on_coat(18.0, -9.0, 2.6)]
    mb.tube(strap, 1.6, 6, "leather", cap0="leather", cap1="leather")
    # six chargers hanging under the strap's chest run (BandolierZone at (14,-6,38), radius 12)
    for k in range(6):
        t = 0.25 + 0.11 * k
        i = min(int(t * (len(strap) - 1)), len(strap) - 2)
        f = t * (len(strap) - 1) - i
        p = [strap[i][j] + (strap[i + 1][j] - strap[i][j]) * f for j in range(3)]
        top = (p[0] + 2.2, p[1], p[2] - 1.0)
        mb.tube([(top[0], top[1], top[2]), (top[0] + 0.4, top[1], top[2] - 3.0)], 0.35, 4, "rope")       # cord
        body = [(top[0] + 0.6, top[1], top[2] - 3.0 - 6.5 * q / 5) for q in range(6)]
        rad = [1.0, 1.7, 1.8, 1.8, 1.7, 1.2]
        mb.tube(body, rad, 8, "walnut", cap0="walnut", cap1="walnut")                                   # charger
        mb.tube([(top[0] + 0.6, top[1], top[2] - 2.6), (top[0] + 0.6, top[1], top[2] - 1.4)], 1.1, 8, "walnut_end"
                if "walnut_end" in gg.CELLS else "walnut", cap0="walnut", cap1="walnut")                   # cap
    # shot bag on the right hip (ShotBagZone (10,24,5))
    bag = []
    for z, r in [(-14.0, 0.6), (-13.0, 3.6), (-10.0, 4.8), (-6.0, 4.9), (-3.0, 3.6), (-1.6, 2.2), (-0.6, 2.6)]:
        bag.append([(8.0 + r * 0.8 * math.cos(2 * math.pi * j / 12), 23.5 + r * math.sin(2 * math.pi * j / 12), z + 4.0)
                    for j in range(12)])
    mb.grid(bag, "leather", cap0="leather", cap1="leather")
    mb.tube([(8.0, 23.5, 3.4), (7.0, 20.5, 6.0)], 0.4, 4, "rope")
    # snapsack on the left back hip (SatchelZone (-12,-20,-5))
    mb.box((-13.0, -21.5, -8.0), (12.0, 7.0, 15.0), "burlap")
    mb.box((-11.5, -24.8, -3.0), (10.5, 1.2, 8.0), "leather")      # flap
    mb.tube([(-13.0, -18.5, 0.5), on_coat(-14.0, 39.0, 1.2, front=False)], 0.9, 5, "leather")  # strap up the back
    # leather frogs (holster loops) at both hips (HolsterHipLeft/Right (5,-/+22,0))
    for side in (-1, 1):
        # a flat leather frog hanging from the belt, against the hip
        mb.box((5.0, side * 18.2, -6.0), (5.0, 1.0, 9.0), "leather")
        mb.box((5.0, side * 18.9, -9.5), (5.6, 1.2, 1.6), "leather")
    return []   # no collision: the body never blocks anything


def main():
    import bpy
    os.makedirs(gg.OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    gg.export("SM_Body_Torso", torso)


if __name__ == "__main__":
    main()
