"""
Menu leaf (aged laid paper) from ambientCG Paper004 (CC0, https://ambientcg.com/view?id=Paper004): its laid-line and
fibre detail kept, recoloured to an off-white rag paper, with gentle large-scale toning and darker, worn edges.
Writes paper.jpg (900 x 1100). Needs the Paper004 1K-JPG colour map path as the first argument.

    python SourceArt/UI/Paper/make_paper.py <Paper004_1K-JPG_Color.jpg>
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 900, 1100


def main(src):
    rng = np.random.default_rng(1650)
    im = Image.open(src).convert("RGB").resize((1100, 1100), Image.LANCZOS).crop((100, 0, 100 + W, H))
    a = np.asarray(im).astype(np.float32)
    lum = a.mean(axis=2)
    detail = lum / lum.mean() - 1.0                              # laid lines and fibres, around 0
    base = np.array([228.0, 216.0, 190.0])                       # off-white rag paper
    out = base[None, None, :] * (1.0 + detail[..., None] * 0.35)
    # large-scale toning (age): blurred noise toward a warm buff
    n = Image.fromarray((rng.random((H // 8, W // 8)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    n = np.asarray(n.filter(ImageFilter.GaussianBlur(40))).astype(np.float32) / 255.0
    tone = np.array([206.0, 186.0, 148.0])
    k = np.clip((n - 0.45) * 1.4, 0, 0.55)[..., None]
    out = out * (1 - k) + tone[None, None, :] * k * (out / base[None, None, :])
    # worn, darker edges
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy))
    edge = np.clip(1.0 - d / 70.0, 0, 1) ** 2
    out = out * (1.0 - 0.22 * edge[..., None]) + np.array([150.0, 125.0, 85.0])[None, None, :] * 0.10 * edge[..., None]
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(os.path.join(HERE, "paper.jpg"), quality=92)
    print("paper.jpg %dx%d mean %s" % (W, H, out.reshape(-1, 3).mean(0).round(1)))


if __name__ == "__main__":
    main(sys.argv[1])
