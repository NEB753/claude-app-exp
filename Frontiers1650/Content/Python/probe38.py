"""0.3.38 read-only probe: props near the wharf, exposure / sun settings, the ground material and textures at the camp."""
import unreal

EAL = unreal.EditorAssetLibrary
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log("[probe38] " + m)


def run():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    acts = sub.get_all_level_actors()
    wharf = next((a for a in acts if a.get_actor_label() == "Stl_Wharf"), None)
    if wharf:
        c = wharf.get_actor_location()
        for a in acts:
            p = a.get_actor_location()
            if ((p.x - c.x) ** 2 + (p.y - c.y) ** 2) ** 0.5 < 3000 and a != wharf:
                smc = a.get_component_by_class(unreal.StaticMeshComponent)
                m = smc.get_editor_property("static_mesh") if smc else None
                if not m:
                    continue
                o, e = a.get_actor_bounds(False)
                log("near wharf: %s mesh %s size %.0fx%.0fx%.0f cm scale %s" % (a.get_actor_label(), m.get_name(), e.x * 2, e.y * 2, e.z * 2, a.get_actor_scale3d()))
    for a in acts:
        if isinstance(a, unreal.PostProcessVolume):
            s = a.get_editor_property("settings")
            log("PPV %s unbound %s: exposure method %s (override %s), min/max EV100 %s/%s (override %s/%s), bias %s (override %s)" % (
                a.get_actor_label(), a.get_editor_property("unbound"), s.auto_exposure_method, s.override_auto_exposure_method,
                s.auto_exposure_min_brightness, s.auto_exposure_max_brightness, s.override_auto_exposure_min_brightness,
                s.override_auto_exposure_max_brightness, s.auto_exposure_bias, s.override_auto_exposure_bias))
        elif isinstance(a, unreal.DirectionalLight):
            lc = a.get_component_by_class(unreal.DirectionalLightComponent)
            log("sun %s intensity %s lux, rotation %s" % (a.get_actor_label(), lc.get_editor_property("intensity"), a.get_actor_rotation()))
        elif isinstance(a, unreal.SkyLight):
            sc = a.get_component_by_class(unreal.SkyLightComponent)
            log("sky light intensity %s source %s realtime %s" % (sc.get_editor_property("intensity"), sc.get_editor_property("source_type"), sc.get_editor_property("real_time_capture")))
    for p in ("/Game/Art/PBR/T_sparse_grass_DR", "/Game/Art/PBR/T_forest_leaves_04_DR", "/Game/Art/PBR/T_mud_forest_DR"):
        t = EAL.load_asset(p)
        if t:
            log("%s lod_bias %s max %s filter %s mip %s group %s" % (p, t.get_editor_property("lod_bias"), t.get_editor_property("max_texture_size"),
                                                         t.get_editor_property("filter"), t.get_editor_property("mip_gen_settings"), t.get_editor_property("lod_group")))
    mi = EAL.load_asset("/Game/Materials/Island/MI_Terrain_Island")
    if mi:
        for n in ("TileMeters", "DetailNormalStrength", "DetailFadeStart", "DetailFadeLength", "Breakup", "BreakupAmount"):
            try:
                log("terrain %s = %s" % (n, unreal.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mi, n)))
            except Exception as e:  # noqa: BLE001
                log("terrain %s: %s" % (n, e))
    log("done")
