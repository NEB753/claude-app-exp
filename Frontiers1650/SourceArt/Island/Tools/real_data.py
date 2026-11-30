"""
Real survey data for Roanoke Island (2026-11-30, neb: "look up real vegetation maps and elevation maps to fit the
terrain better"). Used by gen_island.py (SOURCE = "real") and gen_scatter.py.

Sources (all US federal, public domain):
  * Elevation: USGS 3D Elevation Program (3DEP) bare-earth DEM, lidar-derived, 1 m native, resampled here to 7 m.
      https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer  (exportImage)
  * Wetlands: US Fish & Wildlife Service National Wetlands Inventory (NWI), rendered at 7.5 m and read by legend colour.
      https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer  (export)
  * Pre-settlement vegetation: LANDFIRE 2016 Biophysical Settings (BpS), 30 m. BpS = the vegetation the site supported
    under its natural (pre-European) disturbance regime: the closest data there is to 1650.
      https://lfps.usgs.gov/arcgis/rest/services/Landfire_LF2016/LF2016_BPS_CONUS/ImageServer  (exportImage)
      class names: https://landfire.gov/sites/default/files/CSV/LF2016/LF16_BPS.csv
      structure: BpS model 13610 description (USFS FEIS) https://research.fs.usda.gov/sites/default/files/feis/bps/13610_58_60.pdf

Frame: UTM zone 18N (EPSG:32618), north-up, 7 m per pixel. The camp (300 m south of the Fort Raleigh National Historic
Site earthwork, 35.9388 N 75.7098 W) is at pixel (CAMP_PX); the box runs 2048 m west / 10240 m east and 2048 m north / 13312 m
south of it in real metres, which is exactly the game's terrain grid at half scale (x -1024..5120, y -6656..1024 m).

  python3 real_data.py fetch    downloads into ../Ref/real/ (dem_cm_plus2000_16bit.png, nwi.png, bps.png, meta)
  python3 real_data.py preview  writes ../Previews/real_data_overview.jpg
"""
import json
import os
import sys
import urllib.request

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
REAL = os.path.join(ROOT, "Ref", "real")

FORT_RALEIGH_LONLAT = (-75.7098, 35.9388)   # the 1585 earthwork (Fort Raleigh National Historic Site)
# The camp sits 300 m (real) south of the earthwork: the settlement (palisade, houses, farm, path to the wharf) needs
# ~120 game m of land toward the sound, and the earthwork is only ~70 m from today's shore.
CAMP_OFFSET_REAL_M = (0.0, -300.0)
EPSG = 32618
M_PER_PX = 7.0
WEST, EAST, NORTH, SOUTH = 2048.0, 10240.0, 2048.0, 13312.0
W = int(round((WEST + EAST) / M_PER_PX))      # 1755
H = int(round((NORTH + SOUTH) / M_PER_PX))    # 2194
CAMP_PX = (WEST / M_PER_PX, NORTH / M_PER_PX)

# NWI legend colours (MapServer legend, layer 0) -> class id
NWI_CLASSES = {
    (0, 124, 135): 1,     # Estuarine and Marine Deepwater
    (102, 194, 165): 2,   # Estuarine and Marine Wetland (salt/brackish marsh, tidal flats, estuarine shrub)
    (127, 195, 25): 3,    # Freshwater Emergent Wetland
    (0, 135, 55): 4,      # Freshwater Forested/Shrub Wetland (swamp forest)
    (103, 139, 192): 5,   # Freshwater Pond
    (18, 0, 124): 6,      # Lake
    (179, 135, 83): 7,    # Other
    (0, 143, 191): 8,     # Riverine
}
NWI_NAMES = {0: "upland", 1: "estuarine deepwater", 2: "estuarine wetland", 3: "freshwater emergent",
             4: "freshwater forested/shrub", 5: "pond", 6: "lake", 7: "other", 8: "riverine"}

# LANDFIRE BpS values found in the box -> short name used by gen_scatter
BPS_NAMES = {
    11: "water", 31: "barren",
    1454: "longleaf_sandhill", 1455: "longleaf_upland",
    1457: "maritime_forest", 1849: "maritime_forest",          # Central Atlantic Coastal Plain Maritime Forest (13610)
    1458: "maritime_forest_south",                              # Southern Atlantic Coastal Plain Maritime Forest
    1459: "dune_grassland",                                     # Dune and Maritime Grassland
    1463: "carolina_bay", 1465: "floodplain",
    1468: "tidal_marsh", 1867: "tidal_marsh",                   # Gulf and Atlantic Coastal Plain Tidal Marsh
    1868: "sparse",                                             # Sparsely Vegetated Systems (beaches, overwash)
    1869: "swamp_forest",                                       # Nonriverine Swamp and Wet Hardwood Forest
}

# BpS 13610 reference condition (USFS FEIS model description): share of the landscape in each succession class, the
# canopy cover and tree height that define it. gen_scatter lays these out as patches.
MARITIME_CLASSES = [
    # name, share, canopy cover (0..1), tree height band (m), what it looks like
    ("A_early", 0.07, 0.10, (0, 3), "shrub thicket: yaupon, wax myrtle, live-oak seedlings, grasses"),
    ("B_mid_closed", 0.22, 0.70, (3, 5), "young live oak, closed; shrubs only at edges and openings"),
    ("C_mid_open", 0.07, 0.25, (2, 5), "scattered young live oak, open: shrubs and grass between"),
    ("D_late_open", 0.13, 0.50, (5, 10), "old live oak, open: kept open by storms and fire; shrubs in the gaps"),
    ("E_late_closed", 0.51, 0.90, (5, 10), "old live oak, closed: dense shade, almost no herbs, shrubs at edges"),
]


