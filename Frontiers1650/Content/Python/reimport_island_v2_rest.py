"""
The rest of reimport_island_v2 once all tiles are in (2026-11-30). On the PC the GPU drops out after ~55 imports in one
editor process, and passes that re-load all 162 tiles died early in the creek step; so this runs only the remaining
steps, meant for an editor started with -nullrhi (mesh imports and saves need no GPU). run() is deferred: it waits for the
terrain collision, then
  creek, litter, outer, shore, Island_Vegetation rebuild, save;
  build_settlement (_layout: buildings, fire into the hearth, tents on the new ground), place_props,
  import_guns.build() (d85724b stocks), cache_instances.build(), save.
Each step is logged OK / FAILED; one failing step does not stop the rest.
"""
import traceback

import unreal

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def log(m):
    unreal.log("[island_rest] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:  # noqa: BLE001
        unreal.log_error("[island_rest] %s FAILED\n%s" % (name, traceback.format_exc()))


def _veg():
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            return "%d instances, %d sets" % (a.rebuild(), len(a.get_editor_property("sets")))
    return "no Island_Vegetation"


def _settlement():
    import build_settlement as bs
    bs.fix_material_usage()
    bs._layout()


def _fields_count():
    out = []
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField):
            n = 0
            for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
                n += c.get_instance_count()
            out.append("%s %d" % (a.get_actor_label(), n))
    return ", ".join(out)


def w_creek():
    import import_creek
    step("creek", import_creek.build)
    les.save_current_level()


def w_litter_outer():
    import import_litter
    step("litter", import_litter.build)
    import import_outer
    step("outer", import_outer.build)
    les.save_current_level()


def w_shore():
    import import_shore
    step("shore", import_shore.build)
    les.save_current_level()


def w_final():
    step("Island_Vegetation rebuild", _veg)
    les.save_current_level()
    step("build_settlement", _settlement)
    import place_props
    step("place_props", place_props.build)
    import import_guns
    step("import_guns", import_guns.build)
    import cache_instances
    step("cache_instances", cache_instances.build)
    step("field totals", _fields_count)
    les.save_current_level()
    log("done")


_WORK = {"fn": None}


def work():
    import import_creek
    step("creek", import_creek.build)
    import import_litter
    step("litter", import_litter.build)
    import import_outer
    step("outer", import_outer.build)
    import import_shore
    step("shore", import_shore.build)
    step("Island_Vegetation rebuild", _veg)
    les.save_current_level()
    log("island steps saved")
    step("build_settlement", _settlement)
    import place_props
    step("place_props", place_props.build)
    import import_guns
    step("import_guns", import_guns.build)
    import cache_instances
    step("cache_instances", cache_instances.build)
    step("field totals", _fields_count)
    les.save_current_level()
    log("done")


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
    log("terrain collision ready after %d ticks" % _st["ticks"])
    try:
        (_WORK["fn"] or work)()
    except Exception:  # noqa: BLE001
        unreal.log_error("[island_rest] " + traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(_st["handle"])
    unreal.SystemLibrary.quit_editor()


def run():
    les.load_level("/Game/Maps/VerticalSlice")
    _st["handle"] = unreal.register_slate_post_tick_callback(_tick)
    return "deferred"


def _go(fn):
    _WORK["fn"] = fn
    return run()


def run_creek():
    return _go(w_creek)


def run_litter_outer():
    return _go(w_litter_outer)


def run_shore():
    return _go(w_shore)


def run_final():
    return _go(w_final)
