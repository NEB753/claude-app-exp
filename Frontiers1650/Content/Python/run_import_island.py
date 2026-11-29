"""Open /Game/Maps/VerticalSlice, run import_island.main(), save the level. For full-editor runners (-ExecutePythonScript)."""
import time

import unreal

import import_island

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def build():
    t0 = time.time()
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open /Game/Maps/VerticalSlice")
    import_island.main()
    les.save_current_level()
    unreal.log("[run_import_island] saved VerticalSlice after %.0f s" % (time.time() - t0))


def place_only():
    """Second stage when the import finished but the editor died before placing (seen 2026-11-29 under -nullrhi):
    place already-imported tiles, distance meshes and vegetation without re-importing anything."""
    t0 = time.time()
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open /Game/Maps/VerticalSlice")
    eal = unreal.EditorAssetLibrary
    tiles = [eal.load_asset(p.split(".")[0]) for p in sorted(eal.list_assets(import_island.DEST_TILES, recursive=False))]
    tiles = [t for t in tiles if isinstance(t, unreal.StaticMesh)]
    import_island.clear_previous()
    for m in tiles:
        import_island.place(m, m.get_name(), max_draw=import_island.NEAR_TILE_MAX_DRAW)
    for name in ("SM_Isl_Far", "SM_Canopy", "SM_FarLand", "SM_WaterPlane"):
        m = eal.load_asset(import_island.DEST + "/" + name)
        if m:
            import_island.place(m, name, cast_shadow=False, collision=False)
        else:
            unreal.log_warning("[run_import_island] missing distance mesh " + name)
    import_island.place_vegetation()
    les.save_current_level()
    unreal.log("[run_import_island] placed %d tiles + distance meshes + vegetation, saved after %.0f s" % (len(tiles), time.time() - t0))
