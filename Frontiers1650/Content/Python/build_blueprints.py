"""
Frontiers: 1650 - Blueprint children for every gameplay class, with real meshes/materials where we have them.

Run in a full editor (texture import needs Slate):  Tools > Execute Python Script...
Prerequisites: build_foliage_materials.py, import_trees.py, build_terrain_materials.py, SourceArt/PBR/pack_pbr.py.

Creates (overwrites) under /Game/Blueprints and /Game/Materials/Props:
  M_Prop_PBR (+ MI_Prop_Bark / Rock / Planks / Daub / Iron / Mud): UV-mapped PBR master for props (DR + NH packing).
  BP_* children of each C++ gameplay class. Level scripts place these BPs, never the raw C++ classes, so
  tuning, meshes and materials live in the BPs.
"""
import os

import unreal

AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
PACKED = os.path.join(PROJECT_DIR, "SourceArt", "PBR", "_packed")
PBR = "/Game/Art/PBR"
PROPS = "/Game/Materials/Props"
BP_ROOT = "/Game/Blueprints"

NORMAL_HLSL = """
float2 xy = NXY * 2.0 - 1.0;
xy.y = -xy.y;
return float3(xy, sqrt(saturate(1.0 - dot(xy, xy))));
"""


def log(msg):
    unreal.log("[F1650 bp] " + msg)


def ensure_dir(p):
    if not EAL.does_directory_exist(p):
        EAL.make_directory(p)


def fresh(folder, name, cls, factory):
    ensure_dir(folder)
    path = folder + "/" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    return AT.create_asset(name, folder, cls, factory)


def import_tex(name, srgb):
    path = PBR + "/" + name
    if not EAL.does_asset_exist(path):
        t = unreal.AssetImportTask()
        t.filename = os.path.join(PACKED, name + ".png")
        t.destination_path = PBR
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        AT.import_asset_tasks([t])
    tex = EAL.load_asset(path)
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings",
                            unreal.TextureCompressionSettings.TC_DEFAULT if srgb else unreal.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    EAL.save_loaded_asset(tex)
    return tex


# ------------------------------------------------------------------ prop material

def build_prop_master():
    mat = fresh(PROPS, "M_Prop_PBR", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    e = lambda cls, x, y: MEL.create_material_expression(mat, cls, x, y)
    uv = e(unreal.MaterialExpressionTextureCoordinate, -1400, 0)
    tile = e(unreal.MaterialExpressionScalarParameter, -1400, 120)
    tile.set_editor_property("parameter_name", "Tiling")
    tile.set_editor_property("default_value", 1.0)
    uvt = e(unreal.MaterialExpressionMultiply, -1200, 40)
    MEL.connect_material_expressions(uv, "", uvt, "A")
    MEL.connect_material_expressions(tile, "", uvt, "B")
    dr = e(unreal.MaterialExpressionTextureSampleParameter2D, -1000, -150)
    dr.set_editor_property("parameter_name", "DR")
    dr.set_editor_property("texture", EAL.load_asset(PBR + "/T_pine_bark_DR"))
    MEL.connect_material_expressions(uvt, "", dr, "UVs")
    nh = e(unreal.MaterialExpressionTextureSampleParameter2D, -1000, 150)
    nh.set_editor_property("parameter_name", "NH")
    nh.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    nh.set_editor_property("texture", EAL.load_asset(PBR + "/T_pine_bark_NH"))
    MEL.connect_material_expressions(uvt, "", nh, "UVs")
    tint = e(unreal.MaterialExpressionVectorParameter, -800, -300)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    col = e(unreal.MaterialExpressionMultiply, -600, -200)
    MEL.connect_material_expressions(dr, "RGB", col, "A")
    MEL.connect_material_expressions(tint, "", col, "B")
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(dr, "A", unreal.MaterialProperty.MP_ROUGHNESS)
    met = e(unreal.MaterialExpressionScalarParameter, -600, -50)
    met.set_editor_property("parameter_name", "Metallic")
    met.set_editor_property("default_value", 0.0)
    MEL.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)
    nxy = e(unreal.MaterialExpressionComponentMask, -800, 150)
    for ch in "rgba":
        nxy.set_editor_property(ch, ch in "rg")
    MEL.connect_material_expressions(nh, "RGBA", nxy, "")
    c = e(unreal.MaterialExpressionCustom, -600, 150)
    c.set_editor_property("code", NORMAL_HLSL)
    c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", "NXY")
    c.set_editor_property("inputs", [ci])
    MEL.connect_material_expressions(nxy, "", c, "NXY")
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def prop_mi(master, name, tex_id, tiling=1.0, metallic=0.0, tint=None):
    mi = fresh(PROPS, name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", master)
    MEL.set_material_instance_texture_parameter_value(mi, "DR", import_tex("T_%s_DR" % tex_id, True))
    MEL.set_material_instance_texture_parameter_value(mi, "NH", import_tex("T_%s_NH" % tex_id, False))
    MEL.set_material_instance_scalar_parameter_value(mi, "Tiling", tiling)
    MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", metallic)
    if tint:
        MEL.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


# ------------------------------------------------------------------ blueprints

def make_bp(folder, name, parent_cls):
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", parent_cls)
    bp = fresh(BP_ROOT + "/" + folder, name, unreal.Blueprint, f)
    if not bp:
        raise RuntimeError("could not create " + name)
    return bp


def cdo(bp):
    return unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))


