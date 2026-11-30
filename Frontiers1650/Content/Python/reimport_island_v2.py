"""
Re-import the regenerated island (cloud 0.3.14: natural coastlines and scatter) IN PLACE, keeping the level's tuning.
Full editor. build().

Does NOT run import_island.main(): that destroys the tagged tile actors and the Island_Vegetation field and recreates
them with default settings (losing culls, shadows, pickup flags, terrain-shadow-off, draw distances, creek, deadfall,
litter, outer and shore sets).
Steps:
  1. Terrain tiles re-imported into the same assets (F1650_REIMPORT=1 path of import_island.import_tiles: LODs, screen
     sizes, MI_Terrain_Island). Existing tile actors keep their settings; tiles without an actor (new ones) get an actor
     copying an existing tile actor's draw distance / shadow / collision.
  2. SM_Isl_Far, SM_Canopy, SM_FarLand, SM_WaterPlane re-imported in place (actors untouched).
  3. Masks: T_GroundLayers (ground_layers_mask.build: re-import only, the material is already wired; the meta origin and
     size are unchanged) and T_CanopyShadow re-imported.
  4. Creek (import_creek.build: re-cuts SM_Isl_02_12 and re-places its tagged actors), deadfall sets (CSV paths
     unchanged, so the rebuild below reloads them), import_litter, import_outer, import_shore.
  5. Island_Vegetation rebuilt from the new CSVs (set settings untouched), level saved.
  6. Report: tiles, actors added, field totals, and how far the ground moved under the settlement actors (Stl_*),
     traced before and after once the terrain collision answers.
"""
import os
import time
import traceback

import unreal

EAL = unreal.EditorAssetLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())


def log(m):
    unreal.log("[reimport_island_v2] " + m)


def ground_z(x, y):
    world = unreal.EditorLevelLibrary.get_editor_world()
    ignore = [a for a in actor_sub.get_all_level_actors()
              if not a.get_actor_label().startswith("SM_Isl") or "Far" in a.get_actor_label()]
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 4000), unreal.Vector(x, y, -4000),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore,
                                                 unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[5].z if hit else None


def step(name, fn):
    try:
        r = fn()
        log("%s OK" % name)
        return r
    except Exception:
        unreal.log_error("[reimport_island_v2] %s FAILED\n%s" % (name, traceback.format_exc()))


DONE = os.path.join(PROJECT_DIR, "Saved", "reimport_island_v2_done.txt")


_failed = set()


def import_tiles(ii, limit=0):
    """import_island.import_tiles with F1650_REIMPORT=1, made resumable: tiles finished in an earlier (crashed) run are
    listed in Saved/reimport_island_v2_done.txt and loaded instead of re-imported. Delete that file for a fresh pass."""
    import glob
    done = set(open(DONE).read().split()) if os.path.exists(DONE) else set()
    meshes, fresh = [], 0
    for f in sorted(glob.glob(os.path.join(ii.FBX, "SM_Isl_??_??_LOD0.fbx"))):
        base = os.path.basename(f)[:-len("_LOD0.fbx")]
        if base in done and EAL.does_asset_exist(ii.DEST_TILES + "/" + base):
            meshes.append(EAL.load_asset(ii.DEST_TILES + "/" + base))
            continue
        if base in _failed:
            continue
        if limit and fresh >= limit:
            return None   # more to do: the caller comes back next tick
        fresh += 1
        mesh = ii.import_mesh(f, ii.DEST_TILES, base, collision_complex=True)
        if not mesh:
            unreal.log_warning("[reimport_island_v2] %s import failed" % base)
            _failed.add(base)
            continue
        for lod in (1, 2, 3):
            lf = os.path.join(ii.FBX, "%s_LOD%d.fbx" % (base, lod))
            if os.path.exists(lf) and ii.sm_sub.import_lod(mesh, lod, lf) < 0:
                unreal.log_warning("[reimport_island_v2] %s LOD%d failed" % (base, lod))
        try:
            ii.sm_sub.set_lod_screen_sizes(mesh, ii.TILE_LOD_SCREEN[:ii.sm_sub.get_lod_count(mesh)])
        except Exception:
            pass
        ii.assign(mesh, "M_Terrain", ii.MAT_DIR + "/MI_Terrain_Island")
        EAL.save_loaded_asset(mesh)
        meshes.append(mesh)
        with open(DONE, "a") as fh:
            fh.write(base + " ")
    log("tiles: %d (%d from an earlier run)" % (len(meshes), len(done)))
    return meshes


def _probe():
    out = {}
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl.startswith("Stl_") and not isinstance(a, unreal.FrontiersInstanceField):
            p = a.get_actor_location()
            out[lbl] = ground_z(p.x, p.y)
    return out


