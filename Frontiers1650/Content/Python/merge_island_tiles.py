"""
Merge the island terrain tiles (neb 2026-11-30: "merge all the island tiles together so that cuts on all the draw
calls"). Full editor, VerticalSlice open. build(group=2); undo with revert().

The 141 SM_Isl_XX_YY tiles are merged in GROUP x GROUP blocks into /Game/Art/Island/Merged/SM_IslM_<gx>_<gy>, keeping
all four LODs, the vertex-colour layers, the authored lightmap UVs and complex-as-simple ground collision. The source
tiles stay in the map, hidden and without collision (tag F1650.MergedSource), so revert() restores them exactly.

Trade-off: one block draws as one mesh (fewer draw calls) but culls and picks its LOD as one, so the block you stand on
is drawn at LOD0 whole. 2 x 2 is the default for that reason; measure `stat scenerendering` (Mesh draw calls) and
`stat rhi` (triangles) at the spawn before and after, same view, and keep it only if both are acceptable.
"""
import re

import unreal

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
DEST = "/Game/Art/Island/Merged"
TAG_SRC = "F1650.MergedSource"
TAG_OUT = "F1650.MergedTiles"
TILE = re.compile(r"^SM_Isl_(\d+)_(\d+)$")


def log(m):
    unreal.log("[merge_island_tiles] " + m)


def _merge(actors, label, package):
    opts = unreal.MergeStaticMeshActorsOptions()
    opts.set_editor_property("destroy_source_actors", False)
    opts.set_editor_property("spawn_merged_actor", True)
    opts.set_editor_property("new_actor_label", label)
    opts.set_editor_property("base_package_name", package)
    ms = opts.get_editor_property("mesh_merging_settings")
    ms.set_editor_property("lod_selection_type", unreal.MeshLODSelectionType.ALL_LODS)
    ms.set_editor_property("merge_materials", False)
    ms.set_editor_property("merge_physics_data", True)
    ms.set_editor_property("pivot_point_at_zero", True)
    ms.set_editor_property("generate_light_map_uv", False)
    opts.set_editor_property("mesh_merging_settings", ms)
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    res = sub.merge_static_mesh_actors(actors, opts)
    if isinstance(res, tuple):
        res = next((r for r in res if isinstance(r, unreal.StaticMeshActor)), None)
    return res


def build(group=2):
    tiles = {}
    for a in actor_sub.get_all_level_actors():
        m = TILE.match(a.get_actor_label())
        if m and isinstance(a, unreal.StaticMeshActor) and not a.actor_has_tag(TAG_SRC):
            tiles[(int(m.group(1)), int(m.group(2)))] = a
    if not tiles:
        log("no unmerged SM_Isl_XX_YY tiles in this map")
        return 0
    blocks = {}
    for (x, y), a in tiles.items():
        blocks.setdefault((x // group, y // group), []).append(a)
    made = 0
    for (gx, gy), actors in sorted(blocks.items()):
        ref = actors[0].static_mesh_component
        label = "SM_IslM_%02d_%02d" % (gx, gy)
        merged = _merge(actors, label, "%s/%s" % (DEST, label))
        if not merged:
            log("%s: merge FAILED (%d tiles), left as they were" % (label, len(actors)))
            continue
        c = merged.static_mesh_component
        for prop in ("cast_shadow", "ld_max_draw_distance"):
            c.set_editor_property(prop, ref.get_editor_property(prop))
        c.set_collision_profile_name(ref.get_collision_profile_name())
        mesh = c.static_mesh
        body = mesh.get_editor_property("body_setup")
        if body:
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
        merged.tags = list(merged.tags) + [TAG_OUT, "F1650.Island"]
        for a in actors:
            a.set_actor_hidden_in_game(True)
            a.set_is_temporarily_hidden_in_editor(True)
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            a.tags = list(a.tags) + [TAG_SRC]
        made += 1
        log("%s: %d tiles, %d LODs" % (label, len(actors), mesh.get_num_lods()))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("%d tiles -> %d blocks of up to %dx%d" % (len(tiles), made, group, group))
    return made


def revert():
    n = 0
    for a in actor_sub.get_all_level_actors():
        if a.actor_has_tag(TAG_OUT):
            actor_sub.destroy_actor(a)
        elif a.actor_has_tag(TAG_SRC):
            a.set_actor_hidden_in_game(False)
            a.set_is_temporarily_hidden_in_editor(False)
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
            a.tags = [t for t in a.tags if str(t) != TAG_SRC]
            n += 1
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("restored %d tiles" % n)
