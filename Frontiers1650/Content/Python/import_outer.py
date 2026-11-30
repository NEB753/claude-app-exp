"""
Island-wide detail (SourceArt/Island/Tools/gen_outer.py): shrubs, ferns, grasses, deadfall and leaf litter beyond the
camp's 1.3 km detail radius, in 800 m map cells. Full editor, island level open. build().

Adds one FFrontiersInstanceSet per set and cell, "<Set>__<cx>_<cy>", to Island_Vegetation. Mesh, cull distances,
collision, shadows and pickup settings are copied from the level's existing set of the same name (so anything tuned on
the PC carries over), falling back to outer_summary.json. Earlier outer sets are replaced. Needs the 0.3.12 C++ (each
set's component is distance-culled whole at its CullEnd, so cells far from the player cost nothing).
remove() takes them all out again.
"""
import json
import os

import unreal

PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
OUTER_DIR = "SourceArt/Island/Masks/Scatter/Outer"
COPY = ("mesh", "cull_start", "cull_end", "collision", "cast_shadow", "pickup", "pickup_follow_speed", "instances_per_leaf")


def log(m):
    unreal.log("[import_outer] " + m)


def field():
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            return a
    raise RuntimeError("no Island_Vegetation field in the open level")


def _save():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()


def remove():
    f = field()
    sets = [s for s in f.get_editor_property("sets") if "__" not in str(s.get_editor_property("name"))]
    f.set_editor_property("sets", sets)
    log("outer sets removed; Island_Vegetation rebuilt: %d instances" % f.rebuild())
    _save()


def build():
    summary = json.load(open(os.path.join(PROJECT_DIR, OUTER_DIR, "outer_summary.json")))
    f = field()
    sets = [s for s in f.get_editor_property("sets") if "__" not in str(s.get_editor_property("name"))]
    base = {str(s.get_editor_property("name")): s for s in sets}
    added, missing = 0, []
    for name, info in sorted(summary["sets"].items()):
        src = base.get(name)
        if not src or not src.get_editor_property("mesh"):
            missing.append(name)
            continue
        for fn, n in sorted(info["files"].items()):
            st = unreal.FrontiersInstanceSet()
            for k in COPY:
                try:
                    st.set_editor_property(k, src.get_editor_property(k))
                except Exception:  # noqa: BLE001
                    pass
            st.set_editor_property("name", fn[:-4])
            st.set_editor_property("csv_path", OUTER_DIR + "/" + fn)
            sets.append(st)
            added += 1
    f.set_editor_property("sets", sets)
    if missing:
        unreal.log_warning("[import_outer] no base set in the level for %s; those were skipped" % missing)
    log("%d outer cell sets (%d instances in the CSVs); Island_Vegetation rebuilt: %d instances"
        % (added, summary["total"], f.rebuild()))
    _save()
