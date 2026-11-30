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
    # neb's prop sheet (2026-11-30, SourceArt/Props): the small ones are pickups
    "wash_tub": (8.0, 10.0), "crate_small": (9.0, 10.0), "powder_keg": (25.0, 14.0), "lantern": (1.2, 0.0),
    "bedroll": (3.0, 8.0), "pike": (2.6, 8.0), "hand_tools": (4.0, 6.0),
}
# big or fixed things: plain static mesh actors, not pickups
STATIC = {"workbench", "sawhorse", "crate", "tanning_rack", "cannon", "cannonballs", "bales", "signpost", "well",
          "handcart", "brush_pile", "log_stack", "fence_post_rail", "fence_wattle", "fence_split_rail"}
# straight runs: role -> bay length (cm); `count` bays laid end to end along the anchor's local X, no jitter
RUNS = {"fence_post_rail": 300.0, "fence_wattle": 242.0}

# vignettes: anchor label (prefix match), then (role, local x cm, local y cm, count)
COOK = [("pot", 70, 40, 1), ("bucket", -150, 90, 1), ("stool", 130, -130, 1), ("stool", -130, -150, 1),
        ("bowl", 110, -60, 2), ("spoon", 95, -40, 1), ("basket", 180, 70, 1), ("billet", -210, -40, 9),
        ("crock", 90, 150, 1), ("jug", -70, 175, 1), ("plate", -40, -120, 2)]
TENT = [("sack", 0, 230, 1), ("basket", 60, -230, 1), ("stool", -80, 240, 1), ("candle", 40, 250, 1), ("pipe", 70, 250, 1),
        ("bedroll", -70, -210, 1), ("lantern", 110, 230, 1), ("pike", 160, -280, 1)]
HOUSE = [("bucket", 0.30, 0.28, 1), ("stool", -0.25, 0.20, 2), ("crock", 0.32, -0.30, 1), ("sack", -0.32, -0.28, 1),
         ("chest", -0.05, -0.33, 1), ("basket", 0.10, 0.30, 1), ("candle", -0.05, -0.30, 1), ("jug", 0.28, -0.20, 1),
         ("tankard", 0.22, -0.25, 1), ("plate", 0.18, -0.15, 1)]
YARD = [("chopping_block", 350, 0, 1), ("billet", 420, 60, 14), ("sack", 300, -160, 2), ("rope", 380, -90, 1),
        # the work yard round the barn (all outside its 9 x 6 m footprint; the door at u -150..150 on +v stays clear)
        ("workbench", -380, 500, 1), ("sawhorse", 340, 520, 1), ("wash_tub", -600, 440, 1), ("tanning_rack", -640, 60, 1),
        ("handcart", 620, -380, 1), ("log_stack", 680, 260, 1), ("brush_pile", 1150, 0, 1), ("crate", -660, -400, 1),
        ("crate_small", -560, -440, 2), ("bales", -150, -500, 1), ("fence_wattle", -360, -760, 3),
        ("fence_post_rail", -450, 800, 3)]
GATE = [("signpost", 320, -420, 1), ("cannon", -460, -380, 1), ("cannonballs", -360, -470, 1), ("powder_keg", -560, -480, 1)]
# the far side of the tripod from the PlayerStart (neb spawned facing into the well, 2026-11-30)
CAMP = [("well", -650, 520, 1), ("wash_tub", -560, 380, 1)]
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


def _settle(a, gz):
    """Move a spawned prop so the bottom of its bounds sits 0.5 cm above the ground height gz."""
    o, e = a.get_actor_bounds(False)
    loc = a.get_actor_location()
    a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z + (gz + 0.5) - (o.z - e.z)), False, False)


def _spawn(mesh, loc, rot, role, area, placed):
    if role in STATIC:
        a = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
        a.static_mesh_component.set_static_mesh(mesh)
        a.set_actor_label("Prop_%s_%s_%d" % (area, role, len(placed)))
        a.set_folder_path("Props")
        placed.append(a)
        return a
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
    return a


