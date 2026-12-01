"""
Roanoke's shore "stones": what really lies on the ground there, modelled and placed island-wide.

Research (HISTORICAL_REFERENCES.md, "Stone and shell on Roanoke Island"): Roanoke and the Outer Banks have no native
rock. The ground is sand, peat, mud, clay and shell beds. What a 1650 visitor would see instead of stones:
  * oyster reefs and clumps on the sound flats at the marsh edges, and drifts of broken shell (oyster, clam/quahog)
    on the sound beaches;
  * shell middens: low mounds of oyster and clam shell where Carolina Algonquian people ate and camped by the water
    (the Tillett site at Wanchese, the island's south end, is one);
  * eroding shoreline: the island loses ~0.7 m a year; banks cut into the forest drop peat blocks, root wads, stumps
    and whole trees onto the beach;
  * the only real stones: ship ballast. Rounded cobbles (flint, granite, sandstone, greenstone) dumped or spilled at a
    landing. Plausible at the wharf, not attested for Roanoke specifically.

Outputs
  SourceArt/Island/Textures/T_ShoreProps_D.png / _N.png   4096, 2x2 cells: oyster shell, peat, ballast cobbles
                                                          (4 sub-cells: flint, granite, sandstone, greenstone),
                                                          midden ground
  SourceArt/Island/Textures/T_ShellHash_D.png / _N.png    2048 RGBA, a 1.6 m drift of broken shell (masked patch)
  SourceArt/Island/FBX/Shore/SM_Shore_<Name>_LOD<n>.fbx  OysterClumpA-C, ShellMidden, CobbleA-D, PeatBlockA-B,
                                                          ShellHash (patch). Slots M_ShoreProps / M_ShellHash.
  SourceArt/Island/Masks/Scatter/Shore/<Set>__<cx>_<cy>.csv + shore_summary.json (800 m cells like gen_outer.py)
  SourceArt/Island/Previews/Shore_*.png                   Cycles renders of the props
Run: python3 gen_shore.py [--no-fbx] [--no-render]
"""
import csv
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_island as gi  # noqa: E402
import natural_scatter as ns  # noqa: E402

TEX = os.path.join(HERE, "..", "Textures")
FBX = os.path.join(gi.OUT_FBX, "Shore")
OUT = os.path.join(gi.OUT_MASK, "Scatter", "Shore")
PREV = os.path.join(HERE, "..", "Previews")
for d_ in (TEX, FBX, PREV):
    os.makedirs(d_, exist_ok=True)
CELL_M = 800.0
SIZE = 4096
C2 = SIZE // 2


# ----------------------------------------------------------------------------- texture helpers

def noise(shape, rng, cells, octaves=4, gain=0.5):
    out = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        n = rng.random((cells * 2 ** o + 1, cells * 2 ** o + 1)).astype(np.float32)
        z = ndimage.zoom(n, (shape[0] / (n.shape[0] - 1), shape[1] / (n.shape[1] - 1)), order=3)[:shape[0], :shape[1]]
        out += amp * z
        tot += amp
        amp *= gain
    return out / tot


def normal_from_height(hgt, strength):
    gy, gx = np.gradient(hgt.astype(np.float32))
    n = np.stack([-gx * strength, gy * strength, np.ones_like(hgt)], -1)     # OpenGL green (UE import flips)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)


def lerp3(a, b, t):
    return a * (1 - t[..., None]) + b * t[..., None]


