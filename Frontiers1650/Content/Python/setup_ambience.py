"""
Set up the island soundscape (AFrontiersAmbience) in the open level.

Run in the editor (Tools > Execute Python Script) after importing sounds into /Game/Audio/Ambience:
  Looping beds (any of these that exist are used; set to loop automatically):
    A_Wind_Pines      everywhere     wind through pine and oak canopy
    A_Surf            shore          surf / lapping water, played from the nearest shore point (directional)
    A_Forest_Birds    inland         daytime songbird bed
    A_Insects         inland         crickets / cicadas, quiet
    A_Marsh           shore          marsh birds, frogs, reeds
  One-shot calls (every asset whose name starts with the prefix joins that group):
    OS_Gull_*         shore          gulls, terns
    OS_Crow_*         inland         crows
    OS_Woodpecker_*   inland
    OS_Songbird_*     inland         single calls (cardinal, wren, chickadee)
    OS_Creak_*        everywhere     close branch and trunk creaks
Shore points come from SourceArt/Island/Masks/shore_points.csv (gen_shore_points.py).
Every sound must be logged in ASSET_ATTRIBUTION.md with its licence (CC0 / CC-BY only, no non-commercial).
"""
import csv
import os

import unreal

AUDIO = "/Game/Audio/Ambience"
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SHORE_CSV = os.path.join(PROJECT_DIR, "SourceArt", "Island", "Masks", "shore_points.csv")

Z = unreal.FrontiersAmbienceZone
LAYERS = [("A_Wind_Pines", 0.55, Z.EVERYWHERE, False), ("A_Surf", 0.9, Z.SHORE, True),
          ("A_Forest_Birds", 0.45, Z.INLAND, False), ("A_Insects", 0.25, Z.INLAND, False),
          ("A_Marsh", 0.4, Z.SHORE, False)]
# prefix, zone, min/max interval s, distance m, height m
ONESHOTS = [("OS_Gull_", Z.SHORE, 8, 25, (10, 40), (3, 20)), ("OS_Crow_", Z.INLAND, 15, 45, (20, 60), (5, 20)),
            ("OS_Woodpecker_", Z.INLAND, 20, 60, (15, 45), (3, 12)), ("OS_Songbird_", Z.INLAND, 5, 18, (8, 30), (2, 12)),
            ("OS_Creak_", Z.EVERYWHERE, 25, 70, (4, 15), (2, 8))]

eal = unreal.EditorAssetLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log("[setup_ambience] " + m)


def sound(name):
    path = "%s/%s" % (AUDIO, name)
    return eal.load_asset(path) if eal.does_asset_exist(path) else None


def sounds_with_prefix(prefix):
    out = []
    for p in eal.list_assets(AUDIO, recursive=True, include_folder=False):
        n = p.split("/")[-1].split(".")[0]
        if n.startswith(prefix):
            a = eal.load_asset(p)
            if isinstance(a, unreal.SoundBase):
                out.append(a)
    return out


def main():
    amb = None
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersAmbience):
            amb = a
    if not amb:
        amb = actor_sub.spawn_actor_from_class(unreal.FrontiersAmbience, unreal.Vector(0, 0, 0))
        amb.set_actor_label("Island_Ambience")

    layers = []
    for name, vol, zone, at_shore in LAYERS:
        s = sound(name)
        if not s:
            unreal.log_warning("[setup_ambience] missing %s/%s" % (AUDIO, name))
            continue
        if isinstance(s, unreal.SoundWave):
            s.set_editor_property("looping", True)
            eal.save_loaded_asset(s)
        L = unreal.FrontiersAmbienceLayer()
        L.set_editor_property("sound", s)
        L.set_editor_property("volume", vol)
        L.set_editor_property("zone", zone)
        try:
            L.set_editor_property("at_nearest_shore", at_shore)      # bool 'b' prefix is stripped in Python
        except Exception:  # noqa: BLE001
            L.set_editor_property("b_at_nearest_shore", at_shore)
        layers.append(L)
    amb.set_editor_property("sound_layers", layers)

    shots = []
    for prefix, zone, lo, hi, dist, height in ONESHOTS:
        ss = sounds_with_prefix(prefix)
        if not ss:
            continue
        O = unreal.FrontiersAmbienceOneShot()
        O.set_editor_property("sounds", ss)
        O.set_editor_property("zone", zone)
        O.set_editor_property("min_interval", float(lo))
        O.set_editor_property("max_interval", float(hi))
        O.set_editor_property("distance_range", unreal.Vector2D(dist[0] * 100.0, dist[1] * 100.0))
        O.set_editor_property("height_range", unreal.Vector2D(height[0] * 100.0, height[1] * 100.0))
        shots.append(O)
    amb.set_editor_property("one_shots", shots)

    pts = []
    if os.path.exists(SHORE_CSV):
        with open(SHORE_CSV) as f:
            for row in csv.DictReader(f):
                pts.append(unreal.Vector2D(float(row["x_cm"]), float(row["y_cm"])))
    amb.set_editor_property("shore_points", pts)
    log("ambience: %d beds, %d call groups, %d shore points" % (len(layers), len(shots), len(pts)))


if __name__ == "__main__":
    main()
