"""
Prop scale audit (neb 2026-11-30: "a lot of props and scenery are not the right size: the crate at the dock, some
benches"). Full editor, open map. build(fix=True).

For every StaticMeshActor whose mesh or label matches a known object, compare its largest world dimension with the
real size of that object. Anything outside 0.7x-1.4x is logged and, with fix=True, scaled uniformly to the real size
(feet stay on the ground: the actor is re-dropped so its lowest point keeps its old height).
Sizes are the largest dimension in cm, for period objects (see HISTORICAL_REFERENCES.md, camp props).
"""
import unreal

REAL_CM = [  # (keyword in mesh or label, real largest dimension cm)
    ("cratesmall", 45), ("crate", 65), ("chest", 90), ("cask", 75), ("barrel", 85), ("keg", 45), ("bucket", 32),
    ("stool", 45), ("table", 180), ("chair", 95), ("bed", 190), ("workbench", 200), ("bench", 160),
    ("sawhorse", 110), ("washtub", 70), ("lantern", 35), ("bottle", 28), ("jug", 30), ("sack", 85), ("rope", 60),
    ("cannonballs", 70), ("cannon", 260), ("bale", 110), ("signpost", 230), ("well", 220), ("handcart", 230),
    ("logstack", 220), ("choppingblock", 75), ("anvil", 70), ("kettle", 40), ("pot", 35), ("pike", 450),
]
LOW, HIGH = 0.7, 1.4


def log(m):
    unreal.log("[scale_audit] " + m)


def real_size(name):
    n = name.lower().replace("_", "")
    for key, cm in REAL_CM:
        if key in n:
            return key, cm
    return None, None


def build(fix=True):
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    bad = 0
    for a in sub.get_all_level_actors():
        if not isinstance(a, unreal.StaticMeshActor):
            continue
        smc = a.static_mesh_component
        mesh = smc.static_mesh
        if not mesh:
            continue
        key, cm = real_size(mesh.get_name())
        if not key:
            key, cm = real_size(a.get_actor_label())
        if not key:
            continue
        origin, ext = a.get_actor_bounds(False)
        size = 2.0 * max(ext.x, ext.y, ext.z)
        if size <= 0:
            continue
        ratio = size / cm
        if LOW <= ratio <= HIGH:
            continue
        bad += 1
        log("%-40s %-28s %6.0f cm, real ~%d cm (x%.2f)%s" % (a.get_actor_label(), mesh.get_name(), size, cm, ratio,
                                                               "  -> fixed" if fix else ""))
        if fix:
            floor = origin.z - ext.z
            a.set_actor_scale3d(a.get_actor_scale3d() * (1.0 / ratio))
            o2, e2 = a.get_actor_bounds(False)
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z + (floor - (o2.z - e2.z))), False, False)
    log("%d props out of scale%s" % (bad, ", fixed" if fix else ""))
    if fix and bad:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return bad
