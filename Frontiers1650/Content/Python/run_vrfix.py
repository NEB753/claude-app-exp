"""
PCVR fixes, one editor run (2026-11-30). run() (deferred: place_props waits for the terrain collision).
  import_guns.build() (wheellock pistol + BP_Firearm_Wheellock, stock material overrides cleared),
  import_neb_props.build(place=False) (23 props from neb's sheet on M_NebAtlas), then place_props.build(); save.
"""
import traceback

import unreal

EAL = unreal.EditorAssetLibrary


def log(m):
    unreal.log("[run_vrfix] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:  # noqa: BLE001
        unreal.log_error("[run_vrfix] %s FAILED %s" % (name, traceback.format_exc()))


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
    early()
    import place_props
    step("place_props", place_props.build)
    step("props near the spawn", near_spawn)
    step("ambience", ambience)
    step("blank meshes", blank_meshes)
    step("sky / grass probe", sky_grass_probe)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("done")
    unreal.unregister_slate_post_tick_callback(_st["handle"])
    unreal.SystemLibrary.quit_editor()


def ambience():
    import setup_ambience
    setup_ambience.main()
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return "%d FrontiersAmbience actor(s) in the level" % len([a for a in sub.get_all_level_actors() if isinstance(a, unreal.FrontiersAmbience)])


def wind():
    """Trees/grass sway from MPC_Wind (WindStrength x vertex colour). Make sure the global strength isn't 0."""
    mpc = unreal.EditorAssetLibrary.load_asset("/Game/Materials/Foliage/MPC_Wind")
    out = []
    sc = list(mpc.get_editor_property("scalar_parameters"))
    for i, p in enumerate(sc):
        out.append("%s=%s" % (p.get_editor_property("parameter_name"), p.get_editor_property("default_value")))
        if str(p.get_editor_property("parameter_name")) == "WindStrength" and p.get_editor_property("default_value") < 0.8:
            p.set_editor_property("default_value", 1.0)
            sc[i] = p
            out.append("WindStrength -> 1.0")
    mpc.set_editor_property("scalar_parameters", sc)
    unreal.EditorAssetLibrary.save_loaded_asset(mpc)
    return ", ".join(out)


def two_sided_atlas():
    """neb saw flipped / missing faces on the well and some atlas props: render M_NebAtlas two-sided."""
    m = unreal.EditorAssetLibrary.load_asset("/Game/Art/Weapons/M_NebAtlas")
    if not m:
        return "M_NebAtlas missing"
    m.set_editor_property("two_sided", True)
    unreal.MaterialEditingLibrary.recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return "M_NebAtlas two-sided"


def blank_meshes():
    """Level actors still showing Engine basic shapes / placeholders (neb: 'blank meshes')."""
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = []
    for a in sub.get_all_level_actors():
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            m = c.get_editor_property("static_mesh")
            if m and ("/Engine/BasicShapes" in m.get_path_name() or "/Engine/EngineMeshes" in m.get_path_name()) and c.is_visible():
                out.append("%s.%s=%s" % (a.get_actor_label(), c.get_name(), m.get_name()))
        if "Placeholder" in a.get_class().get_name():
            out.append("%s (%s)" % (a.get_actor_label(), a.get_class().get_name()))
    return "%d: %s" % (len(out), out[:80])


def sky_grass_probe():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = []
    for a in sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if "Sky" in lbl or "Cloud" in lbl:
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                mat = c.get_material(0)
                out.append("%s mat %s" % (lbl, mat.get_path_name() if mat else None))
    for p in ("/Game/Art/PBR/T_sparse_grass_DR",):
        t = unreal.EditorAssetLibrary.load_asset(p)
        if t:
            out.append("%s lod_group %s mip %s lod_bias %s" % (p, t.get_editor_property("lod_group"), t.get_editor_property("mip_gen_settings"), t.get_editor_property("lod_bias")))
    return "; ".join(out)


def near_spawn():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ps = [a for a in sub.get_all_level_actors() if isinstance(a, unreal.PlayerStart)]
    if not ps:
        return "no PlayerStart"
    c = ps[0].get_actor_location()
    out = []
    for a in sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if not lbl.startswith("Prop_"):
            continue
        p = a.get_actor_location()
        d = ((p.x - c.x) ** 2 + (p.y - c.y) ** 2) ** 0.5
        if d < 1200:
            smc = a.get_component_by_class(unreal.StaticMeshComponent)
            m = smc.get_editor_property("static_mesh") if smc else None
            out.append((round(d), lbl, m.get_name() if m else None))
    out.sort()
    return "PlayerStart %s; within 12 m: %s" % (c, out)


def early():
    import make_input_assets
    step("input assets", make_input_assets.build)
    step("wind", wind)
    import import_guns
    step("import_guns (d24ff29 faces fixed)", import_guns.build)
    import import_neb_props
    step("import_neb_props", lambda: len(import_neb_props.build(place=False)))
    import setup_hands_poly1
    step("PolyOne hands", setup_hands_poly1.build)


def run():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    _st["handle"] = unreal.register_slate_post_tick_callback(_tick)
    return "deferred"
