"""
Period props (Poly Haven, CC0; SourceArt/Props/fetch_props.py) -> /Game/Art/Props. Full editor. build().

Each model: FBX + 2K textures imported to /Game/Art/Props/<id> (materials from the FBX), the mesh renamed
SM_Prop_<Role>[_2] (role from props_sources.json). Quest budget: meshes over ~5k triangles get LOD0 reduced toward 5k
and two further LODs (50 % / 25 %); a simple convex hull (NDOP26) is added where a mesh has no simple collision (all
props are AFrontiersPickups). Then props_manifest.json gets each role's mesh paths (a list = variants), and
place_props.build() can run.
"""
import json
import os

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT, "SourceArt", "Props")
DEST = "/Game/Art/Props"
HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "props_manifest.json")
TRI_BUDGET = 5000


def log(m):
    unreal.log("[import_props] " + m)


def tris(mesh):
    try:
        return sm_sub.get_number_triangles(mesh, 0) if hasattr(sm_sub, "get_number_triangles") else mesh.get_num_triangles(0)
    except Exception:  # noqa: BLE001
        return -1


def import_one(rec):
    """Legacy FBX importer with Combine Meshes: Poly Haven FBXs carry hoops, handles and lids as separate objects, and
    Interchange imported them as separate meshes (only one part got placed, 2026-11-30)."""
    fbx = os.path.join(SRC, rec["fbx"].replace("/", os.sep))
    dest = "%s/%s" % (DEST, rec["id"])
    for p in EAL.list_assets(dest, recursive=True, include_folder=False):
        if isinstance(EAL.load_asset(p), unreal.StaticMesh):
            EAL.delete_asset(p)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    t = unreal.AssetImportTask()
    t.filename = fbx
    t.destination_path = dest
    t.destination_name = "SM_" + rec["id"]
    t.automated = True
    t.replace_existing = True
    t.save = True
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_materials", True)
    ui.set_editor_property("import_textures", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    smd = ui.get_editor_property("static_mesh_import_data")
    smd.set_editor_property("combine_meshes", True)
    smd.set_editor_property("auto_generate_collision", False)
    t.options = ui
    AT.import_asset_tasks([t])
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 1")
    meshes = [p for p in EAL.list_assets(dest, recursive=True, include_folder=False)
              if isinstance(EAL.load_asset(p), unreal.StaticMesh)]
    return [EAL.load_asset(p) for p in meshes]


def lods(mesh):
    n = tris(mesh)
    if n <= 0 or n <= TRI_BUDGET:
        return n, n
    p0 = max(0.05, min(1.0, TRI_BUDGET / float(n)))
    try:   # LOD0 itself toward the budget (set_lods' first entry alone did not reduce LOD0)
        rs = unreal.MeshReductionSettings()
        rs.set_editor_property("percent_triangles", p0)
        sm_sub.set_lod_reduction_settings(mesh, 0, rs)
    except Exception as e:  # noqa: BLE001
        log("LOD0 reduction not set on %s: %s" % (mesh.get_name(), e))
    opts = unreal.StaticMeshReductionOptions()
    opts.set_editor_property("auto_compute_lod_screen_size", False)
    settings = []
    for pct, screen in ((p0, 1.0), (p0 * 0.5, 0.35), (p0 * 0.25, 0.12)):
        s = unreal.StaticMeshReductionSettings()
        s.set_editor_property("percent_triangles", pct)
        s.set_editor_property("screen_size", screen)
        settings.append(s)
    opts.set_editor_property("reduction_settings", settings)
    sm_sub.set_lods(mesh, opts)
    return n, tris(mesh)


def build():
    recs = json.load(open(os.path.join(SRC, "props_sources.json")))
    manifest = json.load(open(MANIFEST))
    by_role, report = {}, []
    for rec in recs:
        meshes = import_one(rec)
        if not meshes:
            report.append("%s: import failed" % rec["id"])
            continue
        # the main mesh: the one with the most triangles (some FBX carry a lid or handle as a second mesh)
        meshes.sort(key=lambda m: -tris(m))
        main = meshes[0]
        role = rec["role"]
        k = len(by_role.get(role, []))
        name = "SM_Prop_%s%s" % ("".join(w.capitalize() for w in role.split("_")), "" if k == 0 else "_%d" % (k + 1))
        new_path = "%s/%s/%s" % (DEST, rec["id"], name)
        if main.get_path_name().split(".")[0] != new_path:
            if EAL.does_asset_exist(new_path):
                EAL.delete_asset(new_path)
            EAL.rename_asset(main.get_path_name().split(".")[0], new_path)
            main = EAL.load_asset(new_path)
        before, after = lods(main)
        if sm_sub.get_simple_collision_count(main) == 0:
            sm_sub.add_simple_collisions(main, unreal.ScriptingCollisionShapeType.NDOP26)
        EAL.save_loaded_asset(main)
        by_role.setdefault(role, []).append(new_path)
        b = main.get_bounding_box()
        report.append("%s -> %s: %d tris%s, LODs %d, size %.0fx%.0fx%.0f cm, extra meshes %d" % (
            rec["id"], name, before, "" if before == after else " (LOD0 now %d)" % after, sm_sub.get_lod_count(main),
            b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z, len(meshes) - 1))
    for role, paths in by_role.items():
        manifest[role] = paths if len(paths) > 1 else paths[0]
    json.dump(manifest, open(MANIFEST, "w"), indent=2)
    for r in report:
        log(r)
    log("manifest roles filled: %s" % sorted(by_role))


def _find(name):
    for p in EAL.list_assets("/Game/Art", recursive=True, include_folder=False):
        if p.split("/")[-1].split(".")[0] == name:
            return p.split(".")[0]
    return None


def build_and_place():
    """Import the Poly Haven props, point billet / chopping_block at the game's own split log and stump meshes, then
    run place_props.build() (saves the level)."""
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    build()
    manifest = json.load(open(MANIFEST))
    for role, name in (("billet", "SM_Bld_DeadfallLogSmall"), ("chopping_block", "SM_Bld_Stump")):
        p = _find(name)
        if p:
            manifest[role] = p
            log("%s -> %s (the game's own mesh)" % (role, p))
    json.dump(manifest, open(MANIFEST, "w"), indent=2)
    import place_props
    r = place_props.build()
    log("place_props: %s" % (r,))


_st = {"handle": None, "ticks": 0, "busy": False}


def _ground_ready():
    world = unreal.EditorLevelLibrary.get_editor_world()
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(0, 0, 4000), unreal.Vector(0, 0, -4000),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    return bool(hit) and hit.to_tuple()[0]


def _tick(dt):
    if _st["busy"]:
        return
    _st["ticks"] += 1
    if _st["ticks"] < 120 or (not _ground_ready() and _st["ticks"] < 1500):
        return
    _st["busy"] = True
    try:
        log("terrain collision ready after %d ticks" % _st["ticks"])
        import place_props
        log("place_props: %s" % (place_props.build(),))
    except Exception:  # noqa: BLE001
        import traceback
        unreal.log_error("[import_props] " + traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(_st["handle"])
    unreal.SystemLibrary.quit_editor()


def place_deferred():
    """place_props once the terrain collision answers (it lags the map load; traces before that miss)."""
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    _st["handle"] = unreal.register_slate_post_tick_callback(_tick)
    return "deferred"
