"""
Update 1 editor pass (2026-11-30). Full editor, island open. build(). Each step is logged OK / FAILED.
  1. setup_ui.build()                 menu fonts, paper leaf, UI sounds
  2. building atlas re-import         T_Buildings_D / _N (riven-shake roof strip) with every texture setting kept
  3. what is at the spawn             actors within 4 m of the PlayerStart, and every actor using an Engine BasicShape
  4. make_antitile.build()            MF_AntiTile + T_MacroNoise (wiring into materials is a separate step)
  5. make_foliage_types.build()       FT_<Name> per instance set, linked (saves the level)
"""
import math
import os
import traceback

import unreal

EAL = unreal.EditorAssetLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
TEX_SRC = os.path.join(PROJECT, "SourceArt", "Buildings", "Textures")
TEX_DST = "/Game/Art/Buildings/Textures"
KEEP = ("srgb", "compression_settings", "lod_group", "max_texture_size", "flip_green_channel", "address_x", "address_y",
        "mip_gen_settings", "never_stream", "compression_quality", "lossy_compression_amount", "filter", "virtual_texture_streaming",
        "adjust_brightness", "adjust_saturation", "adjust_rgb_curve", "downscale")


def log(m):
    unreal.log("[update1_pass] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:
        unreal.log_error("[update1_pass] %s FAILED\n%s" % (name, traceback.format_exc()))


def reimport_atlas():
    done = []
    for name in ("T_Buildings_D", "T_Buildings_N"):
        path = "%s/%s" % (TEX_DST, name)
        old = EAL.load_asset(path)
        saved = {}
        for k in KEEP:
            try:
                saved[k] = old.get_editor_property(k)
            except Exception:  # noqa: BLE001
                pass
        t = unreal.AssetImportTask()
        t.filename = os.path.join(TEX_SRC, name + ".png")
        t.destination_path = TEX_DST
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
        done.append("%s (%d settings restored)" % (name, len(saved)))
    return ", ".join(done)


def at_spawn():
    starts = [a for a in actor_sub.get_all_level_actors() if isinstance(a, unreal.PlayerStart)]
    p = starts[0].get_actor_location() if starts else unreal.Vector(-300, -500, 100)
    near, shapes = [], []
    for a in actor_sub.get_all_level_actors():
        loc = a.get_actor_location()
        d = math.dist((loc.x, loc.y), (p.x, p.y))
        meshes = []
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            m = c.get_editor_property("static_mesh")
            if m:
                meshes.append(m.get_path_name())
        if d < 400 and not isinstance(a, unreal.FrontiersInstanceField):
            near.append("%s [%s] %.0f cm away, meshes %s, folder %s" % (a.get_actor_label(), a.get_class().get_name(), d, meshes,
                                                                     a.get_folder_path()))
        if any(m.startswith("/Engine/BasicShapes/") for m in meshes):
            shapes.append("%s [%s] at (%.0f, %.0f, %.0f) %s" % (a.get_actor_label(), a.get_class().get_name(), loc.x, loc.y, loc.z, meshes))
    for n in near:
        log("near spawn: " + n)
    for s in shapes:
        log("BasicShape user: " + s)
    return "%d near, %d BasicShape users" % (len(near), len(shapes))


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    import setup_ui
    step("setup_ui", setup_ui.build)
    step("atlas re-import", reimport_atlas)
    step("spawn check", at_spawn)
    import make_antitile
    step("make_antitile", make_antitile.build)
    import make_foliage_types
    step("make_foliage_types", make_foliage_types.build)
    log("done")
