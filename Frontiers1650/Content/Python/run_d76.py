"""
d76d842 on the PC, one editor run (2026-11-30). run() (deferred: place_props waits for the terrain collision).
  import_guns.build() (wheellock pistol + BP_Firearm_Wheellock, stock material overrides cleared),
  import_neb_props.build(place=False) (23 props from neb's sheet on M_NebAtlas), then place_props.build(); save.
"""
import traceback

import unreal

EAL = unreal.EditorAssetLibrary


def log(m):
    unreal.log("[run_d76] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:  # noqa: BLE001
        unreal.log_error("[run_d76] %s FAILED %s" % (name, traceback.format_exc()))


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
    import place_props
    step("place_props", place_props.build)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("done")
    unreal.unregister_slate_post_tick_callback(_st["handle"])
    unreal.SystemLibrary.quit_editor()


def run():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    import import_guns
    step("import_guns", import_guns.build)
    import import_neb_props
    step("import_neb_props", lambda: len(import_neb_props.build(place=False)))
    _st["handle"] = unreal.register_slate_post_tick_callback(_tick)
    return "deferred"
