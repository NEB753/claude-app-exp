"""
Distance meshes for the Roanoke Island level. Each is ONE draw call, so the horizon costs ~3 draw calls.

  SM_Isl_Far    the whole map area at 25.6 m spacing, 1.5 m lower than the near tiles. It sits under them and
                shows wherever the near tiles are culled (give the near tiles a max draw distance of ~1.2 km).
  SM_Canopy     a canopy shell over every forested part of the map area (tree-top height, dipping to the
                ground at forest edges so it reads as a tree line). The material must dither it away inside
                ~450 m of the camera, where the real tree instances take over.
  SM_FarLand    the mainland across Croatan Sound, the Albemarle shores and the Outer Banks (Bodie, Hatteras
                toward Croatoan), from Ref/outer_banks_sat_ref.png (~0.54 km/px), out to ~16 km in game.
                Vertex colour R = sand/beach, B = forest canopy, G = marsh.
Needs SourceArt/Island/Masks/fields.npz from gen_island.py.
"""
import math
import os

import numpy as np
from PIL import Image
from scipy import ndimage

import gen_island as gi

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = gi.ROOT
SAT = os.path.join(ROOT, "Ref", "outer_banks_sat_ref.png")

SAT_KM_PER_PX_REAL = 0.54
CAMP_SAT_PX = (390.6, 239.8)       # where the camp (map CAMP_PX) falls on the satellite image
MAP_RECT_SAT = (387.4, 237.6, 409.4, 263.5)


def mesh_from_grid(name, X, Y, Z, colors, keep, mat_name, uv_scale=1.0 / 64.0):
    import bpy
    nr, nc = Z.shape
    vid = -np.ones((nr, nc), np.int64)
    verts, cols = [], []
    used = np.zeros((nr, nc), bool)
    used[:-1, :-1] |= keep
    used[1:, :-1] |= keep
    used[:-1, 1:] |= keep
    used[1:, 1:] |= keep
    for r in range(nr):
        for c in range(nc):
            if used[r, c]:
                vid[r, c] = len(verts)
                verts.append((float(X[r, c]), float(Y[r, c]), float(Z[r, c])))
                cols.append(tuple(float(v) for v in colors[r, c]))
    faces = []
    for r in range(nr - 1):
        for c in range(nc - 1):
            if keep[r, c]:
                faces.append((vid[r, c], vid[r, c + 1], vid[r + 1, c + 1], vid[r + 1, c]))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    up = [p.normal.z for p in me.polygons]
    if up and np.mean(up) < 0:
        me.flip_normals()
    uv = me.uv_layers.new(name="UVMap")
    lm = me.uv_layers.new(name="Lightmap")
    xmin, xmax = X.min(), X.max()
    ymin, ymax = Y.min(), Y.max()
    col = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
    for i, v in enumerate(col.data):
        v.color = cols[i]
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            x, y, _ = verts[me.loops[li].vertex_index]
            uv.data[li].uv = ((x - xmin) * uv_scale, (y - ymin) * uv_scale)
            lm.data[li].uv = ((x - xmin) / (xmax - xmin + 1e-6), (y - ymin) / (ymax - ymin + 1e-6))
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, len(faces) * 2


