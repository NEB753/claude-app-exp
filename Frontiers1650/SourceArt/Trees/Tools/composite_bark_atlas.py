"""
Rebuild T_TreeBark_D / T_TreeBark_N from CC0 Poly Haven bark photos, keeping the strip layout in
Textures/atlas_layout.json["bark_strips"] (8 vertical strips, 256 x 2048 each), so every tree mesh's UVs still fit.

Each photo set (2k, SourceArt/PBR/<id>/, fetched by fetch_pbr.py) is resized to one 256 x 256 tile and repeated
down its strip. Albedo is rescaled so its mean linear luminance hits a realistic bark value (0.08-0.18), because
photo scans and the old procedural strips were far too bright in-engine.

Strip -> photo (coastal species using it):
  pine     pine_bark            loblolly, longleaf (reddish-brown plates)
  hemlock  japanese_cedar_bark  red cedar, bald cypress (fibrous, stringy)
  redoak   bark_brown_02        live oak (dark, deeply furrowed)
  whiteoak bark_brown_02        water oak, black gum (a little lighter/greyer)
  chestnut bark_brown_01        sweetgum (corky ridges)
  shaggy   bark_brown_01        (New England set)
  smooth   trident_maple_bark   red bay, wax myrtle, yaupon, ferns/grass stems
  birch    trident_maple_bark   (New England set, lightened)

    python SourceArt/Trees/Tools/composite_bark_atlas.py
"""
import json
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "..", "Textures")
PBR = os.path.join(HERE, "..", "..", "PBR")
SIZE = int(os.environ.get("F1650_BARK_SIZE", "4096"))  # 4096 for PC/Link; device profiles cap Quest at 2048
TILE = 256

# strip: (photo id, target mean linear luminance, rgb tint multiplier)
STRIPS = {
    "pine": ("pine_bark", 0.13, (1.08, 0.97, 0.9)),
    "hemlock": ("japanese_cedar_bark", 0.11, (1.05, 0.98, 0.94)),
    "redoak": ("bark_brown_02", 0.07, (1.06, 0.97, 0.88)),   # LiveOak: dark grey-brown (was 0.085 neutral)
    "whiteoak": ("bark_brown_02", 0.055, (1.10, 0.97, 0.84)),   # BlackGum / WaterOak: dark grey-brown, furrowed (0.12 cool grey read near-white in sun; 0.085 still pale grey, 2026-11-30)
    "chestnut": ("bark_brown_01", 0.10, (1.0, 0.97, 0.94)),
    "shaggy": ("bark_brown_01", 0.12, (1.0, 1.0, 1.0)),
    "smooth": ("trident_maple_bark", 0.08, (1.06, 0.97, 0.88)),  # RedBay / WaxMyrtle / Yaupon stems: dark grey-brown (was 0.15 neutral: pale white saplings)
    "birch": ("trident_maple_bark", 0.32, (1.0, 1.0, 1.0)),
}


def srgb_to_lin(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255.0


def photo(aid, kind):
    for res in ("4k", "2k", "1k"):
        p = os.path.join(PBR, aid, "%s_%s_%s.jpg" % (aid, kind, res))
        if os.path.exists(p):
            return Image.open(p).convert("RGB")
    raise FileNotFoundError("%s %s" % (aid, kind))


def main():
    layout = json.load(open(os.path.join(TEX, "atlas_layout.json")))["bark_strips"]
    d_atlas = Image.new("RGB", (SIZE, SIZE))
    n_atlas = Image.new("RGB", (SIZE, SIZE))
    for name, (u0, u1) in layout.items():
        aid, target, tint = STRIPS[name]
        x0, x1 = int(u0 * SIZE), int(u1 * SIZE)
        w = x1 - x0
        d = np.asarray(photo(aid, "diff").resize((w, w), Image.LANCZOS), np.float32)
        lin = srgb_to_lin(d)
        lum = (lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean()
        lin = lin * (target / max(lum, 1e-4)) * np.array(tint, np.float32)
        d_tile = Image.fromarray(lin_to_srgb(lin).astype(np.uint8), "RGB")
        n_tile = photo(aid, "nor_gl").resize((w, w), Image.LANCZOS)
        for y in range(0, SIZE, w):
            d_atlas.paste(d_tile, (x0, y))
            n_atlas.paste(n_tile, (x0, y))
        print("%-9s <- %-20s mean linear %.3f -> %.3f" % (name, aid, lum, target))
    d_atlas.save(os.path.join(TEX, "T_TreeBark_D.png"), optimize=True)
    n_atlas.save(os.path.join(TEX, "T_TreeBark_N.png"), optimize=True)
    print("wrote T_TreeBark_D.png + T_TreeBark_N.png")


if __name__ == "__main__":
    main()
