"""
Move the instance fields' instances out of the map into Content/Data/Instances/*.f1si (0.3.19). Full editor, island
level open, after the 0.3.19 compile. build().

For each AFrontiersInstanceField: WriteCacheFromComponents() writes the cache from the components exactly as they are
(no CSV re-read, pickups/chop flags and clearing untouched) and swaps them for transient components built from it.
Then the level is saved, which drops ~650k instances from VerticalSlice.umap. Prints the map size before and after.
"""
import os

import unreal

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log("[cache_instances] " + m)


def map_size():
    world = unreal.EditorLevelLibrary.get_editor_world()
    pkg = world.get_outermost().get_name() if world else "/Game/Maps/VerticalSlice"
    path = os.path.join(unreal.Paths.project_content_dir(), pkg[len("/Game/"):] + ".umap")
    return path, (os.path.getsize(path) if os.path.exists(path) else -1)


def build():
    path, before = map_size()
    total = 0
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField):
            n = a.write_cache_from_components()
            log("%s: %d instances cached as %s" % (a.get_actor_label(), n, a.get_editor_property("cache_name")))
            total += n
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    _, after = map_size()
    log("%d instances cached; %s %.1f MB -> %.1f MB" % (total, os.path.basename(path), before / 1048576.0, after / 1048576.0))
    return total
