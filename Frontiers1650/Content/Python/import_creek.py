"""
Import the creek (SourceArt/Island/Tools/gen_creek.py) into the open island level. Full editor. build().

1. Re-imports the terrain tiles the creek corridor cuts (Masks/creek.json "touched_tiles"; LOD0 has the hole, LOD1-3
   are lowered under the channel) over the existing /Game/Art/Island/Tiles assets, so the placed tile actors update.
2. Imports the creek ground chunks SM_Creek_<nn> (LOD0-3, complex-as-simple collision) and SM_Creek_Water.
3. Materials:
     MI_Terrain_Creek  child of MI_Terrain_Island with LayerMaskNear = -1e7, so the creek mesh always uses its own
                       0.4 m vertex-colour layers (bed, mud, bank) instead of the 2 m T_GroundLayers mask. Its seam
                       vertices carry the mask's own values, so the two meet without a visible edge.
     MI_Creek_Water    child of M_Water, UseDepthFade off (depth from the ribbon's vertex colour R, the Quest-safe
                       path): amber tea-coloured shallows, near-black pools (tannin blackwater).
4. Places the chunks and the water at the origin (tag F1650.Creek, folder Island/Creek), AWaterSource drink volumes
   every 6 m along the water (their plane hidden), and a "Waypoint.Creek" target for the menu's Go to.
5. Adds Masks/Scatter/Creek/<Species>.csv as extra sets "Creek_<Species>" on Island_Vegetation (same mesh, cull and
   collision as the island set of that species) and rebuilds it. The island CSVs were already cleared along the creek
   by gen_creek.py.
Re-running replaces everything it placed.
"""
import glob
import json
import os

import unreal

import import_island as ii

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
AT = unreal.AssetToolsHelpers.get_asset_tools()

PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
ISL = os.path.join(PROJECT_DIR, "SourceArt", "Island")
FBX = os.path.join(ISL, "FBX")
CREEK_FBX = os.path.join(FBX, "Creek")
MASKS = os.path.join(ISL, "Masks")
DEST = "/Game/Art/Island/Creek"
MAT_DIR = "/Game/Materials/Island"
TAG = "F1650.Creek"
CHUNK_LOD_SCREEN = [1.0, 0.3, 0.12, 0.04]
MAX_DRAW = 125000.0          # same as the near terrain tiles


def log(m):
    unreal.log("[import_creek] " + m)


def warn(m):
    unreal.log_warning("[import_creek] " + m)


def import_with_lods(lod0, dest, name, screens):
    mesh = ii.import_mesh(lod0, dest, name, collision_complex=True)
    if not mesh:
        return None
    base = lod0[:-len("_LOD0.fbx")]
    for lod in (1, 2, 3):
        lf = "%s_LOD%d.fbx" % (base, lod)
        if os.path.exists(lf) and sm_sub.import_lod(mesh, lod, lf) < 0:
            warn("%s LOD%d failed" % (name, lod))
    try:
        sm_sub.set_lod_screen_sizes(mesh, screens[:sm_sub.get_lod_count(mesh)])
    except Exception:  # noqa: BLE001
        pass
    return mesh


