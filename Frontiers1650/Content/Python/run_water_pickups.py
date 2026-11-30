"""Runner for cloud ba74416: open VerticalSlice, then build_creek_water.build() and import_pickups.build(). Full editor."""
import traceback

import unreal


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    for name in ("build_creek_water", "import_pickups"):
        try:
            __import__(name).build()
            unreal.log("[run_wp] %s OK" % name)
        except Exception:
            unreal.log_error("[run_wp] %s FAILED\n%s" % (name, traceback.format_exc()))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.log("[run_wp] level saved")
