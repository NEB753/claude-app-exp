"""
Build the building trim-sheet atlas T_Buildings_D.png (RGB albedo, A = roughness) and T_Buildings_N.png
(OpenGL-style tangent normal: in UE tick "Flip Green Channel") in the layout of building_atlas_layout.py.

Two sources:
  python gen_building_atlas.py                       # from neb's reference sheet (Ref/neb_colonial_texture_atlas_ref.png)
  python gen_building_atlas.py --photos <dir>        # from CC0 photo PBR sets (Poly Haven / ambientCG), see PHOTO_SETS
Options: --size 2048|4096 (default 2048 for the sheet, 4096 for photos), --no-match (photos: skip colour matching).

The reference sheet's swatches are only ~100 px each, so the sheet build is a low-detail stand-in that sets the look.
The photo build keeps the photo detail and, unless --no-match, matches each material's colour and contrast to neb's
swatch for that material, so the result looks like the sheet at photo resolution.
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter, sobel

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import building_atlas_layout as L  # noqa: E402

REF = os.path.join(ROOT, "Ref", "neb_colonial_texture_atlas_ref.png")
OUT = os.path.join(ROOT, "Textures")

# Swatch crops on neb's sheet (x0, y0, x1, y1) and how to use them.
#   rot: degrees to rotate the crop so its grain/rows match the strip convention
#   rough: base roughness, nstr: normal strength
SHEET = {
    "clapboard":  dict(box=(1052, 448, 1141, 538), rot=0, scale=2, rough=0.88, nstr=3.0),
    "vplanks":    dict(box=(409, 448, 506, 538), rot=0, rough=0.88, nstr=2.5),
    "timber":     dict(box=(305, 448, 404, 538), rot=90, rough=0.85, nstr=2.0),
    "bark":       dict(box=(150, 604, 256, 698), rot=0, rough=0.95, nstr=4.0),
    "fieldstone": dict(box=(520, 135, 590, 225), rot=0, scale=2, rough=0.9, nstr=5.0),
    "daub":       dict(box=(130, 290, 218, 368), rot=0, rough=0.95, nstr=2.0),
    "thatch":     dict(box=(315, 1105, 421, 1175), rot=0, rough=0.97, nstr=4.0),
    "shingles":   dict(box=(15, 1105, 120, 1175), rot=0, rough=0.9, nstr=3.5),
    "canvas":     dict(box=(285, 756, 388, 834), rot=0, rough=0.95, nstr=1.0),
    "wattle":     dict(box=(272, 605, 369, 699), rot=0, rough=0.92, nstr=4.0),
}
SHEET_CELLS = {
    "endgrain": dict(box=(20, 607, 52, 636), rough=0.85, nstr=2.0),
    "iron":     dict(box=(144, 997, 236, 1059), rough=0.7, nstr=2.0),
    "rust":     dict(box=(365, 997, 463, 1059), rough=0.8, nstr=2.0),
    "flag":     dict(box=(537, 757, 702, 832), rough=0.95, nstr=0.5),
    "window":   dict(box=(1180, 136, 1236, 224), rough=0.4, nstr=1.5),
    "rope":     dict(box=(931, 607, 1000, 695), rough=0.95, nstr=3.0),
    "earth":    dict(box=(15, 889, 170, 949), rough=0.97, nstr=2.0),
    "hearth":   dict(box=(1090, 889, 1240, 949), rough=0.95, nstr=3.0),
    "straw":    dict(box=(424, 1105, 518, 1175), rough=0.97, nstr=3.0),
}

# Photo sets (folder names under --photos). Each folder holds *_diff*, *_nor_gl* or *_nor*, *_rough* images
# (Poly Haven names) or *_Color, *_NormalGL, *_Roughness (ambientCG names). world_m = real width of the photo.
PHOTO_SETS = {   # folder names as downloaded on neb's PC (SourceArt/Buildings/Photo/<folder>, see sources.json there)
    # world_m: metres the photo's width covers. Colour: the photo's luminance detail (contrast `con`) tinted with the
    # swatch's hue, keeping `keep` of the photo's own colour, at sRGB luminance `lum` (weathered, Quest-safe albedo).
    "clapboard":  dict(folder="clapboard_siding", world_m=3.0, rot=0, lum=0.30, con=1.4, keep=0.15),   # ambientCG WoodSiding007 (painted: hue dropped)
    "vplanks":    dict(folder="vertical_planks", world_m=2.5, rot=90, lum=0.30, con=1.0, keep=0.35),  # Poly Haven raw_plank_wall
    "timber":     dict(folder="hewn_timber", world_m=2.0, rot=90, lum=0.33, con=1.0, keep=0.35),      # Poly Haven rough_wood
    "bark":       dict(folder="rough_bark", world_m=2.0, rot=90, lum=0.27, con=1.0, keep=0.4),        # Poly Haven bark_brown_02
    "fieldstone": dict(folder="fieldstone_wall", world_m=3.0, rot=0, lum=0.38, con=0.9, keep=0.2),    # Poly Haven rustic_stone_wall (blue/red: hue dropped)
    "daub":       dict(folder="lime_daub", world_m=2.0, rot=0, lum=0.56, con=1.4, keep=0.08),          # Poly Haven clay_plaster
    "thatch":     dict(folder="thatch", world_m=2.0, rot=0, lum=0.34, con=1.3, keep=0.5),             # ambientCG ThatchedRoof001A
    "shingles":   dict(folder="wood_shakes", world_m=4.0, rot=0, lum=0.30, con=1.0, keep=0.3),        # Poly Haven roof_planks (riven boards down the slope)
    "canvas":     dict(folder="linen_canvas", world_m=1.0, rot=0, lum=0.52, con=1.6, keep=0.4),       # Poly Haven rough_linen
    "wattle":     dict(folder="wattle", world_m=1.5, rot=0),                                          # none yet: sheet swatch
}
PHOTO_CELLS = {"endgrain": "log_end_grain", "iron": "wrought_iron", "rust": "wrought_iron", "earth": "packed_earth"}


# --------------------------------------------------------------------------------------------- helpers

def to_f(img):
    return np.asarray(img.convert("RGB"), np.float32) / 255.0


def seamless(a, frac=0.25):
    """Make an RGB float tile wrap in both directions by cross-fading with a half-offset copy."""
    h, w = a.shape[:2]
    b = np.roll(np.roll(a, h // 2, 0), w // 2, 1)
    y = np.minimum(np.arange(h), h - 1 - np.arange(h)) / (h * frac)
    x = np.minimum(np.arange(w), w - 1 - np.arange(w)) / (w * frac)
    m = np.clip(np.minimum(y[:, None], x[None, :]), 0, 1)
    m = m * m * (3 - 2 * m)
    return a * m[..., None] + b * (1 - m[..., None])


def resize(a, w, h):
    im = Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8))
    return to_f(im.resize((w, h), Image.LANCZOS))


def height_to_normal(rgb, strength):
    lum = rgb[..., 0] * 0.3 + rgb[..., 1] * 0.59 + rgb[..., 2] * 0.11
    hgt = lum - gaussian_filter(lum, 12, mode="wrap")          # high-pass: shape, not tone
    hgt = gaussian_filter(hgt, 0.8, mode="wrap")
    dx = sobel(hgt, 1, mode="wrap") * strength
    dy = sobel(hgt, 0, mode="wrap") * strength
    n = np.dstack([-dx, dy, np.ones_like(dx)])                 # OpenGL (+Y up)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def match_colour(src, ref):
    """Per-channel mean/std transfer from ref onto src (in a decorrelated-enough space: plain RGB is fine here)."""
    out = np.empty_like(src)
    for c in range(3):
        s, r = src[..., c], ref[..., c]
        out[..., c] = (s - s.mean()) / (s.std() + 1e-5) * r.std() + r.mean()
    return np.clip(out, 0, 1)


def tint_match(src, ref, lum=None, con=1.0, keep=0.3):
    """Photo luminance detail at the swatch's hue: robust to painted or oddly coloured photos, unlike per-channel
    transfer. lum: target mean sRGB luminance (default the swatch's); con scales the photo's own contrast."""
    w = np.array([0.2126, 0.7152, 0.0722], np.float32)
    sl, rl = src @ w, ref @ w
    target = rl.mean() if lum is None else lum
    detail = np.clip((sl - sl.mean()) / (sl.std() + 1e-5), -2.0, 2.5)    # no black gaps
    std = min(sl.std(), 0.16) * con
    L_ = np.clip(target + detail * std, target * 0.4, 0.95)            # gaps stay dark brown, not black
    hue = ref.reshape(-1, 3).mean(0) / (rl.mean() + 1e-5)
    own = src / (sl[..., None] + 1e-4)
    own = own / (own.reshape(-1, 3).mean(0) + 1e-5) * hue      # photo hue variation around the swatch hue
    return np.clip(L_[..., None] * (hue * (1 - keep) + own * keep), 0, 1)


def normalise_height(h):
    """Centre on 0.5 (the surface plane) using robust percentiles: joints sink, stone faces stand proud."""
    lo, hi = np.percentile(h, 2), np.percentile(h, 98)
    hn = np.clip((h - lo) / max(hi - lo, 1e-5), 0, 1)
    return (0.5 + (hn - np.median(hn)) * 0.9).clip(0, 1).astype(np.float32)


def find(folder, keys):
    for f in sorted(os.listdir(folder)):
        lf = f.lower()
        if any(k in lf for k in keys) and lf.endswith((".png", ".jpg", ".jpeg", ".tif", ".exr")) is True:
            return os.path.join(folder, f)
    return None


# --------------------------------------------------------------------------------------------- builds

def build(size, photos=None, match=True):
    D = np.zeros((size, size, 3), np.float32)
    R = np.full((size, size), 0.9, np.float32)
    H = np.full((size, size), 0.5, np.float32)      # height for PC parallax: 0.5 = surface plane, flat everywhere ...
    HEIGHT_STRIPS = ("fieldstone",)                  # ... except these strips
    HEIGHT_CELLS = ("hearth",)
    N = np.zeros((size, size, 3), np.float32)
    N[...] = (0.5, 0.5, 1.0)
    sheet = Image.open(REF).convert("RGB")
    tile_w = round(L.TILE_W_FRAC * size)
    notes = {}

    def sheet_crop(box, rot=0):
        c = sheet.crop(box)
        if rot:
            c = c.rotate(rot, expand=True)
        return to_f(c)

    for name in L.STRIPS:
        r0, r1 = L.strip_rows(name, size)
        sh = r1 - r0
        spec = SHEET[name]
        ref = sheet_crop(spec["box"], spec["rot"])
        nrm = None
        rough = None
        if photos and name in PHOTO_SETS and os.path.isdir(os.path.join(photos, PHOTO_SETS[name]["folder"])):
            ps = PHOTO_SETS[name]
            fd = os.path.join(photos, ps["folder"])
            dif = find(fd, ["diff", "color", "colour", "albedo", "basecolor"])
            nor = find(fd, ["nor_gl", "normalgl", "normal_gl", "nor"])
            rgh = find(fd, ["rough"])
            hgt = find(fd, ["height", "disp"])
            if dif:
                # world_m of photo -> pixels at this atlas density; crop a tile_w x sh window (2 m x 1.5 m)
                px_per_m = size / L.ATLAS_WORLD_M
                im = Image.open(dif).convert("RGB")
                if ps["rot"]:
                    im = im.rotate(ps["rot"], expand=True)
                scale = (ps["world_m"] * px_per_m) / im.width
                im = im.resize((max(tile_w, round(im.width * scale)), max(sh, round(im.height * scale))), Image.LANCZOS)
                tile = to_f(im.crop((0, 0, tile_w, sh)))
                tile = seamless(tile, 0.12)
                if match:
                    tile = tint_match(tile, ref, ps.get("lum"), ps.get("con", 1.0), ps.get("keep", 0.3))
                if nor:
                    nim = Image.open(nor).convert("RGB")
                    if ps["rot"]:
                        nim = nim.rotate(ps["rot"], expand=True)   # note: rotating a normal map also rotates XY;
                    nim = nim.resize(im.size, Image.LANCZOS)       # handled below for 90-degree turns
                    nt = to_f(nim.crop((0, 0, tile_w, sh)))
                    if ps["rot"] in (90, -270):
                        nt = np.dstack([1 - nt[..., 1], nt[..., 0], nt[..., 2]])
                    nrm = seamless(nt, 0.12)
                if rgh:
                    gim = Image.open(rgh).convert("L")
                    if ps["rot"]:
                        gim = gim.rotate(ps["rot"], expand=True)
                    gim = gim.resize(im.size, Image.LANCZOS)
                    rough = seamless(np.asarray(gim.crop((0, 0, tile_w, sh)), np.float32)[..., None] / 255.0, 0.12)[..., 0]
                if hgt and name in HEIGHT_STRIPS:
                    him = Image.open(hgt).convert("L")
                    if ps["rot"]:
                        him = him.rotate(ps["rot"], expand=True)
                    him = him.resize(im.size, Image.LANCZOS)
                    ht = np.asarray(him.crop((0, 0, tile_w, sh)), np.float32) / 255.0
                    ht = seamless(np.repeat(ht[..., None], 3, 2), 0.12)[..., 0]
                    H[r0:r1] = np.tile(normalise_height(ht), (1, size // tile_w))
                notes[name] = "photo:" + os.path.basename(dif)
        if name not in notes:
            # crop the swatch to the tile's aspect (2 m x 1.5 m) so it is scaled uniformly, not stretched
            hh, ww = ref.shape[:2]
            want_h = int(round(ww * sh / tile_w))
            if want_h <= hh:
                y0 = (hh - want_h) // 2
                ref_c = ref[y0:y0 + want_h]
            else:
                want_w = int(round(hh * tile_w / sh))
                x0 = (ww - want_w) // 2
                ref_c = ref[:, x0:x0 + want_w]
            k = spec.get("scale", 1)          # k repeats of the swatch per 2 m x 1.5 m tile (smaller boards/stones)
            tile = seamless(resize(ref_c, tile_w // k, sh // k), 0.25)
            tile = np.tile(tile, (k, k, 1))
            notes[name] = "sheet"
        if nrm is None:
            nrm = height_to_normal(tile, 0.4 * spec["nstr"] * size / 2048.0)
        if rough is None:
            lum = tile.mean(2)
            rough = np.clip(spec["rough"] + (lum.mean() - lum) * 0.15, 0.3, 1.0)
        reps = size // tile_w
        D[r0:r1] = np.tile(tile, (1, reps, 1))
        N[r0:r1] = np.tile(nrm, (1, reps, 1))
        R[r0:r1] = np.tile(rough, (1, reps))

    for name, spec in SHEET_CELLS.items():
        span = 2 if name == "flag" else 1
        x0, y0, x1, y1 = L.cell_rect("flag_l" if name == "flag" else name, size)
        x1 = x0 + (x1 - x0) * span
        ref = sheet_crop(spec["box"])
        tile = resize(ref, x1 - x0, y1 - y0)
        if photos and name in PHOTO_CELLS:
            fd = os.path.join(photos, PHOTO_CELLS[name])
            dif = find(fd, ["diff", "color", "colour", "albedo"]) if os.path.isdir(fd) else None
            if dif:
                tile = match_colour(to_f(Image.open(dif).convert("RGB").resize((x1 - x0, y1 - y0), Image.LANCZOS)), ref)
                notes[name] = "photo:" + os.path.basename(dif)
        if name in ("iron", "rust", "earth", "straw", "hearth"):
            tile = seamless(tile, 0.25)
        D[y0:y1, x0:x1] = tile
        N[y0:y1, x0:x1] = height_to_normal(tile, 0.4 * spec["nstr"] * size / 2048.0)
        lum = tile.mean(2)
        R[y0:y1, x0:x1] = np.clip(spec["rough"] + (lum.mean() - lum) * 0.15, 0.3, 1.0)
        if name in HEIGHT_CELLS:     # no height scan: cobbles from luminance (stones lighter and raised than the joints)
            H[y0:y1, x0:x1] = normalise_height(gaussian_filter(lum - gaussian_filter(lum, 10, mode="wrap"), 1.0, mode="wrap"))
        notes.setdefault(name, "sheet")

    os.makedirs(OUT, exist_ok=True)
    # Alpha = height (PC parallax in M_Buildings_Trim; Quest ignores it). Roughness is no longer stored: the material is
    # fully rough by neb's direction.
    d8 = np.clip(np.dstack([D, H[..., None]]) * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(d8, "RGBA").save(os.path.join(OUT, "T_Buildings_D.png"), optimize=True)
    n8 = np.clip(N * 255 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(n8, "RGB").save(os.path.join(OUT, "T_Buildings_N.png"), optimize=True)
    prev = Image.fromarray(d8[..., :3]).resize((1024, 1024), Image.LANCZOS)
    prev.save(os.path.join(OUT, "T_Buildings_D_preview.jpg"), quality=88)
    json.dump({"size": size, "sources": notes}, open(os.path.join(OUT, "T_Buildings_sources.json"), "w"), indent=1)
    print("atlas %d px ->" % size, OUT)
    for k, v in notes.items():
        print("  %-11s %s" % (k, v))


if __name__ == "__main__":
    argv = sys.argv[1:]
    photos = argv[argv.index("--photos") + 1] if "--photos" in argv else None
    size = int(argv[argv.index("--size") + 1]) if "--size" in argv else (4096 if photos else 2048)
    build(size, photos, match="--no-match" not in argv)
