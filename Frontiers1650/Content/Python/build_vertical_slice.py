"""
Frontiers: 1650 - vertical slice level builder.

Run inside the Unreal Editor (UE 5.7) after the C++ module has compiled:
    Tools > Execute Python Script... > Content/Python/build_vertical_slice.py
or from the editor's Python console:
    import build_vertical_slice; build_vertical_slice.build()

Creates /Game/Maps/VerticalSlice: a ~250 x 250 m forest clearing with a settler's house, a camp,
a shooting range, a stream, harvestable trees and berry bushes, one buildable palisade outline,
the matchlock musket and its reload kit. Then it saves the level. Lighting must be built afterwards
(Build > Build Lighting Only) because Quest uses baked lighting.

STATUS: ran headless on 2026-11-29 (UE 5.7.4, UnrealEditor-Cmd -run=pythonscript): 0 errors, all
properties set, map saved with 58 actors. Headless runs also work:
    UnrealEditor-Cmd.exe <path>/Frontiers1650.uproject -run=pythonscript -script=<path>/build_vertical_slice.py -unattended -nullrhi
"""

import math
import unreal

MAP_PATH = "/Game/Maps/VerticalSlice"
CLEARING_RADIUS = 3800.0  # cm

# Layout (cm, clearing centre = origin, +X east, +Y south in UE's left-handed frame).
CABIN = unreal.Vector(-1500.0, 900.0, 0.0)
CAMP = unreal.Vector(0.0, -300.0, 0.0)
RANGE_LINE = unreal.Vector(600.0, 1700.0, 0.0)
RANGE_TARGET_DISTANCES_M = [15, 25, 40]
STREAM_Y = -2700.0
PALISADE = unreal.Vector(700.0, -1000.0, 0.0)


def log(msg):
    unreal.log("[F1650 builder] " + msg)


def actor_subsystem():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def spawn(cls, loc, yaw=0.0, label=None):
    a = actor_subsystem().spawn_actor_from_class(cls, loc, unreal.Rotator(0.0, 0.0, yaw))
    if a is None:
        unreal.log_error("[F1650 builder] failed to spawn %s" % cls)
        return None
    if label:
        a.set_actor_label(label)
    return a


def set_prop(obj, name, value):
    try:
        obj.set_editor_property(name, value)
    except Exception as e:  # property names are Pythonized; log and continue so one typo doesn't stop the build
        unreal.log_warning("[F1650 builder] could not set %s.%s: %s" % (obj.get_name(), name, e))


def load_mesh(path):
    return unreal.EditorAssetLibrary.load_asset(path)


def new_level():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if unreal.EditorAssetLibrary.does_asset_exist(MAP_PATH):
        log("map exists, opening and clearing it")
        les.load_level(MAP_PATH)
        for a in actor_subsystem().get_all_level_actors():
            actor_subsystem().destroy_actor(a)
    else:
        les.new_level(MAP_PATH)
    return les


def build_environment():
    plane = load_mesh("/Engine/BasicShapes/Plane.Plane")
    ground = spawn(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), label="Ground_250m")
    smc = ground.static_mesh_component
    smc.set_static_mesh(plane)
    ground.set_actor_scale3d(unreal.Vector(260.0, 260.0, 1.0))  # engine plane is 1 m; 260 m incl. margin
    set_prop(smc, "mobility", unreal.ComponentMobility.STATIC)

    sun = spawn(unreal.DirectionalLight, unreal.Vector(0, 0, 2000), label="Sun_Static")
    sun.set_actor_rotation(unreal.Rotator(0.0, -40.0, 35.0), False)  # late-afternoon autumn sun
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    set_prop(lc, "mobility", unreal.ComponentMobility.STATIC)
    set_prop(lc, "intensity", 4.0)
    set_prop(lc, "light_color", unreal.Color(255, 236, 205, 255))

    sky = spawn(unreal.SkyLight, unreal.Vector(0, 0, 1500), label="SkyLight_Static")
    sc = sky.get_component_by_class(unreal.SkyLightComponent)
    set_prop(sc, "mobility", unreal.ComponentMobility.STATIC)
    set_prop(sc, "intensity", 0.8)

    fog = spawn(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), label="Fog")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    set_prop(fc, "fog_density", 0.012)
    set_prop(fc, "fog_inscattering_luminance", unreal.LinearColor(0.45, 0.5, 0.55, 1.0))

    lmiv = spawn(unreal.LightmassImportanceVolume, unreal.Vector(0, 0, 500), label="LightmassImportance_Clearing")
    lmiv.set_actor_scale3d(unreal.Vector(45.0, 45.0, 10.0))

    spawn(unreal.PlayerStart, CAMP + unreal.Vector(-300, -200, 100), yaw=30.0, label="PlayerStart")


