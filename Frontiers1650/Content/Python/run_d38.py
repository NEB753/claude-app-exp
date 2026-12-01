"""
d38b0e5 on the PC, one editor run (2026-11-30). run() (deferred: place_props waits for the terrain collision).
  1. import_buildings.import_one for SM_Bld_MeetingHouse (+ _Door), FieldBarn, BoatShed, CookTripod (all LODs), on
     MI_Buildings_Atlas (make_mi re-imports T_Buildings_D / _N).
  2. every SM_Bld_* mesh checked: any slot not on MI_Buildings_Atlas is put back on it (the tent keeps
     MI_Canvas_Atlas: the same atlas and parameters, two-sided for the canvas).
  3. import_guns.build() (now also SM_Prop_Billet, a 45 cm split billet; saves the level).
  4. place_props.build() so the woodpiles use the billet; level saved.
"""
import traceback

import unreal

EAL = unreal.EditorAssetLibrary


def log(m):
    unreal.log("[run_d38] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:  # noqa: BLE001
        unreal.log_error("[run_d38] %s FAILED\n%s" % (name, traceback.format_exc()))


def buildings():
    import import_buildings as ib
    mi = ib.make_mi()
    out = []
    for base, lods in (("SM_Bld_MeetingHouse", 3), ("SM_Bld_MeetingHouse_Door", 2), ("SM_Bld_FieldBarn", 3),
                       ("SM_Bld_BoatShed", 3), ("SM_Bld_CookTripod", 3)):
        m = ib.import_one(base, lods, mi)
        out.append("%s %s" % (base, "ok" if m else "FAILED"))
    return ", ".join(out)


def one_atlas():
    mi = EAL.load_asset("/Game/Art/Buildings/MI_Buildings_Atlas")
    fixed, kept = [], []
    for p in EAL.list_assets("/Game/Art/Buildings", recursive=True, include_folder=False):
        n = p.split("/")[-1].split(".")[0]
        if not n.startswith("SM_Bld_"):
            continue
        mesh = EAL.load_asset(p)
        if not isinstance(mesh, unreal.StaticMesh):
            continue
        changed = False
        for i, sm in enumerate(mesh.static_materials):
            cur = sm.material_interface.get_name() if sm.material_interface else None
            if cur == "MI_Buildings_Atlas":
                continue
            if n == "SM_Bld_Tent" and cur == "MI_Canvas_Atlas":
                kept.append(n)
                continue
            mesh.set_material(i, mi)
            fixed.append("%s[%d] %s" % (n, i, cur))
            changed = True
        if changed:
            EAL.save_loaded_asset(mesh)
    return "re-pointed %s; kept canvas on %s" % (fixed or "none", kept)


def guns():
    import import_guns
    import_guns.build()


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
    step("buildings", buildings)
    step("one atlas", one_atlas)
    step("import_guns", guns)
    _st["handle"] = unreal.register_slate_post_tick_callback(_tick)
    return "deferred"
