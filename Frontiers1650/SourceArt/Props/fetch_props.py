"""
Period props from Poly Haven (CC0, https://polyhaven.com/license), checked against HISTORICAL_REFERENCES.md for an
English settlement of 1585-1650. Downloads each model's FBX with its 2K textures into _raw/<id>/ (gitignored) and
writes props_sources.json (id, title, authors, licence, page, polycount, role) for ASSET_ATTRIBUTION.md.
Left out on purpose (look modern or wrong for the period): jug_01 (floral china), Barrel_01/barrel_03 (steel drums),
wooden_stool_01 (turned 19th-c. legs), treasure_chest (100k tris), the axes (thumbnails show odd crops; the game has
its own hatchet).

    python SourceArt/Props/fetch_props.py
"""
import json
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "_raw")
UA = {"User-Agent": "Frontiers1650-asset-fetch/1.0 (indie game; CC0 props)"}
PROPS = {   # Poly Haven id: role
    "wooden_bucket_02": "bucket", "wooden_bucket_01": "bucket",
    "wooden_stool_02": "stool",
    "planter_pot_clay": "crock", "ceramic_pot": "crock",
    "wooden_bowl_02": "bowl",
    "carved_wooden_plate": "plate",
    "wooden_spoon": "spoon",
    "wicker_basket_01": "basket",
    "wine_barrel_01": "cask",
    "wooden_candlestick": "candle",
    "wooden_crate_01": "chest",
}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def main():
    os.makedirs(RAW, exist_ok=True)
    meta = json.loads(get("https://api.polyhaven.com/assets?t=models").decode("utf-8"))
    rec = []
    for pid, role in PROPS.items():
        files = json.loads(get("https://api.polyhaven.com/files/%s" % pid).decode("utf-8"))
        fb = files["fbx"]["2k"]["fbx"]
        d = os.path.join(RAW, pid)
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, os.path.basename(fb["url"]))
        if not os.path.exists(dst):
            open(dst, "wb").write(get(fb["url"]))
        for rel, inc in fb.get("include", {}).items():
            p = os.path.join(d, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if not os.path.exists(p):
                open(p, "wb").write(get(inc["url"]))
        m = meta.get(pid, {})
        rec.append({"id": pid, "role": role, "title": m.get("name", pid), "authors": list(m.get("authors", {}).keys()),
                    "licence": "CC0", "page": "https://polyhaven.com/a/%s" % pid, "polycount": m.get("polycount"),
                    "fbx": os.path.relpath(dst, HERE).replace("\\", "/")})
        print("%-22s %-7s %6s tris  %s" % (pid, role, m.get("polycount"), ", ".join(rec[-1]["authors"])))
    json.dump(rec, open(os.path.join(HERE, "props_sources.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
