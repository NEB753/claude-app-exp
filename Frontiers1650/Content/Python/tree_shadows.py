"""
Frontiers: 1650 - real dynamic shadows for all canopy trees within ~100 m (neb: "shadows for all the trees, no need for
shrubs and small trees"). Full editor, VerticalSlice.

- Movable sun CSM: 2 cascades to SHADOW_DISTANCE.
- Casters: the 8 canopy species (sets with collision) + choppable tree BPs; RedBay/WaxMyrtle/Yaupon/Fern/grasses none.
- Shadow pass uses cheaper LODs: r.Shadow.LODDistanceFactor (Config/DefaultEngine.ini [SystemSettings]) scales
  primitive screen size in the shadow depth pass, so shadows draw LOD2/impostor where the view draws LOD0/1.
"""
import unreal

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
SHADOW_DISTANCE = 10000.0
CANOPY = {"LoblollyPine", "LongleafPine", "LiveOak", "RedCedar", "Sweetgum", "WaterOak", "BaldCypress", "BlackGum"}


def log(m):
    unreal.log("[tree_shadows] " + m)


def build():
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open VerticalSlice")
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.DirectionalLight):
            lc = a.get_component_by_class(unreal.DirectionalLightComponent)
            lc.set_editor_property("dynamic_shadow_distance_movable_light", SHADOW_DISTANCE)
            lc.set_editor_property("dynamic_shadow_cascades", 2)
            lc.set_editor_property("cascade_distribution_exponent", 3.0)
        elif isinstance(a, unreal.FrontiersInstanceField):
            sets = a.get_editor_property("sets")
            casting = []
            for s in sets:
                cast = str(s.get_editor_property("name")) in CANOPY
                s.set_editor_property("cast_shadow", cast)
                if cast:
                    casting.append(str(s.get_editor_property("name")))
            a.set_editor_property("sets", sets)
            log("vegetation rebuilt: %d instances; casting: %s" % (a.rebuild(), ", ".join(casting)))
        elif "ChoppableTree" in a.get_class().get_name():
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                c.set_editor_property("cast_shadow", True)
    les.save_current_level()
    log("sun CSM: 2 cascades to %d m" % (SHADOW_DISTANCE / 100))
