"""
Rebuild T_CoastLeaf_D (and a matching T_CoastLeaf_N) from CC0 photo leaves (ambientCG), keeping the exact cell layout
in Textures/atlas_layout.json["coast_cells"], so the UVs on the existing coastal tree meshes still fit.

Sources (CC0 1.0, ambientCG.com, 2K-JPG; extracted to SourceArt/PBR/ambientcg/<id>/ by hand, see README):
  LeafSet019 conifer sprays     -> red cedar, bald cypress
  LeafSet009 rounded leaves     -> live oak (small, dark), black gum, yaupon (tiny)
  LeafSet010 lobed leaves       -> sweetgum
  LeafSet005 elongated leaves   -> water oak, red bay, wax myrtle
  Foliage006 grass strands      -> pine needle fascicles (loblolly, longleaf), needlerush
  Foliage008 grass blades       -> spartina, sea oats / beach grass, meadow grass
The fern cell is a frond of narrowed LeafSet005 leaves as pinnae (no CC0 photo fern card was available).

Each cell is a spray: a twig drawn here, photo leaves placed along it (random rotation/scale, fixed seed).
Normals: the leaves' own NormalGL maps are composited with their XY rotated to match the sprite rotation.
Alpha is made binary (clip 0.4 in the material) and colour is dilated into empty texels so mips don't halo.

    python SourceArt/Trees/Tools/composite_leaf_atlas.py
"""
import json
import math
import os
import random
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "..", "Textures")
ACG = os.path.join(HERE, "..", "..", "PBR", "ambientcg")
# 4096 for PC; Quest cooks it to 2048 through the device-profile TextureLODGroups cap (MaxLODSize 2048).
# Every pixel constant below is written for a 512 px cell (the 2K atlas) and scaled by the real cell size, so the
# 4K atlas has the same composition as the 2K one, drawn from the 2K photo sources at about twice the sprite size
# (largest sprite scale 0.8, so nothing is upsampled).
SIZE = int(os.environ.get("LEAF_ATLAS_SIZE", "4096"))
CELL = SIZE // 4


def load_set(aid):
    c = Image.open(os.path.join(ACG, aid, "%s_2K-JPG_Color.jpg" % aid)).convert("RGB")
    o = Image.open(os.path.join(ACG, aid, "%s_2K-JPG_Opacity.jpg" % aid)).convert("L")
    n = Image.open(os.path.join(ACG, aid, "%s_2K-JPG_NormalGL.jpg" % aid)).convert("RGB")
    return c, o, n


def sprites(aid, min_px=300):
    """Connected components of the opacity map -> list of (rgba, normal_rgb) crops, stem at the bottom."""
    c, o, n = load_set(aid)
    small = 512
    m = np.asarray(o.resize((small, small))) > 100
    lab = np.zeros(m.shape, np.int32)
    boxes = []
    cur = 0
    h, w = m.shape
    for y0 in range(h):
        for x0 in range(w):
            if m[y0, x0] and not lab[y0, x0]:
                cur += 1
                q = deque([(y0, x0)])
                lab[y0, x0] = cur
                ys, xs = [y0], [x0]
                while q:
                    y, x = q.popleft()
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        yy, xx = y + dy, x + dx
                        if 0 <= yy < h and 0 <= xx < w and m[yy, xx] and not lab[yy, xx]:
                            lab[yy, xx] = cur
                            q.append((yy, xx))
                            ys.append(yy)
                            xs.append(xx)
                if len(ys) * (o.size[0] / small) ** 2 >= min_px:
                    boxes.append((min(xs), min(ys), max(xs) + 1, max(ys) + 1))
    # x and y scale separately: LeafSet005 is 2048 x 1024, and one shared scale cropped its leaves twice as tall with
    # empty space below, so the sprites hung away from their twigs (fixed 2026-11-29). Crops are trimmed to the leaf.
    scx, scy = o.size[0] / small, o.size[1] / small
    out = []
    for (x0, y0, x1, y1) in boxes:
        b = (int(x0 * scx) - 4, int(y0 * scy) - 4, int(x1 * scx) + 4, int(y1 * scy) + 4)
        a = o.crop(b)
        t = a.point(lambda v: 255 if v > 40 else 0).getbbox()
        if t:
            b = (b[0] + t[0] - 2, b[1] + t[1] - 2, b[0] + t[2] + 2, b[1] + t[3] + 2)
            a = o.crop(b)
        rgba = c.crop(b).convert("RGBA")
        rgba.putalpha(a)
        out.append((rgba, n.crop(b)))
    return out


