"""
Import the modelled long guns and musket kit (SourceArt/Weapons, gen_guns.py) and put them on the game's Blueprints.
Full editor. build().

  Textures  /Game/Art/Weapons/T_NebAtlas_D_4K + T_NebAtlas_N_4K   neb's atlas, painted light toned down, + normal map
            (make_atlas_maps.py; the Quest profile caps them at 2K)
  Material  /Game/Art/Weapons/M_NebAtlas      atlas + normal on UV0, fully rough, no metal (neb: all materials fully rough)
  Meshes    /Game/Art/Weapons/SM_Gun_* and SM_Kit_*: UV0 = atlas, UV1 = authored lightmap (no generated lightmap UVs,
            lightmap index 1), UCX convex hulls as simple collision.
  BPs       BP_Firearm_Matchlock / BP_Firearm_Flintlock get StockArt / SerpentineArt / PanCoverArt and their lock
            angles; BP_Firearm_Wheellock (created here) is the pistol, with its own layout (muzzle, pan, grip, body); BP_Ramrod, BP_PrimingFlask (powder horn) and BP_PowderCharge (apostle) get ArtMesh + tip.
  Level     every FrontiersFirearm / ReloadTool in the open level reruns construction so placed guns pick the art up;
            the bandolier and shot bag are placed by the camp's gun rack spot if there is one (Prop_ pickups).
Needs the 0.3.29 C++ (FrontiersFirearm StockArt... and the Layout properties, ReloadTool ArtMesh).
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
          "SM_Gun_Wheellock_Stock", "SM_Gun_Wheellock_Dog", "SM_Gun_Wheellock_PanCover",
          "SM_Kit_Ramrod", "SM_Kit_PowderHorn", "SM_Kit_ApostleCharge", "SM_Kit_ApostleBody", "SM_Kit_ApostleCap", "SM_Kit_Bandolier", "SM_Kit_ShotBag",
          "SM_Prop_Billet"]


def log(m):
    unreal.log("[import_guns] " + m)


def warn(m):
    unreal.log_warning("[import_guns] " + m)


def material():
    # neb's atlas with its painted light toned down (T_NebAtlas_D_*) plus a normal map from its detail (T_NebAtlas_N_*),
    # both made by SourceArt/Weapons/Tools/make_atlas_maps.py from neb's own 4K file; Quest's texture cap (2K) gives
    # the 2K mip, which matches neb's 2K file (same picture at half size).
    d4 = os.path.join(SRC, "Textures", "T_NebAtlas_D_4K.png")
    tex = it.import_texture(d4 if os.path.exists(d4) else os.path.join(SRC, "Textures", "T_NebAtlas_4K.png"), DEST)
    if tex:
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN4)
        EAL.save_loaded_asset(tex)
    n4 = os.path.join(SRC, "Textures", "T_NebAtlas_N_4K.png")
    ntex = it.import_texture(n4, DEST, normal=True) if os.path.exists(n4) else None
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
    if ntex:
        ns = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, 300)
        ns.set_editor_property("parameter_name", "AtlasNormal")
        ns.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        ns.set_editor_property("texture", ntex)
        MEL.connect_material_property(ns, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(one, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def import_meshes(mat, names=None, fbx=None, dest=None):
    names, fbx, dest = names or MESHES, fbx or FBX, dest or DEST
    out = {}
    for name in names:
        f = os.path.join(fbx, name + ".fbx")
        if not os.path.exists(f):
            warn("missing " + f)
            continue
        AT.import_asset_tasks([it.fbx_task(f, dest, name)])
        mesh = EAL.load_asset(dest + "/" + name)
        if not mesh:
            warn("import failed: " + name)
            continue
        bs = sm_sub.get_lod_build_settings(mesh, 0)
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("recompute_tangents", True)
        bs.set_editor_property("use_full_precision_u_vs", True)
        sm_sub.set_lod_build_settings(mesh, 0, bs)
        mesh.set_editor_property("light_map_coordinate_index", 1)
        big = any(k in name for k in ("Stock", "Well", "Cannon", "Handcart", "Workbench", "TanningRack", "LogStack"))
        mesh.set_editor_property("light_map_resolution", 128 if big else 64)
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


def cdo(bp_path, parent=None):
    if parent is not None and not EAL.does_asset_exist(bp_path):
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", parent)
        folder, name = bp_path.rsplit("/", 1)
        AT.create_asset(name, folder, unreal.Blueprint, f)
    bp = EAL.load_asset(bp_path)
    if not bp:
        warn("no blueprint " + bp_path)
        return None, None
    return bp, unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))


def set_props(bp_path, props, parent=None):
    bp, d = cdo(bp_path, parent)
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
    w = unreal.EditorLevelLibrary.get_editor_world()
    if not w or "VerticalSlice" not in w.get_name():   # don't reload an open level (its collision would lag again)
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
    wl = meta.get("wheellock")
    if "SM_Gun_Wheellock_Stock" in m and wl:
        # horseman's wheellock pistol: runs the flintlock state machine (spanning = cocking); the dog lies on the pan
        # at pitch 0 when spanned and ready, and is swung forward off it (-60) otherwise
        V = lambda p: unreal.Vector(p[0], p[1], p[2])  # noqa: E731
        set_props(BP + "/BP_Firearm_Wheellock", {
            "lock": unreal.FirearmLock.FLINTLOCK,
            "stock_art": m["SM_Gun_Wheellock_Stock"], "serpentine_art": m.get("SM_Gun_Wheellock_Dog"),
            "pan_cover_art": m.get("SM_Gun_Wheellock_PanCover"),
            "serpentine_rest_pitch": -60.0, "serpentine_fire_pitch": 0.0, "serpentine_cocked_pitch": 0.0,
            "pan_cover_hinge": unreal.Vector(1.6, 0.0, 0.35), "pan_cover_open_rotation": unreal.Rotator(0.0, 0.0, -80.0),
            "muzzle_location": V(wl["muzzle"]), "pan_location": V(wl["pan"]), "lock_pivot_location": V(wl["pivot"]),
            "wrist_grip_location": V(wl["grip"]), "body_extent": unreal.Vector(26.0, 2.6, 8.0), "mass_kg": 1.3,
            "has_fore_grip": False}, parent=unreal.FrontiersFirearm)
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
    # one wheellock pistol beside the first placed long gun, if the level has none yet
    pist_bp = EAL.load_asset(BP + "/BP_Firearm_Wheellock")
    actors = actor_sub.get_all_level_actors()
    if pist_bp and not any(a.get_actor_label() == "Wheellock_Pistol" for a in actors):
        guns = [a for a in actors if isinstance(a, unreal.FrontiersFirearm)]
        if guns:
            loc = guns[0].get_actor_location() + unreal.Vector(0.0, 45.0, 10.0)
            p = actor_sub.spawn_actor_from_object(pist_bp, loc, guns[0].get_actor_rotation())
            if p:
                p.set_actor_label("Wheellock_Pistol")
                log("placed the wheellock pistol by %s" % guns[0].get_actor_label())
        else:
            warn("no long gun in the level to place the pistol by")
    log("%d placed guns/tools refreshed; save the level to keep it" % n)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