def cell_oyster(rng, n):
    """Outer valve of an oyster: rough concentric growth lamellae from the hinge, chalky grey-white with brown and
    purple-grey bands; the whole cell is one big valve so each shell's UV island shows a stretch of rings."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    hx, hy = 0.5, -0.15                                                   # hinge off the cell: no star
    r = np.hypot((xx - hx) * 1.25, yy - hy)
    wob = noise((n, n), rng, 5) * 0.10 + noise((n, n), rng, 20, 3) * 0.035 + noise((n, n), rng, 90, 2) * 0.01
    ring = r + wob
    freq = 30 + 18 * noise((n, n), rng, 3, 2)                             # growth bands bunch and spread
    lam = np.sin(ring * 2 * math.pi * freq) * 0.5 + 0.5
    lam = np.clip((lam - 0.55) * 3.0, 0, 1) * np.clip(noise((n, n), rng, 14, 3) * 2.2 - 0.5, 0, 1)   # broken, flaky edges
    band = noise((n, n), rng, 3, 3)
    base = lerp3(np.array([0.62, 0.60, 0.56]), np.array([0.42, 0.39, 0.35]), np.clip(band * 1.4 - 0.2, 0, 1))
    base = lerp3(base, np.array([0.43, 0.37, 0.40]), np.clip(noise((n, n), rng, 5) * 2 - 1.1, 0, 0.5))   # purple-grey
    base = lerp3(base, np.array([0.33, 0.27, 0.19]), np.clip(noise((n, n), rng, 8) * 2.2 - 1.2, 0, 0.8))  # mud/algae stain
    base = lerp3(base, np.array([0.24, 0.27, 0.18]), np.clip(noise((n, n), rng, 6) * 2.4 - 1.5, 0, 0.6))  # green algae
    grit = noise((n, n), rng, 160, 2)
    pits = (rng.random((n, n)) < 0.01).astype(np.float32)
    pits = ndimage.gaussian_filter(pits, 1.2) * 6
    col = base * (0.82 + 0.28 * lam[..., None]) * (0.85 + 0.3 * grit[..., None]) * (1 - 0.35 * np.clip(pits, 0, 1))[..., None]
    hgt = lam * 0.7 + grit * 0.5 + band * 0.4 - pits * 0.5
    return np.clip(col, 0, 1), hgt


def cell_peat(rng, n):
    """Cut bank peat: dark fibrous organic soil in horizontal layers, pale root strands, sand specks."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    layers = noise((n, n), rng, 4, 3)
    fib = ndimage.zoom(rng.random((n // 2, 16)).astype(np.float32), (2, n / 16), order=1)[:n, :n]
    fib = ndimage.gaussian_filter(fib, (1.2, 6))
    base = lerp3(np.array([0.11, 0.075, 0.05]), np.array([0.20, 0.14, 0.09]), np.clip(layers * 1.5 - 0.3, 0, 1))
    col = base * (0.75 + 0.5 * fib[..., None])
    img = Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8))
    hmap = Image.fromarray((np.clip(fib, 0, 1) * 160).astype(np.uint8))
    d, dh = ImageDraw.Draw(img), ImageDraw.Draw(hmap)
    for _ in range(140):        # roots
        x, y = rng.uniform(0, n), rng.uniform(0, n)
        a = rng.uniform(-0.6, 0.6) + (math.pi / 2 if rng.random() < 0.5 else 0)
        w = int(rng.uniform(2, 9))
        tone = tuple(int(v) for v in rng.uniform(0.85, 1.15) * np.array([92, 70, 48]))
        pts = []
        for _ in range(int(rng.uniform(8, 30))):
            pts.append((x, y))
            a += rng.normal(0, 0.25)
            x, y = x + math.cos(a) * 14, y + math.sin(a) * 14
        d.line(pts, fill=tone, width=w)
        dh.line(pts, fill=230, width=w)
    a = np.asarray(img).astype(np.float32) / 255
    sp = rng.random((n, n)) < 0.004
    a[sp] = np.array([0.55, 0.48, 0.36])
    hgt = np.asarray(hmap).astype(np.float32) / 255 + layers * 0.3
    return a, hgt


def cell_cobbles(rng, n):
    """Four ballast stone types in 2x2 sub-cells: flint, granite, sandstone, greenstone."""
    m = n // 2
    col = np.zeros((n, n, 3), np.float32)
    hgt = np.zeros((n, n), np.float32)
    for k in range(4):
        a = noise((m, m), rng, 6, 4)
        f = noise((m, m), rng, 64, 2)
        if k == 0:      # flint: dark brown-grey glassy core, chalky white cortex patches
            c = lerp3(np.array([0.16, 0.15, 0.14]), np.array([0.30, 0.26, 0.22]), a)
            cortex = np.clip((noise((m, m), rng, 4, 3) - 0.58) * 6, 0, 1)
            c = lerp3(c, np.array([0.72, 0.70, 0.64]) * (0.85 + 0.3 * f[..., None]), cortex)
            hh = a * 0.3 + cortex * 0.4
        elif k == 1:    # granite: pink-grey with black and white grains
            c = lerp3(np.array([0.55, 0.47, 0.44]), np.array([0.66, 0.60, 0.56]), a)
            g = rng.random((m, m))
            c[g < 0.07] = np.array([0.08, 0.08, 0.08])
            c[g > 0.94] = np.array([0.85, 0.84, 0.80])
            c = ndimage.gaussian_filter(c, (0.7, 0.7, 0))
            hh = f * 0.5
        elif k == 2:    # sandstone: tan, fine grain, faint bedding
            yy = np.mgrid[0:m, 0:m][0].astype(np.float32) / m
            bed = np.sin((yy + a * 0.08) * 2 * math.pi * 9) * 0.5 + 0.5
            c = lerp3(np.array([0.50, 0.40, 0.28]), np.array([0.64, 0.54, 0.38]), np.clip(a * 0.7 + bed * 0.3, 0, 1))
            c *= (0.9 + 0.2 * f)[..., None]
            hh = f * 0.6 + bed * 0.2
        else:           # greenstone / basalt: dark green-grey, fine
            c = lerp3(np.array([0.17, 0.19, 0.17]), np.array([0.29, 0.31, 0.27]), a) * (0.9 + 0.2 * f)[..., None]
            hh = f * 0.4
        # sea wear: a pale salt/lime film in the hollows
        film = np.clip(noise((m, m), rng, 10, 3) * 2 - 1.15, 0, 0.35)
        c = lerp3(c, np.array([0.62, 0.60, 0.55]), film)
        oy, ox = (k // 2) * m, (k % 2) * m
        col[oy:oy + m, ox:ox + m] = c
        hgt[oy:oy + m, ox:ox + m] = hh
    return col, hgt


def shell_fragment(rng, s):
    """One broken shell fragment as (RGBA image, height image), size ~s px."""
    w = max(6, int(s))
    img = Image.new("RGBA", (w * 2, w * 2), (0, 0, 0, 0))
    hm = Image.new("L", (w * 2, w * 2), 0)
    d, dh = ImageDraw.Draw(img), ImageDraw.Draw(hm)
    kind = rng.random()
    cx = cy = w
    if kind < 0.18:     # whole small clam (quahog) valve: rounded triangle, rings, purple edge
        pts = [(cx + math.cos(a) * w * (0.85 + 0.12 * math.cos(3 * a)), cy + math.sin(a) * w * 0.8) for a in np.linspace(0, 2 * math.pi, 28)]
        base = tuple(int(v) for v in np.array([205, 196, 180]) * rng.uniform(0.8, 1.0))
        d.polygon(pts, fill=base + (255,))
        dh.polygon(pts, fill=150)
        for k in range(1, 6):
            q = [(cx + (x - cx) * k / 6, cy + (y - cy) * k / 6) for x, y in pts]
            d.line(q + [q[0]], fill=tuple(int(v * 0.86) for v in base) + (255,), width=1)
            dh.line(q + [q[0]], fill=190, width=1)
        if rng.random() < 0.6:
            d.line(pts[16:24], fill=(110, 80, 120, 255), width=max(2, w // 6))
    else:               # broken oyster/clam piece: jagged polygon, chalky
        n = int(rng.uniform(5, 9))
        ang = np.sort(rng.uniform(0, 2 * math.pi, n))
        pts = [(cx + math.cos(a) * w * rng.uniform(0.45, 1.0), cy + math.sin(a) * w * rng.uniform(0.35, 0.8)) for a in ang]
        t = rng.random()
        base = (np.array([210, 200, 180]) * (0.6 + 0.4 * t)).astype(int)     # bleached cream to grey
        if rng.random() < 0.18:
            base = (base * np.array([0.85, 0.84, 0.86])).astype(int)          # blue-grey weathered
        if rng.random() < 0.15:
            base = (base * np.array([0.9, 0.82, 0.68])).astype(int)           # tan, iron-stained
        if rng.random() < 0.12:
            base = np.array([95, 82, 70])                                     # dark (stained) piece
        d.polygon(pts, fill=tuple(int(v) for v in base) + (255,))
        dh.polygon(pts, fill=int(rng.uniform(90, 160)))
        for _ in range(3):
            i = int(rng.integers(0, n))
            d.line([pts[i], (cx, cy)], fill=tuple(int(v * 0.88) for v in base) + (255,), width=1)
    # shading: a light gradient across the piece, chalky grain, darker broken rim
    a = np.asarray(img).astype(np.float32)
    hh, ww = a.shape[:2]
    gy, gx = np.mgrid[0:hh, 0:ww].astype(np.float32)
    ang = rng.uniform(0, 6.28)
    grad = 0.82 + 0.3 * ((gx * math.cos(ang) + gy * math.sin(ang)) / max(hh, ww))
    grain = 0.88 + 0.24 * rng.random((hh, ww)).astype(np.float32)
    alpha = a[..., 3] / 255.0
    rim = np.clip(alpha - ndimage.minimum_filter(alpha, 3), 0, 1)
    a[..., :3] *= (grad * grain * (1 - 0.35 * rim))[..., None]
    a[..., :3] = ndimage.gaussian_filter(a[..., :3], (0.6, 0.6, 0))
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    rot = rng.uniform(0, 360)
    return img.rotate(rot, Image.BICUBIC, expand=True), hm.rotate(rot, Image.BICUBIC, expand=True)


def cell_midden(rng, n):
    """Midden ground: dark shelly soil packed with broken oyster and clam."""
    soil = lerp3(np.array([0.14, 0.12, 0.10]), np.array([0.24, 0.20, 0.16]), noise((n, n), rng, 8, 4))
    img = Image.fromarray((soil * 255).astype(np.uint8)).convert("RGBA")
    hm = Image.fromarray((noise((n, n), rng, 32, 3) * 60).astype(np.uint8))
    px_m = n / 2.5
    for _ in range(int(n * n / 260)):          # middens are packed with shell
        fr, fh = shell_fragment(rng, rng.uniform(0.012, 0.05) * px_m)
        x, y = int(rng.uniform(0, n - fr.size[0])), int(rng.uniform(0, n - fr.size[1]))
        img.alpha_composite(fr, (x, y))
        hm.paste(fh, (x, y), fr.split()[3])
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    return a, np.asarray(hm).astype(np.float32) / 255


def build_textures():
    rng = np.random.default_rng(1585)
    col = np.zeros((SIZE, SIZE, 3), np.float32)
    hgt = np.zeros((SIZE, SIZE), np.float32)
    for i, fn in enumerate((cell_oyster, cell_peat, cell_cobbles, cell_midden)):
        c, h = fn(rng, C2)
        oy, ox = (i // 2) * C2, (i % 2) * C2
        col[oy:oy + C2, ox:ox + C2] = c
        hgt[oy:oy + C2, ox:ox + C2] = h
        print("shore atlas cell", fn.__name__)
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).save(os.path.join(TEX, "T_ShoreProps_D.png"), optimize=True)
    Image.fromarray(normal_from_height(ndimage.gaussian_filter(hgt, 1.0), 6.0)).save(os.path.join(TEX, "T_ShoreProps_N.png"), optimize=True)
    # shell hash patch (1.6 m)
    n = 2048
    px_m = n / 1.6
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    hm = Image.new("L", (n, n), 0)
    rr = random.Random(1586)
    import gen_litter as gl
    pts = [(rr.uniform(0.04, 0.96) * n, rr.uniform(0.04, 0.96) * n) for _ in range(5200)]
    ph = rng.uniform(0, 6.28, 3)

    def drift_keep(x, y):
        """An irregular drift, not the patch square: lobed rim, thinning to scattered pieces."""
        u, v = x / n - 0.5, y / n - 0.5
        th = math.atan2(v, u)
        rad = 0.30 + 0.07 * math.sin(3 * th + ph[0]) + 0.04 * math.sin(5 * th + ph[1]) + 0.03 * math.sin(9 * th + ph[2])
        return min(1.0, max(0.0, (rad - math.hypot(u, v)) / 0.10 + 0.08))
    for x, y in pts:
        if rng.random() > drift_keep(x, y):
            continue
        fr, fh = shell_fragment(rng, rng.uniform(0.01, 0.045) * px_m)
        p = (int(x - fr.size[0] / 2), int(y - fr.size[1] / 2))
        if p[0] < 0 or p[1] < 0 or p[0] + fr.size[0] > n or p[1] + fr.size[1] > n:
            continue
        img.alpha_composite(fr, p)
        hm.paste(fh, p, fr.split()[3])
    a = np.asarray(img).copy()
    a[..., 3] = np.where(a[..., 3] > 100, 255, 0)
    Image.fromarray(a).save(os.path.join(TEX, "T_ShellHash_D.png"), optimize=True)
    Image.fromarray(normal_from_height(np.asarray(hm).astype(np.float32) / 255, 5.0)).save(os.path.join(TEX, "T_ShellHash_N.png"), optimize=True)
    print("shell hash cover %.0f%%" % (100 * (a[..., 3] > 0).mean()))


# ----------------------------------------------------------------------------- meshes

def cell_rect(i, sub=None):
    """Blender UV rect (u0, v0, u1, v1) of atlas cell i (row 0 at the image top); sub = 0..3 for the cobble sub-cells."""
    cx, cy = i % 2, i // 2
    u0, v1 = cx * 0.5, 1 - cy * 0.5
    if sub is None:
        return u0, v1 - 0.5, u0 + 0.5, v1
    sx, sy = sub % 2, sub // 2
    return u0 + sx * 0.25, v1 - (sy + 1) * 0.25, u0 + (sx + 1) * 0.25, v1 - sy * 0.25


def mk_mesh(name, verts, faces, uvs, slot):
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    mat = bpy.data.materials.get(slot) or bpy.data.materials.new(slot)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def join(obs, name):
    import bpy
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


def decimated(ob, ratio, name):
    import bpy
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name
    bpy.context.scene.collection.objects.link(c)
    m = c.modifiers.new("dec", "DECIMATE")
    m.ratio = ratio
    bpy.context.view_layer.objects.active = c
    bpy.ops.object.modifier_apply(modifier="dec")
    return c


def oyster_shell(rng, name, L, rect):
    """One cupped, ruffle-edged oyster valve with thickness. L = length (m)."""
    rings, segs = 4, 10
    W = L * rng.uniform(0.5, 0.7)
    cup = L * rng.uniform(0.08, 0.16)
    thick = 0.006
    ph = rng.uniform(0, 6.28)
    verts, uvs, faces = [], [], []
    u0, v0, u1, v1 = rect
    ou, ov = rng.uniform(0.1, 0.5), rng.uniform(0.15, 0.55)       # which stretch of the big valve texture
    for side in (0, 1):
        verts.append((0.0, 0.0, cup + (0 if side == 0 else -thick)))
        uvs.append((u0 + (ou + 0.2) * (u1 - u0), v0 + (1 - ov) * (v1 - v0)))
        for r in range(1, rings + 1):
            t = r / rings
            for s in range(segs):
                a = 2 * math.pi * s / segs
                rad = t * (1 + 0.12 * math.sin(3 * a + ph) + 0.08 * rng.normal())
                x, y = math.cos(a) * rad * L * 0.5, math.sin(a) * rad * W * 0.5
                z = cup * (1 - t * t) + (0.004 * math.sin(7 * a + ph) * t ** 3 if r == rings else 0) - (thick if side else 0)
                verts.append((x, y, z))
                uvs.append((u0 + (ou + 0.2 + x / L * 0.4) * (u1 - u0), v0 + (1 - ov - y / L * 0.4) * (v1 - v0)))
    per = 1 + rings * segs

    def vid(side, r, s):
        return side * per + (0 if r == 0 else 1 + (r - 1) * segs + s % segs)
    for side in (0, 1):
        for s in range(segs):
            tri = (vid(side, 0, 0), vid(side, 1, s), vid(side, 1, s + 1))
            faces.append(tri if side == 0 else tri[::-1])
            for r in range(1, rings):
                q = (vid(side, r, s), vid(side, r + 1, s), vid(side, r + 1, s + 1), vid(side, r, s + 1))
                faces.append(q if side == 0 else q[::-1])
    for s in range(segs):       # rim
        faces.append((vid(0, rings, s), vid(1, rings, s), vid(1, rings, s + 1), vid(0, rings, s + 1)))
    return mk_mesh(name, verts, faces, uvs, "M_ShoreProps")


def oyster_clump(seed, name):
    import bpy
    from mathutils import Euler, Vector
    rng = np.random.default_rng(seed)
    obs = []
    n = int(rng.integers(12, 20))
    for k in range(n):
        ob = oyster_shell(rng, "%s_%d" % (name, k), rng.uniform(0.07, 0.15), cell_rect(0))
        r = rng.uniform(0, 0.16) * (k / n) ** 0.5
        a = rng.uniform(0, 2 * math.pi)
        # reef oysters grow upright and lean on each other; a few lie flat at the foot
        tilt = rng.uniform(55, 85) if rng.random() < 0.7 else rng.uniform(0, 25)
        ob.rotation_euler = Euler((math.radians(tilt), 0, a + math.pi / 2), "XYZ")
        ob.location = Vector((math.cos(a) * r, math.sin(a) * r, rng.uniform(0.0, 0.05) + (0.04 if tilt > 50 else 0)))
        obs.append(ob)
    ob = join(obs, name)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def cobble(seed, name, sub):
    import bmesh
    import bpy
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    sx, sy, sz = rng.uniform(0.09, 0.16), rng.uniform(0.07, 0.12), rng.uniform(0.045, 0.08)
    ph = rng.uniform(0, 6.28, 3)
    for v in bm.verts:
        x, y, z = v.co
        k = 1 + 0.08 * math.sin(2.1 * x + ph[0]) * math.cos(1.7 * y + ph[1]) + 0.05 * math.sin(3.3 * z + ph[2])
        v.co = (x * sx * k, y * sy * k, z * sz * k + sz * 0.75)     # sits on the ground, a little buried
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    u0, v0, u1, v1 = cell_rect(2, sub)
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            x, y, z = me.vertices[me.loops[li].vertex_index].co
            a = math.atan2(y, x) / (2 * math.pi) + 0.5
            b = (z / (2 * sz) + 0.5) * 0.9
            uvl.data[li].uv = (u0 + (0.05 + 0.9 * a) * (u1 - u0), v0 + (0.05 + 0.9 * min(1, max(0, b))) * (v1 - v0))
    mat = bpy.data.materials.get("M_ShoreProps") or bpy.data.materials.new("M_ShoreProps")
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def peat_block(seed, name):
    import bmesh
    import bpy
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
    L, W, H = rng.uniform(0.7, 1.2), rng.uniform(0.45, 0.7), rng.uniform(0.3, 0.45)
    ph = rng.uniform(0, 6.28, 4)
    for v in bm.verts:
        x, y, z = v.co
        # spherify the cube a little, then lumpy noise: a wave-rounded slab of bank, not a box
        ln = math.sqrt(x * x + y * y + z * z) + 1e-6
        x, y, z = (x * 0.55 + 0.45 * x / ln * 0.6, y * 0.55 + 0.45 * y / ln * 0.6, z * 0.55 + 0.45 * z / ln * 0.6)
        k = (1 + 0.22 * math.sin(4.3 * x + ph[0]) * math.cos(3.1 * y + ph[1]) + 0.14 * math.sin(6.7 * z + ph[2])
             + 0.08 * math.sin(11 * x + 7 * y + ph[3]))
        top = 1 - 0.35 * max(0, z) * (abs(x) + abs(y))
        v.co = (x * L * k * top, y * W * k * top, (z + 0.5) * H * (0.85 + 0.15 * k) - 0.08)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    u0, v0, u1, v1 = cell_rect(1)
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        p.use_smooth = True
        nx, ny, nz = p.normal
        for li in p.loop_indices:
            x, y, z = me.vertices[me.loops[li].vertex_index].co
            a, b = (y, z) if abs(nx) >= max(abs(ny), abs(nz)) else ((x, z) if abs(ny) >= abs(nz) else (x, y))
            uvl.data[li].uv = (u0 + (0.5 + a / 1.4) * (u1 - u0), v0 + (0.5 + b / 1.4) * (v1 - v0))
    mat = bpy.data.materials.get("M_ShoreProps") or bpy.data.materials.new("M_ShoreProps")
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    # a few roots sticking out of the cut face
    roots = [ob]
    for k in range(int(rng.integers(4, 8))):
        bpy.ops.mesh.primitive_cylinder_add(vertices=5, radius=rng.uniform(0.008, 0.025), depth=rng.uniform(0.25, 0.6))
        r = bpy.context.active_object
        r.rotation_euler = (rng.uniform(1.0, 2.1), 0, rng.uniform(0, 6.28))
        r.location = (rng.uniform(-L * 0.4, L * 0.4), rng.uniform(-W * 0.4, W * 0.4), rng.uniform(0.05, H * 0.8))
        r.data.materials.append(mat)
        uv = r.data.uv_layers[0] if r.data.uv_layers else r.data.uv_layers.new(name="UVMap")
        for d in uv.data:      # root strands live in the pale-root part of the peat cell
            d.uv = (u0 + (0.3 + 0.4 * d.uv[0]) * (u1 - u0), v0 + (0.3 + 0.4 * d.uv[1]) * (v1 - v0))
        roots.append(r)
    ob = join(roots, name)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def midden(seed, name, n=26):
    rng = np.random.default_rng(seed)
    A, B, Hm = 2.6, 1.8, rng.uniform(0.35, 0.55)
    ph = rng.uniform(0, 6.28, 3)
    u0, v0, u1, v1 = cell_rect(3)
    verts, uvs, faces = [], [], []
    m = n * 2 // 3
    for j in range(m + 1):
        for i in range(n + 1):
            x = (i / n * 2 - 1) * A * 1.1
            y = (j / m * 2 - 1) * B * 1.1
            r = math.hypot(x / A, y / B) * (1 + 0.12 * math.sin(3 * math.atan2(y, x) + ph[0]))
            z = Hm * max(0.0, 1 - r * r) ** 1.4 + 0.03 * math.sin(5 * x + ph[1]) * math.cos(4 * y + ph[2]) * max(0, 1 - r)
            z -= 0.15 * min(1.0, max(0.0, r - 1.0) * 4)        # skirt into the ground
            verts.append((x, y, z))
            uvs.append((u0 + (x / (A * 2.2) + 0.5) * (u1 - u0), v0 + (y / (A * 2.2) + 0.5) * (v1 - v0)))
    for j in range(m):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    return mk_mesh(name, verts, faces, uvs, "M_ShoreProps")


def patch(name, lod):
    """1.6 m ground patch with drooped edges (same as the litter patches), M_ShellHash."""
    n = 8 if lod == 0 else 2
    verts, uvs, faces = [], [], []
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = i / n, j / n
            x, y = (u - 0.5) * 1.6, (v - 0.5) * 1.6
            e = max(abs(u - 0.5), abs(v - 0.5)) * 2
            verts.append((x, y, 0.012 - 0.04 * max(0.0, e - 0.6) / 0.4))
            uvs.append((u, v))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    return mk_mesh(name, verts, faces, uvs, "M_ShellHash")


MESHES = {     # name: (builder, LOD ratios after LOD0)
    "OysterClumpA": (lambda nm: oyster_clump(11, nm), (0.35, 0.12)),
    "OysterClumpB": (lambda nm: oyster_clump(12, nm), (0.35, 0.12)),
    "OysterClumpC": (lambda nm: oyster_clump(13, nm), (0.35, 0.12)),
    "ShellMidden": (lambda nm: midden(21, nm), (0.3,)),
    "CobbleA": (lambda nm: cobble(31, nm, 0), (0.3,)),
    "CobbleB": (lambda nm: cobble(32, nm, 1), (0.3,)),
    "CobbleC": (lambda nm: cobble(33, nm, 2), (0.3,)),
    "CobbleD": (lambda nm: cobble(34, nm, 3), (0.3,)),
    "PeatBlockA": (lambda nm: peat_block(41, nm), (0.35, 0.12)),
    "PeatBlockB": (lambda nm: peat_block(42, nm), (0.35, 0.12)),
}


def export_meshes():
    tris = {}
    for name, (fn, ratios) in MESHES.items():
        gi.clear()
        base = "SM_Shore_" + name
        ob = fn(base)
        t0 = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        gi.export(os.path.join(FBX, base + "_LOD0.fbx"), [ob])
        lt = [t0]
        for k, r in enumerate(ratios, 1):
            d = decimated(ob, r, base + "_LOD%d" % k)
            lt.append(sum(len(p.vertices) - 2 for p in d.data.polygons))
            gi.export(os.path.join(FBX, base + "_LOD%d.fbx" % k), [d])
        tris[name] = lt
    for lod in (0, 1):
        gi.clear()
        ob = patch("SM_Shore_ShellHash", lod)
        gi.export(os.path.join(FBX, "SM_Shore_ShellHash_LOD%d.fbx" % lod), [ob])
    tris["ShellHash"] = [128, 8]
    gi.clear()
    print("shore meshes (tris per LOD):", tris)
    return tris


# ----------------------------------------------------------------------------- placement

def place():
    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    h = d["h"].astype(np.float64)
    L = d["layers"].astype(np.float32) / 255.0
    sd = d["sd"].astype(np.float64)
    dmarsh = d["dmarsh"].astype(np.float64)
    camp_h = float(d["camp_h"])
    x0, y0, step = float(d["x0"]), float(d["y0"]), float(d["step"])
    rows, cols = h.shape
    xmax, ymax = x0 + (cols - 1) * step, y0 + (rows - 1) * step
    rng = np.random.default_rng(15851)

    def S(a, X, Y):
        return ndimage.map_coordinates(a, [(Y - y0) / step, (X - x0) / step], order=1, mode="nearest")

    def grid(sp):
        """Uniform random candidates at one per sp^2 (no lattice: see natural_scatter.py)."""
        return ns.random_points(rng, x0, y0, xmax, ymax, sp)

    out = {}

    def emit(name, X, Y, lo, hi, z_off=0.0):
        if len(X):
            Z = S(h, X, Y) - camp_h + z_off
            out.setdefault(name, []).append(np.stack([X * 100, -Y * 100, Z * 100, rng.uniform(0, 360, len(X)),
                                                      rng.uniform(lo, hi, len(X))], -1))

    r_camp = lambda X, Y: np.hypot(X, Y)  # noqa: E731
    gy, gx = np.gradient(h, step)
    slope = lambda X, Y: np.hypot(S(gx, X, Y), S(gy, X, Y))  # noqa: E731

    # oyster reefs: patches on the shallow sound flats, mostly off the marsh edges
    X, Y = grid(14.0)
    hh, dm, s = S(h, X, Y), S(dmarsh, X, Y), S(sd, X, Y)
    p = ((hh > -0.45) & (hh < -0.08)).astype(float) * np.where(dm < 60, 0.35, 0.06) * (r_camp(X, Y) > 60)
    m = rng.random(len(X)) < p
    cx, cy = X[m], Y[m]
    reef_X, reef_Y = [], []
    for x, y in zip(cx, cy):
        k = int(rng.integers(4, 16))
        rx, ry = x + rng.normal(0, 3.0, k), y + rng.normal(0, 3.0, k)
        ok = (S(h, rx, ry) > -0.5) & (S(h, rx, ry) < -0.02)
        reef_X.append(rx[ok])
        reef_Y.append(ry[ok])
    RX, RY = np.concatenate(reef_X), np.concatenate(reef_Y)
    which = rng.integers(0, 3, len(RX))
    for i, nm in enumerate(("OysterClumpA", "OysterClumpB", "OysterClumpC")):
        emit(nm, RX[which == i], RY[which == i], 0.8, 1.4, -0.02)

    # shell drifts on the sound beaches: the swash line, and thinner up the beach
    X, Y = grid(3.5)
    hh, sa, s = S(h, X, Y), S(L[..., 0], X, Y), S(sd, X, Y)
    p = (sa > 0.5) * np.clip(1 - np.abs(hh - 0.12) / 0.45, 0, 1) * 0.45 * (r_camp(X, Y) > 35)
    m = rng.random(len(X)) < p
    SX, SY = X[m], Y[m]
    keep = ns.thin_min_distance(SX, SY, 1.2, rng)
    SX, SY = SX[keep], SY[keep]

    # shell middens: low shell mounds on the upland edge just above the water, more toward the south end (Wanchese)
    X, Y = grid(40.0)
    hh, s, f = S(h, X, Y), S(sd, X, Y), S(L[..., 2], X, Y)
    cand = (s > 12) & (s < 60) & (hh > 0.8) & (hh < 3.5) & (slope(X, Y) < 0.08) & (r_camp(X, Y) > 450)
    X, Y = X[cand], Y[cand]
    south = np.clip((-Y - 3000) / 2500, 0, 1)
    pr = 0.04 + 0.16 * south
    m = rng.random(len(X)) < pr
    MX, MY = X[m], Y[m]
    keep = []                    # at least 250 m apart
    for i in range(len(MX)):
        if all(math.hypot(MX[i] - MX[j], MY[i] - MY[j]) > 250 for j in keep):
            keep.append(i)
    MX, MY = MX[keep], MY[keep]
    emit("ShellMidden", MX, MY, 0.8, 1.4, -0.05)
    # shell scatter around each midden: drifts and a few clumps tossed on top
    for x, y in zip(MX, MY):
        k = 14
        a, r = rng.uniform(0, 6.28, k), rng.uniform(1.5, 6.5, k)
        SX, SY = np.concatenate([SX, x + np.cos(a) * r]), np.concatenate([SY, y + np.sin(a) * r])
        k = 5
        a, r = rng.uniform(0, 6.28, k), rng.uniform(0, 1.4, k)
        emit("OysterClumpA", x + np.cos(a) * r, y + np.sin(a) * r, 0.7, 1.1, 0.25)

    # all shell drifts at once: overlapping patches get different heights (3 mm steps), so they never z-fight
    lift = ns.stack_layers(SX, SY, 1.6 * 1.3 * 1.2)
    sc_ = rng.uniform(0.6, 1.3, len(SX))
    Z = S(h, SX, SY) - camp_h + lift
    out.setdefault("ShellHash", []).append(np.stack([SX * 100, -SY * 100, Z * 100, rng.uniform(0, 360, len(SX)), sc_], -1))

    # eroding forest shores: where the forest runs right to the water, the bank drops peat, stumps and trees
    X, Y = grid(6.0)
    hh, s, f = S(h, X, Y), S(sd, X, Y), S(L[..., 2], X, Y)
    fx, fy = S(gx, X, Y), S(gy, X, Y)
    g = np.hypot(fx, fy) + 1e-6
    f_in = S(L[..., 2], X + fx / g * 15, Y + fy / g * 15)       # 15 m up the slope
    eroding = (s > -6) & (s < 4) & (hh > -0.35) & (hh < 0.6) & (f_in > 0.6) & (r_camp(X, Y) > 60)
    for nm, pr, lo, hi, zo in (("PeatBlockA", 0.10, 0.7, 1.4, -0.08), ("PeatBlockB", 0.10, 0.7, 1.4, -0.08),
                               ("BeachStump", 0.07, 0.8, 1.2, -0.1), ("BeachLog", 0.05, 0.8, 1.2, -0.05)):
        m = eroding & (rng.random(len(X)) < pr)
        emit(nm, X[m], Y[m], lo, hi, zo)

    # ballast cobbles: spilled at the landing below the camp (wharf), in the swash zone and a small dumped heap
    X, Y = grid(1.2)
    hh = S(h, X, Y)
    wx, wy = -32.0, 377.6            # nearest sound water to the camp (the wharf's shore)
    dw = np.hypot(X - wx, Y - wy)
    p = (dw < 70) * (hh > -0.4) * (hh < 0.5) * 0.18 * np.clip(1 - dw / 70, 0, 1)
    m = rng.random(len(X)) < p
    CX, CY = X[m], Y[m]
    hx, hy = wx + 18, wy - 8         # the heap, just west of the wharf root
    a, r = rng.uniform(0, 6.28, 60), np.abs(rng.normal(0, 1.1, 60))
    CX, CY = np.concatenate([CX, hx + np.cos(a) * r]), np.concatenate([CY, hy + np.sin(a) * r])
    w = rng.integers(0, 4, len(CX))
    for i, nm in enumerate(("CobbleA", "CobbleB", "CobbleC", "CobbleD")):
        emit(nm, CX[w == i], CY[w == i], 0.7, 1.6, -0.02)

    # write per 800 m cell
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    CULL = {"OysterClumpA": (4500, 6000, False), "OysterClumpB": (4500, 6000, False), "OysterClumpC": (4500, 6000, False),
            "ShellHash": (3000, 4000, False), "ShellMidden": (15000, 18000, True),
            "CobbleA": (3500, 4500, False), "CobbleB": (3500, 4500, False), "CobbleC": (3500, 4500, False),
            "CobbleD": (3500, 4500, False), "PeatBlockA": (8000, 10000, True), "PeatBlockB": (8000, 10000, True),
            "BeachStump": (12000, 15000, True), "BeachLog": (15000, 18000, True)}
    MESH = {k: "/Game/Art/Island/Shore/SM_Shore_" + k for k in CULL}
    MESH["BeachStump"] = "/Game/Art/Buildings/SM_Bld_Stump"
    MESH["BeachLog"] = "/Game/Art/Buildings/SM_Bld_DeadfallLog"
    summary = {"cell_m": CELL_M, "sets": {}, "total": 0}
    for name, parts in sorted(out.items()):
        a = np.concatenate(parts)
        bx = np.floor((a[:, 0] / 100.0) / CELL_M).astype(int)
        by = np.floor((-a[:, 1] / 100.0) / CELL_M).astype(int)
        files = {}
        for cx_, cy_ in sorted(set(zip(bx.tolist(), by.tolist()))):
            m = (bx == cx_) & (by == cy_)
            fn = "Shore_%s__%d_%d.csv" % (name, cx_, cy_)
            with open(os.path.join(OUT, fn), "w", newline="") as fh:
                wr = csv.writer(fh)
                wr.writerow(["x_cm", "y_cm", "z_cm", "yaw_deg", "scale"])
                for row in a[m]:
                    wr.writerow(["%.0f" % row[0], "%.0f" % row[1], "%.1f" % row[2], "%.0f" % row[3], "%.2f" % row[4]])
            files[fn] = int(m.sum())
        cs, ce, coll = CULL[name]
        summary["sets"][name] = dict(count=int(len(a)), files=files, cull_start=cs, cull_end=ce, collision=coll, mesh=MESH[name])
        summary["total"] += int(len(a))
        print("%-14s %6d in %d cells" % (name, len(a), len(files)))
    summary["middens_ue_cm"] = [[round(float(x * 100)), round(float(-y * 100))] for x, y in zip(MX, MY)]
    summary["ballast_heap_ue_cm"] = [round(hx * 100), round(-hy * 100)]
    json.dump(summary, open(os.path.join(OUT, "shore_summary.json"), "w"), indent=1)
    print("shore total", summary["total"], "middens", len(MX))
    return summary


# ----------------------------------------------------------------------------- preview render

def render_previews():
    """Cycles CPU render of every prop on a sand plane, textured from the atlas."""
    import bpy
    gi.clear()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 48
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.view_settings.view_transform = "Filmic" if "Filmic" in [v.identifier for v in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Standard"
    atlas = bpy.data.images.load(os.path.join(TEX, "T_ShoreProps_D.png"))
    hash_img = bpy.data.images.load(os.path.join(TEX, "T_ShellHash_D.png"))

    def tex_mat(name, img, alpha=False):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.85
        if alpha:
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
            m.blend_method = "CLIP" if hasattr(m, "blend_method") else None
        return m
    mp, mh = tex_mat("M_ShoreProps_prev", atlas), tex_mat("M_ShellHash_prev", hash_img, True)
    sand = bpy.data.materials.new("sand")
    sand.use_nodes = True
    sand.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.36, 0.26, 1)
    sand.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.context.active_object.data.materials.append(sand)
    items = []
    layout = [("OysterClumpA", (-1.6, 0.9)), ("OysterClumpB", (-1.1, 0.5)), ("OysterClumpC", (-0.5, 1.0)),
              ("CobbleA", (0.4, 0.2)), ("CobbleB", (0.75, 0.35)), ("CobbleC", (0.55, -0.1)), ("CobbleD", (0.95, 0.0)),
              ("PeatBlockA", (1.9, 1.3)), ("PeatBlockB", (2.7, 0.6)), ("ShellMidden", (-1.0, 3.4))]
    for name, (x, y) in layout:
        ob = MESHES[name][0]("prev_" + name)
        ob.location = (x, y, 0)
        ob.data.materials.clear()
        ob.data.materials.append(mp)
        items.append(ob)
    for x, y in ((0.2, -0.9), (-1.3, -0.4), (1.6, -0.6)):
        ob = patch("prev_hash", 0)
        ob.location = (x, y, 0)
        ob.data.materials.clear()
        ob.data.materials.append(mh)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.location = (0.4, -4.6, 2.3)
    cam.rotation_euler = (math.radians(62), 0, 0)
    cam.data.lens = 30
    sc.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
    sc.collection.objects.link(sun)
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.62, 0.72, 1)
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7
    sc.render.filepath = os.path.join(PREV, "Shore_Props.png")
    bpy.ops.render.render(write_still=True)
    print("preview", sc.render.filepath)


def main():
    args = sys.argv[1:]
    build_textures()
    summary = place()
    if "--no-fbx" not in args:
        summary["tris"] = export_meshes()
        json.dump(summary, open(os.path.join(OUT, "shore_summary.json"), "w"), indent=1)
    if "--no-render" not in args:
        render_previews()


if __name__ == "__main__":
    main()
