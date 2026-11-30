"""
neb's atlas is a painted image with lighting baked in (highlights, cast shadows, rim darkening) and no normal map, so in
engine the guns and props read flat and painted next to the photoscanned props. This makes, from T_NebAtlas_4K.png:

Each size is made from neb's own file of that size (T_NebAtlas_4K.png -> _D_4K/_N_4K, T_NebAtlas_2K.png -> _D_2K/_N_2K).

  T_NebAtlas_D_4K/_2K.png  base colour with the large-scale painted light taken out (luminance divided by its own blur,
                           blended 65%), local contrast kept, so wood grain / pitting / weave stay but the baked
                           sunlight does not fight the engine's light.
  T_NebAtlas_N_4K/_2K.png  tangent-space normal map, OpenGL green (import_trees.import_texture(normal=True) flips it for UE) from a height
                           built out of the fine detail of the luminance (high-passed at two scales).
Run: python3 make_atlas_maps.py   (numpy, scipy, Pillow)
"""
import os

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.normpath(os.path.join(HERE, "..", "Textures"))


# gen_guns.CELLS["walnut"] (a thin sliver of the warm board) with a margin for mips: gun stocks, rods, bench tops
WALNUT = (0.0200, 0.2390, 0.2140, 0.2515)
WALNUT_RGB = np.array([0.36, 0.23, 0.13])     # oiled walnut, sRGB 0-1 (~ #5C3A21)


IRON = (0.8023, 0.9032, 0.9886, 0.9912)       # gen_guns.CELLS["iron"]: barrels, lock plates, bands, hoops
IRON_RGB = np.array([0.20, 0.19, 0.18])       # dark browned iron, sRGB 0-1 (~ #33302E)


def even_cell(d, sc, rect, rgb, keep, along=40, margin=0.004):
    """Replace a cell's slow tone changes with one colour, keeping `keep` of its fine detail."""
    H, W = d.shape[:2]
    r0, r1 = int((rect[1] - margin) * H), int(min(rect[3] + margin, 1.0) * H)
    c0, c1 = int((rect[0] - margin) * W), int(min(rect[2] + margin, 1.0) * W)
    lin = d[r0:r1, c0:c1].astype(np.float32) ** 2.2
    slow = ndimage.gaussian_filter(lin, (along * sc, along * sc, 0))
    lum = lambda a: a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722  # noqa: E731
    detail = np.clip(lum(lin) / np.maximum(lum(slow), 1e-4), 0.3, 2.5) ** keep
    d = d.copy()
    d[r0:r1, c0:c1] = np.clip((rgb ** 2.2)[None, None, :] * detail[..., None], 0, 1) ** (1 / 2.2)
    return d


def oiled_walnut(d, sc):
    """The sliver came out blond and blotchy on a stock (its tone wanders along the board). Pull it to an even oiled
    walnut: keep the fine grain (70%), replace the slow tone changes along the grain with one walnut colour."""
    H, W = d.shape[:2]
    r0, r1, c0, c1 = int(WALNUT[1] * H), int(WALNUT[3] * H), int(WALNUT[0] * W), int(WALNUT[2] * W)
    reg = d[r0:r1, c0:c1].astype(np.float32)
    lin = reg ** 2.2
    slow = ndimage.gaussian_filter(lin, (2 * sc, 40 * sc, 0))
    grain = np.clip(lin / np.maximum(slow, 1e-4), 0.4, 2.2) ** 0.7
    out = np.clip((WALNUT_RGB ** 2.2)[None, None, :] * grain, 0, 1) ** (1 / 2.2)
    d = d.copy()
    d[r0:r1, c0:c1] = out
    return d


def maps(src_name, tag):
    src = np.asarray(Image.open(os.path.join(TEX, src_name)).convert("RGB")).astype(np.float32) / 255.0
    sc = src.shape[0] / 4096.0                       # blur radii are tuned at 4K
    lin = src ** 2.2
    lum = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2] + 1e-4
    # de-light: the painted light lives at large scale; divide it out, keep each region's mean brightness
    big = ndimage.gaussian_filter(lum, 48 * sc)
    region = ndimage.gaussian_filter(lum, 160 * sc)
    # capped low on the bright side: dark cells (iron) next to bright ones were lifted toward their neighbours and
    # came out frosty blue-white on the barrel (d0e_matchlock.jpg)
    gain = np.clip((region / np.maximum(big, 1e-4)) ** 0.65, 0.6, 1.12)
    d = np.clip(lin * gain[..., None], 0, 1) ** (1 / 2.2)
    # height: fine and mid detail of luminance (grain, pits, weave)
    lg = np.log(lum)
    h = (lg - ndimage.gaussian_filter(lg, 3 * sc)) + (lg - ndimage.gaussian_filter(lg, 14 * sc)) * 0.6
    h = ndimage.gaussian_filter(h, 0.7 * sc)
    gy, gx = np.gradient(h)
    k = 6.0 * sc
    n = np.dstack([-gx * k, gy * k, np.ones_like(h)])   # OpenGL green (up); the UE import flips it
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    nimg = ((n * 0.5 + 0.5) * 255).astype(np.uint8)
    d = oiled_walnut(d, sc)
    d = even_cell(d, sc, IRON, IRON_RGB, 0.6)
    dimg = (d * 255).astype(np.uint8)
    Image.fromarray(dimg).save(os.path.join(TEX, "T_NebAtlas_D_%s.png" % tag))
    Image.fromarray(nimg).save(os.path.join(TEX, "T_NebAtlas_N_%s.png" % tag))
    return src, dimg, nimg


def main():
    src, dimg, nimg = maps("T_NebAtlas_4K.png", "4K")
    maps("T_NebAtlas_2K.png", "2K")
    tiles = [Image.fromarray((src * 255).astype(np.uint8)), Image.fromarray(dimg), Image.fromarray(nimg)]
    sheet = Image.new("RGB", (3072, 1024))
    for i, im in enumerate(tiles):
        sheet.paste(im.resize((1024, 1024)), (i * 1024, 0))
    sheet.save(os.path.join(TEX, "atlas_maps_preview.jpg"), quality=85)
    # a close crop (walnut board and iron) at full 4K resolution: original | de-lit | normal
    box = (0, 700, 900, 1100)
    crop = Image.new("RGB", (900, 1200))
    for i, im in enumerate(tiles):
        crop.paste(im.crop(box), (0, i * 400))
    crop.save(os.path.join(TEX, "atlas_maps_crop.jpg"), quality=88)
    print("wrote D/N 4K (from 4K) + 2K (from 2K), previews")


if __name__ == "__main__":
    main()
