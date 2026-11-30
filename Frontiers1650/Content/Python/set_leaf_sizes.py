"""
HISM leaf-cluster sizes for the low-poly instance sets (cloud review 2026-11-30): bigger clusters mean fewer draws on
Quest (mobile GPUScene draws per cluster/LOD bucket), and for low-poly meshes the extra triangles are small. Tree sets
stay at 0 (engine default): big tree clusters cost millions of triangles (measured 2026-11-29).
Sets FFrontiersInstanceSet.InstancesPerLeaf on Island_Vegetation, rebuilds it and saves the level. Full editor.
build(scale=1.0) multiplies every value (0.5 to halve); reset() puts every set back to 0.

Result 2026-11-30 (ES3.1 preview, Quest 2 profile): NO effect. Spawn 282 -> 284 draws, creek 323 -> 323, triangles
unchanged. With r.Mobile.SupportGPUScene on, instanced draws are made per mesh LOD section after GPU culling, not per
HISM cluster, so leaf size no longer drives the draw count. The level was reset to 0 (engine default).
"""
import unreal

LEAF = {}
for n in ("MeadowGrass", "SeaOats", "Spartina", "Needlerush", "Fern", "Creek_Fern", "Creek_Needlerush"):
    LEAF[n] = 64
for n in ("Yaupon", "WaxMyrtle", "RedBay", "Creek_Yaupon", "Creek_WaxMyrtle", "Creek_RedBay"):
    LEAF[n] = 32
for n in ("DeadfallBranch", "DeadfallTwigs", "DeadfallLogSmall", "DeadfallLog", "Stump", "Creek_DeadfallLog"):
    LEAF[n] = 32
LITTER_LEAF = 64


def log(m):
    unreal.log("[set_leaf_sizes] " + m)


def build(scale=1.0, overrides=None):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/VerticalSlice")
    field = None
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            field = a
    if not field:
        raise RuntimeError("no Island_Vegetation field")
    sets = field.get_editor_property("sets")
    done = {}
    for s in sets:
        n = str(s.get_editor_property("name"))
        v = (overrides or {}).get(n)
        if v is None:
            v = LEAF.get(n, LITTER_LEAF if n.startswith("Litter") else 0)
            v = int(round(v * scale)) if v else 0
        s.set_editor_property("instances_per_leaf", v)
        if v:
            done[n] = v
    field.set_editor_property("sets", sets)
    log("instances per leaf: %s; trees and others left at 0" % done)
    log("Island_Vegetation rebuilt: %d instances" % field.rebuild())
    les.save_current_level()
    log("saved")


def reset():
    """Put every set back to the engine default leaf size (0)."""
    build(overrides={str(s.get_editor_property("name")): 0 for s in _field().get_editor_property("sets")})


def _field():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            return a
    raise RuntimeError("no Island_Vegetation field")
