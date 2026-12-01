"""3342950 editor pass: build ghost, musket FX, collision audit (fix)."""
import traceback

import unreal


def log(m):
    unreal.log("[pass40] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (str(r)[:300],)))
    except Exception:  # noqa: BLE001
        unreal.log_error("[pass40] %s FAILED %s" % (name, traceback.format_exc()))


def run():
    import setup_build_ghost
    step("build ghost", setup_build_ghost.build)
    import setup_musket_fx
    step("musket fx", setup_musket_fx.build)
    import collision_audit
    step("collision audit", lambda: collision_audit.build(fix=True))
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("done")
