"""
Import and assemble the Roanoke Island level (half scale) from SourceArt/Island.

Run in the editor (Tools > Execute Python Script) with the target map open, or headless:
  UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script="<path>/import_island.py"
Steps (each logs what it did; re-running replaces assets and actors it made, tagged "F1650.Island"):
  1. Terrain tiles SM_Isl_XX_YY (LOD0-3, vertex-colour layers, full-precision UV0, UV1 lightmaps,
     complex-as-simple collision) -> /Game/Art/Island/Tiles
  2. Distance meshes SM_Isl_Far, SM_Canopy, SM_FarLand and SM_WaterPlane -> /Game/Art/Island
  3. Coastal tree set (import_trees.main_coastal) -> /Game/Art/TreesCoastal
  4. Places the tiles, distance meshes and water at the origin (camp = origin, camp ground = Z 0,
     sea level = island_meta.json sea_level_ue_cm), and one AFrontiersInstanceField with every species set.
Material slots arrive named M_Terrain, M_Canopy, M_FarLand, M_Water; this script assigns the instances below
if they exist (the PC side authors the parents):
  MI_Terrain_Island  (child of M_Terrain_VertexBlend: R sand, G marsh, B forest floor, A grass/dirt)
  MI_Canopy_Far      (masked; dithers OUT inside ~450 m of the camera so it never covers real trees)
  MI_FarLand         (R sand, G marsh, B canopy)
  MI_Water_Sound     (the water material)
"""
import csv  # noqa: F401
import glob
import json
import os

import unreal

import import_trees as it

PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
ISL = os.path.join(PROJECT_DIR, "SourceArt", "Island")
FBX = os.path.join(ISL, "FBX")
MASKS = os.path.join(ISL, "Masks")
DEST = "/Game/Art/Island"
DEST_TILES = DEST + "/Tiles"
MAT_DIR = "/Game/Materials/Island"
TAG = "F1650.Island"

NEAR_TILE_MAX_DRAW = 125000.0   # cm; SM_Isl_Far (1.5 m lower) shows beyond this
TILE_LOD_SCREEN = [1.0, 0.5, 0.25, 0.1]

eal = unreal.EditorAssetLibrary
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log("[import_island] " + m)


def warn(m):
    unreal.log_warning("[import_island] " + m)


