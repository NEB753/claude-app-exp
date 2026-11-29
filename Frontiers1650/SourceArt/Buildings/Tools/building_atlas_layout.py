"""
Shared layout of the building trim-sheet atlas (T_Buildings_D / _N). Used by gen_building_atlas.py (texture side)
and gen_buildings.py (mesh UVs), so meshes stay valid when the atlas is rebuilt at another resolution or from
other source photos.

Image space, row 0 = top. Ten horizontal strips, each 1.5 m tall in the world and tiling endlessly in U
(the atlas is 16 m wide in world units at 256 px/m for the 4096 version, 128 px/m for the 2048 version).
Below the strips is one row of 16 square cells for small unique bits (end grain, iron, flag, window, rope ...).
"""
STRIP_H_FRAC = 384.0 / 4096.0        # each strip's height as a fraction of the atlas
STRIP_WORLD_M = 1.5                  # world height covered by one strip
ATLAS_WORLD_M = 16.0                 # world width covered by the atlas width (U = 1.0)
TILE_W_FRAC = 512.0 / 4096.0         # source tile width inside a strip (2 m); 8 tiles across
CELL_FRAC = 256.0 / 4096.0           # bottom row cells (16 across)

STRIPS = ["clapboard",   # horizontal weathered clapboards, boards run along U
          "vplanks",     # vertical boards (barn, doors, shutters), boards run along V
          "timber",      # hewn timber, grain along U (beams, posts: length along U)
          "bark",        # rough bark of whole logs, grain along U (palisade logs: length along U)
          "fieldstone",  # rounded fieldstone with mortar (chimneys, foundations)
          "daub",        # lime-washed daub / plaster
          "thatch",      # reed/straw thatch, straws run along V (down the slope)
          "shingles",    # riven wood shingles / shakes, courses run along U, butts toward V=bottom
          "canvas",      # linen/canvas (tents, awnings)
          "wattle"]      # woven wattle (fences, wattle panels)

CELLS = ["endgrain", "iron", "rust", "flag_l", "flag_r", "window", "rope", "earth",
         "hearth", "straw", "spare10", "spare11", "spare12", "spare13", "spare14", "spare15"]


def strip_rows(name, size):
    """Pixel rows [r0, r1) of a strip in an atlas of `size` px."""
    i = STRIPS.index(name)
    h = round(STRIP_H_FRAC * size)
    return i * h, (i + 1) * h


def strip_v(name, inset_px=2.0, size=4096):
    """Blender UV v range (v_bottom, v_top) of a strip, inset to avoid bleeding into neighbours."""
    r0, r1 = strip_rows(name, size)
    return 1.0 - (r1 - inset_px) / size, 1.0 - (r0 + inset_px) / size


def cell_rect(name, size=4096):
    """Pixel rect (x0, y0, x1, y1) of a cell; flag uses two cells side by side via flag_l..flag_r."""
    i = CELLS.index(name)
    c = round(CELL_FRAC * size)
    y0 = round(STRIP_H_FRAC * size) * len(STRIPS)
    return i * c, y0, (i + 1) * c, y0 + c


def cell_uv(name, inset_px=2.0, size=4096, span=1):
    """Blender UV rect (u0, v0, u1, v1) of a cell (span = how many cells wide)."""
    x0, y0, x1, y1 = cell_rect(name, size)
    x1 = x0 + (x1 - x0) * span
    return (x0 + inset_px) / size, 1.0 - (y1 - inset_px) / size, (x1 - inset_px) / size, 1.0 - (y0 + inset_px) / size
