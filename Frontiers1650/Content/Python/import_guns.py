"""
Import the modelled long guns and musket kit (SourceArt/Weapons, gen_guns.py) and put them on the game's Blueprints.
Full editor. build().

  Textures  /Game/Art/Weapons/T_NebAtlas      neb's texture atlas (4K source; the Quest profile caps it at 2K)
  Material  /Game/Art/Weapons/M_NebAtlas      atlas on UV0, fully rough, no metal (neb: all materials fully rough)
  Meshes    /Game/Art/Weapons/SM_Gun_* and SM_Kit_*: UV0 = atlas, UV1 = authored lightmap (no generated lightmap UVs,
            lightmap index 1), UCX convex hulls as simple collision.
  BPs       BP_Firearm_Matchlock / BP_Firearm_Flintlock get StockArt / SerpentineArt / PanCoverArt and their lock
            angles; BP_Ramrod, BP_PrimingFlask (powder horn) and BP_PowderCharge (apostle) get ArtMesh + tip.
  Level     every FrontiersFirearm / ReloadTool in the open level reruns construction so placed guns pick the art up;
            the bandolier and shot bag are placed by the camp's gun rack spot if there is one (Prop_ pickups).
Needs the 0.3.25 C++ (FrontiersFirearm StockArt..., ReloadTool ArtMesh).
"""
import json
import os

import unreal

import import_trees as it

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT_DIR, "SourceArt", "Weapons")
FBX = os.path.join(SRC, "FBX")
DEST = "/Game/Art/Weapons"
BP = "/Game/Blueprints/Weapons"
MESHES = ["SM_Gun_Matchlock_Stock", "SM_Gun_Matchlock_Serpentine", "SM_Gun_Matchlock_PanCover",
          "SM_Gun_Flintlock_Stock", "SM_Gun_Flintlock_Cock", "SM_Gun_Flintlock_Frizzen",
          "SM_Kit_Ramrod", "SM_Kit_PowderHorn", "SM_Kit_ApostleCharge", "SM_Kit_Bandolier", "SM_Kit_ShotBag",
          "SM_Prop_Billet"]


def log(m):
    unreal.log("[import_guns] " + m)


def warn(m):
    unreal.log_warning("[import_guns] " + m)


def material():
    tex = it.import_texture(os.path.join(SRC, "Textures", "T_NebAtlas_4K.png"), DEST)
    if tex:
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN4)
        EAL.save_loaded_asset(tex)
    path = DEST + "/M_NebAtlas"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = AT.create_asset("M_NebAtlas", DEST, unreal.Material, unreal.MaterialFactoryNew())
    ts = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, 0)
    ts.set_editor_property("parameter_name", "Atlas")
    if tex:
        ts.set_editor_property("texture", tex)
    one = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 200)
    one.set_editor_property("r", 1.0)
    spec = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 280)
    spec.set_editor_property("r", 0.35)
    MEL.connect_material_property(ts, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(one, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def import_meshes(mat):
    out = {}
    for name in MESHES:
        f = os.path.join(FBX, name + ".fbx")
        if not os.path.exists(f):
            warn("missing " + f)
            continue
        AT.import_asset_tasks([it.fbx_task(f, DEST, name)])
        mesh = EAL.load_asset(DEST + "/" + name)
        if not mesh:
            warn("import failed: " + name)
            continue
        bs = sm_sub.get_lod_build_settings(mesh, 0)
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("recompute_tangents", True)
        bs.set_editor_property("use_full_precision_u_vs", True)
        sm_sub.set_lod_build_settings(mesh, 0, bs)
        mesh.set_editor_property("light_map_coordinate_index", 1)
        mesh.set_editor_property("light_map_resolution", 128 if "Stock" in name else 64)
        mesh.set_material(0, mat)
        hulls = sm_sub.get_convex_collision_count(mesh)
        if hulls == 0:
            warn("%s: no UCX hulls came in; adding a box" % name)
            sm_sub.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
        EAL.save_loaded_asset(mesh)
        log("%s: %d verts, %d UV channels (want 2), %d hulls" % (name, sm_sub.get_number_verts(mesh, 0),
                                                                    sm_sub.get_num_uv_channels(mesh, 0), hulls))
        out[name] = mesh
    return out


def cdo(bp_path):
    bp = EAL.load_asset(bp_path)
    if not bp:
        warn("no blueprint " + bp_path)
        return None, None
    return bp, unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))


