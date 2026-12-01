"""
0.3.37 editor pass (from pass34): input assets (Y = screenshot), sky atmosphere + volumetric clouds, drill board, scale audit.
0.3.34 editor pass after neb's second PCVR test (2026-11-30). run() (deferred: work starts after editor start-up).
  input assets again (unique OpenXR descriptions), PolyOne hands re-set (roll fix + skin tint), and the old slice
  placeholders that showed as blue-grey posts by the spawn: ChoppableTree_* (Engine cylinders; the island's own trees
  are the choppable ones now) and Palisade_Outline (the real palisade ring replaced it) removed; target posts and the
  firing line get the fence-post / split-rail meshes from neb's prop set.
"""
import traceback

import unreal

EAL = unreal.EditorAssetLibrary
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log("[pass37] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:  # noqa: BLE001
        unreal.log_error("[pass37] %s FAILED %s" % (name, traceback.format_exc()))


def placeholders():
    post = EAL.load_asset("/Game/Art/Props/Neb/SM_Prop_FencePostRail")
    rail = EAL.load_asset("/Game/Art/Props/Neb/SM_Prop_FenceSplitRail")
    removed, swapped = [], []
    for a in sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl.startswith("ChoppableTree_") or lbl == "Palisade_Outline":
            sub.destroy_actor(a)
            removed.append(lbl)
            continue
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            m = c.get_editor_property("static_mesh")
            if not m or "/Engine/BasicShapes" not in m.get_path_name():
                continue
            if lbl.startswith("Target_") and c.get_name() == "Post" and post:
                c.set_static_mesh(post)
                c.set_relative_scale3d(unreal.Vector(1, 1, 1))
                swapped.append("%s.Post" % lbl)
            elif lbl == "Range_FiringLine" and rail:
                c.set_static_mesh(rail)
                c.set_relative_scale3d(unreal.Vector(1, 1, 1))
                swapped.append(lbl)
    return "removed %s; swapped %s" % (removed, swapped)


def work():
    import make_input_assets
    step("input assets", make_input_assets.build)
    import setup_sky_pcvr
    step("sky", setup_sky_pcvr.build)
    import setup_drill_board
    step("drill board", setup_drill_board.build)
    import scale_audit
    step("scale audit", lambda: scale_audit.build(fix=True))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)   # content only; the level is saved above
    log("done")


_st = {"handle": None, "ticks": 0, "busy": False}


def _tick(dt):
    if _st["busy"]:
        return
    _st["ticks"] += 1
    if _st["ticks"] < 120:
        return
    _st["busy"] = True
    try:
        work()
    except Exception:  # noqa: BLE001
        unreal.log_error("[pass37] " + traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(_st["handle"])
    unreal.SystemLibrary.quit_editor()


def run():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    _st["handle"] = unreal.register_slate_post_tick_callback(_tick)
    return "deferred"
