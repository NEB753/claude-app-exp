"""
After the 0.3.15-0.3.17 C++ compile (footsteps, run toggle, chopping, Foliage Types): one editor pass that hooks up the
recordings and marks the pickups, so the level is ready for VR Preview. Full editor. build().
  1. setup_footsteps.build()     SourceArt/Audio/Footsteps -> BP_FrontiersVRCharacter's Footsteps component
  2. import_chop_audio.build()   SourceArt/Audio/Chop -> /Game/Audio/Chop/SW_*
  3. setup_chopping.build()      CPU access on canopy meshes, M_EndGrain, BP_FrontiersTree, choppable canopy sets
  4. setup_interactables.build() cobbles / oysters / peat / small logs as pickups (+ convex collision)
Each step is logged OK / FAILED; the level is saved by steps 3 and 4.
"""
import traceback

import unreal


def log(m):
    unreal.log("[run_vr_setup] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:
        unreal.log_error("[run_vr_setup] %s FAILED\n%s" % (name, traceback.format_exc()))


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    import setup_footsteps
    import import_chop_audio
    import setup_chopping
    import setup_interactables
    step("footsteps", setup_footsteps.build)
    step("chop audio", import_chop_audio.build)
    step("chopping", setup_chopping.build)
    step("interactables", setup_interactables.build)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("done")
