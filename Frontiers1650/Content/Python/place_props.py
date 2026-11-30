"""
Scattered, pick-up-able props around the settlement: the cook fire, the wharf landing, the tents, inside each house and
a woodpile by the barn. Full editor, island level open, after build_settlement.py. build(). Re-runnable: everything it
places is labelled "Prop_*" (folder Props) and is replaced.

Every prop is an AFrontiersPickup (physics, magnetic free grip, hover outline), so it can be picked up, carried, dropped
and thrown; heavy ones (cask, iron pot, full sack) trail the hand. Meshes come from props_manifest.json (role -> asset
path), filled in when the props are imported (CC0 models, see ASSET_ATTRIBUTION.md). Roles with no mesh yet are
skipped, so the script can run before every prop exists. Each mesh needs simple collision (convex), as all pickups do;
the script adds convex hulls when a mesh has none.

Props are set on the ground (or a house floor) by a trace straight down, bottom of the mesh on the surface, with random
yaw and a little jitter so no two groups look stamped.
"""
import json
import math
import os
import random

import unreal

EAL = unreal.EditorAssetLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "props_manifest.json")

# role: (mass kg, follow speed; 0 = rigid in the hand)
ROLES = {
    "bucket": (2.5, 0.0), "stool": (3.0, 6.0), "crock": (2.0, 0.0), "jug": (1.6, 0.0), "bowl": (0.4, 0.0),
    "plate": (0.6, 0.0), "tankard": (0.5, 0.0), "spoon": (0.1, 0.0), "pot": (9.0, 10.0), "basket": (1.0, 0.0),
    "sack": (25.0, 12.0), "cask": (35.0, 14.0), "billet": (2.5, 0.0), "chest": (12.0, 10.0), "bottle": (1.0, 0.0),
    "pipe": (0.05, 0.0), "candle": (0.3, 0.0), "chopping_block": (30.0, 14.0), "rope": (2.0, 0.0),
}

# vignettes: anchor label (prefix match), then (role, local x cm, local y cm, count)
COOK = [("pot", 70, 40, 1), ("bucket", -150, 90, 1), ("stool", 130, -130, 1), ("stool", -130, -150, 1),
        ("bowl", 110, -60, 2), ("spoon", 95, -40, 1), ("basket", 180, 70, 1), ("billet", -210, -40, 9),
        ("crock", 90, 150, 1), ("jug", -70, 175, 1), ("plate", -40, -120, 2)]
TENT = [("sack", 0, 230, 1), ("basket", 60, -230, 1), ("stool", -80, 240, 1), ("candle", 40, 250, 1), ("pipe", 70, 250, 1)]
HOUSE = [("bucket", 0.30, 0.28, 1), ("stool", -0.25, 0.20, 2), ("crock", 0.32, -0.30, 1), ("sack", -0.32, -0.28, 1),
         ("chest", -0.05, -0.33, 1), ("basket", 0.10, 0.30, 1), ("candle", -0.05, -0.30, 1), ("jug", 0.28, -0.20, 1),
         ("tankard", 0.22, -0.25, 1), ("plate", 0.18, -0.15, 1)]
YARD = [("chopping_block", 350, 0, 1), ("billet", 420, 60, 14), ("sack", 300, -160, 2), ("rope", 380, -90, 1)]
WHARF = [("cask", 0, 0, 4), ("sack", 120, 140, 4), ("rope", -80, 160, 1), ("bottle", 60, -120, 2), ("jug", 30, -160, 1)]
HOUSE_DIMS = {"SmallHouse": (600, 450), "WattleDaubCottage": (560, 420), "Farmhouse": (840, 520),
              "GovernorsHouse": (960, 600), "MeetingHouse": (1100, 720)}


def log(m):
    unreal.log("[place_props] " + m)


def manifest():
    if not os.path.exists(MANIFEST):
        return {}
    roles = json.load(open(MANIFEST))
    out = {}
    for role, path in roles.items():
        if role.startswith("_"):
            continue
        paths = path if isinstance(path, list) else [path]
        meshes = [EAL.load_asset(p) for p in paths if EAL.does_asset_exist(p)]
        if meshes:
            out[role] = meshes
    return out


def ensure_collision(mesh, done):
    k = mesh.get_path_name()
    if k in done:
        return
    done.add(k)
    if sm_sub.get_convex_collision_count(mesh) + sm_sub.get_simple_collision_count(mesh) > 0:
        return
    try:
        if not sm_sub.set_convex_decomposition_collisions(mesh, 4, 12, 100000):
            raise RuntimeError("false")
    except Exception:  # noqa: BLE001
        sm_sub.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
    EAL.save_loaded_asset(mesh)


_SKY = []


