"""Open VerticalSlice, build static lighting (Preview quality), save. For full-editor runners."""
import time

import unreal

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


NEAR_TILE_M = 450.0       # tiles whose centre is within this of the camp get detailed lightmaps
NEAR_TILE_LIGHTMAP = 512  # 512 m tile / 512 texels = 1 m per texel near the camp
FAR_TILE_LIGHTMAP = 16
IMPORTANCE_HALF_M = 300.0
# Distance meshes never need baking: movable takes them out of Lightmass entirely.
MOVABLE_LABELS = ("SM_Isl_Far", "SM_Canopy", "SM_FarLand", "SM_WaterPlane", "SkyDome")


def prepare():
    """Make the bake tractable: vegetation re-split (near trees cast baked shadows, far ones none, all lit by the
    volumetric lightmap), detailed lightmaps only on tiles near the camp, importance volume over the playable area."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    near = far = 0
    for a in actors:
        if isinstance(a, unreal.FrontiersInstanceField):
            n = a.rebuild()
            unreal.log("[run_build_lighting] vegetation rebuilt: %d instances" % n)
        elif isinstance(a, unreal.StaticMeshActor) and a.get_actor_label() in MOVABLE_LABELS:
            a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            a.static_mesh_component.set_editor_property("cast_shadow", False)
        elif isinstance(a, unreal.StaticMeshActor) and a.get_actor_label().startswith("SM_Isl_"):
            c = a.static_mesh_component
            o, ext = a.get_actor_bounds(False)
            d = (o.x ** 2 + o.y ** 2) ** 0.5 / 100.0
            res = NEAR_TILE_LIGHTMAP if d < NEAR_TILE_M else FAR_TILE_LIGHTMAP
            near += res == NEAR_TILE_LIGHTMAP
            far += res == FAR_TILE_LIGHTMAP
            c.set_editor_property("override_light_map_res", True)
            c.set_editor_property("overridden_light_map_res", res)
        elif isinstance(a, unreal.LightmassImportanceVolume):
            a.set_actor_location(unreal.Vector(0, 0, 0), False, False)
            # default brush is 200 uu across: scale to IMPORTANCE_HALF_M each way, 60 m tall
            a.set_actor_scale3d(unreal.Vector(IMPORTANCE_HALF_M, IMPORTANCE_HALF_M, 30.0))
    unreal.log("[run_build_lighting] tile lightmaps: %d near @%d, %d far @%d; importance volume +-%d m"
               % (near, NEAR_TILE_LIGHTMAP, far, FAR_TILE_LIGHTMAP, IMPORTANCE_HALF_M))


def build():
    t0 = time.time()
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open VerticalSlice")
    prepare()
    ok = les.build_light_maps(unreal.LightingBuildQuality.QUALITY_PREVIEW, True)
    unreal.log("[run_build_lighting] build_light_maps returned %s after %.0f s" % (ok, time.time() - t0))
    les.save_current_level()
    unreal.log("[run_build_lighting] saved")