def main():
    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    h = d["h"]
    layers = d["layers"].astype(np.float32) / 255.0
    sd = d["sd"]
    swamp = d["swamp"].astype(np.float32)
    camp_h = float(d["camp_h"])
    x0, y0, step = float(d["x0"]), float(d["y0"]), float(d["step"])
    rows, cols = h.shape
    xs = x0 + np.arange(cols) * step
    ys = y0 + np.arange(rows) * step
    X, Y = np.meshgrid(xs, ys)
    stats = {}

    # ---------------- SM_Isl_Far: stride 8 (51.2 m); the near tiles cover the first ~1.2 km
    s8 = 8
    X8, Y8, H8, L8 = X[::s8, ::s8], Y[::s8, ::s8], h[::s8, ::s8], layers[::s8, ::s8]
    keep = np.zeros((H8.shape[0] - 1, H8.shape[1] - 1), bool)
    for dr in (0, 1):
        for dc in (0, 1):
            keep |= H8[dr:H8.shape[0] - 1 + dr, dc:H8.shape[1] - 1 + dc] > gi.DEEP
    gi.clear()
    ob, t = mesh_from_grid("SM_Isl_Far", X8, Y8, H8 - camp_h - 1.5, L8, keep, "M_Terrain", uv_scale=0.25)
    s = 4
    Xf, Yf, Hf = X[::s, ::s], Y[::s, ::s], h[::s, ::s]
    gi.export(os.path.join(gi.OUT_FBX, "SM_Isl_Far.fbx"), [ob])
    stats["SM_Isl_Far"] = t

    # ---------------- SM_Canopy: forest areas at 25.6 m
    forest = layers[..., 2]
    forest_s = ndimage.gaussian_filter(forest, 3)
    is_forest = (forest_s > 0.5) & (sd > 10)
    # no canopy over the camp clearing
    r = np.hypot(X, Y)
    is_forest &= r > 90
    edge = ndimage.distance_transform_edt(is_forest) * step              # metres to the forest edge
    rng = np.random.default_rng(7)
    lumps = gi.fbm(h.shape, rng, 3, 120)
    ch = (16.0 + 4.0 * swamp * 0 + 3.0 * lumps) * gi.smoothstep(0, 30, edge)
    ch = np.where(swamp > 0.5, ch * 0.85, ch)
    Hc = (h + ch)[::s, ::s]
    Fc = is_forest[::s, ::s]
    keep = Fc[:-1, :-1] & Fc[1:, :-1] & Fc[:-1, 1:] & Fc[1:, 1:]
    # keep the edge quads too so the canopy comes down to the ground
    keep |= ndimage.binary_dilation(keep, iterations=1) & (Hf[:-1, :-1] > 0.3)
    colc = np.zeros(Hc.shape + (4,), np.float32)
    colc[..., 2] = 1.0
    colc[..., 1] = swamp[::s, ::s]
    colc[..., 3] = np.clip(gi.smoothstep(0, 30, edge[::s, ::s]), 0, 1)   # A = 0 at the edge (material: darker/trunk band)
    gi.clear()
    ob, t = mesh_from_grid("SM_Canopy", Xf, Yf, Hc - camp_h, colc, keep, "M_Canopy", uv_scale=1.0 / 24.0)
    gi.export(os.path.join(gi.OUT_FBX, "SM_Canopy.fbx"), [ob])
    stats["SM_Canopy"] = t

    # ---------------- SM_FarLand from the satellite reference
    sat = np.asarray(Image.open(SAT).convert("RGB")).astype(np.float32)
    R, G, B = sat[..., 0], sat[..., 1], sat[..., 2]
    land = (G > 45) & (R > 30) & ~((B > R + 12) & (B > G - 5))
    land |= (R > 150) & (G > 140) & (B > 120)                              # beaches/towns (light)
    land &= ~((R > 200) & (G < 60))                                       # red X marker
    # the "Roanoke Island" label sits over the sound/Bodie Island: rebuild the barrier strip underneath
    lab = (slice(238, 268), slice(409, 560))
    land[lab] = False
    land = ndimage.binary_opening(land, np.ones((2, 2)))
    # barrier centreline across the label rows, interpolated from rows above/below
    def barrier_x(row):
        xs_ = np.where(land[row, 405:440])[0]
        return 405 + xs_.mean() if len(xs_) else None
    xa, xb = barrier_x(236), barrier_x(270)
    if xa and xb:
        for row in range(237, 270):
            xc = xa + (xb - xa) * (row - 236) / 34.0
            land[row, int(xc - 1.5):int(xc + 2.0)] = True
    land = ndimage.binary_closing(land, np.ones((3, 3)))
    d_in = ndimage.distance_transform_edt(land)
    marshy = (G > R * 1.05) & (B > R * 0.95) & land                          # wet greenish tones

    km_world = SAT_KM_PER_PX_REAL * gi.SCALE * 1000.0                    # game metres per sat pixel (270 m)
    half = 16000.0
    stepf = 250.0
    gx = np.arange(-half, half + 1, stepf)
    GX, GY = np.meshgrid(gx, gx)
    SX = CAMP_SAT_PX[0] + GX / km_world
    SY = CAMP_SAT_PX[1] - GY / km_world
    co = [SY.ravel(), SX.ravel()]
    L = ndimage.map_coordinates(land.astype(np.float32), co, order=1).reshape(GX.shape)
    D = ndimage.map_coordinates(d_in.astype(np.float32), co, order=1).reshape(GX.shape)
    M = ndimage.map_coordinates(ndimage.gaussian_filter(marshy.astype(np.float32), 1), co, order=1).reshape(GX.shape)
    inmap = (SX > MAP_RECT_SAT[0] + 0.5) & (SX < MAP_RECT_SAT[2] - 0.3) & (SY > MAP_RECT_SAT[1] + 0.3) & (SY < MAP_RECT_SAT[3] - 0.3)
    canopy = np.clip((D - 0.4) / 0.8, 0, 1) * np.clip(1 - M * 1.5, 0, 1)
    Hl = np.where(L > 0.5, 0.8 + 15.0 * canopy, -3.0)
    keep = (L[:-1, :-1] + L[1:, :-1] + L[:-1, 1:] + L[1:, 1:] > 0.5) & ~(inmap[:-1, :-1] & inmap[1:, 1:])
    colf = np.zeros(GX.shape + (4,), np.float32)
    colf[..., 0] = np.clip(1 - canopy - M, 0, 1)
    colf[..., 1] = np.clip(M, 0, 1)
    colf[..., 2] = canopy
    colf[..., 3] = 1.0
    gi.clear()
    ob, t = mesh_from_grid("SM_FarLand", GX, GY, Hl - camp_h, colf, keep, "M_FarLand", uv_scale=1.0 / 200.0)
    gi.export(os.path.join(gi.OUT_FBX, "SM_FarLand.fbx"), [ob])
    stats["SM_FarLand"] = t

    # preview of the far land mask with the near map rectangle
    pv = np.zeros(GX.shape + (3,), np.uint8)
    pv[L > 0.5] = (60, 90, 40)
    pv[(L > 0.5) & (canopy < 0.3)] = (170, 160, 110)
    pv[inmap] = (200, 60, 60)
    Image.fromarray(np.flipud(pv)).resize((512, 512), Image.NEAREST).save(os.path.join(gi.OUT_PREV, "farland_preview.png"))
    print(stats)
    import json
    j = os.path.join(gi.OUT_FBX, "island_tiles.json")
    meta = json.load(open(j))
    meta["distance_meshes"] = stats
    json.dump(meta, open(j, "w"), indent=1)


if __name__ == "__main__":
    main()