def build_forest():
    forest = spawn(unreal.ProceduralForest, unreal.Vector(0, 0, 0), label="Forest_Scatter")
    set_prop(forest, "seed", 1650)
    set_prop(forest, "area_size", 25000.0)
    set_prop(forest, "clearing_radius", CLEARING_RADIUS)
    # Keep the stream bank and the far end of the range free of trees.
    set_prop(forest, "corridor_start", unreal.Vector(-12500, STREAM_Y, 0))
    set_prop(forest, "corridor_end", unreal.Vector(12500, STREAM_Y, 0))
    set_prop(forest, "corridor_half_width", 450.0)
    excl = [
        unreal.Vector(RANGE_LINE.x + 4500, RANGE_LINE.y, 600.0),
        unreal.Vector(CABIN.x, CABIN.y, 900.0),
    ]
    set_prop(forest, "exclusions", excl)
    forest.regenerate()
    log("forest: %d trees" % forest.get_tree_count())


def build_cabin():
    cabin = spawn(unreal.PlaceholderCabin, CABIN, label="SettlerHouse")
    hinge = cabin.get_door_hinge_transform()
    door = spawn(unreal.ConstrainedInteractable, hinge.translation, yaw=hinge.rotation.rotator().yaw, label="SettlerHouse_Door")
    set_prop(door, "min_value", 0.0)
    set_prop(door, "max_value", 105.0)
    chest = spawn(unreal.StorageChest, CABIN + unreal.Vector(-150, 120, 0), label="SettlerHouse_Chest")
    return cabin, door, chest


def build_camp(registry_ids):
    fire = spawn(unreal.Campfire, CAMP, label="Campfire")

    # Seat log and a few loose logs for fuel / building.
    for i in range(4):
        ang = i * 1.3
        p = CAMP + unreal.Vector(math.cos(ang) * 220, math.sin(ang) * 220, 30)
        log_actor = spawn(unreal.FrontiersItemActor, p, yaw=math.degrees(ang), label="Log_%d" % i)
        set_prop(log_actor, "item_id", "log")

    musket = spawn(unreal.FrontiersFirearm, CAMP + unreal.Vector(180, -120, 60), yaw=15.0, label="Matchlock_Musket")
    spawn(unreal.RamrodTool, CAMP + unreal.Vector(200, -160, 40), yaw=15.0, label="Ramrod")
    spawn(unreal.PrimingFlaskTool, CAMP + unreal.Vector(160, -190, 40), label="PrimingFlask")
    spawn(unreal.MeleeTool, CAMP + unreal.Vector(-160, 160, 40), yaw=70.0, label="Hatchet")

    for i in range(2):
        fish = spawn(unreal.FrontiersItemActor, CAMP + unreal.Vector(-100 + i * 30, -220, 30), label="RawFish_%d" % i)
        set_prop(fish, "item_id", "fish_raw")
    return fire, musket


def build_range():
    # Firing line marker (a low rail) and targets down range along +X.
    rail = spawn(unreal.StaticMeshActor, RANGE_LINE + unreal.Vector(0, 0, 45), label="Range_FiringLine")
    rail.static_mesh_component.set_static_mesh(load_mesh("/Engine/BasicShapes/Cube.Cube"))
    rail.set_actor_scale3d(unreal.Vector(0.15, 4.0, 0.9))
    for i, d in enumerate(RANGE_TARGET_DISTANCES_M):
        offset_y = (i - 1) * 250.0
        t = spawn(unreal.ShootingTarget, RANGE_LINE + unreal.Vector(d * 100.0, offset_y, 0), yaw=0.0, label="Target_%dm" % d)
    # Spare musket balls and charges at the firing line.
    for i in range(6):
        b = spawn(unreal.MusketBallTool, RANGE_LINE + unreal.Vector(-30, -100 + i * 8, 100), label="Ball_%d" % i)
        set_prop(b, "item_id", "musket_ball")


def build_stream():
    for i in range(-4, 5):
        w = spawn(unreal.WaterSource, unreal.Vector(i * 600.0, STREAM_Y + math.sin(i * 0.7) * 120.0, -20.0), yaw=math.degrees(math.sin(i) * 0.15), label="Stream_%d" % (i + 4))


def build_resources():
    # Choppable pines around the clearing edge.
    for i in range(8):
        ang = i * (2 * math.pi / 8) + 0.2
        r = CLEARING_RADIUS - 300.0
        spawn(unreal.HarvestableResource, unreal.Vector(math.cos(ang) * r, math.sin(ang) * r, 0), yaw=i * 37.0, label="ChoppablePine_%d" % i)
    # Berry bushes in a sunny patch north of the camp and near the stream.
    for i in range(6):
        spawn(unreal.BerryBush, unreal.Vector(-2400 + i * 280, -1800 - (i % 2) * 220, 0), label="BerryBush_%d" % i)
    for i in range(3):
        g = spawn(unreal.FrontiersItemActor, unreal.Vector(-2000 + i * 160, -2300, 20), label="Groundnut_%d" % i)
        set_prop(g, "item_id", "groundnut")


def build_construction():
    spawn(unreal.PalisadeSection, PALISADE + unreal.Vector(0, 0, 130), yaw=0.0, label="Palisade_Outline")


def build(save=True):
    les = new_level()
    build_environment()
    build_forest()
    build_cabin()
    build_camp(None)
    build_range()
    build_stream()
    build_resources()
    build_construction()
    if save:
        les.save_current_level()
        log("saved %s. Next: Build > Build Lighting Only, then save again." % MAP_PATH)


if __name__ == "__main__":
    build()
