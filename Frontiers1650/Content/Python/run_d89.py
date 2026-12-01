"""Runner for cloud d89bf9d: VerticalSlice, build_creek_water (new defaults), import_creek, import_litter; then report
SM_Creek_Water vertex colours and the litter instance count. Full editor. build()."""
import traceback

import unreal


def build():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/VerticalSlice")
    for name in ("build_creek_water", "import_creek", "import_litter"):
        try:
            __import__(name).build()
            unreal.log("[run_d89] %s OK" % name)
        except Exception:
            unreal.log_error("[run_d89] %s FAILED\n%s" % (name, traceback.format_exc()))
    m = unreal.EditorAssetLibrary.load_asset("/Game/Art/Island/Creek/SM_Creek_Water")
    sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    unreal.log("[run_d89] SM_Creek_Water has vertex colours: %s" % sm_sub.has_vertex_colors(m))
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            tot = {}
            for c in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
                nm = c.get_name()
                if "Litter" in nm:
                    tot[nm] = c.get_instance_count()
            unreal.log("[run_d89] litter HISMs %s total %d; field %d" % (tot, sum(tot.values()), a.get_instance_count()))
    les.save_current_level()
    unreal.log("[run_d89] saved")