def _lying_rot(mesh, yaw):
    """Rotation that lays the mesh's longest axis level, pointing along yaw (deg). Python Rotator is (roll, pitch, yaw)."""
    b = mesh.get_bounding_box()
    ext = (b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z)
    axis = ext.index(max(ext))
    if axis == 0:
        return unreal.Rotator(0.0, 0.0, yaw)
    if axis == 1:
        return unreal.Rotator(0.0, 0.0, yaw - 90.0)
    return unreal.Rotator(0.0, 90.0, yaw)


def billet_pile(area, xf, origin, u, v, count, meshes, rng, done, placed, occupied, ignore):
    """A stacked pile: rows of 5, 4, 3, 2 billets, all lying the same way, each row resting in the grooves of the one
    below with a little clearance, so no two start inside each other (overlapping physics bodies kick each other through
    the ground when they wake). 0.3.25: the old loose heap jittered 9-14 billets in a 70 cm square."""
    mesh0 = rng.choice(meshes["billet"])
    ensure_collision(mesh0, done)
    b = mesh0.get_bounding_box()
    ext = sorted((b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z))
    D, L = ext[1] * 1.04, ext[2]                     # diameter (larger cross extent, a little clearance), length
    yaw = rng.uniform(0, 360)
    c = unreal.MathLibrary.transform_location(xf, unreal.Vector(u, v, 0.0))
    du = (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)))
    dv = (-du[1], du[0])
    rows, left = [], count
    n = min(5, count)
    while left > 0 and n > 0:
        rows.append(min(n, left))
        left -= rows[-1]
        n -= 1
    s = D * 1.08
    under = {}
    for r, nr in enumerate(rows):
        for k in range(nr):
            off = (k - (nr - 1) / 2.0) * s
            along = rng.uniform(-4.0, 4.0)
            x = c.x + du[0] * along + dv[0] * off
            y = c.y + du[1] * along + dv[1] * off
            if r == 0:
                gz = ground(x, y, origin.z + 250.0, ignore)
                if gz is None:
                    continue
                z = gz + D / 2.0 + 0.5
            else:
                below = [under.get((r - 1, k)), under.get((r - 1, k + 1))]
                if None in below:
                    continue
                z = max(below) + D * 0.87
            under[(r, k)] = z
            mesh = rng.choice(meshes["billet"])
            ensure_collision(mesh, done)
            a = _spawn(mesh, unreal.Vector(x, y, z), _lying_rot(mesh, yaw + rng.uniform(-3, 3)), "billet", area, placed)
            o, e = a.get_actor_bounds(False)
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x + x - o.x, loc.y + y - o.y, loc.z + z - o.z), False, False)
    occupied.append((c.x, c.y, 0.5 * math.hypot(L, s * rows[0]) if rows else 0.0))


def place_group(area, anchor, entries, meshes, rng, done, placed, frac=None, occupied=None):
    """Each item gets its own footprint (circle round its bounds); a spot that would overlap an item already placed is
    re-drawn, then dropped, so no two props start inside each other."""
    occupied = [] if occupied is None else occupied
    xf = anchor.get_actor_transform()
    origin = anchor.get_actor_location()
    ignore = [anchor] if not frac else []
    for role, u, v, count in entries:
        if role not in meshes:
            continue
        if frac:
            u, v = u * frac[0], v * frac[1]
        if role == "billet" and count > 1:
            billet_pile(area, xf, origin, u, v, count, meshes, rng, done, placed, occupied, ignore)
            continue
        if role in RUNS:
            mesh = meshes[role][0]
            ensure_collision(mesh, done)
            yaw = anchor.get_actor_rotation().yaw
            for i in range(count):
                p = unreal.MathLibrary.transform_location(xf, unreal.Vector(u + i * RUNS[role], v, 0.0))
                gz = ground(p.x, p.y, origin.z + 120.0, ignore)
                if gz is not None:
                    _spawn(mesh, unreal.Vector(p.x, p.y, gz - 12.0), unreal.Rotator(0.0, 0.0, yaw), role, area, placed)
            continue
        for i in range(count):
            mesh = rng.choice(meshes[role])
            ensure_collision(mesh, done)
            b = mesh.get_bounding_box()
            lying = role == "cask" and i == 3
            rad = 0.5 * math.hypot(b.max.x - b.min.x, b.max.y - b.min.y)
            if lying:
                rad = 0.5 * max(b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z)
            spot = None
            for attempt in range(48):
                spread = (35.0 if count > 1 else 8.0) * (1.0 + attempt / 6.0)
                if attempt >= 24:          # blocked (spawn keep-out, another prop): look further out, up to ~10 m
                    spread = 60.0 * (attempt - 23)
                ju, jv = rng.uniform(-spread, spread), rng.uniform(-spread, spread)
                p = unreal.MathLibrary.transform_location(xf, unreal.Vector(u + ju, v + jv, 0.0))
                if all(math.hypot(p.x - ox, p.y - oy) > rad + orad + 2.0 for ox, oy, orad in occupied):
                    spot = p
                    break
            if spot is None:
                continue
            # outdoors start just above the ground so the trace can't land on the tripod crossbar or a barn eave (2026-11-30)
            gz = ground(spot.x, spot.y, origin.z + (150.0 if frac else (250.0 if area == "Wharf" else 60.0)), ignore)
            if gz is None:
                continue
            rot = _lying_rot(mesh, rng.uniform(0, 360)) if lying else unreal.Rotator(0.0, 0.0, rng.uniform(0, 360))
            a = _spawn(mesh, unreal.Vector(spot.x, spot.y, gz - b.min.z + 0.5), rot, role, area, placed)
            _settle(a, gz)
            occupied.append((spot.x, spot.y, rad))