def rotate_normals(nimg, angle_deg):
    """Rotate tangent-space XY of an OpenGL normal map by angle (image rotated CCW by angle)."""
    a = np.asarray(nimg, np.float32) / 127.5 - 1.0
    t = math.radians(angle_deg)
    x, y = a[..., 0], a[..., 1]
    # PIL rotates CCW with +y image-down; in normal space +Y is up, so the XY rotation is CCW too.
    xr = x * math.cos(t) - y * math.sin(t)
    yr = x * math.sin(t) + y * math.cos(t)
    a = np.stack([xr, yr, a[..., 2]], -1)
    return Image.fromarray(((a + 1.0) * 127.5).clip(0, 255).astype(np.uint8), "RGB")


def place(cell_rgba, cell_n, spr, xy, scale, angle, tint=(1, 1, 1), sx=1.0):
    rgba, nrm = spr
    w, h = rgba.size
    ns = (max(2, int(w * scale * sx)), max(2, int(h * scale)))
    rgba = rgba.resize(ns, Image.LANCZOS)
    nrm = nrm.resize(ns, Image.LANCZOS)
    if tint != (1, 1, 1):
        r, g, b, a = rgba.split()
        r = r.point(lambda v: min(255, int(v * tint[0])))
        g = g.point(lambda v: min(255, int(v * tint[1])))
        b = b.point(lambda v: min(255, int(v * tint[2])))
        rgba = Image.merge("RGBA", (r, g, b, a))
    rgba = rgba.rotate(angle, resample=Image.BICUBIC, expand=True)
    nrm = rotate_normals(nrm, angle).rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=(128, 128, 255))
    # anchor = sprite bottom-centre (the petiole) lands on xy
    ox = int(xy[0] - rgba.size[0] / 2)
    oy = int(xy[1] - rgba.size[1] / 2)
    cell_rgba.alpha_composite(rgba, (ox, oy))
    cell_n.paste(nrm, (ox, oy), rgba.split()[3])


def twig(draw, pts, width, col=(74, 56, 40, 255)):
    draw.line(pts, fill=col, width=width, joint="curve")


def _bez(p, t):
    return ((1 - t) ** 2 * p[0][0] + 2 * (1 - t) * t * p[1][0] + t * t * p[2][0],
            (1 - t) ** 2 * p[0][1] + 2 * (1 - t) * t * p[1][1] + t * t * p[2][1])


