"""
Update 2, editor pass 1 (2026-11-30). Full editor, island open. build(). Each step logged OK / FAILED.
  1. make_fire_fx.build()            flame card + hearth decal materials, earthen hearth replaces the cobble ring
  2. tree bark atlas re-import       T_TreeBark_D / _N (smooth + whiteoak strips darkened), settings kept
  3. marsh anti-tiling               MF_AntiTile on the brown_mud_02 (marsh) layer of the island terrain material
  4. marsh cull distance             FT_Spartina / FT_Needlerush cull pushed from 45-60 m to 55-80 m
  5. rebuild every instance field    picks up the widened shrub scales and the denser marsh CSVs; writes the caches
"""
import os
import traceback

import unreal

EAL = unreal.EditorAssetLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
KEEP = ("srgb", "compression_settings", "lod_group", "max_texture_size", "flip_green_channel", "address_x", "address_y",
        "mip_gen_settings", "never_stream", "compression_quality", "filter", "virtual_texture_streaming", "downscale")


def log(m):
    unreal.log("[update2_pass] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:
        unreal.log_error("[update2_pass] %s FAILED\n%s" % (name, traceback.format_exc()))


def reimport_bark():
    out = []
    for name in ("T_TreeBark_D", "T_TreeBark_N"):
        found = [p for p in EAL.list_assets("/Game/Art", recursive=True, include_folder=False) if p.split("/")[-1].split(".")[0] == name]
        if not found:
            out.append("%s not found" % name)
            continue
        path = found[0].split(".")[0]
        old = EAL.load_asset(path)
        saved = {}
        for k in KEEP:
            try:
                saved[k] = old.get_editor_property(k)
            except Exception:  # noqa: BLE001
                pass
        t = unreal.AssetImportTask()
        t.filename = os.path.join(PROJECT, "SourceArt", "Trees", "Textures", name + ".png")
        t.destination_path = path.rsplit("/", 1)[0]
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
        out.append("%s at %s (%d settings kept)" % (name, path, len(saved)))
    return "; ".join(out)


def marsh_antitile():
    import update1_pass3 as p3
    p3.LAYERS = ("brown_mud_02",)
    mat = EAL.load_asset(p3.MAT)
    # update1_pass3 skips a material that already has an MF_AntiTile call; this pass adds one more layer, so call the
    # wiring body directly with that guard bypassed
    orig = p3._walk

    def walk_no_guard(m):
        return [e for e in orig(m) if not isinstance(e, unreal.MaterialExpressionMaterialFunctionCall)] + \
               [e for e in orig(m) if isinstance(e, unreal.MaterialExpressionMaterialFunctionCall)]
    nodes = orig(mat)
    calls = [e for e in nodes if isinstance(e, unreal.MaterialExpressionMaterialFunctionCall)]
    # temporarily hide the existing calls from the guard
    p3._walk = lambda m: [e for e in orig(m) if not isinstance(e, unreal.MaterialExpressionMaterialFunctionCall)]
    try:
        r = p3.antitile_terrain()
    finally:
        p3._walk = orig
    return "%s (existing anti-tile calls: %d)" % (r, len(calls))


def marsh_cull():
    out = []
    for n in ("Spartina", "Needlerush"):
        ft = EAL.load_asset("/Game/Foliage/Types/FT_%s" % n)
        if not ft:
            out.append("FT_%s missing" % n)
            continue
        cd = ft.get_editor_property("cull_distance")
        old = (cd.get_editor_property("min"), cd.get_editor_property("max"))
        cd.set_editor_property("min", 5500)
        cd.set_editor_property("max", 8000)
        ft.set_editor_property("cull_distance", cd)
        EAL.save_loaded_asset(ft)
        out.append("FT_%s cull %s -> (5500, 8000)" % (n, old))
    return "; ".join(out)


def rebuild_fields():
    out = []
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField):
            out.append("%s %d" % (a.get_actor_label(), a.rebuild()))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return ", ".join(out)


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    import make_fire_fx
    step("fire fx + hearth", make_fire_fx.build)
    step("bark re-import", reimport_bark)
    step("marsh anti-tile", marsh_antitile)
    step("marsh cull", marsh_cull)
    step("rebuild fields", rebuild_fields)
    log("done")


def marsh_antitile_dr_only():
    """The marsh layer (brown_mud_02) has no NH sample (its height is a constant in HeightBlend): wire MF_AntiTile for
    the albedo only. The function's NH input gets the same texture (its NH output is unused, so it compiles away)."""
    import update1_pass3 as p3
    MEL = unreal.MaterialEditingLibrary
    func = EAL.load_asset("/Game/Materials/Functions/MF_AntiTile")
    mat = EAL.load_asset(p3.MAT)
    nodes = p3._walk(mat)
    dr = [e for e in nodes if isinstance(e, unreal.MaterialExpressionTextureSample) and e.get_editor_property("texture")
          and e.get_editor_property("texture").get_name() == "T_brown_mud_02_DR"
          and isinstance(MEL.get_inputs_for_material_expression(mat, e)[0], unreal.MaterialExpressionFeatureLevelSwitch)]
    if len(dr) != 1:
        return "marsh DR samples found: %d; nothing done" % len(dr)
    dr = dr[0]
    uv = MEL.get_inputs_for_material_expression(mat, dr)[0]
    call = MEL.create_material_expression(mat, unreal.MaterialExpressionMaterialFunctionCall, -2600, 900)
    call.set_editor_property("material_function", func)
    t = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureObject, -2900, 900)
    t.set_editor_property("texture", dr.get_editor_property("texture"))
    t.set_editor_property("sampler_type", dr.get_editor_property("sampler_type"))
    MEL.connect_material_expressions(t, "", call, "DR")
    MEL.connect_material_expressions(t, "", call, "NH")
    MEL.connect_material_expressions(uv, "", call, "UV")
    moved = []
    for u, inp, out in p3._users(mat, nodes, dr):
        MEL.connect_material_expressions(call, "DR", u, inp)
        moved.append("%s.%s(%s)" % (u.get_name(), inp, out))
    MEL.delete_material_expression(mat, dr)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return "brown_mud_02 DR -> MF_AntiTile -> %s" % moved


def build2():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    step("marsh anti-tile (DR only)", marsh_antitile_dr_only)
    m = EAL.load_asset("/Game/FX/M_HearthDecal")
    unreal.MaterialEditingLibrary.recompile_material(m)
    log("M_HearthDecal recompiled (blend %s, domain %s)" % (m.get_editor_property("blend_mode"), m.get_editor_property("material_domain")))


def build3():
    """Bark atlas re-import only (second darkening of the oak strips)."""
    step("bark re-import", reimport_bark)