def ground(x, y, z_from, ignore):
    # Every trace used to start inside SkyDome (a huge Engine sphere with simple collision) and report an initial
    # overlap at the start point, so every prop floated at the trace start (2026-11-30). Ignore it and trace complex.
    if not _SKY:
        _SKY.extend(a for a in actor_sub.get_all_level_actors() if a.get_actor_label() in ("SkyDome", "SkySphere"))
    hit = unreal.SystemLibrary.line_trace_single(
        unreal.EditorLevelLibrary.get_editor_world(), unreal.Vector(x, y, z_from), unreal.Vector(x, y, z_from - 2000.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, list(ignore) + _SKY, unreal.DrawDebugTrace.NONE, True)
    if not hit:
        return None
    t = hit.to_tuple()
    if not t[0]:   # no blocking hit (e.g. the terrain collision isn't ready yet): the location is then the trace start
        return None
    for v in t:
        if isinstance(v, unreal.Vector) and abs(v.x - x) < 1 and abs(v.y - y) < 1:
            return v.z
    return None


def clear():
    n = 0
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label().startswith("Prop_"):
            actor_sub.destroy_actor(a)
            n += 1
    return n


def place_group(area, anchor, entries, meshes, rng, done, placed, frac=None):
    xf = anchor.get_actor_transform()
    origin = anchor.get_actor_location()
    for role, u, v, count in entries:
        if role not in meshes:
            continue
        if frac:
            u, v = u * frac[0], v * frac[1]
        for i in range(count):
            mesh = rng.choice(meshes[role])
            ensure_collision(mesh, done)
            # small piles: each extra item a little apart, billets in a loose heap
            ju, jv = (rng.uniform(-35, 35), rng.uniform(-35, 35)) if count > 1 else (rng.uniform(-8, 8), rng.uniform(-8, 8))
            p = unreal.MathLibrary.transform_location(xf, unreal.Vector(u + ju, v + jv, 0.0))
            # outdoors start just above the ground so the trace can't land on the cook tripod's crossbar or a barn
            # eave (cook / yard props sat 1.5-3 m up, 2026-11-30); the wharf deck and house floors need the higher start
            z_from = origin.z + (150.0 if frac else (250.0 if area == "Wharf" else 60.0))
            gz = ground(p.x, p.y, z_from, [anchor] if not frac else [])
            if gz is None:
                continue
            b = mesh.get_bounding_box()
            stack = (i // 5) * 12.0 if role == "billet" else 0.0
            loc = unreal.Vector(p.x, p.y, gz - b.min.z + 0.5 + stack)
            rot = unreal.Rotator(0.0, 0.0, rng.uniform(0, 360))
            if role in ("billet",) or (role == "cask" and i == 3):
                # lying down: keep the mesh's longest axis horizontal. Pitching a mesh that is already long along X
                # stood the billets on end 1.3-1.6 m up (2026-11-30).
                ex, ez = b.max.x - b.min.x, b.max.z - b.min.z
                if ez > ex:          # modelled upright (cask): tip it over onto its side
                    rot = unreal.Rotator(90.0, 0.0, rng.uniform(0, 360))
                    loc.z = gz + ex * 0.5 + 0.5 + stack
                else:                # modelled lying (split log): yaw only, resting on its own bottom
                    loc.z = gz - b.min.z + 0.5 + stack
            a = actor_sub.spawn_actor_from_class(unreal.FrontiersPickup, loc, rot)
            mass, follow = ROLES.get(role, (1.0, 0.0))
            a.set_editor_property("pickup_mesh", mesh)
            a.set_editor_property("mass_kg", mass)
            grip = a.get_editor_property("grip")
            if grip:
                grip.set_editor_property("follow_speed", follow)
            a.set_actor_label("Prop_%s_%s_%d" % (area, role, len(placed)))
            a.set_folder_path("Props")
            placed.append(a)


def build(seed=1650):
    meshes = manifest()
    if not meshes:
        unreal.log_warning("[place_props] props_manifest.json lists no existing meshes yet")
        return 0
    rng = random.Random(seed)
    log("cleared %d old props" % clear())
    done, placed = set(), []
    actors = {a.get_actor_label(): a for a in actor_sub.get_all_level_actors()}
    for label, a in sorted(actors.items()):
        if label == "Stl_CookTripod":
            place_group("Cook", a, COOK, meshes, rng, done, placed)
        elif label.startswith("Stl_Tent"):
            place_group("Tent", a, TENT, meshes, rng, done, placed)
        elif label == "Stl_FieldBarn":
            place_group("Yard", a, YARD, meshes, rng, done, placed)
        elif label.startswith("Stl_") and label[4:] in HOUSE_DIMS:
            place_group("House", a, HOUSE, meshes, rng, done, placed, frac=HOUSE_DIMS[label[4:]])
        elif label == "Stl_Wharf":
            # the landward end: from the wharf's centre toward the camp, past its half length
            c = a.get_actor_location()
            d = math.hypot(c.x, c.y) or 1.0
            ext = a.get_actor_bounds(False)[1]
            reach = max(ext.x, ext.y) + 250.0
            pos = unreal.Vector(c.x - c.x / d * reach, c.y - c.y / d * reach, c.z)
            tmp = actor_sub.spawn_actor_from_class(unreal.TargetPoint, pos, unreal.Rotator(0, 0, math.degrees(math.atan2(-c.y, -c.x))))
            place_group("Wharf", tmp, WHARF, meshes, rng, done, placed)
            actor_sub.destroy_actor(tmp)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    by_area = {}
    for a in placed:
        k = a.get_actor_label().split("_")[1]
        by_area[k] = by_area.get(k, 0) + 1
    log("placed %d props %s; roles with meshes: %s" % (len(placed), by_area, sorted(meshes)))
    return len(placed)
