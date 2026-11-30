"""Part B texture audit, read-only probe (2026-11-30): which textures the terrain layers, house walls and roofs use, at
what resolution and tiling. Logs only; changes nothing."""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary


def log(m):
    unreal.log("[audit_probe] " + m)


def tex_info(t):
    try:
        sx, sy = t.blueprint_get_size_x(), t.blueprint_get_size_y()
    except Exception:  # noqa: BLE001
        sx = sy = -1
    out = []
    for k in ("max_texture_size", "lod_group", "compression_settings", "srgb", "lod_bias", "never_stream"):
        try:
            out.append("%s=%s" % (k, t.get_editor_property(k)))
        except Exception:  # noqa: BLE001
            pass
    return "%s %dx%d %s" % (t.get_path_name().split(".")[0], sx, sy, " ".join(out))


def material_textures(m):
    texs = []
    if isinstance(m, unreal.MaterialInstance):
        base = m.get_base_material()
        for pn in MEL.get_texture_parameter_names(base):
            v = MEL.get_material_instance_texture_parameter_value(m, pn)
            if v:
                texs.append(v)
        for pn in MEL.get_scalar_parameter_names(base):
            log("  %s scalar %s = %s" % (m.get_name(), pn, MEL.get_material_instance_scalar_parameter_value(m, pn)))
        try:
            texs += list(MEL.get_used_textures(base))
        except Exception:  # noqa: BLE001
            pass
    else:
        texs = list(MEL.get_used_textures(m))
    seen, out = set(), []
    for t in texs:
        if t.get_path_name() not in seen:
            seen.add(t.get_path_name())
            out.append(t)
    return out


def build():
    for p in ("/Game/Materials/Island/MI_Terrain_Island", "/Game/Materials/Island/M_Terrain_VertexBlend"):
        m = EAL.load_asset(p)
        log("material %s parent %s" % (p, m.get_base_material().get_path_name() if isinstance(m, unreal.MaterialInstance) else "-"))
        for t in material_textures(m):
            log("  tex " + tex_info(t))
    for name in ("SM_Bld_GovernorsHouse", "SM_Bld_SmallHouse", "SM_Bld_Storehouse"):
        found = [p for p in EAL.list_assets("/Game/Art", recursive=True, include_folder=False) if p.split("/")[-1].split(".")[0] == name]
        if not found:
            log("%s not found" % name)
            continue
        mesh = EAL.load_asset(found[0])
        b = mesh.get_bounding_box()
        log("mesh %s bounds %s .. %s, %d material slots" % (name, b.min, b.max, len(mesh.static_materials)))
        for i, sm in enumerate(mesh.static_materials):
            mi = sm.material_interface
            log(" slot %d %s -> %s" % (i, sm.material_slot_name, mi.get_path_name() if mi else None))
            if mi:
                for t in material_textures(mi):
                    log("   tex " + tex_info(t))
    world_probe()
    log("done")


def world_probe():
    """Level actors: Prop_* object name -> label + mesh (to read f1650.Pickups.Report by name); house transforms."""
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl.startswith("Prop_") or lbl in ("GovernorsHouse", "SmallHouse", "Storehouse", "Campfire", "CookTripod") or lbl.startswith("Stl_"):
            smc = a.get_component_by_class(unreal.StaticMeshComponent)
            m = smc.get_editor_property("static_mesh") if smc else None
            log("actor %s label %s mesh %s at %s rot %s" % (a.get_name(), lbl, m.get_name() if m else None,
                                                         a.get_actor_location(), a.get_actor_rotation()))


def build_world():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    build()
