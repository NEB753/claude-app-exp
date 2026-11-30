"""
Vertical boards that match the other buildings (2026-11-30, neb: the plank strip cut from neb's atlas read as huge, dark
upward planks that didn't fit the clapboard-and-thatch houses; "use a consistent texture atlas across all the buildings").

The "vplanks" strip of T_Buildings_D / _N is rebuilt from the atlas's own clapboard strip: 1.5 m pieces of the clapboard
cut along U and turned 90 degrees, so the vertical boards are the same wood, colour, board width and weathering as the
clapboard walls. Pieces meet at board edges; the strip still tiles in U. _N from the board height. Alpha (roughness)
copied from the clapboard pieces. Replaces make_nebplanks_strip.py's strip (its backup *_pre_nebplanks.png is the original).

    python SourceArt/Buildings/Tools/make_vplanks_from_clapboard.py
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import building_atlas_layout as L  # noqa: E402
from make_nebplanks_strip import height_to_normal  # noqa: E402  (numpy port, no scipy)

TEX = os.path.join(os.path.dirname(HERE), "Textures")


def main():
    dpath, npath = os.path.join(TEX, "T_Buildings_D.png"), os.path.join(TEX, "T_Buildings_N.png")
    D = np.asarray(Image.open(dpath).convert("RGBA")).copy()
    N = np.asarray(Image.open(npath).convert("RGB")).copy()
    size = D.shape[0]
    c0, c1 = L.strip_rows("clapboard", size)
    v0, v1 = L.strip_rows("vplanks", size)
    H = c1 - c0                                         # 384 px = 1.5 m; a square piece of it is 1.5 x 1.5 m
    clap = D[c0:c1]
    out = np.zeros_like(D[v0:v1])
    x, k = 0, 0
    while x < size:
        w = min(H, size - x)
        sx = (k * 997) % (size - H)                     # a different stretch of clapboard for each piece
        piece = np.rot90(clap[:, sx:sx + H], 1)         # boards now run along V
        out[:, x:x + w] = piece[:, :w]
        x += w
        k += 1
    D[v0:v1] = out
    rgb = out[..., :3].astype(float) / 255.0
    N[v0:v1] = (height_to_normal(rgb, 0.7) * 255).astype(np.uint8)
    Image.fromarray(D, "RGBA").save(dpath, optimize=True)
    Image.fromarray(N, "RGB").save(npath, optimize=True)
    Image.fromarray(np.concatenate([D[c0:c1, :1536, :3], D[v0:v1, :1536, :3]], 0)).resize((768, 384)).save(
        os.path.join(TEX, "vplanks_from_clapboard_preview.jpg"), quality=88)
    print("vplanks rebuilt from the clapboard strip (%d pieces)" % k)


if __name__ == "__main__":
    main()