def build(seed=1650):
    meshes = manifest()
    if not meshes:
        unreal.log_warning("[place_props] props_manifest.json lists no existing meshes yet")
        return 0
    rng = random.Random(seed)
    log("cleared %d old props" % clear())
    done, placed, occupied = set(), [], []
    actors = {a.get_actor_label(): a for a in actor_sub.get_all_level_actors()}
    # keep the player's spawn clear: neb spawned inside the new well (playtest 2026-11-30)
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.PlayerStart):
            c = a.get_actor_location()
            occupied.append((c.x, c.y, 450.0))
    for label, a in sorted(actors.items()):
        if label == "Stl_CookTripod":
            # the tripod's collision is one 1.8 m box over the hearth: nothing may start inside it
            c = a.get_actor_location()
            occupied.append((c.x, c.y, 128.0))
            place_group("Cook", a, COOK, meshes, rng, done, placed, occupied=occupied)
            place_group("Camp", a, CAMP, meshes, rng, done, placed, occupied=occupied)
        elif label.startswith("Stl_Tent"):
            place_group("Tent", a, TENT, meshes, rng, done, placed, occupied=occupied)
        elif label == "Stl_FieldBarn":
            place_group("Yard", a, YARD, meshes, rng, done, placed, occupied=occupied)
        elif label == "Stl_Gatehouse":
            place_group("Gate", a, GATE, meshes, rng, done, placed, occupied=occupied)
        elif label.startswith("Stl_") and label[4:] in HOUSE_DIMS:
            place_group("House", a, HOUSE, meshes, rng, done, placed, frac=HOUSE_DIMS[label[4:]], occupied=occupied)
        elif label == "Stl_Wharf":
            # the landward end: from the wharf's centre toward the camp, past its half length
            c = a.get_actor_location()
            d = math.hypot(c.x, c.y) or 1.0
            ext = a.get_actor_bounds(False)[1]
            reach = max(ext.x, ext.y) + 250.0
            pos = unreal.Vector(c.x - c.x / d * reach, c.y - c.y / d * reach, c.z)
            tmp = actor_sub.spawn_actor_from_class(unreal.TargetPoint, pos, unreal.Rotator(0, 0, math.degrees(math.atan2(-c.y, -c.x))))
            place_group("Wharf", tmp, WHARF, meshes, rng, done, placed, occupied=occupied)
            actor_sub.destroy_actor(tmp)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    by_area = {}
    for a in placed:
        k = a.get_actor_label().split("_")[1]
        by_area[k] = by_area.get(k, 0) + 1
    log("placed %d props %s; roles with meshes: %s" % (len(placed), by_area, sorted(meshes)))
    return len(placed)