def set_props(bp_path, props):
    bp, d = cdo(bp_path)
    if not d:
        return
    for k, v in props.items():
        try:
            d.set_editor_property(k, v)
        except Exception as e:  # noqa: BLE001
            warn("%s.%s not set (%s): compile the 0.3.25 C++ first" % (bp_path, k, e))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("set " + bp_path.split("/")[-1])


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    mat = material()
    m = import_meshes(mat)
    meta = json.load(open(os.path.join(FBX, "guns_meta.json")))
    tip = meta.get("match_tip", [1.65, 0, 7.0])
    if "SM_Gun_Matchlock_Stock" in m:
        set_props(BP + "/BP_Firearm_Matchlock", {
            "stock_art": m["SM_Gun_Matchlock_Stock"], "serpentine_art": m.get("SM_Gun_Matchlock_Serpentine"),
            "pan_cover_art": m.get("SM_Gun_Matchlock_PanCover"),
            "serpentine_rest_pitch": 0.0, "serpentine_fire_pitch": -50.0, "serpentine_cocked_pitch": 0.0,
            "pan_cover_hinge": unreal.Vector(1.6, 0.0, 0.35), "pan_cover_open_rotation": unreal.Rotator(0.0, 0.0, -80.0),
            "match_tip_local": unreal.Vector(tip[0], tip[1], tip[2])})
    if "SM_Gun_Flintlock_Stock" in m:
        # Python Rotator is (roll, pitch, yaw): the frizzen opens by pitch -70
        set_props(BP + "/BP_Firearm_Flintlock", {
            "stock_art": m["SM_Gun_Flintlock_Stock"], "serpentine_art": m.get("SM_Gun_Flintlock_Cock"),
            "pan_cover_art": m.get("SM_Gun_Flintlock_Frizzen"),
            "serpentine_rest_pitch": -45.0, "serpentine_fire_pitch": -45.0, "serpentine_cocked_pitch": 0.0,
            "pan_cover_hinge": unreal.Vector(2.2, 0.0, -0.6), "pan_cover_open_rotation": unreal.Rotator(0.0, -70.0, 0.0)})
    if "SM_Kit_Ramrod" in m:
        set_props(BP + "/BP_Ramrod", {"art_mesh": m["SM_Kit_Ramrod"], "art_tip_local": unreal.Vector(0, 0, 55.0)})
    if "SM_Kit_PowderHorn" in m:
        t = meta["SM_Kit_PowderHorn"]["extra"]
        set_props(BP + "/BP_PrimingFlask", {"art_mesh": m["SM_Kit_PowderHorn"], "art_tip_local": unreal.Vector(*t)})
    if "SM_Kit_ApostleCharge" in m:
        set_props(BP + "/BP_PowderCharge", {"art_mesh": m["SM_Kit_ApostleCharge"], "art_tip_local": unreal.Vector(0, 0, 8.0),
                                            "use_registry_mesh": False})
    # placed guns and tools pick the art up; plain (non-Blueprint) ones placed by the slice script get it set directly
    n = 0
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersFirearm):
            if a.get_class() == unreal.FrontiersFirearm.static_class() and "SM_Gun_Matchlock_Stock" in m:
                flint = a.get_editor_property("lock") == unreal.FirearmLock.FLINTLOCK
                k = "Flintlock" if flint else "Matchlock"
                a.set_editor_property("stock_art", m.get("SM_Gun_%s_Stock" % k))
                a.set_editor_property("serpentine_art", m.get("SM_Gun_%s_%s" % (k, "Cock" if flint else "Serpentine")))
                a.set_editor_property("pan_cover_art", m.get("SM_Gun_%s_%s" % (k, "Frizzen" if flint else "PanCover")))
                if flint:
                    a.set_editor_property("serpentine_rest_pitch", -45.0)
                    a.set_editor_property("serpentine_fire_pitch", -45.0)
                    a.set_editor_property("pan_cover_hinge", unreal.Vector(2.2, 0.0, -0.6))
                    a.set_editor_property("pan_cover_open_rotation", unreal.Rotator(0.0, -70.0, 0.0))
            if hasattr(a, "rerun_construction_scripts"):   # not exposed on Actor in 5.7 Python
                a.rerun_construction_scripts()
            n += 1
        elif isinstance(a, unreal.ReloadTool):
            art = {unreal.RamrodTool: ("SM_Kit_Ramrod", unreal.Vector(0, 0, 55.0)),
                   unreal.PrimingFlaskTool: ("SM_Kit_PowderHorn", unreal.Vector(*meta["SM_Kit_PowderHorn"]["extra"])),
                   unreal.PowderChargeTool: ("SM_Kit_ApostleCharge", unreal.Vector(0, 0, 8.0))}
            for cls, (mesh_name, tip_v) in art.items():
                if a.get_class() == cls.static_class() and mesh_name in m:
                    a.set_editor_property("art_mesh", m[mesh_name])
                    a.set_editor_property("art_tip_local", tip_v)
            if hasattr(a, "rerun_construction_scripts"):   # not exposed on Actor in 5.7 Python
                a.rerun_construction_scripts()
            n += 1
    log("%d placed guns/tools refreshed; save the level to keep it" % n)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
