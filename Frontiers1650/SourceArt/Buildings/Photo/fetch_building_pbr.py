"""
CC0 photo PBR sources for the 1650s building trim atlas (neb's building reference sheet). 2K, with colour, normal
(OpenGL), roughness, AO and height where the source has them. Writes SourceArt/Buildings/Photo/<name>/ and
sources.json. Re-runnable (skips existing files). All assets are CC0 1.0.

    python SourceArt/Buildings/Photo/fetch_building_pbr.py
"""
import io
import json
import os
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Frontiers1650-asset-fetch/1.0"}

# folder name: (site, asset id, what it is for)
SETS = {
    "clapboard_siding": ("ambientcg", "WoodSiding007", "weathered horizontal clapboard / wood siding"),
    "vertical_planks": ("polyhaven", "raw_plank_wall", "vertical weathered planks (doors, gables, barn boards)"),
    "hewn_timber": ("polyhaven", "rough_wood", "hewn / rough timber beams and posts"),
    "rough_bark": ("polyhaven", "bark_brown_02", "rough bark for palisade logs"),
    "log_end_grain": ("ambientcg", "TreeEnd001", "cut log end grain (palisade tops, wood pile)"),
    "fieldstone_wall": ("polyhaven", "rustic_stone_wall", "fieldstone wall, rounded stones in mortar (chimneys, footings)"),
    "lime_daub": ("polyhaven", "clay_plaster", "lime plaster / whitewashed clay daub"),
    "thatch": ("ambientcg", "ThatchedRoof001A", "straw / reed thatch roof"),
    "wood_shakes": ("polyhaven", "roof_planks", "wooden roof boards (closest CC0 match to riven shakes/shingles)"),
    "linen_canvas": ("polyhaven", "rough_linen", "coarse linen / canvas (tents, sacks, sails)"),
    "wrought_iron": ("polyhaven", "rust_coarse_01", "rusty wrought iron (hinges, hardware, pots)"),
    "packed_earth": ("polyhaven", "stony_dirt_path", "packed earth with gravel (floors, yards, paths)"),
}
PH_MAPS = {"Diffuse": "color", "nor_gl": "normal_gl", "Rough": "roughness", "AO": "ao", "Displacement": "height"}
ACG_MAPS = {"_Color.jpg": "color", "_NormalGL.jpg": "normal_gl", "_Roughness.jpg": "roughness",
            "_AmbientOcclusion.jpg": "ao", "_Displacement.jpg": "height", "_Opacity.jpg": "opacity"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def polyhaven(aid, out):
    files = json.loads(get("https://api.polyhaven.com/files/" + aid))
    got = {}
    for key, short in PH_MAPS.items():
        e = files.get(key, {}).get("2k", {})
        fmt = "jpg" if "jpg" in e else ("png" if "png" in e else None)
        if not fmt:
            continue
        dst = os.path.join(out, "%s_%s_2k.%s" % (aid, short, fmt))
        if not os.path.exists(dst):
            open(dst, "wb").write(get(e[fmt]["url"]))
        got[short] = os.path.basename(dst)
    return got, "https://polyhaven.com/a/" + aid


def ambientcg(aid, out):
    got = {}
    existing = [f for f in os.listdir(out)] if os.path.isdir(out) else []
    if not any(f.endswith("_color_2k.jpg") for f in existing):
        z = zipfile.ZipFile(io.BytesIO(get("https://ambientcg.com/get?file=%s_2K-JPG.zip" % aid)))
        for info in z.infolist():
            name = info.filename
            if "/" in name or ".." in name:
                continue  # flat archives only; never write outside the folder
            for suffix, short in ACG_MAPS.items():
                if name.endswith(suffix):
                    open(os.path.join(out, "%s_%s_2k.jpg" % (aid, short)), "wb").write(z.read(info))
    for f in os.listdir(out):
        for short in ACG_MAPS.values():
            if f.endswith("_%s_2k.jpg" % short):
                got[short] = f
    return got, "https://ambientcg.com/a/" + aid


def main():
    record = []
    for folder, (site, aid, role) in SETS.items():
        out = os.path.join(HERE, folder)
        os.makedirs(out, exist_ok=True)
        got, page = (polyhaven if site == "polyhaven" else ambientcg)(aid, out)
        record.append({"folder": folder, "site": "Poly Haven" if site == "polyhaven" else "ambientCG", "asset_id": aid,
                       "page": page, "license": "CC0 1.0", "role": role, "maps": got})
        print("%-17s %-10s %-20s %s" % (folder, site, aid, ", ".join(sorted(got))))
    json.dump(record, open(os.path.join(HERE, "sources.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
