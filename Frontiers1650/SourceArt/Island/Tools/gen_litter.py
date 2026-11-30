"""
Leaf-litter patches for the Roanoke Island forest floor (neb: "ground decals of leaves / dead branches / twigs").

Real decals need the deferred decal path, which the Quest build (mobile forward, no Mobile HDR) doesn't have. These are
low ground-hugging meshes instead: a 1.6 m patch with ragged, alpha-masked edges whose texture is a pile of dry photo
leaves, so the forest floor gets real leaf silhouettes and edges on top of the tiling ground material. Edges droop
4 cm into the ground, so the patch never shows a floating rim on gentle slopes.

Atlas T_Litter_D/_N (4096^2; Quest cooks it to 2048 through the device-profile cap), four 2048 px cells (1280 px/m):
  oak       live oak + water oak leaves, curled and brown, a few twigs          (under oaks)
  pine      loblolly / longleaf needle straw, orange-brown, a few cone scales   (under pines)
  sweetgum  star-shaped sweetgum and black gum leaves, spiky gumballs            (under sweetgum / black gum)
  mixed     all of the above with more twigs                                    (elsewhere in the forest)
Leaves come from the same CC0 ambientCG scans as the canopy (SourceArt/PBR/ambientcg), recoloured to dry browns by
luminance; lower layers are darkened so the pile reads as depth.

Meshes FBX/Litter/SM_Litter_<Cell>_LOD0/1.fbx (8x8 grid = 128 tris; LOD1 2x2 = 8 tris), slot M_Litter, vertex colour
R = G = 0 (no wind sway in the foliage material), normals up.
Placement Masks/Scatter/Litter/Litter_<Cell>.csv within LITTER_RADIUS of the camp on forest floor, typed by the
nearest canopy tree, kept off the camp, the creek and slopes over ~7 deg.

Run: python gen_litter.py   (bpy 5.x for the meshes; --no-fbx skips them)
"""
import csv
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "Trees", "Tools"))
import composite_leaf_atlas as cla  # noqa: E402
import gen_island as gi  # noqa: E402
import natural_scatter as ns  # noqa: E402

TEX = os.path.join(HERE, "..", "..", "Trees", "Textures")
OUT_FBX = os.path.join(gi.OUT_FBX, "Litter")
OUT_CSV = os.path.join(gi.OUT_MASK, "Scatter", "Litter")
for d_ in (OUT_FBX, OUT_CSV):
    os.makedirs(d_, exist_ok=True)

SIZE = 4096
CELL = SIZE // 2
PATCH_M = 1.6
PX_PER_M = CELL / PATCH_M
CELLS = ["oak", "pine", "sweetgum", "mixed"]
LITTER_RADIUS = 350.0
SPACING = 3.4

# Darker than the first pass: the PC saw pale ovals on the forest floor (2026-11-29). Shaded, damp litter under a
# canopy sits close to the forest-floor ground texture in value, so patches blend in instead of standing out.
_DIM = 0.74
DRY = [tuple(c * _DIM for c in rgb) for rgb in
       [(0.60, 0.46, 0.29), (0.52, 0.32, 0.17), (0.36, 0.25, 0.15), (0.47, 0.41, 0.32), (0.66, 0.52, 0.34),
        (0.42, 0.37, 0.21)]]
STRAW = [tuple(c * 0.8 for c in rgb) for rgb in [(0.64, 0.42, 0.22), (0.58, 0.36, 0.18), (0.70, 0.52, 0.32), (0.48, 0.32, 0.18)]]