def _utm():
    from pyproj import Transformer
    t = Transformer.from_crs(4326, EPSG, always_xy=True)
    cx, cy = t.transform(*FORT_RALEIGH_LONLAT)
    return cx + CAMP_OFFSET_REAL_M[0], cy + CAMP_OFFSET_REAL_M[1]


def bbox():
    cx, cy = _utm()
    return (cx - WEST, cy - SOUTH, cx + EAST, cy + NORTH)


def _get(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "terrain-generator"})
    with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as f:
        f.write(r.read())


def fetch():
    import tifffile
    os.makedirs(REAL, exist_ok=True)
    b = ",".join("%.3f" % v for v in bbox())
    tmp = os.path.join(REAL, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    _get("https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=%s&bboxSR=%d"
         "&imageSR=%d&size=%d,%d&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image"
         % (b, EPSG, EPSG, W, H), os.path.join(tmp, "dem.tif"))
    dem = tifffile.imread(os.path.join(tmp, "dem.tif")).astype(np.float64)
    Image.fromarray(np.clip(np.round(dem * 100 + 2000), 0, 65535).astype(np.uint16)).save(
        os.path.join(REAL, "dem_cm_plus2000_16bit.png"))
    _get("https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/export?bbox=%s"
         "&bboxSR=%d&imageSR=%d&size=%d,%d&format=png32&transparent=true&layers=show:0&f=image" % (b, EPSG, EPSG, W, H),
         os.path.join(REAL, "nwi.png"))
    bw, bh = int(round(W * M_PER_PX / 28.0)), int(round(H * M_PER_PX / 28.0))
    _get("https://lfps.usgs.gov/arcgis/rest/services/Landfire_LF2016/LF2016_BPS_CONUS/ImageServer/exportImage?bbox=%s"
         "&bboxSR=%d&imageSR=%d&size=%d,%d&format=tiff&interpolation=RSP_NearestNeighbor&f=image" % (b, EPSG, EPSG, bw, bh),
         os.path.join(tmp, "bps.tif"))
    bps = tifffile.imread(os.path.join(tmp, "bps.tif")).astype(np.uint16)
    Image.fromarray(bps).save(os.path.join(REAL, "bps_lf2016_value_16bit.png"))
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    json.dump(dict(epsg=EPSG, bbox_utm=bbox(), m_per_px=M_PER_PX, size=[W, H], fort_raleigh_lonlat=FORT_RALEIGH_LONLAT,
                   camp_offset_real_m=CAMP_OFFSET_REAL_M, camp_px=CAMP_PX,
                   files={"dem_cm_plus2000_16bit.png": "3DEP bare-earth DEM, (cm + 2000), row 0 north",
                          "nwi.png": "NWI wetlands map render (legend colours, black polygon outlines)",
                          "bps_lf2016_value_16bit.png": "LANDFIRE LF2016 BpS VALUE, ~28 m px, same box"},
                   fetched="2026-11-30"), open(os.path.join(REAL, "real_meta.json"), "w"), indent=1)
    print("fetched into", REAL)


def load():
    """Arrays on the 7 m grid (H, W), row 0 = north: dem (m above NAVD88 ~ mean sea level), nwi (class id),
    bps (LANDFIRE value, nearest-resampled)."""
    from scipy import ndimage
    dem = np.asarray(Image.open(os.path.join(REAL, "dem_cm_plus2000_16bit.png")), np.float64) / 100.0 - 20.0
    rgba = np.asarray(Image.open(os.path.join(REAL, "nwi.png")).convert("RGBA").resize((W, H), Image.NEAREST))
    nwi = np.full((H, W), -1, np.int16)
    nwi[rgba[..., 3] < 128] = 0                                       # transparent: upland
    for c, k in NWI_CLASSES.items():
        nwi[(np.abs(rgba[..., :3].astype(int) - np.array(c)).sum(-1) < 6) & (rgba[..., 3] >= 128)] = k
    # polygon outlines (black) and anti-aliased edges: take the nearest classified pixel
    bad = nwi < 0
    if bad.any():
        idx = ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True)
        nwi = nwi[tuple(idx)]
    bps_s = np.asarray(Image.open(os.path.join(REAL, "bps_lf2016_value_16bit.png")), np.int32)
    yy = np.clip((np.arange(H) + 0.5) * bps_s.shape[0] / H, 0, bps_s.shape[0] - 1).astype(int)
    xx = np.clip((np.arange(W) + 0.5) * bps_s.shape[1] / W, 0, bps_s.shape[1] - 1).astype(int)
    bps = bps_s[yy][:, xx]
    return dict(dem=dem, nwi=nwi, bps=bps)


def preview():
    d = load()
    dem, nwi = d["dem"], d["nwi"]
    v = np.clip((dem + 1) / 12, 0, 1)
    rgb = np.stack([v * 0.85 + 0.1, v * 0.8 + 0.1, v * 0.7 + 0.1], -1)
    over = {2: (0.35, 0.55, 0.30), 3: (0.55, 0.70, 0.20), 4: (0.10, 0.35, 0.15)}
    for k, c in over.items():
        m = nwi == k
        rgb[m] = rgb[m] * 0.4 + np.array(c) * 0.6
    water = np.isin(nwi, (1, 5, 6, 8)) | ((dem < 0.05) & (nwi == 0))
    rgb[water] = (0.12, 0.24, 0.42)
    Image.fromarray((rgb * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS).save(
        os.path.join(ROOT, "Previews", "real_data_overview.jpg"), quality=88)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "preview"
    if cmd == "fetch":
        fetch()
    preview()