def import_mesh(fbx_path, dest, name, collision_complex=False):
    task = it.fbx_task(fbx_path, dest, name)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    asset_tools.import_asset_tasks([task])
    mesh = eal.load_asset(dest + "/" + name)
    if not mesh:
        warn("import failed: " + fbx_path)
        return None
    # full-precision UVs (tile-local metres would otherwise quantise at half precision)
    try:
        for i in range(sm_sub.get_lod_count(mesh)):
            bs = sm_sub.get_lod_build_settings(mesh, i)
            bs.set_editor_property("use_full_precision_u_vs", True)
            bs.set_editor_property("generate_lightmap_u_vs", False)
            bs.set_editor_property("recompute_normals", False)
            bs.set_editor_property("recompute_tangents", True)
            sm_sub.set_lod_build_settings(mesh, i, bs)
    except Exception as e:  # noqa: BLE001
        warn("%s: build settings not set (%s)" % (name, e))
    mesh.set_editor_property("light_map_coordinate_index", 1)
    if collision_complex:
        try:
            sm_sub.set_collision_complexity(mesh, unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        except Exception:
            bs = mesh.get_editor_property("body_setup")
            if bs:
                bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    return mesh


def assign(mesh, slot, mi_path):
    mi = eal.load_asset(mi_path) if eal.does_asset_exist(mi_path) else None
    if not mi:
        warn("material %s missing; slot %s on %s left as imported" % (mi_path, slot, mesh.get_name()))
        return
    idx = mesh.get_material_index(slot)
    if idx is not None and idx >= 0:
        mesh.set_material(idx, mi)


def import_tiles():
    tiles = sorted(glob.glob(os.path.join(FBX, "SM_Isl_??_??_LOD0.fbx")))
    meshes = []
    for f in tiles:
        base = os.path.basename(f)[:-len("_LOD0.fbx")]
        # Resumable: an editor crash part-way (seen 2026-11-29: RHI thread crash after 54 tiles) leaves the earlier
        # tiles saved. Set F1650_REIMPORT=1 to force a full re-import.
        existing = DEST_TILES + "/" + base
        if os.environ.get("F1650_REIMPORT") != "1" and eal.does_asset_exist(existing):
            mesh = eal.load_asset(existing)
            if mesh and sm_sub.get_lod_count(mesh) >= 4:
                meshes.append(mesh)
                continue
        mesh = import_mesh(f, DEST_TILES, base, collision_complex=True)
        if not mesh:
            continue
        for lod in (1, 2, 3):
            lf = os.path.join(FBX, "%s_LOD%d.fbx" % (base, lod))
            if os.path.exists(lf) and sm_sub.import_lod(mesh, lod, lf) < 0:
                warn("%s LOD%d failed" % (base, lod))
        try:
            sm_sub.set_lod_screen_sizes(mesh, TILE_LOD_SCREEN[:sm_sub.get_lod_count(mesh)])
        except Exception:
            pass
        assign(mesh, "M_Terrain", MAT_DIR + "/MI_Terrain_Island")
        eal.save_loaded_asset(mesh)
        meshes.append(mesh)
    log("tiles imported: %d" % len(meshes))
    return meshes


def import_distance():
    out = {}
    for name, slot, mi, coll in (("SM_Isl_Far", "M_Terrain", "MI_Terrain_Island", False),
                                 ("SM_Canopy", "M_Canopy", "MI_Canopy_Far", False),
                                 ("SM_FarLand", "M_FarLand", "MI_FarLand", False),
                                 ("SM_WaterPlane", "M_Water", "MI_Water_Sound", False)):
        f = os.path.join(FBX, name + ".fbx")
        if not os.path.exists(f):
            warn("missing " + f)
            continue
        m = import_mesh(f, DEST, name, collision_complex=coll)
        if m:
            assign(m, slot, MAT_DIR + "/" + mi)
            eal.save_loaded_asset(m)
            out[name] = m
    return out


def clear_previous():
    for a in actor_sub.get_all_level_actors():
        if a.actor_has_tag(TAG):
            actor_sub.destroy_actor(a)


def place(mesh, label, max_draw=0.0, cast_shadow=True, collision=True):
    a = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    a.set_actor_label(label)
    a.tags = [TAG]
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    c.set_mobility(unreal.ComponentMobility.STATIC)
    if max_draw > 0:
        c.set_editor_property("ld_max_draw_distance", max_draw)
    c.set_editor_property("cast_shadow", cast_shadow)
    if not collision:
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    a.set_folder_path("Island")
    return a


SETS = [
    # name, cull start/end (m), collision, cast shadow
    ("LoblollyPine", 420, 460, True, True), ("LongleafPine", 420, 460, True, True), ("LiveOak", 420, 460, True, True),
    ("RedCedar", 380, 420, True, True), ("Sweetgum", 420, 460, True, True), ("WaterOak", 420, 460, True, True),
    ("BaldCypress", 420, 460, True, True), ("BlackGum", 420, 460, True, True),
    ("RedBay", 90, 110, False, False), ("WaxMyrtle", 80, 100, False, False), ("Yaupon", 70, 90, False, False),
    ("Fern", 35, 45, False, False), ("MeadowGrass", 30, 40, False, False), ("SeaOats", 45, 55, False, False),
    ("Spartina", 45, 60, False, False), ("Needlerush", 45, 60, False, False),
]


def place_vegetation():
    field = actor_sub.spawn_actor_from_class(unreal.FrontiersInstanceField, unreal.Vector(0, 0, 0))
    field.set_actor_label("Island_Vegetation")
    field.tags = [TAG]
    field.set_folder_path("Island")
    sets = []
    for name, cs, ce, coll, shadow in SETS:
        mesh_path = "%s/%s/SM_%s" % (it.DEST_COAST, name, name)
        mesh = eal.load_asset(mesh_path)
        if not mesh:
            warn("no mesh for " + name)
            continue
        s = unreal.FrontiersInstanceSet()
        s.set_editor_property("name", name)
        s.set_editor_property("mesh", mesh)
        s.set_editor_property("csv_path", "SourceArt/Island/Masks/Scatter/%s.csv" % name)
        s.set_editor_property("cull_start", cs * 100.0)
        s.set_editor_property("cull_end", ce * 100.0)
        s.set_editor_property("collision", coll)  # bCollision (Python drops the b prefix)
        s.set_editor_property("cast_shadow", shadow)  # bCastShadow
        sets.append(s)
    field.set_editor_property("sets", sets)
    n = field.rebuild()
    log("vegetation instances: %d" % n)


def main():
    meta = json.load(open(os.path.join(MASKS, "island_meta.json")))
    log("sea level (UE cm): %.0f ; camp ground: %.2f m above sea" % (meta["sea_level_ue_cm"], meta["camp_ground_m_above_sea"]))
    tiles = import_tiles()
    dist = import_distance()
    it.main_coastal()
    clear_previous()
    for m in tiles:
        place(m, m.get_name(), max_draw=NEAR_TILE_MAX_DRAW)
    if "SM_Isl_Far" in dist:
        place(dist["SM_Isl_Far"], "SM_Isl_Far", cast_shadow=False, collision=False)
    if "SM_Canopy" in dist:
        place(dist["SM_Canopy"], "SM_Canopy", cast_shadow=False, collision=False)
    if "SM_FarLand" in dist:
        place(dist["SM_FarLand"], "SM_FarLand", cast_shadow=False, collision=False)
    if "SM_WaterPlane" in dist:
        place(dist["SM_WaterPlane"], "SM_WaterPlane", cast_shadow=False, collision=False)
    place_vegetation()
    log("done. Remove the old flat ground and the ProceduralForest scatter from the map, then save.")


if __name__ == "__main__":
    main()
