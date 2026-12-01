"""
Fixes for neb's 2026-11-30 12:06 screenshot, in one editor pass (full editor). run() is deferred: it waits for the
terrain collision.
  1. Fire into the pit. The Campfire goes to Stl_CookTripod's X/Y (the tripod mesh carries the stone ring and the
     ash bed). Z = the ground there; the trace ignores the tripod, the fire and pickups. Leftover FirePit_* actors
     are deleted.
  2. Tent canvas (one tent face was pure black). /Game/Art/Buildings/M_Canvas is a copy of the building atlas
     material: two-sided, Two Sided Foliage shading, subsurface colour (0.35, 0.32, 0.26) so daylight comes through
     the linen. MI_Canvas_Atlas (same parameters) goes on SM_Bld_Tent and any other tent / sail / awning mesh.
  3. House textures. T_Buildings_D / _N are re-imported with their settings kept (make_nebplanks_strip.py: wall
     boards from neb's atlas, a warmer shake roof).
  4. place_props.build() with the b856a04 rules: nothing on the hearth, billets in woodpiles. Saves the level.
"""
import math
import os
import traceback

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
KEEP = ("srgb", "compression_settings", "lod_group", "max_texture_size", "flip_green_channel", "address_x", "address_y",
        "mip_gen_settings", "never_stream", "compression_quality", "filter", "virtual_texture_streaming", "downscale")


def log(m):
    unreal.log("[fix_neb_shot] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:  # noqa: BLE001
        unreal.log_error("[fix_neb_shot] %s FAILED\n%s" % (name, traceback.format_exc()))


def fire_into_hearth():
    acts = {a.get_actor_label(): a for a in actor_sub.get_all_level_actors()}
    tri, fire = acts.get("Stl_CookTripod"), acts.get("Campfire")
    if not tri or not fire:
        return "tripod %s, fire %s: nothing done" % (bool(tri), bool(fire))
    c = tri.get_actor_location()
    ignore = [tri, fire] + [a for a in acts.values() if isinstance(a, unreal.FrontiersPickup)]
    ignore += [a for a in acts.values() if a.get_actor_label() in ("SkyDome", "SkySphere")]
    world = unreal.EditorLevelLibrary.get_editor_world()
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(c.x, c.y, c.z + 200), unreal.Vector(c.x, c.y, c.z - 500),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore,
                                                 unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    gz = t[4].z if t and t[0] else c.z
    old = fire.get_actor_location()
    fire.set_actor_location(unreal.Vector(c.x, c.y, gz), False, False)
    if hasattr(fire, "rerun_construction_scripts"):
        fire.rerun_construction_scripts()
    gone = 0
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label().startswith("FirePit_"):
            actor_sub.destroy_actor(a)
            gone += 1
    return "Campfire moved %.0f cm into the tripod's hearth, ground Z %.1f (hit %s); %d FirePit_* actors deleted" % (
        math.hypot(old.x - c.x, old.y - c.y), gz, bool(t and t[0]), gone)


def canvas_material():
    mi = EAL.load_asset("/Game/Art/Buildings/MI_Buildings_Atlas")
    parent = mi.get_editor_property("parent")
    base_path = parent.get_path_name().split(".")[0]
    mpath, ipath = "/Game/Art/Buildings/M_Canvas", "/Game/Art/Buildings/MI_Canvas_Atlas"
    if not EAL.does_asset_exist(mpath):
        EAL.duplicate_asset(base_path, mpath)
    m = EAL.load_asset(mpath)
    m.set_editor_property("two_sided", True)
    sm = [getattr(unreal.MaterialShadingModel, n) for n in dir(unreal.MaterialShadingModel) if "FOLIAGE" in n.upper()]
    m.set_editor_property("shading_model", sm[0])   # MSM_TWO_SIDED_FOLIAGE (the Python name varies by version)
    sss = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 900)
    sss.set_editor_property("constant", unreal.LinearColor(0.35, 0.32, 0.26, 1.0))
    MEL.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    if not EAL.does_asset_exist(ipath):
        EAL.duplicate_asset("/Game/Art/Buildings/MI_Buildings_Atlas", ipath)
    ci = EAL.load_asset(ipath)
    MEL.set_material_instance_parent(ci, m)
    EAL.save_loaded_asset(ci)
    done = []
    for p in EAL.list_assets("/Game/Art", recursive=True, include_folder=False):
        n = p.split("/")[-1].split(".")[0]
        if n.startswith("SM_") and any(k in n.lower() for k in ("tent", "sail", "awning", "canvas")):
            mesh = EAL.load_asset(p)
            if not isinstance(mesh, unreal.StaticMesh):
                continue
            for i, sm in enumerate(mesh.static_materials):
                if sm.material_interface and sm.material_interface.get_name() == "MI_Buildings_Atlas":
                    mesh.set_material(i, ci)
                    done.append("%s[%d]" % (n, i))
            EAL.save_loaded_asset(mesh)
    return "M_Canvas (copy of %s), two-sided foliage; on %s" % (base_path, done)


def reimport_atlas():
    out = []
    for name in ("T_Buildings_D", "T_Buildings_N"):
        path = "/Game/Art/Buildings/Textures/" + name
        old = EAL.load_asset(path)
        saved = {}
        for k in KEEP:
            try:
                saved[k] = old.get_editor_property(k)
            except Exception:  # noqa: BLE001
                pass
        t = unreal.AssetImportTask()
        t.filename = os.path.join(PROJECT, "SourceArt", "Buildings", "Textures", name + ".png")
        t.destination_path = "/Game/Art/Buildings/Textures"
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        t.save = False
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        tex = EAL.load_asset(path)
        for k, v in saved.items():
            try:
                tex.set_editor_property(k, v)
            except Exception:  # noqa: BLE001
                pass
        EAL.save_loaded_asset(tex)
        out.append("%s (%d settings kept)" % (name, len(saved)))
    return ", ".join(out)


def props():
    import place_props
    return place_props.build()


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
    step("fire into the hearth", fire_into_hearth)
    step("tent canvas material", canvas_material)
    step("building atlas re-import", reimport_atlas)
    step("place_props", props)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("done")
    unreal.unregister_slate_post_tick_callback(_st["handle"])
    unreal.SystemLibrary.quit_editor()


def run():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    _st["handle"] = unreal.register_slate_post_tick_callback(_tick)
    return "deferred"


def canvas_only():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    step("tent canvas material", canvas_material)
