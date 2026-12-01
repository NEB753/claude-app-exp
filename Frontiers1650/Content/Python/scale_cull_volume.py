"""Scale CullDistance_Island (default 200 uu brush) to cover the whole half-scale island (~8 x 9 km, 2 km tall)."""
import unreal

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def build():
    les.load_level("/Game/Maps/VerticalSlice")
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.CullDistanceVolume):
            a.set_actor_location(unreal.Vector(200000, -250000, 0), False, False)
            a.set_actor_scale3d(unreal.Vector(4500, 5000, 1000))
            o, ext = a.get_actor_bounds(False)
            unreal.log("[scale_cull_volume] %s extent %.0f x %.0f x %.0f m" % (a.get_actor_label(), ext.x / 50, ext.y / 50, ext.z / 50))
    les.save_current_level()
