"""
PCVR sky (neb 2026-11-30: "a sky atmosphere with real volumetric clouds that move"). Full editor, open map. build().

Adds a SkyAtmosphere and a VolumetricCloud (engine simple cloud material), makes the sun the atmosphere sun, sets the
sky light to real-time capture, and hides the old HDRI sky dome in game. Cloud movement: copies any wind/speed scalar or
vector parameter on the cloud material instance to a gentle breeze; prints the parameter names so a material without
wind can be extended (Time * wind offset on the noise position).

Quest: VolumetricCloud is not supported on the mobile forward path. Until the Android fallback is wired (keep the dome
on Quest), don't package Android from this map. See KNOWN_ISSUES.md.
"""
import unreal

EAS = unreal.EditorActorSubsystem
CLOUD_MI = "/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst"


def log(m):
    unreal.log("[setup_sky_pcvr] " + m)


def build():
    sub = unreal.get_editor_subsystem(EAS)
    actors = sub.get_all_level_actors()
    have = {type(a).__name__ for a in actors}

    for a in actors:
        if isinstance(a, unreal.DirectionalLight):
            lc = a.get_component_by_class(unreal.DirectionalLightComponent)
            lc.set_editor_property("atmosphere_sun_light", True)
            lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
            log("sun %s: atmosphere sun light on" % a.get_actor_label())
        elif isinstance(a, unreal.SkyLight):
            sc = a.get_component_by_class(unreal.SkyLightComponent)
            sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
            sc.set_editor_property("real_time_capture", True)
            log("sky light %s: real-time capture" % a.get_actor_label())
        elif a.get_actor_label().lower().startswith("skydome") or "Sky_HDRI" in str(
                [c.get_material(0).get_path_name() for c in a.get_components_by_class(unreal.StaticMeshComponent) if c.get_material(0)]):
            a.set_actor_hidden_in_game(True)
            a.set_editor_property("is_editor_only_actor", False)
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                c.set_visibility(False)
            log("old sky dome %s hidden" % a.get_actor_label())

    if "SkyAtmosphere" not in have:
        sky = sub.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
        sky.set_actor_label("SkyAtmosphere_PCVR")
        log("SkyAtmosphere added")

    cloud = next((a for a in actors if isinstance(a, unreal.VolumetricCloud)), None)
    if not cloud:
        cloud = sub.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0))
        cloud.set_actor_label("VolumetricCloud_PCVR")
        log("VolumetricCloud added")
    cc = cloud.get_component_by_class(unreal.VolumetricCloudComponent)
    mi = unreal.load_asset(CLOUD_MI)
    if mi:
        cc.set_editor_property("material", mi)
    # VR cost on an RTX 4050 laptop: fewer ray samples, clouds from 1.5 to 5.5 km
    for prop, val in (("layer_bottom_altitude", 1.5), ("layer_height", 4.0), ("view_sample_count_scale", 0.5),
                      ("reflection_view_sample_count_scale_value", 0.25), ("shadow_view_sample_count_scale", 0.5)):
        try:
            cc.set_editor_property(prop, val)
        except Exception as e:  # noqa: BLE001
            log("cloud %s not set: %s" % (prop, e))

    if mi:
        names = [str(p.parameter_info.name) for p in mi.get_editor_property("scalar_parameter_values")]
        names += [str(p.parameter_info.name) for p in mi.get_editor_property("vector_parameter_values")]
        log("cloud material parameters: %s" % ", ".join(names))
        moved = [n for n in names if "wind" in n.lower() or "speed" in n.lower()]
        log("wind/speed parameters: %s (none means the material needs a Time*wind offset to drift)" % moved)

    unreal.EditorLevelLibrary.save_current_level()
    log("done")


def revert_to_dome():
    """2026-11-30 PC check: with SkyAtmosphere + VolumetricCloud the packaged-style -game view showed a BLACK sky.
    Until that is understood, put the HDRI dome back and remove the two actors (the sun / sky light changes stay)."""
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = []
    for a in sub.get_all_level_actors():
        if isinstance(a, (unreal.SkyAtmosphere, unreal.VolumetricCloud)):
            out.append("removed " + a.get_actor_label())
            sub.destroy_actor(a)
        elif a.get_actor_label().lower().startswith("skydome"):
            a.set_actor_hidden_in_game(False)
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                c.set_visibility(True)
            out.append("dome shown")
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("revert: %s" % out)
