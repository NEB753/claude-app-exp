"""
Frontiers: 1650 - switch /Game/Maps/VerticalSlice to fully dynamic lighting (neb, 2026-11-29: "we can use dynamic
lighting and movable lights, no need for static"). Full editor.

- Sun: movable directional light (ready for a day/night cycle), CSM 2 cascades to 35 m. Only trees and props inside
  that range land in the shadow pass; shrubs, ground cover and far meshes never cast.
- Sky light: movable, real-time capture off, recaptured here (recapture again whenever the sun changes).
- No precomputed lighting: World Settings force it off, the LightmassImportanceVolume and the canopy shadow proxy go.
- Vegetation instances: static mobility (cheaper draw caching), trees cast dynamic shadows, everything else none.
- Forest shade: without baked canopy shadows the forest floor would read fully sunlit, so M_Terrain_VertexBlend
  darkens the forest-floor layer (vertex colour B) by ForestShade. One multiply, no texture.
Mobile settings it relies on (Config/DefaultEngine.ini): r.Mobile.AllowMovableDirectionalLights=True,
r.Mobile.EnableStaticAndCSMShadowReceivers=True; Lumen/Nanite/VSM stay off.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

SHADOW_DISTANCE = 3500.0
CASCADES = 2
FOREST_SHADE = 0.55


def log(m):
    unreal.log("[dynamic_lighting] " + m)


def forest_shade():
    m = EAL.load_asset("/Game/Materials/Island/M_Terrain_VertexBlend")
    base = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    if base and base.get_class().get_name() == "MaterialExpressionMultiply" and base.get_editor_property("desc") == "ForestShade":
        log("terrain already has ForestShade")
        return
    vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -700, -900)
    shade = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, -780)
    shade.set_editor_property("parameter_name", "ForestShade")
    shade.set_editor_property("default_value", FOREST_SHADE)
    shade.set_editor_property("group", "Lighting")
    lerp = MEL.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -450, -850)
    lerp.set_editor_property("const_a", 1.0)
    MEL.connect_material_expressions(shade, "", lerp, "B")
    MEL.connect_material_expressions(vc, "B", lerp, "Alpha")
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, -700)
    mul.set_editor_property("desc", "ForestShade")
    MEL.connect_material_expressions(base, "", mul, "A")
    MEL.connect_material_expressions(lerp, "", mul, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    log("M_Terrain_VertexBlend: forest floor shaded x%.2f (vertex colour B)" % FOREST_SHADE)


def build():
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open VerticalSlice")
    world = unreal.EditorLevelLibrary.get_editor_world()
    ws = world.get_world_settings()
    ws.set_editor_property("force_no_precomputed_lighting", True)

    sky = None
    removed = []
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if isinstance(a, unreal.DirectionalLight):
            lc = a.get_component_by_class(unreal.DirectionalLightComponent)
            lc.set_mobility(unreal.ComponentMobility.MOVABLE)
            lc.set_editor_property("dynamic_shadow_distance_movable_light", SHADOW_DISTANCE)
            lc.set_editor_property("dynamic_shadow_cascades", CASCADES)
            lc.set_editor_property("cascade_distribution_exponent", 2.5)
            lc.set_editor_property("cast_shadows", True)
            a.set_actor_label("Sun")
        elif isinstance(a, unreal.SkyLight):
            sky = a.get_component_by_class(unreal.SkyLightComponent)
            sky.set_mobility(unreal.ComponentMobility.MOVABLE)
            sky.set_editor_property("real_time_capture", False)
            sky.set_editor_property("intensity", 1.35)
            a.set_actor_label("SkyLight")
        elif isinstance(a, unreal.LightmassImportanceVolume) or lbl == "Canopy_ShadowProxy":
            removed.append(lbl)
            actor_sub.destroy_actor(a)
        elif isinstance(a, unreal.FrontiersInstanceField):
            a.set_editor_property("static_shadow_radius", 1.0e9)  # every set static
            sets = a.get_editor_property("sets")
            for s in sets:
                s.set_editor_property("cast_shadow", bool(s.get_editor_property("collision")))  # trees only
            a.set_editor_property("sets", sets)
            log("vegetation rebuilt: %d instances (static; trees cast inside the %d m CSM range)" % (a.rebuild(), SHADOW_DISTANCE / 100))
    if sky:
        sky.recapture_sky()
    forest_shade()
    les.save_current_level()
    built = "/Game/Maps/VerticalSlice_BuiltData"
    if EAL.does_asset_exist(built):
        ok = EAL.delete_asset(built)
        log("built lighting data %s: %s" % (built, "deleted" if ok else "could not delete (left in place, ignored: force_no_precomputed_lighting)"))
    log("sun movable (%d cascades, %d m), sky light movable (recaptured), precomputed lighting off; removed %s"
        % (CASCADES, SHADOW_DISTANCE / 100, removed))
