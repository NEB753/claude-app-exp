"""
Footstep surface map for the Roanoke Island level: what the ground is made of, every 2 m, for the footstep sounds
(UFrontiersSurfaceSubsystem reads it at runtime; the terrain is one vertex-coloured mesh, so a trace alone can't tell
sand from marsh mud).

Source: Masks/ground_layers.png (the same warped 2 m layer weights the terrain material blends, so the sound matches
what the player sees), heights from fields.npz (below sea level = wading), the creek course (creek.json), the camp
clearing (trampled dirt), shell drifts and ballast cobbles from Masks/Scatter/Shore.

Surfaces (must match EFrontiersSurface in Core/FrontiersTypes.h):
  0 Dirt   1 Leaves (forest litter)   2 Grass   3 Sand   4 Mud (salt marsh)   5 Water (wading)   6 Wood   7 Stone   8 Shell
Wood is never in the map: floors, logs and the wharf report it through their physical material.

Output: Content/Data/SurfaceMap.f1sm (packaged as a non-asset file: DirectoriesToAlwaysStageAsNonUFS = Data)
  'F1SM', int32 version=1, float x0_cm, float y0_cm, float cell_cm, int32 width, int32 height, int32 zlib_bytes, zlib(w*h
  uint8, row-major, row j covers UE Y from y0 + j*cell). Little-endian.
Run after gen_ground_layers.py, gen_creek.py, gen_shore.py:  python gen_surface_map.py
"""
import glob
import json
import os
import struct
import sys
import zlib

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_island as gi  # noqa: E402

PROJECT = os.path.normpath(os.path.join(gi.ROOT, "..", ".."))
OUT = os.path.join(PROJECT, "Content", "Data", "SurfaceMap.f1sm")
DIRT, LEAVES, GRASS, SAND, MUD, WATER, WOOD, STONE, SHELL = range(9)


def main():
    meta = json.load(open(os.path.join(gi.OUT_MASK, "island_meta.json")))["ground_layers"]
    gl = np.asarray(Image.open(os.path.join(gi.OUT_MASK, meta["file"])).convert("RGBA"), np.float32) / 255.0
    H, W = gl.shape[:2]
    cell = meta["m_per_px"] * 100.0
    x0, y0 = meta["ue_x0_cm"], meta["ue_y0_cm"]
    # cell centres in UE cm, then Blender metres (+Y north) for the fields
    ux = x0 + (np.arange(W) + 0.5) * cell
    uy = y0 + (np.arange(H) + 0.5) * cell
    UX, UY = np.meshgrid(ux, uy)
    BX, BY = UX / 100.0, -UY / 100.0

    d = np.load(os.path.join(gi.OUT_MASK, "fields.npz"))
    h = d["h"].astype(np.float64)
    fx0, fy0, step = float(d["x0"]), float(d["y0"]), float(d["step"])
    hh = ndimage.map_coordinates(h, [(BY - fy0) / step, (BX - fx0) / step], order=1, mode="nearest")

    # dominant layer: sand, marsh mud, forest floor, grass/dirt
    dom = np.argmax(gl, -1)
    surf = np.choose(dom, [SAND, MUD, LEAVES, GRASS]).astype(np.uint8)
    # forest floor thinning into grass reads as leaves underfoot only where the litter dominates clearly
    surf[(dom == 2) & (gl[..., 2] < 0.45) & (gl[..., 3] > 0.25)] = GRASS
    # camp clearing: trampled dirt
    r = np.hypot(UX, UY) / 100.0
    surf[(r < 38.0) & (surf != SAND)] = DIRT
    # below sea level (and the creek): wading
    surf[hh < -0.04] = WATER
    creek = json.load(open(os.path.join(gi.OUT_MASK, "creek.json")))
    course = np.array(creek["course_ue_cm"], np.float64)
    hw = np.interp(np.linspace(0, 1, len(course)), np.linspace(0, 1, len(creek["half_width_m"])), creek["half_width_m"]) * 100.0
    near = (UX > course[:, 0].min() - 500) & (UX < course[:, 0].max() + 500) & (UY > course[:, 1].min() - 500) & (UY < course[:, 1].max() + 500)
    from scipy.spatial import cKDTree
    t = cKDTree(course[:, :2])
    dist, idx = t.query(np.stack([UX[near], UY[near]], -1))
    sub = surf[near]
    sub[dist < hw[idx] + 30.0] = WATER
    sub[(dist >= hw[idx] + 30.0) & (dist < hw[idx] + 150.0)] = MUD          # wet banks
    surf[near] = sub

    # shell drifts and middens, ballast cobbles
    def stamp(pattern, sid, radius_cm):
        for f in glob.glob(os.path.join(gi.OUT_MASK, "Scatter", "Shore", pattern)):
            a = np.loadtxt(f, delimiter=",", skiprows=1, ndmin=2)
            if not len(a):
                continue
            for x, y in a[:, :2]:
                c0, r0 = int((x - x0) / cell), int((y - y0) / cell)
                k = int(np.ceil(radius_cm / cell))
                for rr in range(r0 - k, r0 + k + 1):
                    for cc in range(c0 - k, c0 + k + 1):
                        if 0 <= rr < H and 0 <= cc < W and surf[rr, cc] != WATER:
                            cx, cy = x0 + (cc + 0.5) * cell, y0 + (rr + 0.5) * cell
                            if (cx - x) ** 2 + (cy - y) ** 2 <= radius_cm ** 2:
                                surf[rr, cc] = sid
    stamp("Shore_ShellHash__*.csv", SHELL, 90.0)
    stamp("Shore_ShellMidden__*.csv", SHELL, 300.0)
    stamp("Shore_Cobble*__*.csv", STONE, 60.0)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    raw = surf.tobytes()
    z = zlib.compress(raw, 9)
    with open(OUT, "wb") as fh:
        fh.write(b"F1SM")
        fh.write(struct.pack("<ifffiii", 1, x0, y0, cell, W, H, len(z)))
        fh.write(z)
    names = ["Dirt", "Leaves", "Grass", "Sand", "Mud", "Water", "Wood", "Stone", "Shell"]
    land = surf != WATER
    counts = {names[i]: round(float((surf == i).sum() * (cell / 100) ** 2 / 1e6), 3) for i in range(9) if (surf == i).any()}
    print("surface map %dx%d @ %.0f cm, %d KB -> %s" % (W, H, cell, len(z) // 1024, OUT))
    print("km2:", counts)
    # preview
    pal = np.array([[120, 95, 70], [90, 70, 40], [110, 140, 70], [210, 195, 150], [80, 85, 60], [60, 90, 120],
                    [150, 110, 70], [140, 140, 140], [235, 230, 220]], np.uint8)
    Image.fromarray(pal[surf]).resize((W // 4, H // 4), Image.NEAREST).save(os.path.join(gi.OUT_PREV, "surface_map.png"))
    return land


if __name__ == "__main__":
    main()