def dry(sprite, col, rng):
    """Recolour a green photo leaf to a dry brown, keeping its luminance detail (veins, curl, shading)."""
    rgba, nrm = sprite
    a = np.asarray(rgba, np.float32)
    lum = a[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    m = a[..., 3] > 100
    mean = max(1.0, float(lum[m].mean())) if m.any() else 128.0
    k = np.clip(lum / mean, 0.45, 1.45)[..., None]
    j = rng.uniform(0.88, 1.12)
    jitter = np.array([j * rng.uniform(0.97, 1.03), j * rng.uniform(0.97, 1.03), j * rng.uniform(0.94, 1.0)], np.float32)
    rgb = np.clip(np.array(col, np.float32) * jitter * k * 255.0, 0, 255)
    out = np.concatenate([rgb, a[..., 3:4]], -1).astype(np.uint8)
    return Image.fromarray(out, "RGBA"), nrm


def shade(sprite, f):
    rgba, nrm = sprite
    r, g, b, a = rgba.split()
    return Image.merge("RGBA", [c.point(lambda v: int(v * f)) for c in (r, g, b)] + [a]), nrm


def disc_points(rng, n, cell):
    """Points in the patch: a union of 3-5 overlapping lobes of different size, each with a noisy rim, so the outline
    is an irregular drift rather than an oval; density thins out over the outer half so edges feather away."""
    blobs = []
    for k in range(rng.randint(3, 5)):
        r0 = rng.uniform(0.38, 0.6) if k else rng.uniform(0.6, 0.74)
        a, d = rng.uniform(0, 6.28), (0.0 if k == 0 else rng.uniform(0.2, max(0.25, 0.97 - r0)))
        blobs.append((d * math.cos(a), d * math.sin(a), r0, rng.uniform(0, 6.28), rng.uniform(0.08, 0.18), rng.randint(3, 6)))
    pts = []
    tries = 0
    while len(pts) < n and tries < n * 30:
        tries += 1
        x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
        best = -9.0     # 1 at a lobe centre, 0 at its rim, negative outside
        for bx, by, r0, ph, amp, lob in blobs:
            th = math.atan2(y - by, x - bx)
            edge = r0 * (1 + amp * math.sin(lob * th + ph) + 0.5 * amp * math.sin((2 * lob + 1) * th + 2 * ph))
            best = max(best, 1 - math.hypot(x - bx, y - by) / edge)
        if best <= -0.5 or math.hypot(x, y) > 0.98:
            continue
        # full density inside, thinning toward the rim, then a few strays beyond it so the edge never reads as a line
        keep = min(1.0, best / 0.4) ** 1.3 if best > 0 else 0.22 * (1 + best / 0.5) ** 2
        if rng.random() < keep:
            pts.append(((x * 0.44 + 0.5) * cell, (y * 0.44 + 0.5) * cell))   # sprites stay inside the cell
    return pts


def twig_layer(img, rng, n, cell, col=(70, 52, 36, 255)):
    d = ImageDraw.Draw(img)
    for _ in range(n):
        cx, cy = rng.uniform(0.15, 0.85) * cell, rng.uniform(0.15, 0.85) * cell
        L = rng.uniform(0.08, 0.3) * PX_PER_M
        a = rng.uniform(0, math.pi)
        w = max(3, int(rng.uniform(0.004, 0.009) * PX_PER_M))
        pts = []
        for t in np.linspace(-0.5, 0.5, 6):
            pts.append((cx + math.cos(a) * L * t + rng.uniform(-3, 3), cy + math.sin(a) * L * t + rng.uniform(-3, 3)))
        d.line(pts, fill=col, width=w, joint="curve")
        for _k in range(rng.randint(0, 2)):
            p = pts[rng.randint(1, 4)]
            b = a + rng.choice([-1, 1]) * rng.uniform(0.4, 0.9)
            l2 = L * rng.uniform(0.15, 0.35)
            d.line([p, (p[0] + math.cos(b) * l2, p[1] + math.sin(b) * l2)], fill=col, width=max(2, w - 2))


def gumball(img, nrm, rng, xy, r):
    """Sweetgum fruit: a dark spiky ball with a rounded normal."""
    d = ImageDraw.Draw(img)
    pts = []
    for k in range(28):
        th = 2 * math.pi * k / 28
        rr = r * (1.22 if k % 2 else 0.92)
        pts.append((xy[0] + math.cos(th) * rr, xy[1] + math.sin(th) * rr))
    c = rng.choice([(58, 42, 28), (74, 54, 34), (48, 36, 26)])
    d.polygon(pts, fill=c + (255,))
    d.ellipse([xy[0] - r * 0.35, xy[1] - r * 0.35, xy[0] + r * 0.05, xy[1] + r * 0.05], fill=(min(255, c[0] + 30), min(255, c[1] + 22), min(255, c[2] + 14), 255))
    yy, xx = np.mgrid[-int(r * 1.3):int(r * 1.3) + 1, -int(r * 1.3):int(r * 1.3) + 1]
    rr = np.hypot(xx, yy) / (r * 1.1)
    m = rr < 1
    nz = np.sqrt(np.clip(1 - rr ** 2, 0, 1))
    n = np.stack([xx / (r * 1.1), -yy / (r * 1.1), nz], -1)
    patch = ((n * 0.5 + 0.5) * 255).astype(np.uint8)
    pim = Image.fromarray(patch, "RGB")
    mim = Image.fromarray((m * 255).astype(np.uint8), "L")
    nrm.paste(pim, (int(xy[0] - r * 1.3), int(xy[1] - r * 1.3)), mim)


def build_cell(kind, S, rng):
    cell = CELL
    img = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    nrm = Image.new("RGB", (cell, cell), (128, 128, 255))
    px_m = PX_PER_M
    # (sprite set, real leaf length m, weight, palette)
    if kind == "oak":
        mix = [(S["LeafSet005"], 0.07, 0.7, DRY), (S["LeafSet009"], 0.055, 0.3, DRY)]   # 009 alone reads as pebbles
        n, twigs, straw = 1500, 10, 0
    elif kind == "pine":
        mix = [(S["LeafSet009"], 0.05, 0.05, DRY)]
        n, twigs, straw = 60, 6, 2600
    elif kind == "sweetgum":
        mix = [(S["LeafSet010"], 0.12, 0.7, DRY), (S["LeafSet009"], 0.07, 0.3, DRY)]
        n, twigs, straw = 650, 8, 0
    else:
        mix = [(S["LeafSet005"], 0.075, 0.45, DRY), (S["LeafSet009"], 0.055, 0.2, DRY), (S["LeafSet010"], 0.12, 0.3, DRY)]
        n, twigs, straw = 900, 18, 700
    # bottom layer: twigs, then straw and leaves interleaved, darkest first
    twig_layer(img, rng, twigs // 2, cell)
    pts = disc_points(rng, n + straw, cell)
    rng.shuffle(pts)
    blades = [s for s in S["Foliage006"] if s[0].size[1] > 5 * s[0].size[0]]
    weights = np.array([w for _, _, w, _ in mix])
    weights = weights / weights.sum()
    total = len(pts)
    def small(spr, sc, sx):
        rgba, nm = spr
        size = (max(2, int(rgba.size[0] * sc * sx)), max(2, int(rgba.size[1] * sc)))
        return rgba.resize(size, Image.LANCZOS), nm.resize(size, Image.LANCZOS)

    for k, (x, y) in enumerate(pts):
        depth = 0.55 + 0.45 * (k / max(1, total - 1))
        if straw and rng.random() < straw / (n + straw):
            spr = rng.choice(blades)
            length = rng.uniform(0.12, 0.22) * px_m
            s2 = shade(dry(small(spr, length / spr[0].size[1], 0.6), rng.choice(STRAW), rng), depth)
        else:
            j = int(np.searchsorted(np.cumsum(weights), rng.random()))
            sprs, real, _, pal = mix[min(j, len(mix) - 1)]
            spr = rng.choice(sprs)
            if max(spr[0].size) > 900 and real < 0.1:
                spr = min(sprs, key=lambda s: max(s[0].size))
            sc = real * rng.uniform(0.8, 1.2) * px_m / max(spr[0].size)
            s2 = shade(dry(small(spr, sc, rng.uniform(0.75, 1.0)), rng.choice(pal), rng), depth)
        cla.place(img, nrm, s2, (x, y), 1.0, rng.uniform(0, 360))
    twig_layer(img, rng, twigs - twigs // 2, cell)
    if kind in ("sweetgum", "mixed"):
        for _ in range(26 if kind == "sweetgum" else 8):
            x, y = rng.choice(pts)
            gumball(img, nrm, rng, (x, y), 0.015 * px_m * rng.uniform(0.85, 1.15))
    return img, nrm


def build_atlas():
    rng = random.Random(1651)
    S = {k: cla.sprites(k) for k in ("LeafSet009", "LeafSet010", "LeafSet005", "Foliage006")}
    atlas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    natlas = Image.new("RGB", (SIZE, SIZE), (128, 128, 255))
    for i, kind in enumerate(CELLS):
        img, nrm = build_cell(kind, S, rng)
        ox, oy = (i % 2) * CELL, (i // 2) * CELL
        atlas.paste(cla.finish(img), (ox, oy))
        natlas.paste(nrm, (ox, oy))
        print("litter cell", kind, "cover %.0f%%" % (100 * (np.asarray(img)[..., 3] > 110).mean()))
    atlas.save(os.path.join(TEX, "T_Litter_D.png"), optimize=True)
    natlas.save(os.path.join(TEX, "T_Litter_N.png"), optimize=True)


def cell_uv(i):
    """Blender UV (v up) of atlas cell i (row 0 at the top of the image)."""
    cx, cy = i % 2, i // 2
    return cx * 0.5, 1 - (cy + 1) * 0.5, (cx + 1) * 0.5, 1 - cy * 0.5


def build_mesh(i, kind, lod):
    import bpy
    n = 8 if lod == 0 else 2
    u0, v0, u1, v1 = cell_uv(i)
    verts, uvs, faces = [], [], []
    for r in range(n + 1):
        for c in range(n + 1):
            x = (c / n - 0.5) * PATCH_M
            y = (r / n - 0.5) * PATCH_M
            rr = math.hypot(x, y) / (PATCH_M * 0.5)
            z = 0.015 - 0.055 * min(1.0, max(0.0, (rr - 0.55) / 0.45)) ** 2
            verts.append((x, y, z))
            uvs.append((u0 + (u1 - u0) * c / n, v0 + (v1 - v0) * r / n))
    for r in range(n):
        for c in range(n):
            a = r * (n + 1) + c
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    name = "SM_Litter_%s%s" % (kind.capitalize(), "" if lod == 0 else "_LOD1")
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    me.uv_layers.new(name="Lightmap")
    col = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
    for v in col.data:
        v.color = (0.0, 0.0, 0.5, 1.0)
    loop_n = []
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]
            me.uv_layers["Lightmap"].data[li].uv = uvs[me.loops[li].vertex_index]
            loop_n.append((0.0, 0.0, 1.0))
    me.normals_split_custom_set(loop_n)
    mat = bpy.data.materials.get("M_Litter") or bpy.data.materials.new("M_Litter")
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def place():
    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    h = d["h"].astype(np.float64)
    L = d["layers"].astype(np.float64) / 255.0
    camp_h = float(d["camp_h"])
    x0, y0, step = float(d["x0"]), float(d["y0"]), float(d["step"])

    def samp(a, X, Y):
        return ndimage.map_coordinates(a, [(Y - y0) / step, (X - x0) / step], order=1, mode="nearest")
    rng = np.random.default_rng(1652)
    # random, not a jittered grid (rows showed), and no two patch centres closer than 1.3 m
    X, Y = ns.random_points(rng, -LITTER_RADIUS, -LITTER_RADIUS, LITTER_RADIUS, LITTER_RADIUS, SPACING * 0.9,
                            LITTER_RADIUS, 24.0)
    keep = ns.thin_min_distance(X, Y, 1.3, rng)
    X, Y = X[keep], Y[keep]
    forest = samp(L[..., 2], X, Y)
    gy, gx = np.gradient(h, step)
    slope = np.hypot(samp(gx, X, Y), samp(gy, X, Y))
    # the patches are placed level (yaw only): on steeper ground the uphill half sinks in and the downhill rim floats
    ok = (forest > 0.6) & (slope < 0.07) & (samp(h, X, Y) > 0.6)
    X, Y = X[ok], Y[ok]
    # nearest canopy tree decides the litter type; patches thin out away from trees
    groups = {"oak": ("LiveOak", "WaterOak"), "pine": ("LoblollyPine", "LongleafPine", "RedCedar", "BaldCypress"),
              "sweetgum": ("Sweetgum", "BlackGum")}
    pts, kinds = [], []
    for kind, names in groups.items():
        for nm in names:
            p = os.path.join(gi.OUT_MASK, "Scatter", nm + ".csv")
            if os.path.exists(p):
                a = np.loadtxt(p, delimiter=",", skiprows=1, ndmin=2)
                if len(a):
                    near = np.hypot(a[:, 0] / 100, a[:, 1] / 100) < LITTER_RADIUS + 20
                    pts.append(np.stack([a[near, 0] / 100.0, -a[near, 1] / 100.0], -1))
                    kinds += [kind] * int(near.sum())
    pts = np.vstack(pts)
    dist, idx = cKDTree(pts).query(np.stack([X, Y], -1))
    p_keep = np.where(dist < 6.0, 0.8, np.where(dist < 11.0, 0.45, 0.15))
    sel = rng.random(len(X)) < p_keep
    # off the creek and its banks
    try:
        import gen_creek as gc
        F = gc.Field()
        C = gc.Creek(F)
        z, orig, dd, ii, _ = C.surface(X, Y)
        sel &= ~((orig - z > 0.005) | (dd < C.half_w[ii] + 2.0))
    except Exception as e:  # noqa: BLE001
        print("creek mask skipped:", e)
    X, Y, dist, idx = X[sel], Y[sel], dist[sel], idx[sel]
    mixed = rng.random(len(X)) < np.where(dist < 5.0, 0.1, 0.45)      # between trees the litter mixes
    kind = np.array(["mixed" if mx else kinds[i] for i, mx in zip(idx, mixed)])
    sc = rng.uniform(0.6, 1.45, len(X))
    # overlapping patches get different heights (3 mm steps), so they never z-fight with each other
    Z = (samp(h, X, Y) - camp_h + ns.stack_layers(X, Y, PATCH_M * 1.45 * 1.2)) * 100.0
    yaw = rng.uniform(0, 360, len(X))
    # per-axis stretch (FrontiersInstanceField reads optional sx, sy): with the random yaw no two outlines repeat
    asp = np.exp(rng.uniform(-0.35, 0.35, len(X)))
    sx, sy = np.sqrt(asp), 1.0 / np.sqrt(asp)
    counts = {}
    for k in CELLS:
        m = kind == k
        counts[k] = int(m.sum())
        with open(os.path.join(OUT_CSV, "Litter_%s.csv" % k.capitalize()), "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["x_cm", "y_cm", "z_cm", "yaw_deg", "scale", "sx", "sy"])
            for x, y, z, a, s, u, v in zip(X[m], Y[m], Z[m], yaw[m], sc[m], sx[m], sy[m]):
                w.writerow(["%.0f" % (x * 100), "%.0f" % (-y * 100), "%.1f" % z, "%.0f" % a, "%.2f" % s, "%.2f" % u, "%.2f" % v])
    print("litter patches", counts)
    return counts


def main(export=True):
    build_atlas()
    counts = place()
    if export:
        for i, kind in enumerate(CELLS):
            for lod in (0, 1):
                gi.clear()
                ob = build_mesh(i, kind, lod)
                gi.export(os.path.join(OUT_FBX, "SM_Litter_%s_LOD%d.fbx" % (kind.capitalize(), lod)), [ob])
        gi.clear()
    return counts


if __name__ == "__main__":
    main(export="--no-fbx" not in sys.argv)