def materials():
    base = EAL.load_asset(MAT_DIR + "/MI_Terrain_Island")
    path = MAT_DIR + "/MI_Terrain_Creek"
    mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else \
        AT.create_asset("MI_Terrain_Creek", MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", base)
    MEL.set_material_instance_scalar_parameter_value(mi, "LayerMaskNear", -1.0e7)
    MEL.set_material_instance_scalar_parameter_value(mi, "LayerMaskFade", 1.0)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    water = EAL.load_asset("/Game/Materials/Water/M_Water")
    wpath = MAT_DIR + "/MI_Creek_Water"
    wmi = EAL.load_asset(wpath) if EAL.does_asset_exist(wpath) else \
        AT.create_asset("MI_Creek_Water", MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    wmi.set_editor_property("parent", water)
    MEL.set_material_instance_static_switch_parameter_value(wmi, "UseDepthFade", False)
    MEL.set_material_instance_vector_parameter_value(wmi, "ShallowColor", unreal.LinearColor(0.30, 0.19, 0.08, 1))
    MEL.set_material_instance_vector_parameter_value(wmi, "DeepColor", unreal.LinearColor(0.025, 0.016, 0.008, 1))
    MEL.update_material_instance(wmi)
    EAL.save_loaded_asset(wmi)
    return path, wpath


def place(mesh, label, folder="Island/Creek", collision=True, cast_shadow=True):
    a = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    a.set_actor_label(label)
    a.tags = [TAG]
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    c.set_mobility(unreal.ComponentMobility.STATIC)
    c.set_editor_property("ld_max_draw_distance", MAX_DRAW)
    c.set_editor_property("cast_shadow", cast_shadow)
    if not collision:
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    a.set_folder_path(folder)
    return a


def vegetation():
    field = None
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            field = a
    if not field:
        warn("no Island_Vegetation field; creek bank planting skipped")
        return 0
    sets = [s for s in field.get_editor_property("sets") if not str(s.get_editor_property("name")).startswith("Creek_")]
    by_name = {str(s.get_editor_property("name")): s for s in sets}
    added = []
    for p in sorted(glob.glob(os.path.join(MASKS, "Scatter", "Creek", "*.csv"))):
        name = os.path.splitext(os.path.basename(p))[0]
        src = by_name.get(name)
        if not src:
            warn("no island set %s to copy for the creek" % name)
            continue
        st = unreal.FrontiersInstanceSet()
        for prop in ("mesh", "cull_start", "cull_end", "collision", "cast_shadow"):
            st.set_editor_property(prop, src.get_editor_property(prop))
        st.set_editor_property("name", "Creek_" + name)
        st.set_editor_property("csv_path", "SourceArt/Island/Masks/Scatter/Creek/%s.csv" % name)
        sets.append(st)
        added.append(name)
    field.set_editor_property("sets", sets)
    n = field.rebuild()
    log("vegetation field rebuilt with creek sets %s: %d instances" % (added, n))
    return n


def build():
    meta = json.load(open(os.path.join(MASKS, "creek.json")))
    # 1. cut terrain tiles
    for t in meta["touched_tiles"]:
        base = "SM_Isl_" + t
        mesh = import_with_lods(os.path.join(FBX, base + "_LOD0.fbx"), ii.DEST_TILES, base, ii.TILE_LOD_SCREEN)
        if mesh:
            ii.assign(mesh, "M_Terrain", MAT_DIR + "/MI_Terrain_Island")
            EAL.save_loaded_asset(mesh)
            log("re-imported %s (%d LODs)" % (base, sm_sub.get_lod_count(mesh)))
    # 2-3. creek meshes and materials
    ground_mi, water_mi = materials()
    chunks = []
    for f in sorted(glob.glob(os.path.join(CREEK_FBX, "SM_Creek_??_LOD0.fbx"))):
        name = os.path.basename(f)[:-len("_LOD0.fbx")]
        m = import_with_lods(f, DEST, name, CHUNK_LOD_SCREEN)
        if m:
            ii.assign(m, "M_Terrain", ground_mi)
            EAL.save_loaded_asset(m)
            chunks.append(m)
    water = ii.import_mesh(os.path.join(CREEK_FBX, "SM_Creek_Water.fbx"), DEST, "SM_Creek_Water")
    if water:
        ii.assign(water, "M_CreekWater", water_mi)
        EAL.save_loaded_asset(water)
    # 4. actors
    for a in actor_sub.get_all_level_actors():
        if a.actor_has_tag(TAG):
            actor_sub.destroy_actor(a)
    for m in chunks:
        place(m, m.get_name())
    if water:
        place(water, "SM_Creek_Water", collision=False, cast_shadow=False)
    n_drink = 0
    for d in meta["drink_spots"]:
        a = actor_sub.spawn_actor_from_class(unreal.WaterSource, unreal.Vector(d["x_cm"], d["y_cm"], d["z_cm"] + 20.0),
                                             unreal.Rotator(0, 0, d["yaw_deg"]))
        a.set_actor_label("Creek_Drink_%02d" % n_drink)
        a.tags = [TAG]
        a.set_folder_path("Island/Creek")
        a.get_editor_property("volume").set_box_extent(unreal.Vector(310.0, d["half_width_cm"] + 60.0, 60.0))
        surf = a.get_editor_property("surface")
        surf.set_visibility(False)
        surf.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        n_drink += 1
    w = meta["waypoint"]
    wp = actor_sub.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(w["x_cm"], w["y_cm"], w["z_cm"]),
                                          unreal.Rotator(0, 0, w["yaw_deg"]))
    wp.set_actor_label("Waypoint_Creek")
    wp.tags = [TAG, "Waypoint.Creek"]
    wp.set_folder_path("Island/Creek")
    log("placed %d creek chunks, water, %d drink volumes, Waypoint_Creek" % (len(chunks), n_drink))
    # 5. bank vegetation (+ the island sets re-read their cleared CSVs)
    vegetation()
    les.save_current_level()
    log("creek %.0f m, chunk tris %s, water tris %s" % (meta["length_m"], meta.get("chunk_tris"), meta.get("water_tris")))
