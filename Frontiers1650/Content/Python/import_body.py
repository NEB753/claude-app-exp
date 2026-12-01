"""
The player's visible torso (SourceArt/Body/FBX/SM_Body_Torso.fbx, gen_body.py) on neb's atlas material, to
/Game/Art/Body. Full editor: import_body.build(). AFrontiersVRCharacter's BodyMesh loads it in its constructor, so
import before compiling/cooking (a missing asset just leaves the body invisible).
"""
import os

import unreal

import import_guns as ig

EAL = unreal.EditorAssetLibrary
FBX = os.path.join(ig.PROJECT_DIR, "SourceArt", "Body", "FBX")
DEST = "/Game/Art/Body"


def build():
    mat = EAL.load_asset(ig.DEST + "/M_NebAtlas") if EAL.does_asset_exist(ig.DEST + "/M_NebAtlas") else ig.material()
    m = ig.import_meshes(mat, ["SM_Body_Torso"], FBX, DEST)
    ig.log("body: %s" % list(m))
    return m
