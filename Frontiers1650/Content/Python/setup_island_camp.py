"""
Frontiers: 1650 - after import_island.py: turn VerticalSlice into the Roanoke camp.

Run in a full editor with /Game/Maps/VerticalSlice open (or via build(), which opens and saves it):
  1. deletes the old flat ground, its collision slab, the ProceduralForest scatter and the blocky stream pieces;
  2. replaces every raw C++ gameplay actor with its Blueprint child (same transform, key properties copied);
  3. drops props onto the island ground (line trace on the terrain tiles' complex collision);
  4. replaces the grey placeholder pines with BP_ChoppableTree_LoblollyPine / _LiveOak (coastal meshes), placed
     just outside the 22 m no-ground-cover ring around the camp;
  5. enlarges the sky dome past the far land (16 km) and sets the map's game mode to BP_FrontiersGameMode.
"""
import math

import unreal

AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
BP = "/Game/Blueprints"
COAST = "/Game/Art/TreesCoastal"


def log(m):
    unreal.log("[setup_island_camp] " + m)


def bp_class(path):
    c = EAL.load_blueprint_class(path)
    if not c:
        raise RuntimeError("missing blueprint " + path)
    return c


def ensure_choppable_bp(species):
    path = "%s/World/BP_ChoppableTree_%s" % (BP, species)
    if not EAL.does_asset_exist(path):
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.HarvestableResource)
        bp = AT.create_asset("BP_ChoppableTree_%s" % species, BP + "/World", unreal.Blueprint, f)
        d = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))
        d.set_editor_property("standing_mesh", EAL.load_asset("%s/%s/SM_%s" % (COAST, species, species)))
        d.set_editor_property("stump_material", EAL.load_asset("/Game/Materials/Props/MI_Prop_Bark"))
        d.set_editor_property("stump_radius", 24.0)
        d.set_editor_property("yield_item", "log")
        d.set_editor_property("max_harvests", 4)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        EAL.save_loaded_asset(bp)
        log("created " + path)
    return bp_class(path)


def ground_z(x, y, fallback=0.0, ignore=None):
    world = unreal.EditorLevelLibrary.get_editor_world()
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 5000), unreal.Vector(x, y, -5000),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore or [], unreal.DrawDebugTrace.NONE, True)
    if hit:
        return hit.to_tuple()[5].z  # (blocking, initial_overlap, time, distance, location, impact_point, ...)
    return fallback


# raw class -> blueprint (order matters: subclasses first)
REPLACE = [
    (unreal.BerryBush, BP + "/World/BP_BerryBush"),
    (unreal.Campfire, BP + "/World/BP_Campfire"),
    (unreal.ShootingTarget, BP + "/World/BP_ShootingTarget"),
    (unreal.StorageChest, BP + "/World/BP_StorageChest"),
    (unreal.PlaceholderCabin, BP + "/World/BP_SettlerHouse"),
    (unreal.ConstrainedInteractable, BP + "/Interaction/BP_Door"),
    (unreal.PalisadeSection, BP + "/Construction/BP_Palisade"),
    (unreal.FrontiersFirearm, BP + "/Weapons/BP_Firearm_Matchlock"),
    (unreal.MeleeTool, BP + "/Weapons/BP_Hatchet"),
    (unreal.RamrodTool, BP + "/Weapons/BP_Ramrod"),
    (unreal.PrimingFlaskTool, BP + "/Weapons/BP_PrimingFlask"),
    (unreal.MusketBallTool, BP + "/Weapons/BP_MusketBall"),
    (unreal.FrontiersItemActor, BP + "/Items/BP_ItemActor"),
]
COPY_PROPS = ["item_id", "min_value", "max_value", "count"]


def is_blueprint_instance(a):
    return a.get_class().get_outer() is not None and "/Game/" in a.get_class().get_path_name()


def cleanup():
    removed = 0
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        cls = a.get_class()
        if lbl in ("Ground_250m", "Ground_Collision") or lbl.startswith("Stream_") \
                or cls == unreal.ProceduralForest.static_class() or cls == unreal.WaterSource.static_class() \
                or (cls == unreal.HarvestableResource.static_class() and lbl.startswith("ChoppablePine")):
            actor_sub.destroy_actor(a)
            removed += 1
    log("removed %d old actors (flat ground, scatter, streams, placeholder pines)" % removed)


def replace_with_blueprints():
    n = 0
    for a in list(actor_sub.get_all_level_actors()):
        if "/Game/Blueprints/" in a.get_class().get_path_name():
            continue
        for raw, bp_path in REPLACE:
            if a.get_class() == raw.static_class():
                loc, rot = a.get_actor_location(), a.get_actor_rotation()
                new = actor_sub.spawn_actor_from_class(bp_class(bp_path), loc, rot)
                new.set_actor_label(a.get_actor_label())
                new.set_actor_scale3d(a.get_actor_scale3d())
                for p in COPY_PROPS:
                    try:
                        new.set_editor_property(p, a.get_editor_property(p))
                    except Exception:
                        pass
                actor_sub.destroy_actor(a)
                n += 1
                break
    log("replaced %d C++ actors with Blueprint children" % n)


def drop_to_ground():
    moved = 0
    for a in actor_sub.get_all_level_actors():
        path = a.get_class().get_path_name()
        if "/Game/Blueprints/" not in path and a.get_class() != unreal.PlayerStart.static_class():
            continue
        loc = a.get_actor_location()
        if abs(loc.x) > 20000 or abs(loc.y) > 20000:
            continue
        # keep each actor's height above the old flat ground (z = 0), re-based on the island surface
        gz = ground_z(loc.x, loc.y, 0.0, [a])
        a.set_actor_location(unreal.Vector(loc.x, loc.y, gz + loc.z), False, False)
        moved += 1
    log("re-based %d actors on the island ground" % moved)


def place_choppable_trees():
    pine = ensure_choppable_bp("LoblollyPine")
    oak = ensure_choppable_bp("LiveOak")
    picks = [(pine, 26.0, 20), (oak, 28.0, 75), (pine, 31.0, 140), (pine, 27.0, 205), (oak, 33.0, 260), (pine, 29.5, 320)]
    for i, (cls, r_m, deg) in enumerate(picks):
        x, y = math.cos(math.radians(deg)) * r_m * 100.0, math.sin(math.radians(deg)) * r_m * 100.0
        a = actor_sub.spawn_actor_from_class(cls, unreal.Vector(x, y, ground_z(x, y) - 5.0), unreal.Rotator(0, 0, deg * 2.3))
        a.set_actor_label("ChoppableTree_%d" % i)
    log("placed %d choppable trees (loblolly pine, live oak) 26-33 m from camp" % len(picks))


def sky_and_mode():
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label() == "SkyDome":
            a.set_actor_scale3d(unreal.Vector(50000.0, 50000.0, 50000.0))  # 25 km radius: past the 16 km far land
    ws = unreal.EditorLevelLibrary.get_editor_world().get_world_settings()
    ws.set_editor_property("default_game_mode", bp_class(BP + "/Core/BP_FrontiersGameMode"))
    log("sky dome 25 km; game mode override = BP_FrontiersGameMode")


def build():
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open VerticalSlice")
    cleanup()
    replace_with_blueprints()
    drop_to_ground()
    place_choppable_trees()
    sky_and_mode()
    les.save_current_level()
    counts = {}
    for a in actor_sub.get_all_level_actors():
        n = a.get_class().get_name()
        counts[n] = counts.get(n, 0) + 1
    log("actors now: " + ", ".join("%s x%d" % kv for kv in sorted(counts.items())))
