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


FAR_TRIS = 40000        # SM_Isl_Far after decimation (one draw)
FARLAND_STEP = 160.0    # SM_FarLand grid (m); was 250


def decimate(ob, target_tris):
    """Collapse-decimate to about target_tris, keeping the boundary (coast) and vertex colours."""
    import bpy
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if n <= target_tris:
        return n
    bpy.context.view_layer.objects.active = ob
    mod = ob.modifiers.new("dec", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = target_tris / float(n)
    mod.use_collapse_triangulate = True
    try:
        mod.use_symmetry = False
    except AttributeError:
        pass
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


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

    # ---------------- SM_Isl_Far: stride 4 (25.6 m, the near tiles' LOD2 grid), decimated where flat
    # It shows wherever the near tiles are culled (~1.2 km from the camera). It used to sit a flat 1.5 m low, which
    # moved its coast up to the 1.5 m contour: beyond 1.2 km the shore jumped inland at every culled tile's square edge
    # (stair steps) and the 0.2 m marsh went under water. Now it sinks only as much as the near tiles' coarser LODs
    # could need: 0.12 m on flat ground and the shore, more on slopes (relief of the above-water surface over ~32 m).
    s4 = 4
    X4, Y4, H4, L4 = X[::s4, ::s4], Y[::s4, ::s4], h[::s4, ::s4], layers[::s4, ::s4]
    dry = np.maximum(h, 0.0)
    relief = ndimage.maximum_filter(dry, 5) - ndimage.minimum_filter(dry, 5)
    off = np.clip(0.12 + 0.5 * relief, 0.12, 1.5)[::s4, ::s4]
    keep = np.zeros((H4.shape[0] - 1, H4.shape[1] - 1), bool)
    for dr in (0, 1):
        for dc in (0, 1):
            keep |= H4[dr:H4.shape[0] - 1 + dr, dc:H4.shape[1] - 1 + dc] > gi.DEEP
    gi.clear()
    ob, t_full = mesh_from_grid("SM_Isl_Far", X4, Y4, H4 - camp_h - off, L4, keep, "M_Terrain", uv_scale=0.25)
    t = decimate(ob, FAR_TRIS)
    s = 4
    Xf, Yf, Hf = X[::s, ::s], Y[::s, ::s], h[::s, ::s]
    gi.export(os.path.join(gi.OUT_FBX, "SM_Isl_Far.fbx"), [ob])
    stats["SM_Isl_Far"] = t
    print("SM_Isl_Far: %d tris before decimation, %d after; sink %.2f-%.2f m" % (t_full, t, off.min(), off.max()))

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
    # the "Roanoke Island" label sits over the sound/Bodie Island: rebuild the barrier strip underneath. It used to be a
    # ruler-straight band of constant width (the long straight sand edge seen north of Bodie): now a wandering
    # centreline with a varying width, like the barrier above and below it.
    lab = (slice(238, 268), slice(409, 560))
    land[lab] = False
    land = ndimage.binary_opening(land, np.ones((2, 2)))
    def barrier_x(row):
        xs_ = np.where(land[row, 405:440])[0]
        return 405 + xs_.mean() if len(xs_) else None
    def barrier_w(row):
        return max(2.0, float(len(np.where(land[row, 405:440])[0])))
    xa, xb = barrier_x(236), barrier_x(270)
    if xa and xb:
        wa, wb = barrier_w(236), barrier_w(270)
        brng = np.random.default_rng(1650)
        ph = brng.uniform(0, 2 * np.pi, 3)
        for row in range(237, 270):
            u = (row - 236) / 34.0
            xc = xa + (xb - xa) * u + 0.9 * math.sin(u * 5.1 + ph[0]) + 0.4 * math.sin(u * 13.0 + ph[1])
            w = (wa + (wb - wa) * u) * (1.0 + 0.35 * math.sin(u * 7.3 + ph[2]))
            land[row, int(round(xc - w / 2)):int(round(xc + w / 2)) + 1] = True
    land = ndimage.binary_closing(land, np.ones((3, 3)))
    d_in = ndimage.distance_transform_edt(land)
    marshy = (G > R * 1.05) & (B > R * 0.95) & land                          # wet greenish tones
    # smooth signed distance (sat px, + inland) with noise, so the shore is a natural curve at any grid size instead of
    # the 270 m pixel steps of the reference image
    sdf = ndimage.gaussian_filter(d_in - ndimage.distance_transform_edt(~land), 1.2)
    nrng = np.random.default_rng(31)
    sdf = sdf + 0.45 * gi.fbm(sdf.shape, nrng, 4, 40) + 0.2 * gi.fbm(sdf.shape, nrng, 3, 160)

    km_world = SAT_KM_PER_PX_REAL * gi.SCALE * 1000.0                    # game metres per sat pixel (270 m)
    half = 16000.0
    stepf = FARLAND_STEP
    gx = np.arange(-half, half + 1, stepf)
    GX, GY = np.meshgrid(gx, gx)
    SX = CAMP_SAT_PX[0] + GX / km_world
    SY = CAMP_SAT_PX[1] - GY / km_world
    co = [SY.ravel(), SX.ravel()]
    SD = ndimage.map_coordinates(sdf.astype(np.float32), co, order=3).reshape(GX.shape)
    L = (SD > 0).astype(np.float32)
    D = np.maximum(SD, 0.0)
    M = ndimage.map_coordinates(ndimage.gaussian_filter(marshy.astype(np.float32), 1), co, order=1).reshape(GX.shape)
    # Where the island map has its own land (or shallows) the island meshes take over: the far land stops under them,
    # following the island's coast instead of the map rectangle's straight edges.
    ii = (GX - x0) / step
    jj = (GY - y0) / step
    inside = (ii >= 0) & (ii <= cols - 1) & (jj >= 0) & (jj <= rows - 1)
    Hi = np.full(GX.shape, -99.0)
    Hi[inside] = ndimage.map_coordinates(h, [jj[inside], ii[inside]], order=1)
    # Inside the island map the satellite (270 m px, hand-registered) and the map disagree by a few hundred metres, so
    # the far land is only allowed in a 500 m band along the map's border (to meet the island's land where it runs off
    # the map, e.g. Bodie's north end) and never over or next to island land.
    x1m, y1m = x0 + (cols - 1) * step, y0 + (rows - 1) * step
    to_edge = np.minimum(np.minimum(GX - x0, x1m - GX), np.minimum(GY - y0, y1m - GY))
    island = ndimage.binary_dilation(Hi > -1.0, iterations=1) | (inside & (to_edge > 500.0))
    canopy = np.clip((D - 0.4) / 0.8, 0, 1) * np.clip(1 - M * 1.5, 0, 1)
    # shore ramp: -3 m a third of a sat pixel out, 0.6 m just inland, then up into the tree line
    ramp = np.clip((SD + 0.33) / 0.5, 0, 1)
    Hl = -3.0 + 3.6 * ramp + 15.0 * canopy
    near_land = (SD[:-1, :-1] > -0.6) | (SD[1:, :-1] > -0.6) | (SD[:-1, 1:] > -0.6) | (SD[1:, 1:] > -0.6)
    keep = near_land & ~(island[:-1, :-1] | island[1:, :-1] | island[:-1, 1:] | island[1:, 1:])
    inmap = island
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
