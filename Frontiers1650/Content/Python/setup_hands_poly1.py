"""
PolyOne Studio "Free Pack - VR Hands (Rigged)" (Fab, added to neb's library 2026-11-30) on BP_FrontiersVRCharacter, in
place of the VR Template glove hands. Full editor. build().

Source: SourceArt/Hands/Poly1_VRHands/free_pack_vr_hands_rigged.fbx (one skeletal mesh SM_HandsVR_Male carrying both
hands: J_Left / J_Right, fingers J_<Side>_Hand<Finger>1..4) + T_VRHands_Base_color.png.
  /Game/Art/Hands/Poly1/SKM_VRHands, T_VRHands_Base_color, M_VRHands (texture base colour, roughness 0.85)
Each hand component gets the same mesh and hides the other hand's root (UFrontiersHandVisualComponent.HideBone).
Grip offset and curl axes come from the reference pose (setup_hands.py's maths, with this rig's bone names): knuckle
line along the controller's forward, palm inward, palm centre on the grip origin. Finger curl stays the component's
procedural grip/trigger blend, so grabbing closes the hand. Not checked in a headset yet.
"""
import json
import os

import unreal

import setup_hands as sh

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT_DIR, "SourceArt", "Hands", "Poly1_VRHands")
DEST = "/Game/Art/Hands/Poly1"
SIDE = {"l": "Left", "r": "Right"}
HAND_ROLL = {"r": 180.0, "l": 180.0}   # v1 (0): palms out/up; v3 (+90): still 90 deg off (neb) -> palm side flipped: 180
SKIN_TINT = unreal.LinearColor(0.74, 0.57, 0.41, 1.0)   # the pack's colour map is near-white; a weathered settler tone
FING = {"thumb": "Thumb", "index": "Index", "middle": "Middle", "ring": "Ring", "pinky": "Pinky"}


def log(m):
    unreal.log("[setup_hands_poly1] " + m)


def bone(side, f, j):
    return "J_%s_Hand%s%d" % (SIDE[side], FING[f], j)


def import_assets():
    import zipfile
    png = os.path.join(SRC, "T_VRHands_Base_color.png")
    if not os.path.exists(png):
        zipfile.ZipFile(os.path.join(SRC, "t_vrhands_base_color.zip")).extract("T_VRHands_Base_color.png", SRC)
    t = unreal.AssetImportTask()
    t.filename = png
    t.destination_path = DEST
    t.automated = True
    t.replace_existing = True
    t.save = True
    AT.import_asset_tasks([t])
    tex = EAL.load_asset(DEST + "/T_VRHands_Base_color")
    if tex:
        tex.set_editor_property("max_texture_size", 2048)
        EAL.save_loaded_asset(tex)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    f = unreal.AssetImportTask()
    f.filename = os.path.join(SRC, "free_pack_vr_hands_rigged.fbx")
    f.destination_path = DEST
    f.destination_name = "SKM_VRHands"
    f.automated = True
    f.replace_existing = True
    f.save = True
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("create_physics_asset", False)
    f.options = ui
    AT.import_asset_tasks([f])
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 1")
    # the import made SKM_VRHands_Skeleton but only the mesh package was saved: the packaged game then asserted
    # (AssetSkeletonObj) loading the hands. Save every package the import touched.
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    mesh = None
    for p in EAL.list_assets(DEST, recursive=True, include_folder=False):
        a = EAL.load_asset(p)
        if isinstance(a, unreal.SkeletalMesh):
            mesh = a
    # material: the pack's colour map, fully rough skin
    mpath = DEST + "/M_VRHands"
    if True:
        if EAL.does_asset_exist(mpath):
            m = EAL.load_asset(mpath)
            MEL.delete_all_material_expressions(m)
        else:
            m = AT.create_asset("M_VRHands", DEST, unreal.Material, unreal.MaterialFactoryNew())
        m.set_editor_property("used_with_skeletal_mesh", True)
        ts = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, 0)
        ts.set_editor_property("parameter_name", "BaseColor")
        if tex:
            ts.set_editor_property("texture", tex)
        r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 200)
        r.set_editor_property("r", 0.85)
        sp = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 300)
        sp.set_editor_property("r", 0.3)
        tint = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -500, 250)
        tint.set_editor_property("parameter_name", "SkinTint")
        tint.set_editor_property("default_value", SKIN_TINT)
        mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 0)
        MEL.connect_material_expressions(ts, "RGB", mul, "A")
        MEL.connect_material_expressions(tint, "", mul, "B")
        MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
        MEL.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)
        MEL.recompile_material(m)
        EAL.save_loaded_asset(m)
    return mesh, EAL.load_asset(mpath)


