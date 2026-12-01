"""0.3.39 editor pass (assets only; run before the compile): the cloud's body torso, impact sounds, build ghost material."""
import traceback

import unreal


def log(m):
    unreal.log("[pass39] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:  # noqa: BLE001
        unreal.log_error("[pass39] %s FAILED %s" % (name, traceback.format_exc()))


def run():
    import import_body
    step("body", import_body.build)
    import import_impact_audio
    step("impact audio", import_impact_audio.build)
    import setup_build_ghost
    step("build ghost", setup_build_ghost.build)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)
    log("done")
