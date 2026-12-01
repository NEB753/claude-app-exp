"""Runner for cloud 8ef9231: open VerticalSlice, then import_creek, reimport_shrubs, import_litter (each build()).
Each step is logged; a failing step is reported and the next still runs. Full editor. build()."""
import traceback

import unreal


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    for name in ("import_creek", "reimport_shrubs", "import_litter"):
        try:
            mod = __import__(name)
            mod.build()
            unreal.log("[run_csl] %s OK" % name)
        except Exception:
            unreal.log_error("[run_csl] %s FAILED\n%s" % (name, traceback.format_exc()))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.log("[run_csl] level saved")