def analyse(mesh, side):
    P = sh.Pose(mesh)
    hand = P.pos("J_%s_Hand" % SIDE[side])
    k = {f: P.pos(bone(side, f, 1)) for f in FING}
    tips = {f: P.pos(bone(side, f, 3)) for f in FING}
    F = sh.norm(sh.sub(k["middle"], hand))
    S = sh.sub(k["index"], k["pinky"])
    S = sh.norm(sh.sub(S, sh.mul(F, sh.dot(S, F))))
    # palm normal from handedness, not the rest curl (this rig rests nearly flat, so the curl cue picked the back
    # of the hand: palms faced up/out in the headset). Right: palm = F x S; left: S x F (F wrist->middle knuckle,
    # S pinky knuckle->index knuckle).
    N = sh.norm(sh.cross(F, S) if side == "r" else sh.cross(S, F))

    def flex_axis(bones):
        acc = [0.0, 0.0, 0.0]
        for b in bones:
            q = P.local(b).rotation
            sg = 1.0 if q.w >= 0 else -1.0
            acc[0] += q.x * sg
            acc[1] += q.y * sg
            acc[2] += q.z * sg
        i = max(range(3), key=lambda n: abs(acc[n]))
        return ("+" if acc[i] > 0 else "-") + "XYZ"[i], [round(c, 3) for c in acc]

    best, flex_acc = flex_axis([bone(side, f, j) for f in ("index", "middle", "ring", "pinky") for j in (1, 2, 3)])
    tbest, thumb_acc = flex_axis([bone(side, "thumb", 2), bone(side, "thumb", 3)])
    palm = sh.add(sh.add(sh.mul(hand, 0.45), sh.mul(k["middle"], 0.55)), sh.mul(N, 3.0))
    span = sh.length(sh.sub(tips["middle"], hand))
    return {"F": F, "S": S, "N": N, "palm": palm, "curl_axis": best, "thumb_axis": tbest, "flex_acc": flex_acc,
            "thumb_acc": thumb_acc, "hand_len": span}


def build():
    mesh, mat = import_assets()
    if not mesh:
        log("FAILED: no skeletal mesh imported")
        return
    bp = EAL.load_asset(sh.PAWN)
    comps = sh.component_templates(bp)
    report = {}
    for side, cname in (("l", "LeftHandVisual"), ("r", "RightHandVisual")):
        a = analyse(mesh, side)
        c = comps[cname]
        try:
            c.set_editor_property("skinned_asset", mesh)
        except Exception:  # noqa: BLE001
            c.set_editor_property("skeletal_mesh", mesh)
        rot, loc = sh.grip_offset(a, side)
        # playtest2 (2026-11-30): the palms faced up instead of inward; roll the hand about the controller's forward axis
        extra = unreal.Rotator(roll=HAND_ROLL[side], pitch=0.0, yaw=0.0)
        rot = unreal.MathLibrary.compose_rotators(rot, extra)
        loc = extra.quaternion().rotate_vector(loc)
        c.set_editor_property("relative_location", loc)
        c.set_editor_property("relative_rotation", rot)
        # a hand about 18-19 cm from wrist to middle fingertip
        sc = 18.5 / a["hand_len"] if a["hand_len"] > 0.5 else 1.0
        c.set_editor_property("relative_scale3d", unreal.Vector(sc, sc, sc))
        c.set_editor_property("relative_location", unreal.Vector(loc.x * sc, loc.y * sc, loc.z * sc))
        c.set_editor_property("curl_axis", unreal.Vector(*sh.AXES[a["curl_axis"]]))
        c.set_editor_property("thumb_curl_axis", unreal.Vector(*sh.AXES[a["thumb_axis"]]))
        c.set_editor_property("curl_sign", 1.0)
        c.set_editor_property("bone_name_format", "J_%s_Hand{Finger}{N}" % SIDE[side])
        c.set_editor_property("hide_bone", "J_%s" % SIDE["r" if side == "l" else "l"])
        n = max(1, len(mesh.get_editor_property("materials")))
        c.set_editor_property("override_materials", [mat] * n)
        report[cname] = {"curl_axis": a["curl_axis"], "thumb_axis": a["thumb_axis"], "flex_acc": a["flex_acc"],
                         "hand_len_units": round(a["hand_len"], 2), "scale": round(sc, 3),
                         "relative_location": [round(loc.x * sc, 1), round(loc.y * sc, 1), round(loc.z * sc, 1)],
                         "relative_rotation": [round(rot.roll, 1), round(rot.pitch, 1), round(rot.yaw, 1)]}
        log("%s: %s" % (cname, report[cname]))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    json.dump(report, open(os.path.join(PROJECT_DIR, "Saved", "hands_poly1_report.json"), "w"), indent=1)
    log("BP_FrontiersVRCharacter saved with the PolyOne hands")


def hands_only():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    build()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    for p in unreal.EditorAssetLibrary.list_assets(DEST, recursive=True, include_folder=False):
        a = unreal.EditorAssetLibrary.load_asset(p)
        extra = ""
        if isinstance(a, unreal.SkeletalMesh):
            sk = a.get_editor_property("skeleton")
            extra = " skeleton %s" % (sk.get_path_name() if sk else None)
        log("asset %s%s" % (p, extra))