def component_templates(bp):
    """name -> component template (inherited native components included)."""
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    out = {}
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)
        obj = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        if obj:
            out[str(unreal.SubobjectDataBlueprintFunctionLibrary.get_variable_name(data))] = obj
    return out


def finish(bp, props=None, materials=None):
    d = cdo(bp)
    for k, v in (props or {}).items():
        d.set_editor_property(k, v)
    if materials:
        comps = component_templates(bp)
        for comp_name, mi in materials.items():
            c = comps.get(comp_name)
            if c is None:
                unreal.log_warning("[F1650 bp] %s: no component %s (have %s)" % (bp.get_name(), comp_name, sorted(comps)))
                continue
            n = max(1, c.get_num_materials())
            for i in range(n):
                c.set_material(i, mi)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("BP %s" % bp.get_path_name().split(".")[0])


def build():
    master = build_prop_master()
    mi = {
        "bark": prop_mi(master, "MI_Prop_Bark", "pine_bark", 1.0),
        "rock": prop_mi(master, "MI_Prop_Rock", "mossy_rock", 1.0),
        "planks": prop_mi(master, "MI_Prop_Planks", "old_planks_02", 1.0),
        "daub": prop_mi(master, "MI_Prop_Daub", "clay_plaster", 1.0),
        "iron": prop_mi(master, "MI_Prop_Iron", "metal_plate", 1.0, metallic=1.0, tint=(0.35, 0.33, 0.31, 1)),
        "mud": prop_mi(master, "MI_Prop_Mud", "mud_forest", 1.0),
        "walnut": prop_mi(master, "MI_Prop_Walnut", "old_planks_02", 2.0, tint=(0.55, 0.38, 0.26, 1)),
    }
    water = EAL.load_asset("/Game/Materials/Water/MI_Water")
    tree = lambda s: EAL.load_asset("/Game/Art/Trees/%s/SM_%s" % (s, s))

    # World
    for species in ("WhitePine", "RedOak", "Chestnut", "Hickory"):
        bp = make_bp("World", "BP_ChoppableTree_%s" % species, unreal.HarvestableResource)
        finish(bp, {"standing_mesh": tree(species), "stump_material": mi["bark"], "stump_radius": 26.0,
                    "yield_item": "log", "max_harvests": 4})
    finish(make_bp("World", "BP_BerryBush", unreal.BerryBush),
           {"standing_mesh": tree("Serviceberry"), "mesh_scale": 0.8})
    finish(make_bp("World", "BP_Campfire", unreal.Campfire), materials={"StoneRing": mi["rock"]})
    finish(make_bp("World", "BP_ShootingTarget", unreal.ShootingTarget), materials={"Post": mi["bark"], "Board": mi["planks"]})
    finish(make_bp("World", "BP_WaterSource", unreal.WaterSource), materials={"Surface": water} if water else None)
    finish(make_bp("World", "BP_StorageChest", unreal.StorageChest), materials={"Box": mi["planks"]})
    finish(make_bp("World", "BP_SettlerHouse", unreal.PlaceholderCabin))
    finish(make_bp("World", "BP_Forest", unreal.ProceduralForest))

    # Interaction / construction
    finish(make_bp("Interaction", "BP_Door", unreal.ConstrainedInteractable), materials={"MovingPart": mi["planks"]})
    finish(make_bp("Construction", "BP_Palisade", unreal.PalisadeSection), materials={"Logs": mi["bark"]})

    # Weapons and tools
    gun = {"StockMesh": mi["walnut"], "BarrelMesh": mi["iron"], "SerpentineMesh": mi["iron"], "PanCoverMesh": mi["iron"]}
    finish(make_bp("Weapons", "BP_Firearm_Matchlock", unreal.FrontiersFirearm), materials=gun)
    bp = make_bp("Weapons", "BP_Firearm_Flintlock", unreal.FrontiersFirearm)
    try:
        finish(bp, {"lock": unreal.FirearmLock.FLINTLOCK}, materials=gun)
    except Exception as ex:  # enum name differs: keep the BP, log it
        unreal.log_warning("[F1650 bp] flintlock lock type not set (%s)" % ex)
        finish(bp, materials=gun)
    finish(make_bp("Weapons", "BP_Hatchet", unreal.MeleeTool), materials={"Haft": mi["walnut"], "HeadMesh": mi["iron"]})
    finish(make_bp("Weapons", "BP_Ramrod", unreal.RamrodTool))
    finish(make_bp("Weapons", "BP_PrimingFlask", unreal.PrimingFlaskTool))
    finish(make_bp("Weapons", "BP_MusketBall", unreal.MusketBallTool))
    finish(make_bp("Weapons", "BP_PowderCharge", unreal.PowderChargeTool))

    # Items and core
    finish(make_bp("Items", "BP_ItemActor", unreal.FrontiersItemActor))
    pawn = make_bp("Core", "BP_FrontiersVRCharacter", unreal.FrontiersVRCharacter)
    finish(pawn)
    gm = make_bp("Core", "BP_FrontiersGameMode", unreal.FrontiersGameMode)
    finish(gm, {"default_pawn_class": unreal.BlueprintEditorLibrary.generated_class(pawn)})
    log("done")


build()
