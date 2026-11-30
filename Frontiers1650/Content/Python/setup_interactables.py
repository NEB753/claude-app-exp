"""
More of the island you can pick up: loose stones, shells, peat and small logs become pickups (AFrontiersPickup on
touch, like the deadfall branches). Full editor, island level open, after import_shore / import_outer. build().

Sets are matched by base name, so the map-cell copies ("Shore_CobbleA__3_-2", "DeadfallLogSmall__1_4") count too.
Each mesh gets simple collision if it has none (convex hulls; a box if convex decomposition fails), because the hand
finds pickups by their collision. Instances in the field stay collision-free unless the set already collides.

  set                 follow speed  (0 = rigid in the hand; higher = trails the hand, feels heavier)
  CobbleA-D           0             ballast stones, 1-3 kg
  OysterClumpA-C      0             a clump of live oysters, can be carried to the fire
  PeatBlockA/B        9             wet peat slabs, heavy
  DeadfallLogSmall    7             a short rotten log, carried with effort (two hands feel right)
"""
import re

import unreal

EAL = unreal.EditorAssetLibrary
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

PICKUPS = {"CobbleA": (0.0, 1), "CobbleB": (0.0, 1), "CobbleC": (0.0, 1), "CobbleD": (0.0, 1),
           "OysterClumpA": (0.0, 2), "OysterClumpB": (0.0, 2), "OysterClumpC": (0.0, 2),
           "PeatBlockA": (9.0, 1), "PeatBlockB": (9.0, 1), "DeadfallLogSmall": (7.0, 3)}


def log(m):
    unreal.log("[setup_interactables] " + m)


def base_name(n):
    n = re.sub(r"__-?\d+_-?\d+$", "", n)
    return n[len("Shore_"):] if n.startswith("Shore_") else n


def ensure_collision(mesh, hulls):
    if sm_sub.get_convex_collision_count(mesh) + sm_sub.get_simple_collision_count(mesh) > 0:
        return "kept"
    try:
        if not sm_sub.set_convex_decomposition_collisions(mesh, hulls, 12, 100000):
            raise RuntimeError("returned false")
        how = "convex x%d" % hulls
    except Exception as ex:  # noqa: BLE001
        sm_sub.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
        how = "box (%s)" % ex
    EAL.save_loaded_asset(mesh)
    return how


def build():
    done_mesh = {}
    marked = 0
    for a in actor_sub.get_all_level_actors():
        if not isinstance(a, unreal.FrontiersInstanceField):
            continue
        sets = list(a.get_editor_property("sets"))
        changed = 0
        for st in sets:
            b = base_name(str(st.get_editor_property("name")))
            if b not in PICKUPS:
                continue
            follow, hulls = PICKUPS[b]
            mesh = st.get_editor_property("mesh")
            if mesh and mesh.get_path_name() not in done_mesh:
                done_mesh[mesh.get_path_name()] = ensure_collision(mesh, hulls)
            st.set_editor_property("pickup", True)
            st.set_editor_property("pickup_follow_speed", follow)
            changed += 1
        if changed:
            a.set_editor_property("sets", sets)
            marked += changed
            log("%s: %d sets now pickups" % (a.get_actor_label(), changed))
    for k, v in done_mesh.items():
        log("%s collision: %s" % (k.split(".")[-1], v))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("%d sets marked; level saved" % marked)
    return marked