def spray(sprs, rng, cell=None, n_leaves=14, scale=(0.18, 0.28), tint=(1, 1, 1), spread=55, branches=4, margin=0.08):
    """A twig with side branches, photo leaves along all of them, kept inside the cell."""
    cell = cell or CELL
    u = cell / 512.0
    scale = (scale[0] * u, scale[1] * u)
    img = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    nrm = Image.new("RGB", (cell, cell), (128, 128, 255))
    d = ImageDraw.Draw(img)
    lo, hi = cell * margin, cell * (1 - margin)
    base = (cell * 0.5, cell * 0.98)
    top = (cell * 0.5 + rng.uniform(-30, 30) * u, cell * 0.12)
    main = [base, ((base[0] + top[0]) / 2 + rng.uniform(-20, 20) * u, cell * 0.55), top]
    twig(d, main, max(1, int(round(5 * u))))
    stems = [(main, 0.0)]
    for b in range(branches):
        t = 0.3 + 0.6 * b / max(1, branches - 1)
        p0 = _bez(main, t)
        side = -1 if b % 2 else 1
        ang = math.radians(side * rng.uniform(35, 60))
        L = cell * rng.uniform(0.22, 0.32) * (1.1 - 0.4 * t)
        p2 = (min(hi, max(lo, p0[0] + math.sin(ang) * L)), max(lo, p0[1] - math.cos(ang) * L))
        p1 = ((p0[0] + p2[0]) / 2, (p0[1] + p2[1]) / 2 - 8 * u)
        twig(d, [p0, p1, p2], max(1, int(round(3 * u))))
        stems.append(([p0, p1, p2], math.degrees(ang)))
    per = max(2, n_leaves // len(stems))
    for pts, stem_ang in stems:
        for i in range(per):
            t = 0.25 + 0.75 * (i + 0.5) / per
            x, y = _bez(pts, t)
            side = -1 if i % 2 else 1
            ang = -stem_ang + side * rng.uniform(spread * 0.4, spread) + rng.uniform(-8, 8)
            s_ = rng.uniform(*scale) * (1.0 - 0.25 * t)
            spr = rng.choice(sprs)
            dist = spr[0].size[1] * s_ * 0.5
            cx = x - math.sin(math.radians(ang)) * dist
            cy = y - math.cos(math.radians(ang)) * dist
            half = max(spr[0].size) * s_ * 0.5
            cx = min(cell - half, max(half, cx))
            cy = min(cell - half, max(half, cy))
            place(img, nrm, spr, (cx, cy), s_, ang, tint)
    return img, nrm


def tuft(sprs, rng, base_rot, cell=None, n=26, scale=(0.22, 0.34), tint=(1, 1, 1), fan=28):
    """Grass/rush tuft: blades rising from the bottom centre. base_rot turns the source blade upright
    (Foliage006 strands are already vertical: 0; Foliage008 blades lie horizontal with the tip to the left: -90 puts
    the tip UP. +90 put tips down / cut ends up, which read as upside-down grass in game, 2026-11-29)."""
    cell = cell or CELL
    u = cell / 512.0
    scale = (scale[0] * u, scale[1] * u)
    img = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    nrm = Image.new("RGB", (cell, cell), (128, 128, 255))
    for _ in range(n):
        spr = rng.choice(sprs)
        s = rng.uniform(*scale)
        lean = rng.uniform(-fan, fan)
        h = max(spr[0].size) * s
        cx = cell * 0.5 + rng.uniform(-35, 35) * u - math.sin(math.radians(lean)) * h * 0.5
        cy = cell - 6 * u - math.cos(math.radians(lean)) * h * 0.5
        place(img, nrm, spr, (cx, cy), s, base_rot + lean, tint)
    return img, nrm


def needles(blades, rng, cell=None, tint=(0.8, 0.95, 0.7), length=(0.22, 0.3)):
    """Pine twig with fascicles of long, thin needles (photo grass strands narrowed to needle width)."""
    cell = cell or CELL
    u = cell / 512.0
    length = (length[0] * u, length[1] * u)
    img = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    nrm = Image.new("RGB", (cell, cell), (128, 128, 255))
    d = ImageDraw.Draw(img)
    top = (cell * 0.5 + rng.uniform(-20, 20) * u, cell * 0.3)
    twig(d, [(cell * 0.5, cell * 0.98), top], max(1, int(round(6 * u))))
    for k in range(10):
        t = k / 9.0
        x = cell * 0.5 + (top[0] - cell * 0.5) * t
        y = cell * 0.95 - (cell * 0.95 - top[1]) * t
        for _ in range(9):
            spr = rng.choice(blades)
            s_ = rng.uniform(*length) * (1.0 - 0.3 * t)
            ang = rng.uniform(-80, 80) * (1.0 - 0.5 * t)
            L = spr[0].size[1] * s_
            cx = x - math.sin(math.radians(ang)) * L * 0.5
            cy = y - math.cos(math.radians(ang)) * L * 0.5
            cx = min(cell - 8 * u, max(8 * u, cx))
            cy = min(cell - 8 * u, max(8 * u, cy))
            place(img, nrm, spr, (cx, cy), s_, ang, tint, sx=0.22)
    return img, nrm


def frond(sprs, rng, cell=None, pairs=14, tint=(0.78, 0.95, 0.68)):
    """Fern frond (Christmas / cinnamon fern habit): a gently curved rachis with alternate pinnae made from narrowed photo
    leaves, longest about 40 % up and tapering to the tip, angled toward the tip. Replaces the generated fern cell."""
    cell = cell or CELL
    u = cell / 512.0
    img = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    nrm = Image.new("RGB", (cell, cell), (128, 128, 255))
    d = ImageDraw.Draw(img)
    bend = rng.uniform(-24, 24) * u
    rach = [(cell * 0.5, cell * 0.99), (cell * 0.5 + bend, cell * 0.5), (cell * 0.5 + bend * 0.4, cell * 0.03)]
    twig(d, rach, max(1, int(round(3 * u))), col=(78, 92, 46, 255))
    longest = cell * 0.42
    slim = [s for s in sprs if s[0].size[1] > 1.4 * s[0].size[0]] or sprs
    for i in range(pairs):
        t = 0.1 + 0.88 * i / (pairs - 1)
        x, y = _bez(rach, t)
        prof = math.sin(math.pi * min(1.0, (t - 0.06) / 0.98) ** 0.75)
        L = longest * max(0.12, prof)
        for side in (1, -1):
            spr = rng.choice(slim)
            s_ = L / spr[0].size[1] * rng.uniform(0.92, 1.05)
            ang = -side * (62 - 22 * t + rng.uniform(-5, 5))   # pinnae sweep toward the tip
            dist = spr[0].size[1] * s_ * 0.5
            ty = y + side * 3 * u                               # alternate, not opposite
            cx = x - math.sin(math.radians(ang)) * dist
            cy = ty - math.cos(math.radians(ang)) * dist
            place(img, nrm, spr, (cx, cy), s_, ang, tint, sx=0.42)
    return img, nrm


def finish(img):
    """Binary alpha and colour dilation for clean mips."""
    a = np.asarray(img.split()[3])
    hard = Image.fromarray(((a > 110) * 255).astype(np.uint8), "L")
    rgb = img.convert("RGB")
    fill = rgb.copy()
    for r in (4 * SIZE / 2048, 12 * SIZE / 2048, 32 * SIZE / 2048):
        blur = fill.filter(ImageFilter.GaussianBlur(r))
        fill = Image.composite(fill, blur, hard)
    out = fill.convert("RGBA")
    out.putalpha(hard)
    return out


def main():
    layout = json.load(open(os.path.join(TEX, "atlas_layout.json")))["coast_cells"]
    old = Image.open(os.path.join(TEX, "T_CoastLeaf_D.png")).convert("RGBA")
    if old.size != (SIZE, SIZE):
        old = old.resize((SIZE, SIZE), Image.LANCZOS)   # only the fern cell is taken from it
    atlas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    natlas = Image.new("RGB", (SIZE, SIZE), (128, 128, 255))
    rng = random.Random(1650)
    S = {k: sprites(k) for k in ("LeafSet019", "LeafSet009", "LeafSet010", "LeafSet005", "Foliage006", "Foliage008")}
    for k, v in S.items():
        print("%s: %d sprites" % (k, len(v)))
    dark = (0.62, 0.78, 0.62)  # live oak / red bay: dark glossy evergreens
    # Shrub cells (red bay, wax myrtle, yaupon) are dense sprays: these are thick evergreen shrubs, and with sparse
    # cells (9 % leaf cover) they read as bare stems in game (PC screenshots 2026-11-29).
    recipe = {
        "loblolly": lambda: needles(S["Foliage006"], rng),
        "longleaf": lambda: needles(S["Foliage006"], rng, tint=(0.85, 1.0, 0.72)),
        "liveoak": lambda: spray(S["LeafSet009"], rng, n_leaves=30, scale=(0.06, 0.09), tint=dark, spread=65, branches=5),
        "redcedar": lambda: spray(S["LeafSet019"], rng, n_leaves=10, scale=(0.14, 0.2), tint=(0.8, 0.9, 0.75), spread=35, branches=4),
        "sweetgum": lambda: spray(S["LeafSet010"], rng, n_leaves=12, scale=(0.13, 0.19), spread=55, branches=3),
        "wateroak": lambda: spray(S["LeafSet005"], rng, n_leaves=20, scale=(0.08, 0.12), tint=(0.85, 0.95, 0.8), spread=55, branches=4),
        "baldcypress": lambda: spray(S["LeafSet019"], rng, n_leaves=10, scale=(0.14, 0.2), tint=(1.0, 1.08, 0.85), spread=45, branches=4),
        "blackgum": lambda: spray(S["LeafSet009"], rng, n_leaves=20, scale=(0.08, 0.12), tint=(0.8, 0.92, 0.78), spread=60, branches=4),
        "redbay": lambda: spray(S["LeafSet005"], rng, n_leaves=48, scale=(0.08, 0.12), tint=dark, spread=55, branches=6),
        "waxmyrtle": lambda: spray(S["LeafSet005"], rng, n_leaves=96, scale=(0.055, 0.085), tint=(0.78, 0.9, 0.7), spread=60, branches=7),
        "yaupon": lambda: spray(S["LeafSet009"], rng, n_leaves=128, scale=(0.04, 0.06), tint=(0.5, 0.66, 0.48), spread=75, branches=8),
        "spartina": lambda: tuft(S["Foliage008"], rng, -90, n=30, tint=(0.9, 1.0, 0.75)),
        "needlerush": lambda: tuft(S["Foliage006"], rng, 0, n=40, scale=(0.3, 0.4), tint=(0.62, 0.72, 0.6), fan=12),
        "beachgrass": lambda: tuft(S["Foliage008"], rng, -90, n=22, tint=(1.15, 1.1, 0.8)),
        "meadowgrass": lambda: tuft(S["Foliage008"], rng, -90, n=30, tint=(0.95, 1.0, 0.8)),
        "fern": lambda: frond(S["LeafSet005"], rng),
    }
    for name, (u0, v0, u1, v1) in layout.items():
        box = (int(u0 * SIZE), int(v0 * SIZE), int(u1 * SIZE), int(v1 * SIZE))
        cell = box[2] - box[0]
        if name in recipe:
            img, nrm = recipe[name]()
            if img.size[0] != cell:
                img, nrm = img.resize((cell, cell), Image.LANCZOS), nrm.resize((cell, cell), Image.LANCZOS)
        else:
            img, nrm = old.crop(box), Image.new("RGB", (cell, cell), (128, 128, 255))
            print("kept generated cell:", name)
        atlas.paste(finish(img), box[:2])
        natlas.paste(nrm, box[:2])
    atlas.save(os.path.join(TEX, "T_CoastLeaf_D.png"), optimize=True)
    natlas.save(os.path.join(TEX, "T_CoastLeaf_N.png"), optimize=True)
    print("wrote T_CoastLeaf_D.png + T_CoastLeaf_N.png")


if __name__ == "__main__":
    main()
