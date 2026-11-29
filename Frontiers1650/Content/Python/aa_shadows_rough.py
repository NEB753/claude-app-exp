"""
neb (2026-11-29): anti-aliasing, softer tree shadows, all trees fully rough. Full editor. build().
- M_Foliage_Master: Fully Rough; alpha-to-coverage for masked leaf/grass cards (needs MSAA: r.MSAACount=4 /
  r.Mobile.AntiAliasing=3 are already set in DefaultEngine.ini; forward shading; no TAA/TSR in VR).
- Sun: source angle 2 deg (softer penumbra), shadow sharpen 0, slightly higher bias against acne.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def build():
    m = EAL.load_asset("/Game/Materials/Foliage/M_Foliage_Master")
    m.set_editor_property("fully_rough", True)
    a2c = "n/a"
    for prop in ("use_alpha_to_coverage", "alpha_to_coverage"):
        try:
            m.set_editor_property(prop, True)
            a2c = prop
            break
        except Exception:
            pass
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    unreal.log("[aa_shadows_rough] M_Foliage_Master fully rough; alpha to coverage: %s" % a2c)
    les.load_level("/Game/Maps/VerticalSlice")
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.DirectionalLight):
            lc = a.get_component_by_class(unreal.DirectionalLightComponent)
            lc.set_editor_property("light_source_angle", 2.0)
            lc.set_editor_property("shadow_sharpen", 0.0)
            lc.set_editor_property("shadow_bias", 0.6)
            lc.set_editor_property("shadow_slope_bias", 0.6)
    les.save_current_level()
    unreal.log("[aa_shadows_rough] sun: source angle 2.0, sharpen 0, bias 0.6")
