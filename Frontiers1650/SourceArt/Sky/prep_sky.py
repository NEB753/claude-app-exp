"""
Prepare the CC0 Poly Haven sky (kloofendal_48d_partly_cloudy_puresky) for the sky dome.

- Finds the sun in the 2k .hdr (RGBE, decoded here: brightest blurred region) and writes sky_meta.json with the
  direction to the sun in the dome's own mapping:  u = 0.5 + atan2(d.y, d.x) / 2pi,  v = 0.5 - asin(d.z) / pi
  (UE world axes, Z up). M_Sky_HDRI samples with exactly that mapping, so the directional light can be aimed at it.
- Writes T_Sky_Kloofendal48d.jpg: Poly Haven's tonemapped JPG resized to 4096 x 2048 (sRGB LDR; Quest has no Mobile HDR).

    python SourceArt/Sky/prep_sky.py
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ID = "kloofendal_48d_partly_cloudy_puresky"
SRC = os.path.join(HERE, ID)


def read_hdr(path):
    with open(path, "rb") as f:
        data = f.read()
    hdr_end = data.index(b"\n\n") + 2
    header = data[:hdr_end].decode("ascii", "ignore")
    assert "32-bit_rle_rgbe" in header, header
    i = hdr_end
    line_end = data.index(b"\n", i)
    res = data[i:line_end].decode().split()  # e.g. -Y 1024 +X 2048
    h, w = int(res[1]), int(res[3])
    i = line_end + 1
    img = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        assert data[i] == 2 and data[i + 1] == 2, "only new-style RLE supported"
        i += 4
        for c in range(4):
            x = 0
            while x < w:
                n = data[i]
                i += 1
                if n > 128:
                    n -= 128
                    img[y, x:x + n, c] = data[i]
                    i += 1
                else:
                    img[y, x:x + n, c] = np.frombuffer(data, np.uint8, n, i)
                    i += n
                x += n
    e = img[..., 3].astype(np.int32)
    scale = np.where(e > 0, np.ldexp(1.0, e - 136), 0.0)
    return img[..., :3].astype(np.float32) * scale[..., None]


def main():
    rgb = read_hdr(os.path.join(SRC, "%s_2k.hdr" % ID))
    h, w, _ = rgb.shape
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    lum_img = Image.fromarray(np.clip(lum / lum.max() * 255.0, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    ys, xs = np.unravel_index(np.argmax(np.asarray(lum_img)), (h, w))
    # refine: luminance-weighted centroid of the brightest 0.01 %
    thr = np.percentile(lum, 99.99)
    yy, xx = np.nonzero(lum >= thr)
    u = (xx.mean() + 0.5) / w
    v = (yy.mean() + 0.5) / h
    az = (u - 0.5) * 2 * math.pi
    el = (0.5 - v) * math.pi
    to_sun = [math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)]
    meta = {"id": ID, "source": "https://polyhaven.com/a/" + ID, "license": "CC0 1.0",
            "sun_uv": [u, v], "sun_elevation_deg": math.degrees(el), "sun_azimuth_deg": math.degrees(az),
            "to_sun_ue": to_sun, "peak_luminance": float(lum.max()),
            "mapping": "u = 0.5 + atan2(d.y, d.x)/2pi, v = 0.5 - asin(d.z)/pi (UE world, Z up)"}
    json.dump(meta, open(os.path.join(HERE, "sky_meta.json"), "w"), indent=1)
    Image.open(os.path.join(SRC, "%s_tonemapped.jpg" % ID)).convert("RGB").resize((4096, 2048), Image.LANCZOS) \
        .save(os.path.join(HERE, "T_Sky_Kloofendal48d.jpg"), quality=92)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