def _import():
    import import_island as ii
    tiles = step("tiles", lambda: import_tiles(ii)) or []
    step("distance meshes", ii.import_distance)

    # actors for tiles that have none (new tiles), copying an existing tile actor's settings
    actors = [a for a in actor_sub.get_all_level_actors() if a.get_actor_label().startswith("SM_Isl_") and "Far" not in a.get_actor_label()]
    have = {a.get_actor_label() for a in actors}
    ref = actors[0].static_mesh_component if actors else None
    added = []
    for m in tiles:
        if m.get_name() in have:
            continue
        ii.place(m, m.get_name(), max_draw=ref.get_editor_property("ld_max_draw_distance") if ref else ii.NEAR_TILE_MAX_DRAW,
                 cast_shadow=ref.get_editor_property("cast_shadow") if ref else False)
        added.append(m.get_name())
    log("tile actors: %d existing, new %s" % (len(have), added))

    import ground_layers_mask
    step("ground layers mask", ground_layers_mask.build)
    import look_pass
    step("canopy shadow mask", lambda: look_pass.import_tex(os.path.join(look_pass.MASKS, "canopy_shadow.png"), "/Game/Art/Island",
                                                             "T_CanopyShadow", srgb=False, clamp=True, gray=True))
    import import_creek
    step("creek", import_creek.build)
    import import_litter
    step("litter", import_litter.build)
    import import_outer
    step("outer", import_outer.build)
    import import_shore
    step("shore", import_shore.build)

    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            log("Island_Vegetation final rebuild: %d instances, %d sets" % (a.rebuild(), len(a.get_editor_property("sets"))))
    les.save_current_level()
    if os.path.exists(DONE):
        os.remove(DONE)
    log("saved")


_st = {"handle": None, "ticks": 0, "phase": 0, "before": {}, "busy": False}


def _camp_ready():
    z = ground_z(0, 0)
    return z is not None and abs(z) < 60.0


def _finish():
    unreal.unregister_slate_post_tick_callback(_st["handle"])
    unreal.SystemLibrary.quit_editor()


def _tick(dt):
    # imports pump Slate, so this callback is re-entered while _import() runs (seen 2026-11-30: the nested tick probed
    # and quit the editor mid-import, which crashed in StaticMeshBuild). Ignore nested ticks.
    if _st["busy"]:
        return
    _st["ticks"] += 1
    _st["busy"] = True
    if _st["ticks"] in (1, 60, 120, 300):
        log("tick %d, phase %d, %.0f s" % (_st["ticks"], _st["phase"], time.time() - _st["t0"]))
    try:
        if _st["phase"] == 0:
            # wait for the editor to finish starting (the level editor's mode manager is created a few frames in;
            # importing before that crashed, 2026-11-30) and for the terrain collision to answer
            if _st["ticks"] < 120 or time.time() - _st["t0"] < 30 or (not _camp_ready() and _st["ticks"] < 900):
                _st["busy"] = False
                return
            _st["before"] = _probe()
            log("probed %d settlement actors before (tick %d)" % (len(_st["before"]), _st["ticks"]))
            _st["phase"] = 1
            _st["busy"] = False
            return
        if _st["phase"] == 1:
            # a few tiles per editor frame: importing all 145 in one frame ended in a D3D12 device removal after ~50
            # tiles twice (2026-11-30), so let the RHI finish frames in between
            import import_island as ii
            if import_tiles(ii, limit=4) is None:
                _st["busy"] = False
                return
            _import()
            _st["phase"], _st["ticks"] = 2, 0
            _st["busy"] = False
            return
        if _st["ticks"] < 60 or (not _camp_ready() and _st["ticks"] < 900):
            _st["busy"] = False
            return
        after = _probe()
        moved = []
        for lbl, z0 in _st["before"].items():
            z1 = after.get(lbl)
            if z0 is not None and z1 is not None:
                moved.append((abs(z1 - z0), lbl, z1 - z0))
        moved.sort(reverse=True)
        log("ground under %d settlement actors: max move %.1f cm; >5 cm: %d" % (len(moved), moved[0][0] if moved else 0,
                                                                                  sum(1 for m in moved if m[0] > 5)))
        for _, lbl, d in moved[:12]:
            log("  %s %+.1f cm" % (lbl, d))
        log("done")
    except Exception:
        unreal.log_error("[reimport_island_v2] " + traceback.format_exc())
    _finish()


def build():
    """Full editor via the runner: returns "deferred" and finishes on editor ticks (terrain collision lags the map load)."""
    log("build: loading the level")
    les.load_level("/Game/Maps/VerticalSlice")
    _st["t0"] = time.time()
    log("build: waiting for editor start-up and terrain collision")
    _st["handle"] = unreal.register_slate_post_tick_callback(_tick)
    return "deferred"
