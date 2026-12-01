"""
Roanoke Island terrain for Frontiers: 1650, built from a reference map (Ref/roanoke_map_ref.png).

Pipeline (run with Python 3.13 + bpy 5.3, numpy, scipy, pillow):
  1. Classify the map: water / land / salt marsh. Clean out modern features (bridges, labels, canals).
  2. Re-shape for 1650: the north end has eroded since the 1580s, so its shore is pushed back out slightly.
     (Approximate: see HISTORICAL_REFERENCES.md. The modern Pirate's Cove canal estate becomes marsh.)
  3. Height field in metres above mean sea level: low maritime uplands (1-4 m) rising to relict dune ridges
     on the north end (up to ~9 m), salt marsh at 0.2-0.5 m with tidal creeks, sand beaches on the
     sound-facing shores, and shallow sounds (Croatan and Roanoke Sounds: 1-4 m deep near the island).
  4. Painted layer weights in vertex colour (mesh painting, no landscape splat textures):
       R = sand / beach / shallow sound bottom
       G = salt-marsh mud and grass
       B = forest floor (pine straw / oak litter); the default layer
       A = open ground: grass, bare dirt (camp clearing, small natural openings)
  5. 512 m tiles, 4 LODs each (6.4 / 12.8 / 25.6 / 51.2 m grid), skirts against LOD cracks, deep-water quads
     dropped, UV0 = tile-local metres / 4 (import with full-precision UVs), UV1 = tile lightmap 0..1.
  6. Outputs: FBX/SM_Isl_<x>_<y>_LOD<n>.fbx, FBX/SM_WaterPlane.fbx, Masks/*.png + island_meta.json,
     Previews/*.jpg.

World mapping: half scale (neb's choice, 2026-11-29): 1 map pixel = 7.0 m real = 3.5 m in game.
Heights stay at real values (the island is flat; halving them would make it a pancake).
The camp (map pixel CAMP_PX) is the world origin, and the terrain is shifted so the camp ground is at Z = 0.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
REF = os.path.join(ROOT, "Ref", "roanoke_map_ref.png")
OUT_FBX = os.path.join(ROOT, "FBX")
OUT_MASK = os.path.join(ROOT, "Masks")
OUT_PREV = os.path.join(ROOT, "Previews")
for d in (OUT_FBX, OUT_MASK, OUT_PREV):
    os.makedirs(d, exist_ok=True)

M_PER_PX_REAL = 7.0
SCALE = 0.5
M_PER_PX = M_PER_PX_REAL * SCALE      # 3.5 m of game world per map pixel
CAMP_PX = (250.0, 172.0)              # north end, by the Fort Raleigh site
TILE = 512.0                          # metres
LOD_N = [80, 40, 20, 10]              # quads per tile side per LOD
DEEP = -3.2                           # quads entirely below this are dropped (opaque water hides them)
CAMP_FLAT_R = 120.0                   # the existing 250 m vertical slice sits inside this
# "real": USGS 3DEP lidar heights + NWI wetlands (real_data.py, 2026-11-30); "map": the traced street map (until 0.3.23)
SOURCE = os.environ.get("F1650_TERRAIN", "real")
CAMP_BLEND_R = 220.0


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def fbm(shape, rng, octaves, base_cells, gain=0.5):
    """Value-noise fBm on a grid (non-periodic); base_cells = cells across the shorter side at octave 0."""
    h, w = shape
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cells = base_cells * (2 ** o)
        gh, gw = int(cells * h / min(h, w)) + 2, int(cells * w / min(h, w)) + 2
        g = rng.uniform(-1, 1, (gh, gw))
        z = ndimage.zoom(g, (h / (gh - 1), w / (gw - 1)), order=3)[:h, :w]
        out += amp * z
        tot += amp
        amp *= gain
    return out / tot


# ----------------------------------------------------------------------------- 1-2. classify the map

def disk(r):
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r + 0.5


COAST_NOISE_PX = (5.0, 1.8)          # shoreline displacement amplitudes (map px, 3.5 m each): ~150 m and ~35 m waves
NORTH_GROW_PX = 14.0                  # 1650 north shore pushed out ~100 m real (erosion since the 1580s; approximate)


def classify():
    """Returns land, marsh, swamp (bool, map px) and sd_px: smooth signed distance to the shore in map px (+ inland).

    The shoreline is the zero line of sd_px, so it is continuous (no pixel stairs): build_fields samples sd_px
    bilinearly. Round structuring elements only (square ones made straight edges and right-angled corners),
    and a fBm displacement so the coast wanders at 30-150 m scales like the real sound shores.
    """
    im = np.asarray(Image.open(REF).convert("RGB")).astype(np.int32)
    H, W, _ = im.shape
    water = np.abs(im - np.array([163, 220, 229])).sum(-1) < 40
    # the map's 5 px green frame: carry the coast out to the edge instead of cutting it (SM_FarLand continues it)
    B = 8
    water[:B] = water[B]
    water[-B:] = water[-B - 1]
    water[:, :B] = water[:, B:B + 1]
    water[:, -B:] = water[:, -B - 1:-B]
    # title box (top right): extend the shore below it straight up (Bodie Island runs nearly N-S there)
    water[:120, 1120:] = water[120:121, 1120:]
    # salt-marsh hatching is drawn with water-blue gaps: average it out before thresholding
    landf = ndimage.gaussian_filter((~water).astype(np.float32), 2.5)
    land = landf > 0.42
    # bridges/causeways are ~6-9 px wide lines: a round 11 px opening removes them; round closing heals shores
    land = ndimage.binary_opening(land, structure=disk(5))
    land = ndimage.binary_closing(land, structure=disk(3))
    lab, n = ndimage.label(land)
    sizes = ndimage.sum(land, lab, range(1, n + 1))
    keep = np.zeros(n + 1, bool)
    keep[1:] = sizes >= 900
    land = keep[lab]
    # drop stray label blocks out in open water (keep islets close to the main shores)
    main = lab == (np.argmax(sizes) + 1)
    d_main = ndimage.distance_transform_edt(~main)
    lab2, n2 = ndimage.label(land)
    for i in range(1, n2 + 1):
        comp = lab2 == i
        if comp.sum() < 4000 and d_main[comp].min() > 45:
            land[comp] = False
    # fill small holes (map labels, icons, modern ponds/pits), keep larger ponds
    holes = ndimage.binary_fill_holes(land) & ~land
    hl, hn = ndimage.label(holes)
    hs = ndimage.sum(holes, hl, range(1, hn + 1))
    small = np.zeros(hn + 1, bool)
    small[1:] = hs < 600
    land |= small[hl]

    # smooth signed distance (px), then the 1650 north shore and the natural shoreline wander
    sd = ndimage.distance_transform_edt(land) - ndimage.distance_transform_edt(~land)
    sd = ndimage.gaussian_filter(sd, 2.0)
    yy, xx = np.mgrid[0:H, 0:W]
    north_w = smoothstep(390, 290, yy) * smoothstep(960, 860, xx)
    sd = sd + NORTH_GROW_PX * north_w * smoothstep(-40, -5, sd)            # only near the shore
    rng = np.random.default_rng(16501)
    near = smoothstep(30, 4, np.abs(sd))
    sd = sd + near * (COAST_NOISE_PX[0] * fbm((H, W), rng, 3, 14) / 0.5 + COAST_NOISE_PX[1] * fbm((H, W), rng, 2, 70) / 0.5)
    land = sd > 0
    # the noise can pinch off specks: drop land specks and water pin-holes under ~600 m2
    lab, n = ndimage.label(land)
    sizes = ndimage.sum(land, lab, range(1, n + 1))
    land = np.concatenate([[False], sizes >= 50])[lab]
    hl, hn = ndimage.label(~land)
    hs = ndimage.sum(~land, hl, range(1, hn + 1))
    land |= np.concatenate([[False], hs < 50])[hl]
    fix = land != (sd > 0)
    sd[fix] = np.where(land[fix], 0.5, -0.5)

    # salt marsh: map draws it as pale green with a darker teal hatch
    def near_c(c, tol):
        return np.abs(im - np.array(c)).sum(-1) < tol
    marshpix = near_c((207, 238, 170), 30) | near_c((139, 191, 178), 40) | near_c((173, 219, 209), 30) | near_c((198, 238, 188), 20)
    frac = ndimage.gaussian_filter(marshpix.astype(np.float32), 7.0)
    # modern Pirate's Cove canal estate (dredged 1970s) -> marsh in 1650: a soft, noisy blob, not a rectangle
    cx, cy, rx, ry = 1080.0, 612.0, 95.0, 140.0
    pc = 1.0 - np.hypot((xx - cx) / rx, (yy - cy) / ry)
    edge_n = fbm((H, W), rng, 3, 20) / 0.5
    frac = np.maximum(frac, smoothstep(-0.05, 0.12, pc + 0.12 * edge_n))
    marsh = ((frac + 0.10 * edge_n) > 0.38) & land
    marsh = ndimage.binary_opening(marsh, disk(2))
    # The map draws every wetland the same way. Only the fringe along open water is salt marsh;
    # the wet interior of the island is swamp forest (bald cypress, black gum, red bay, wax myrtle).
    d_water_px = np.clip(sd, 0, None)
    swamp = marsh & (d_water_px * M_PER_PX_REAL > 380 + 120 * edge_n)
    marsh = marsh & ~swamp
    swamp = ndimage.binary_opening(swamp, disk(1))
    return land, marsh, swamp, sd


REAL_NORTH_GROW_PX = 14.0              # 1650 north shore ~100 m (real) seaward of today's: erosion since the 1580s
# modern works removed by hand (7 m real-data pixels: row0, row1, col0, col1): the Pirate's Cove canal estate and its
# dredged fill (1970s) back to marsh
REAL_MODERN_TO_MARSH = [(890, 1060, 1100, 1260)]


def classify_real():
    """land, marsh, swamp, sd_px (as classify()) plus the real arrays, on the 7 m real-data grid (real_data.py).

    Land and water come from the lidar DEM and the National Wetlands Inventory; NWI estuarine wetland and freshwater
    emergent = marsh, NWI freshwater forested/shrub = swamp forest. Modern works go: causeways, bridges, jetties and
    bulkheads (anything under ~40 m wide sticking into water), dredge-spoil islets, the Pirate's Cove canals, and the
    raised roadbeds across the marsh. The north shore is pushed back out ~100 m for 1650 (approximate).
    """
    import real_data as rd
    d = rd.load()
    dem, nwi = d["dem"], d["nwi"]
    H, W = dem.shape
    wet = np.isin(nwi, (2, 3, 4))
    open_water = np.isin(nwi, (1, 5, 6, 8))
    land = (wet | ((nwi == 0) & (dem > 0.3))) & ~open_water
    for r0, r1, c0, c1 in REAL_MODERN_TO_MARSH:
        box = np.zeros_like(land)
        box[r0:r1, c0:c1] = True
        filled = ndimage.binary_closing(land | wet, structure=disk(8)) & box
        land |= filled
        wet |= filled
        nwi = np.where(filled, 2, nwi)
    # thin things in the water (causeways, bridges, jetties) and spoil islets
    land = ndimage.binary_opening(land, structure=disk(3))
    land = ndimage.binary_closing(land, structure=disk(2))
    lab, n = ndimage.label(land)
    sizes = ndimage.sum(land, lab, range(1, n + 1))
    wet_frac = ndimage.mean(wet.astype(np.float32), lab, range(1, n + 1))
    keep = np.zeros(n + 1, bool)
    keep[1:] = (sizes >= 900) | ((wet_frac > 0.6) & (sizes >= 150))
    land = keep[lab]
    holes = ndimage.binary_fill_holes(land) & ~land
    hl, hn = ndimage.label(holes)
    hs = ndimage.sum(holes, hl, range(1, hn + 1))
    land |= np.concatenate([[False], hs < 60])[hl]           # pin-holes; real ponds stay

    # raised roadbeds across the marsh: thin upland strips inside wetland become wetland
    upl = land & ~wet
    upl_open = ndimage.binary_opening(upl, structure=disk(3))
    strips = upl & ~upl_open & ndimage.binary_dilation(wet, structure=disk(4))
    wet = (wet | strips) & land

    sd = ndimage.distance_transform_edt(land) - ndimage.distance_transform_edt(~land)
    sd = ndimage.gaussian_filter(sd, 1.5)
    # 1650 north shore: the northern coast of the north end (rows < 520, west of col 980), only near the shore
    yy, xx = np.mgrid[0:H, 0:W]
    north_w = smoothstep(560, 420, yy) * smoothstep(1000, 940, xx)
    # only shores that face north: the water is north of them
    facing = ndimage.gaussian_filter(np.gradient(sd, axis=0), 6.0) > 0.15
    grow = REAL_NORTH_GROW_PX * north_w * ndimage.gaussian_filter(facing.astype(np.float32), 8.0)
    sd = sd + grow * smoothstep(-40, -3, sd) * smoothstep(40, 3, sd)
    rng = np.random.default_rng(16501)
    near = smoothstep(20, 3, np.abs(sd))
    sd = sd + near * 0.8 * fbm((H, W), rng, 2, 60) / 0.5         # a little wander in the grown shore only
    land = sd > 0
    fix = land != (sd > 0)
    sd[fix] = np.where(land[fix], 0.5, -0.5)

    marsh = land & wet & (nwi != 4)
    marsh = ndimage.binary_opening(marsh, disk(1))
    swamp = land & (nwi == 4)
    # heights: median over 35 m drops roads, ditches, building pads and runway edges; the dunes and swales stay
    dem_c = ndimage.median_filter(dem, size=5)
    # road embankments and berms (raised strips < ~50 m wide, under 1.2 m) and drainage ditches (cuts < ~35 m wide,
    # under 0.7 m) on the flat ground: a grey top-hat / bottom-hat picks them out; dunes (tall, high local relief) and
    # the real drainage guts (wider, deeper) stay
    relief = ndimage.maximum_filter(dem_c, size=15) - ndimage.minimum_filter(dem_c, size=15)
    flat = smoothstep(4.0, 2.0, relief)
    top = dem_c - ndimage.grey_opening(dem_c, footprint=disk(3))
    dem_c = dem_c - np.where(top < 1.2, top, 0.0) * flat
    bot = ndimage.grey_closing(dem_c, footprint=disk(2)) - dem_c
    dem_c = dem_c + np.where(bot < 0.7, bot, 0.0) * flat
    # what's left of plantation bedding rows and runway edges on the flats: soften (the natural flats are smooth anyway)
    dem_c = dem_c * (1 - 0.7 * flat) + ndimage.gaussian_filter(dem_c, 3.0) * 0.7 * flat
    dem_c = ndimage.gaussian_filter(dem_c, 0.8)
    new_land = land & (dem_c < 0.3) & ~wet                    # the grown north shore: today's water
    real = dict(dem=dem_c, nwi=nwi, bps=d["bps"], new_land=new_land, grow=grow)
    return land, marsh, swamp, sd, real


# ----------------------------------------------------------------------------- 3-4. heights + layers on the world grid

def build_fields(land, marsh, swamp, sd_px, grid, real=None):
    H, W = land.shape
    # signed distance in game metres (positive inland), smooth: the shoreline is its zero line
    sd = sd_px * M_PER_PX
    marsh_f = ndimage.gaussian_filter(marsh.astype(np.float32), 2.0)
    # distance from marsh (to place swamp-edge forest and muddy shores)
    d_marsh = ndimage.distance_transform_edt(~marsh) * M_PER_PX

    # world grid sample positions in map pixels
    xs = np.arange(grid["x0"], grid["x1"] + 1e-6, grid["step"])
    ys = np.arange(grid["y0"], grid["y1"] + 1e-6, grid["step"])
    WX, WY = np.meshgrid(xs, ys)                              # world metres, +Y north
    PX = CAMP_PX[0] + WX / M_PER_PX
    PY = CAMP_PX[1] - WY / M_PER_PX
    coords = [PY.ravel(), PX.ravel()]

    def samp(a, order=1):
        return ndimage.map_coordinates(a, coords, order=order, mode="nearest").reshape(WX.shape)

    sd_w = samp(sd)
    # beyond the reference map the nearest-edge samples would repeat as stripes: taper land off to water within
    # ~100 m of the map edge with a wandering end (SM_FarLand carries the coast on from there)
    out_px = np.hypot(np.clip(-PX, 0, None) + np.clip(PX - (W - 1), 0, None),
                      np.clip(-PY, 0, None) + np.clip(PY - (H - 1), 0, None))
    taper_n = fbm(WX.shape, np.random.default_rng(7), 3, 30)
    sd_w = sd_w - (out_px * (1.4 + 0.8 * taper_n)) * M_PER_PX
    marsh_w = np.clip(samp(marsh_f), 0, 1)
    dmarsh_w = samp(d_marsh)
    swamp_w = np.clip(samp(ndimage.gaussian_filter(swamp.astype(np.float32), 2.0)), 0, 1)
    map_y = PY

    rng = np.random.default_rng(1650)
    n_lo = fbm(WX.shape, rng, 4, 6)                           # ~1 km features
    n_mid = fbm(WX.shape, rng, 4, 40)                         # ~150 m
    n_hi = fbm(WX.shape, rng, 3, 220)                         # ~25 m

    din = np.clip(sd_w, 0, None)
    dout = np.clip(-sd_w, 0, None)

    if real is not None:
        # uplands: the lidar surface (median-cleaned), plus sub-grid micro relief
        dem_w = samp(real["dem"])
        newl = np.clip(samp(ndimage.gaussian_filter(real["new_land"].astype(np.float32), 1.5)), 0, 1)
        # the grown 1650 north shore was water in the survey: a sand ramp up to the bluff foot
        ramp = 0.35 + 0.045 * din
        up = np.maximum(dem_w, 0.35) * (1 - newl) + np.minimum(ramp, np.maximum(dem_w, 0.35) + 2.0) * newl
        up = up + 0.10 * n_hi * smoothstep(0, 30, din)
    else:
        # uplands: rise from the shore, gentle undulation
        up = 0.9 + 2.4 * smoothstep(0, 160, din) + 1.1 * n_lo * smoothstep(0, 250, din) + 0.45 * n_mid + 0.12 * n_hi
        # relict dune ridges on the north end (NE-SW trending, strongest near the northern shore)
        ang = math.radians(35)
        u = WX * math.cos(ang) + WY * math.sin(ang)
        ridges = np.clip(np.sin(u / 95.0 + 2.5 * n_lo), 0, None) ** 2
        north_w = smoothstep(560, 260, map_y)                      # map rows above ~400 = north end
        up += 5.0 * ridges * north_w * smoothstep(20, 160, din) * (0.6 + 0.4 * n_mid)
    # beaches: sand slope in the first ~18 m on non-marsh shores
    beach = smoothstep(26, 4, din) * (1 - marsh_w)
    up = up * (1 - beach * 0.75) + beach * 0.75 * (0.3 + din * 0.05)

    if real is None:
        # swamp forest: low, wet ground (0.6-1.2 m) with hummocks
        up = up * (1 - swamp_w) + (0.85 + 0.25 * n_mid + 0.15 * n_hi) * swamp_w
        mh = 0.34 + 0.10 * n_mid + 0.05 * n_hi
    else:
        # swamp forest keeps its lidar height, with hummocks; marsh: lidar, never more than ~0.9 m (the median keeps
        # a few road-fill crumbs), plus micro relief
        up = up + 0.12 * n_hi * swamp_w
        mh = np.clip(dem_w, 0.0, 0.9) + 0.06 * n_mid + 0.04 * n_hi
    # salt marsh: flat, just above mean water, with micro-relief
    # kept at least ~0.2 m above the water plane: wide flats within a few cm of it flicker against it at a distance
    mh = 0.2 + np.log1p(np.exp((mh - 0.2) * 25.0)) / 25.0                 # soft floor at 0.2 m
    h_land = up * (1 - marsh_w) + mh * marsh_w
    # wet ground grades down into the marsh
    h_land = np.where(marsh_w < 0.5, h_land - 0.8 * smoothstep(40, 0, dmarsh_w) * (h_land - 0.5).clip(0), h_land)

    # sounds: shelve quickly to ~1 m, then to 3-4 m (Croatan Sound is deeper toward the west)
    depth = 0.35 + 1.4 * smoothstep(0, 120, dout) + 2.2 * smoothstep(150, 900, dout) + 0.4 * n_mid * smoothstep(0, 300, dout)
    h_water = -depth
    h = np.where(sd_w >= 0, h_land, h_water)
    # blend across the shoreline so there is no step
    t = smoothstep(-4, 4, sd_w)
    h = h_water * (1 - t) + h_land * t

    # camp: flatten for the 250 m vertical slice and record its elevation
    r = np.hypot(WX, WY)
    camp_ring = (r < CAMP_FLAT_R)
    camp_h = float(np.median(h[camp_ring])) if camp_ring.any() else 3.0
    camp_h = max(camp_h, 2.5)
    flat = camp_h + 0.25 * n_mid + 0.05 * n_hi
    k = smoothstep(CAMP_BLEND_R, CAMP_FLAT_R, r)
    if real is not None:
        k = k * smoothstep(0, 25, sd_w)          # flatten the camp ground only: never push land out into the sound
    h = h * (1 - k) + flat * k

    # ------------- layers
    sand = np.clip(beach * 1.3, 0, 1)
    sand = np.maximum(sand, smoothstep(-0.1, -0.6, h) * (1 - smoothstep(0, 60, dmarsh_w) * 0) * smoothstep(400, 60, dout + 0.0))
    sand = np.where(sd_w < 0, np.maximum(sand, 0.8), sand)
    muddy = smoothstep(60, 0, dmarsh_w) * (sd_w < 0)          # intertidal mud next to marsh
    marsh_l = np.clip(marsh_w * 1.2 + muddy * 0.8, 0, 1)
    sand = sand * (1 - marsh_l)
    camp_open = smoothstep(75, 30, r + 18 * n_hi)
    mclass = np.full(h.shape, -1, np.int8)
    if real is not None:
        # Maritime forest structure (LANDFIRE BpS 13610 reference condition, real_data.MARITIME_CLASSES): patches of
        # shrub thicket (A), young closed (B), young open (C), old open (D) and old closed (E) live-oak forest in their
        # reference shares, laid out by a smooth noise (patches ~0.3-3 ha), salt spray pushing the shore edge toward
        # shrub and open stands. Dune grassland / sparse (BpS) on dry land is open ground.
        import real_data as rd
        bps_w = ndimage.map_coordinates(real["bps"].astype(np.float32), coords, order=0, mode="nearest").reshape(WX.shape)
        dune = np.isin(bps_w, [k for k, v in rd.BPS_NAMES.items() if v in ("dune_grassland", "sparse", "barren")])
        n_patch = fbm(WX.shape, np.random.default_rng(1361), 3, 55) + 0.5 * fbm(WX.shape, np.random.default_rng(1362), 2, 160)
        spray = smoothstep(70, 10, din)
        score = n_patch - 0.9 * spray
        forest_cell = (sd_w > 4) & (marsh_w < 0.5) & (swamp_w < 0.5) & ~dune & (r > 60)
        vals = score[forest_cell]
        cuts = np.cumsum([c[1] for c in rd.MARITIME_CLASSES])[:-1]
        order = ["A_early", "C_mid_open", "B_mid_closed", "D_late_open", "E_late_closed"]     # open -> closed
        share = {c[0]: c[1] for c in rd.MARITIME_CLASSES}
        qs = np.quantile(vals, np.cumsum([share[o] for o in order])[:-1]) if vals.size else []
        idx = np.searchsorted(qs, score)                     # 0..4 in 'order'
        names = [c[0] for c in rd.MARITIME_CLASSES]
        lut = np.array([names.index(o) for o in order], np.int8)
        mclass = np.where(forest_cell, lut[np.clip(idx, 0, 4)], -1).astype(np.int8)
        openness = np.select([mclass == 0, mclass == 2, mclass == 3], [0.85, 0.65, 0.35], 0.0)
        openness = ndimage.gaussian_filter(openness, 1.2)
        dune_f = ndimage.gaussian_filter(dune.astype(np.float32), 1.0) * (sd_w > 0)
        meadow = np.maximum(openness, 0.8 * dune_f) * (1 - marsh_w)
        del cuts
    else:
        meadow = np.clip((n_mid - 0.35) * 3, 0, 1) * smoothstep(30, 120, din) * (1 - marsh_w)
    grass = np.clip(np.maximum(meadow * 0.8, camp_open), 0, 1) * (1 - sand) * (1 - marsh_l)
    forest = np.clip(1 - sand - marsh_l - grass, 0, 1)
    s = sand + marsh_l + forest + grass + 1e-6
    layers = np.stack([sand / s, marsh_l / s, forest / s, grass / s], -1)

    # scatter suitability for the forest pass (exported as masks)
    upland = (sd_w > 8) & (marsh_w < 0.3) & (h > 0.8)
    fields = dict(h=h, layers=layers, sd=sd_w, marsh=marsh_w, dmarsh=dmarsh_w, upland=upland, swamp=swamp_w,
                  WX=WX, WY=WY, camp_h=camp_h, r=r, mclass=mclass)
    return fields


# ----------------------------------------------------------------------------- 5. tiles

def grad_normals(h, step):
    gy, gx = np.gradient(h, step)
    n = np.stack([-gx, -gy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def build_tile_mesh(f, ix, iy, lod, grid, normals):
    import bpy
    n = LOD_N[lod]
    stride = LOD_N[0] // n
    base = LOD_N[0]
    r0, c0 = iy * base, ix * base
    rows, cols = f["h"].shape
    if r0 >= rows - 1 or c0 >= cols - 1:
        return None
    sub = slice(r0, min(r0 + base, rows - 1) + 1, stride), slice(c0, min(c0 + base, cols - 1) + 1, stride)
    H = f["h"][sub]
    if H.shape[0] < 2 or H.shape[1] < 2:
        return None
    WX, WY = f["WX"][sub], f["WY"][sub]
    L = f["layers"][sub]
    N = normals[sub]
    z_off = -f["camp_h"]
    nr, nc = H.shape
    keep = np.zeros((nr - 1, nc - 1), bool)
    for dr in (0, 1):
        for dc in (0, 1):
            keep |= H[dr:nr - 1 + dr, dc:nc - 1 + dc] > DEEP
    hole = f.get("hole")            # gen_creek.py: LOD0 cells the creek meshes replace (rows-1, cols-1)
    if hole is not None and lod == 0:
        keep &= ~hole[r0:r0 + nr - 1, c0:c0 + nc - 1]
    if not keep.any():
        return None
    tx0, ty0 = WX[0, 0], WY[0, 0]
    verts, faces, uv0, uv1, cols_, nrm = [], [], [], [], [], []
    vid = -np.ones((nr, nc), np.int64)

    def addv(r, c, z=None, skirt=False):
        verts.append((WX[r, c], WY[r, c], (H[r, c] if z is None else z) + z_off))
        uv0.append(((WX[r, c] - tx0) / 4.0, (WY[r, c] - ty0) / 4.0))
        uv1.append(((c / (nc - 1)) * 0.98 + 0.01, (r / (nr - 1)) * 0.98 + 0.01))
        lw = L[r, c]
        cols_.append((float(lw[0]), float(lw[1]), float(lw[2]), float(lw[3])))
        nrm.append(tuple(N[r, c]))
        return len(verts) - 1

    for r in range(nr):
        for c in range(nc):
            if (r < nr - 1 and c < nc - 1 and keep[r, c]) or (r > 0 and c > 0 and keep[r - 1, c - 1]) or \
               (r > 0 and c < nc - 1 and keep[r - 1, c]) or (r < nr - 1 and c > 0 and keep[r, c - 1]):
                vid[r, c] = addv(r, c)
    for r in range(nr - 1):
        for c in range(nc - 1):
            if keep[r, c]:
                a, b, cc, d = vid[r, c], vid[r, c + 1], vid[r + 1, c + 1], vid[r + 1, c]
                faces.append((a, b, cc, d))
    # skirts on the four tile borders (hide cracks between tiles at different LODs)
    skirt_depth = 2.5

    def skirt(path):
        prev = None
        for (r, c) in path:
            if vid[r, c] < 0:
                prev = None
                continue
            s = addv(r, c, z=H[r, c] - skirt_depth, skirt=True)
            if prev is not None:
                (pr, pc_, ps) = prev
                faces.append((vid[pr, pc_], ps, s, vid[r, c]))
            prev = (r, c, s)
    skirt([(0, c) for c in range(nc)])
    skirt([(r, nc - 1) for r in range(nr)])
    skirt([(nr - 1, c) for c in range(nc - 1, -1, -1)])
    skirt([(r, 0) for r in range(nr - 1, -1, -1)])

    name = "SM_Isl_%02d_%02d" % (ix, iy) + ("" if lod == 0 else "_LOD%d" % lod)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    # fix winding so faces point up (+Z)
    me.update()
    flip = [p.index for p in me.polygons if p.normal.z < -0.5]
    if flip:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=[bm.faces[i] for i in flip])
        bm.to_mesh(me)
        bm.free()
    l0 = me.uv_layers.new(name="UVMap")
    l1 = me.uv_layers.new(name="Lightmap")
    col = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
    for i, v in enumerate(col.data):
        v.color = cols_[i]
    loop_n = []
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            l0.data[li].uv = uv0[vi]
            l1.data[li].uv = uv1[vi]
            loop_n.append(nrm[vi])
    me.normals_split_custom_set(loop_n)
    mat = bpy.data.materials.get("M_Terrain") or bpy.data.materials.new("M_Terrain")
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, len(faces)


def export(path, obs):
    import bpy
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                             add_leaf_bones=False, apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Y", axis_up="Z", colors_type="LINEAR")


def clear():
    import bpy
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)


def water_plane(camp_h):
    import bpy
    size = 40000.0
    n = 8
    verts, faces = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            verts.append((-size / 2 + size * i / n, -size / 2 + size * j / n, -camp_h))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    me = bpy.data.meshes.new("SM_WaterPlane")
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        for li in p.loop_indices:
            v = verts[me.loops[li].vertex_index]
            uv.data[li].uv = (v[0] / 1000.0, v[1] / 1000.0)
    mat = bpy.data.materials.get("M_Water") or bpy.data.materials.new("M_Water")
    me.materials.append(mat)
    ob = bpy.data.objects.new("SM_WaterPlane", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------------------- previews + masks

def save_masks(f, grid):
    h = f["h"]
    hn = np.clip((h + 4.0) / 14.0, 0, 1)
    Image.fromarray((np.flipud(hn) * 65535).astype(np.uint16)).save(os.path.join(OUT_MASK, "height_m_plus4_div14_16bit.png"))
    lay = (np.flipud(f["layers"]) * 255).astype(np.uint8)
    Image.fromarray(lay, "RGBA").save(os.path.join(OUT_MASK, "layers_RsandGmarshBforestAopen.png"))
    Image.fromarray((np.flipud(f["upland"]) * 255).astype(np.uint8)).save(os.path.join(OUT_MASK, "upland.png"))
    meta = dict(scale=SCALE, m_per_map_px_real=M_PER_PX_REAL, camp_map_px=CAMP_PX, grid_step_m=grid["step"],
                x0=grid["x0"], y0=grid["y0"], x1=grid["x1"], y1=grid["y1"], camp_ground_m_above_sea=f["camp_h"],
                sea_level_ue_cm=-f["camp_h"] * 100, note="Images are north-up; row 0 = y1 (north). World +X east, +Y north (Blender). UE import flips Y.")
    json.dump(meta, open(os.path.join(OUT_MASK, "island_meta.json"), "w"), indent=1)


def preview_map(f):
    h = f["h"]
    lay = f["layers"]
    sand = np.array([0.76, 0.70, 0.55]); marsh = np.array([0.45, 0.47, 0.28]); forest = np.array([0.20, 0.27, 0.14]); grass = np.array([0.42, 0.48, 0.25])
    col = lay[..., 0:1] * sand + lay[..., 1:2] * marsh + lay[..., 2:3] * forest + lay[..., 3:4] * grass
    col = col * (1 - 0.35 * f["swamp"][..., None])
    water = h < 0
    depth = np.clip(-h / 4, 0, 1)[..., None]
    wc = np.array([0.30, 0.42, 0.40]) * (1 - depth) + np.array([0.10, 0.20, 0.25]) * depth
    col = np.where(water[..., None], wc, col)
    n = grad_normals(h, 6.4)
    light = np.clip((n @ np.array([-0.5, 0.5, 0.7])) / np.linalg.norm([-0.5, 0.5, 0.7]), 0, 1)[..., None]
    col = col * (0.55 + 0.6 * light)
    img = Image.fromarray((np.flipud(np.clip(col, 0, 1)) * 255).astype(np.uint8))
    img.save(os.path.join(OUT_PREV, "island_map_preview.jpg"), quality=88)


def main(export_fbx=True):
    global CAMP_PX
    real = None
    if SOURCE == "real":
        import real_data as rd
        CAMP_PX = rd.CAMP_PX
        land, marsh, swamp, sd_px, real = classify_real()
    else:
        land, marsh, swamp, sd_px = classify()
    Hm, Wm = land.shape
    # world extent of the map, snapped to tiles
    x0 = (0 - CAMP_PX[0]) * M_PER_PX
    x1 = (Wm - CAMP_PX[0]) * M_PER_PX
    y1 = (CAMP_PX[1] - 0) * M_PER_PX
    y0 = (CAMP_PX[1] - Hm) * M_PER_PX
    x0 = math.floor(x0 / TILE) * TILE
    y0 = math.floor(y0 / TILE) * TILE
    x1 = math.ceil(x1 / TILE) * TILE
    y1 = math.ceil(y1 / TILE) * TILE
    step = TILE / LOD_N[0]
    grid = dict(x0=x0, x1=x1, y0=y0, y1=y1, step=step)
    f = build_fields(land, marsh, swamp, sd_px, grid, real)
    print("grid", f["h"].shape, "camp ground %.2f m above sea" % f["camp_h"], "h range", float(f["h"].min()), float(f["h"].max()))
    save_masks(f, grid)
    preview_map(f)
    np.savez_compressed(os.path.join(OUT_MASK, "fields.npz"), h=f["h"].astype(np.float32),
                        layers=(f["layers"] * 255).astype(np.uint8), sd=f["sd"].astype(np.float32),
                        dmarsh=f["dmarsh"].astype(np.float32), upland=f["upland"], swamp=f["swamp"].astype(np.float16), camp_h=f["camp_h"],
                        x0=x0, y0=y0, step=step, mclass=f["mclass"], source=SOURCE)
    if not export_fbx:
        return
    import bpy  # noqa: F401
    normals = grad_normals(f["h"], step)
    ntx = int((x1 - x0) / TILE)
    nty = int((y1 - y0) / TILE)
    stats = {}
    for iy in range(nty):
        for ix in range(ntx):
            for lod in range(4):
                clear()
                res = build_tile_mesh(f, ix, iy, lod, grid, normals)
                if res is None:
                    break
                ob, tris = res
                export(os.path.join(OUT_FBX, "SM_Isl_%02d_%02d_LOD%d.fbx" % (ix, iy, lod)), [ob])
                stats.setdefault("%02d_%02d" % (ix, iy), []).append(tris * 2)
    clear()
    export(os.path.join(OUT_FBX, "SM_WaterPlane.fbx"), [water_plane(f["camp_h"])])
    json.dump(dict(tiles=stats, tile_size_m=TILE, origin="camp", grid=grid, camp_ground_m=f["camp_h"]),
              open(os.path.join(OUT_FBX, "island_tiles.json"), "w"), indent=1)
    print("tiles", len(stats), "LOD0 tris total", sum(v[0] for v in stats.values()))


if __name__ == "__main__":
    main(export_fbx="--no-fbx" not in sys.argv)
