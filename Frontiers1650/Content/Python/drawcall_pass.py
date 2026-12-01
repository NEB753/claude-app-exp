"""
Frontiers: 1650 - draw-call pass (2026-11-29). Full editor. build().
- Re-import the building atlas (cloud 91d16eb warmed the daub strip).
- Terrain tiles stop casting shadows: flat ground self-shadowing is invisible here and the tiles were 7 shadow draws
  of ~30k triangles each at the spawn.
- Rebuild every instance field so HISM trees use big leaf clusters (AFrontiersInstanceField::TreeInstancesPerLeaf,
  foliage.MinVertsToSplitNode): the ES3.1 profile drew trees 1-2 instances per draw.
"""
import unreal

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def log(m):
    unreal.log("[drawcall_pass] " + m)


def build():
    import atlas_interiors
    atlas_interiors.atlas()
    les.load_level("/Game/Maps/VerticalSlice")
    n = 0
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl.startswith("SM_Isl_"):
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            if c and c.get_editor_property("cast_shadow"):
                c.set_editor_property("cast_shadow", False)
                n += 1
    log("terrain tiles no longer casting shadows: %d" % n)
    fields = [a for a in actor_sub.get_all_level_actors() if isinstance(a, unreal.FrontiersInstanceField)]
    fields.sort(key=lambda a: 0 if a.get_actor_label().startswith("Stl_") else 1)  # clearing fields first
    for a in fields:
        log("%s rebuilt: %d instances" % (a.get_actor_label(), a.rebuild()))
    les.save_current_level()
    log("saved")
