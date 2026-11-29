"""
Download the CC0 PBR texture sets used by the terrain, from Poly Haven's public API (polyhaven.com, all assets CC0).
Re-runnable: skips files that already exist. Writes SourceArt/PBR/<asset_id>/<asset_id>_<map>_<res>.<ext> and
SourceArt/PBR/sources.json (what was fetched, from where, licence).

    python SourceArt/PBR/fetch_pbr.py
"""
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Frontiers1650-asset-fetch/1.0"}
# asset id -> (role, resolution)
ASSETS = {
    "forest_leaves_04": ("forest floor: pine needles + leaf litter (terrain base layer)", "2k"),
    "coast_sand_01": ("beach sand (terrain R layer)", "2k"),
    "brown_mud_02": ("marsh mud (terrain G layer)", "2k"),
    "sparse_grass": ("short grass over dirt (terrain A layer)", "2k"),
    "forest_leaves_02": ("broadleaf leaf litter (alternative forest floor)", "1k"),
    "damp_beach_sand": ("wet sand (shoreline variant)", "1k"),
    "mud_forest": ("trodden mud path", "1k"),
    "mossy_rock": ("rock / boulders", "1k"),
    "pine_bark": ("pine bark (logs, stumps, hafts, palisade)", "1k"),
    "old_planks_02": ("weathered planks (chest, target board, door)", "1k"),
    "clay_plaster": ("clay daub (wattle-and-daub walls)", "1k"),
    "metal_plate": ("dark iron (musket barrel, lock, hatchet head)", "1k"),
    # bark atlas (SourceArt/Trees/Tools/composite_bark_atlas.py)
    "bark_brown_02": ("rough furrowed bark: live oak, water oak", "2k"),
    "bark_brown_01": ("furrowed bark: sweetgum, black gum", "2k"),
    "japanese_cedar_bark": ("fibrous, stringy bark: red cedar, bald cypress", "2k"),
    "trident_maple_bark": ("smooth grey bark: understory shrubs", "2k"),

}
MAPS = {"Diffuse": "diff", "nor_gl": "nor_gl", "Rough": "rough", "Displacement": "disp"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    record = []
    for aid, (role, res) in ASSETS.items():
        files = json.loads(get("https://api.polyhaven.com/files/" + aid))
        out_dir = os.path.join(HERE, aid)
        os.makedirs(out_dir, exist_ok=True)
        got = {}
        for key, short in MAPS.items():
            entry = files.get(key, {}).get(res, {})
            fmt = "jpg" if "jpg" in entry else ("png" if "png" in entry else None)
            if not fmt:
                print("  %s: no %s at %s" % (aid, key, res))
                continue
            url = entry[fmt]["url"]
            dst = os.path.join(out_dir, "%s_%s_%s.%s" % (aid, short, res, fmt))
            if not os.path.exists(dst):
                data = get(url)
                with open(dst, "wb") as f:
                    f.write(data)
            got[short] = {"file": os.path.relpath(dst, HERE).replace("\\", "/"), "url": url, "bytes": os.path.getsize(dst)}
        record.append({"site": "Poly Haven", "asset_id": aid, "page": "https://polyhaven.com/a/" + aid,
                       "license": "CC0 1.0", "role": role, "resolution": res, "maps": got})
        print("%-18s %s  %s" % (aid, res, ", ".join("%s %.1fMB" % (k, v["bytes"] / 1e6) for k, v in got.items())))
    with open(os.path.join(HERE, "sources.json"), "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
