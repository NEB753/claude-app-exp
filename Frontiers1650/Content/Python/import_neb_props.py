"""
Import the props modelled from neb's prop sheet (SourceArt/Props/Tools/gen_props.py) into /Game/Art/Props/Neb, on the
same atlas material as the guns (M_NebAtlas; created by import_guns.build() if it isn't there yet), then re-run
place_props so the camp, yard, gate and tents get them. Full editor: import_neb_props.build().
  UV0 = neb's atlas, UV1 = authored lightmap (lightmap index 1, no generated lightmap UVs), UCX hulls as collision.
"""
import json
import os

import unreal

import import_guns as ig

EAL = unreal.EditorAssetLibrary
FBX = os.path.join(ig.PROJECT_DIR, "SourceArt", "Props", "FBX")
DEST = "/Game/Art/Props/Neb"


def build(place=True):
    mat = EAL.load_asset(ig.DEST + "/M_NebAtlas") if EAL.does_asset_exist(ig.DEST + "/M_NebAtlas") else ig.material()
    names = sorted(json.load(open(os.path.join(FBX, "props_meta.json"))))
    m = ig.import_meshes(mat, names, FBX, DEST)
    ig.log("neb props: %d of %d imported to %s" % (len(m), len(names), DEST))
    if place:
        import place_props
        place_props.build()
    return m
