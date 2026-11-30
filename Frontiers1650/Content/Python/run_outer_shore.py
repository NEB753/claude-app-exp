"""Runner for cloud 9ed0da6/85dfaa3: VerticalSlice, import_outer.build(), import_shore.build(); then report field totals
and the Island_Vegetation instance memory estimate. Full editor. build()."""
import traceback

import unreal


def build():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/VerticalSlice")
    for name in ("import_outer", "import_shore"):
        try:
            __import__(name).build()
            unreal.log("[run_os] %s OK" % name)
        except Exception:
            unreal.log_error("[run_os] %s FAILED\n%s" % (name, traceback.format_exc()))
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField):
            comps = a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
            n = sum(c.get_instance_count() for c in comps)
            unreal.log("[run_os] field %s: %d sets, %d HISM components, %d instances" % (
                a.get_actor_label(), len(a.get_editor_property("sets")), len(comps), n))
    les.save_current_level()
    unreal.log("[run_os] saved")
