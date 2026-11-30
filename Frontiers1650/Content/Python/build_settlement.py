"""
Frontiers: 1650 - a small fortified English settlement at the Roanoke camp, from the imported building set
(import_buildings.py). Full editor, VerticalSlice. build(). Re-runnable: every actor it places is labelled "Stl_*" and
is deleted and placed again; moved gameplay actors go to fixed spots.

1. Gate leaves: the gatehouse mesh has its two leaves baked in, closed, which shut the fort. They are cut out of
   SM_Bld_PalisadeGate (all LODs; the passage then uses complex collision) and turned into two hinged leaf meshes
   (SM_Bld_PalisadeGate_LeafL/R, pivot on the hinge) for AFrontiersHingedDoor.
2. Blueprints (/Game/Blueprints/Buildings): BP_Bld_<Name> (StaticMeshActor children, tag F1650.ClearsVegetation so the
   instance field leaves the ground under them clear), BP_Door_<House> + BP_Door_GateLeafL/R (AFrontiersHingedDoor
   children), BP_Ladder (component tag "Climbable").
3. Layout, in a "fort frame" whose +u points from the fort centre (world origin, the camp) to the nearest deep water of
   the sound, where the wharf goes: palisade ring R = 32 m with the gatehouse facing the wharf and a watch tower inside
   the front-right wall; Governor's house at the back, Small house (replaces the placeholder settler house), Meeting
   house and Wattle-and-daub cottage around the camp, doors toward the fire; tents and cook tripod by the fire; the
   shooting range along the right-hand wall; berry bushes and groundnuts as a kitchen garden; Farmhouse and Field barn
   outside, flanking the path to the wharf; Wharf (deck 0.75 m above the sound) and Boat shed at the shore.
4. Choppable trees move outside the ring; the vegetation field is rebuilt (clear zones); level saved.
Writes Saved/settlement_layout.json (spawn points for screenshots).
"""
import json
import math
import os

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
ART = "/Game/Art/Buildings"
BPDIR = "/Game/Blueprints/Buildings"
CLEAR_TAG = "F1650.ClearsVegetation"
SEA = -297.3
R = 3200.0
HOUSES = ("SmallHouse", "WattleDaubCottage", "Farmhouse", "GovernorsHouse", "MeetingHouse")
# wall rectangle and wall height (cm) from gen_buildings.py house(W, D, H): Custom Primitive Data 0..2 on each house,
# read by M_Buildings_Trim's InteriorShade (atlas_interiors.py) to darken what is inside the walls.
HOUSE_DIMS = {"SmallHouse": (600, 450, 240), "WattleDaubCottage": (560, 420, 230), "Farmhouse": (840, 520, 250),
              "GovernorsHouse": (960, 600, 440), "MeetingHouse": (1100, 720, 340)}
RING_CSV = "SourceArt/Buildings/Layout/palisade_ring.csv"
BUILDINGS = HOUSES + ("FieldBarn", "PalisadeWall", "PalisadeGate", "WatchTower", "Tent", "CookTripod", "Wharf", "BoatShed")
# gate leaf box in the gate mesh (UE cm; the leaves sit in the passage, |x| < 1.6 m, battens on the +Y = inside face)
LEAF_BOX = (-160.0, 160.0, -3.0, 20.0, -2.0, 296.0)
HINGE_X, HINGE_Y = 158.0, 5.0


def log(m):
    unreal.log("[settlement] " + m)


def ensure_dir(p):
    if not EAL.does_directory_exist(p):
        EAL.make_directory(p)


# ------------------------------------------------------------------ 1. gate leaves

def _pid(i):
    p = unreal.PolygonID()
    p.set_editor_property("id_value", i)
    return p


def _poly_points(d, pid):
    return [d.get_vertex_position(v) for v in d.get_polygon_vertices(pid)]


def _inside(pts, box):
    x0, x1, y0, y1, z0, z1 = box
    return all(x0 <= p.x <= x1 and y0 <= p.y <= y1 and z0 <= p.z <= z1 for p in pts)


def _filter(d, keep):
    """Delete every polygon for which keep(points) is False. Returns (kept, deleted)."""
    kept = deleted = 0
    for i in range(d.get_polygon_count() + 64):  # ids are contiguous after import; a little slack
        pid = _pid(i)
        if not d.is_polygon_valid(pid):
            continue
        if keep(_poly_points(d, pid)):
            kept += 1
        else:
            d.delete_polygon(pid)
            deleted += 1
    return kept, deleted


def _descs(mesh, n):
    return [mesh.get_static_mesh_description(i) for i in range(n)]


def split_gate():
    gate = EAL.load_asset(ART + "/SM_Bld_PalisadeGate")
    n = gate.get_num_lods()
    d0 = gate.get_static_mesh_description(0)
    in_box = sum(1 for i in range(d0.get_polygon_count()) if d0.is_polygon_valid(_pid(i)) and _inside(_poly_points(d0, _pid(i)), LEAF_BOX))
    if in_box == 0 and EAL.does_asset_exist(ART + "/SM_Bld_PalisadeGate_LeafL"):
        log("gate already split")
        return
    # leaf meshes first (from the untouched gate)
    for side, sx in (("L", -1.0), ("R", 1.0)):
        path = "%s/SM_Bld_PalisadeGate_Leaf%s" % (ART, side)
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        leaf = EAL.duplicate_asset(gate.get_path_name().split(".")[0], path)
        box = (0.0, 160.0, LEAF_BOX[2], LEAF_BOX[3], LEAF_BOX[4], LEAF_BOX[5]) if sx > 0 else (-160.0, 0.0) + LEAF_BOX[2:]
        descs = _descs(leaf, min(2, n))
        for d in descs:
            _filter(d, lambda pts, b=box: _inside(pts, b))
            # pivot on the hinge; the right leaf is turned 180 deg so both leaves run along +X from the hinge
            for vi in range(d.get_vertex_count() + 64):
                v = unreal.VertexID()
                v.set_editor_property("id_value", vi)
                if not d.is_vertex_valid(v):
                    continue
                p = d.get_vertex_position(v)
                x, y = p.x - sx * HINGE_X, p.y - HINGE_Y
                if sx > 0:
                    x, y = -x, -y
                d.set_vertex_position(v, unreal.Vector(x, y, p.z))
            if sx > 0:  # a 180 deg turn keeps winding; normals/tangents are rebuilt by the mesh build
                pass
        leaf.build_from_static_mesh_descriptions(descs, False, False)
        sm_sub.remove_collisions(leaf)
        sm_sub.add_simple_collisions(leaf, unreal.ScriptCollisionShapeType.BOX)
        EAL.save_loaded_asset(leaf)
        b = leaf.get_bounding_box()
        log("SM_Bld_PalisadeGate_Leaf%s: %d LODs, bounds %s .. %s" % (side, leaf.get_num_lods(), b.min, b.max))
    descs = _descs(gate, n)
    tot = 0
    for d in descs:
        k, dl = _filter(d, lambda pts: not _inside(pts, LEAF_BOX))
        tot += dl
    gate.build_from_static_mesh_descriptions(descs, False, False)
    bs = gate.get_editor_property("body_setup")
    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(gate)
    log("gatehouse: leaves cut out (%d polys over %d LODs), passage uses complex collision" % (tot, n))


# ------------------------------------------------------------------ 2. blueprints

def bp_class(path):
    return EAL.load_blueprint_class(path)


def component_templates(bp):
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    out = {}
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)
        obj = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        if obj:
            out[str(unreal.SubobjectDataBlueprintFunctionLibrary.get_variable_name(data))] = obj
    return out


def make_bp(name, parent):
    ensure_dir(BPDIR)
    path = BPDIR + "/" + name
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", parent)
    return AT.create_asset(name, BPDIR, unreal.Blueprint, f)


def finish(bp):
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)


def mesh_bp(name, mesh_name, tags=(CLEAR_TAG,), comp_tags=(), no_collision=False):
    bp = make_bp(name, unreal.StaticMeshActor)
    c = component_templates(bp)["StaticMeshComponent"]
    c.set_editor_property("static_mesh", EAL.load_asset(ART + "/SM_Bld_" + mesh_name))
    c.set_editor_property("component_tags", list(comp_tags))
    if no_collision:
        c.set_collision_profile_name("NoCollision")
    if mesh_name in HOUSE_DIMS:
        w, dd, h = HOUSE_DIMS[mesh_name]
        try:
            cpd = unreal.CustomPrimitiveData()
            cpd.set_editor_property("data", [w / 2.0, dd / 2.0, float(h)])
            c.set_editor_property("custom_primitive_data", cpd)
        except Exception as e:  # placed actors get it in place_house_data() anyway
            log("custom primitive data on the %s template failed: %r" % (mesh_name, e))
    d = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))
    d.set_editor_property("tags", list(tags))
    finish(bp)
    return bp


def door_bp(name, mesh_path, ring, latch, max_angle=105.0, open_sign=-1.0, stiffness=140.0, friction=1.6):
    bp = make_bp(name, unreal.FrontiersHingedDoor)
    comps = component_templates(bp)
    leaf = comps["LeafMesh"]
    leaf.set_editor_property("static_mesh", EAL.load_asset(mesh_path))
    leaf.set_editor_property("relative_location", unreal.Vector(0, 0, 0))
    leaf.set_editor_property("relative_scale3d", unreal.Vector(1, 1, 1))
    comps["PullRing"].set_editor_property("relative_location", ring)
    comps["Latch"].set_editor_property("relative_location", latch)
    d = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))
    d.set_editor_property("max_angle", max_angle)
    d.set_editor_property("open_sign", open_sign)
    d.set_editor_property("follow_stiffness", stiffness)
    d.set_editor_property("hinge_friction", friction)
    finish(bp)
    return bp


def build_blueprints():
    out = {}
    for n in BUILDINGS:
        out[n] = mesh_bp("BP_Bld_" + n, n, no_collision=(n == "CookTripod"))
    out["Ladder"] = mesh_bp("BP_Ladder", "Ladder", tags=(), comp_tags=("Climbable",))
    for h in HOUSES:
        b = EAL.load_asset("%s/SM_Bld_%s_Door" % (ART, h)).get_bounding_box()
        free = b.max.x - 13.0
        # outside face is +Y (the house front), inside -Y; handles near the free edge at ~1 m
        out["Door_" + h] = door_bp("BP_Door_" + h, "%s/SM_Bld_%s_Door" % (ART, h),
                                   unreal.Vector(free, 9.0, 100.0), unreal.Vector(free, -11.0, 100.0))
    # gate leaves: 1.56 m x 2.9 m plank leaves, heavy; the fort inside is the gate's +Y.
    # Left leaf (actor yaw = gate yaw): local +Y = inside, so +1 swings it inward.
    # Right leaf (actor turned 180): local -Y = inside, so -1.
    out["GateLeafL"] = door_bp("BP_Door_GateLeafL", ART + "/SM_Bld_PalisadeGate_LeafL",
                               unreal.Vector(135.0, -16.0, 110.0), unreal.Vector(135.0, 18.0, 110.0),
                               max_angle=95.0, open_sign=1.0, stiffness=60.0, friction=2.2)
    out["GateLeafR"] = door_bp("BP_Door_GateLeafR", ART + "/SM_Bld_PalisadeGate_LeafR",
                               unreal.Vector(135.0, 16.0, 110.0), unreal.Vector(135.0, -18.0, 110.0),
                               max_angle=95.0, open_sign=-1.0, stiffness=60.0, friction=2.2)
    log("blueprints: %d (%s)" % (len(out), ", ".join(sorted(out))))
    return {k: unreal.BlueprintEditorLibrary.generated_class(v) for k, v in out.items()}


# ------------------------------------------------------------------ 3. layout helpers

class Ground:
    def __init__(self):
        self.world = unreal.EditorLevelLibrary.get_editor_world()
        # near terrain tiles only: SM_Isl_Far (the coarse whole-island mesh, ~1.5 m lower at the camp) is ignored
        self.ignore = [a for a in actor_sub.get_all_level_actors()
                       if not a.get_actor_label().startswith("SM_Isl") or "Far" in a.get_actor_label()]
        # A run on 2026-11-29 got the whole fort ~1.5 m low (near-tile collision not ready, the far mesh answered).
        # Refuse to lay anything out unless the camp ground reads where it should (Z ~ 0).
        z0 = self.z(0.0, 0.0, fallback=-99999.0)
        if abs(z0) > 60.0:
            raise RuntimeError("terrain trace at the camp gave %.0f cm (expected ~0); collision not ready, re-run" % z0)

    def z(self, x, y, fallback=0.0):
        hit = unreal.SystemLibrary.line_trace_single(self.world, unreal.Vector(x, y, 4000), unreal.Vector(x, y, -4000),
                                                     unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, self.ignore,
                                                     unreal.DrawDebugTrace.NONE, True)
        return hit.to_tuple()[5].z if hit else fallback


def find_sound(g):
    """Direction (deg) and distance to the nearest deep water: ground below sea - 30 cm for 40 m in a row."""
    best = None
    for yaw in range(0, 360, 5):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        run = 0
        first = None
        for r in range(15000, 70000, 200):
            if g.z(r * c, r * s, 0.0) < SEA - 30:
                first = first if run else r
                run += 200
                if run >= 4000:
                    break
            else:
                run = 0
        if run >= 4000 and (best is None or first < best[1]):
            best = (yaw, first)
    return best


def yaw_for(local_axis_deg, world_deg):
    return (world_deg - local_axis_deg + 540.0) % 360.0 - 180.0


def footprint_z(g, cls_bounds, x, y, yaw, sink=3.0, floor=False):
    """Ground height for a building: lowest point under it minus `sink`, or for a house with a plank floor (2 cm above
    its origin) the highest point under the inner footprint, so the terrain never pokes through the floor (the walls
    and sills reach 30 cm below the origin and hide the gap on the low side)."""
    b = cls_bounds
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    zs = []
    k = 0.6 if floor else 1.0
    for lx in (b.min.x * k, 0.0, b.max.x * k):
        for ly in (b.min.y * k, 0.0, b.max.y * k):
            zs.append(g.z(x + lx * c - ly * s, y + lx * s + ly * c))
    if floor:
        if max(zs) - min(zs) > 25.0:
            log("WARNING: %.0f cm of slope under a house at (%.0f, %.0f)" % (max(zs) - min(zs), x, y))
        return max(zs)
    return min(zs) - sink


def spawn(cls, label, x, y, z, yaw):
    a = actor_sub.spawn_actor_from_class(cls, unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw))
    a.set_actor_label("Stl_" + label)
    a.set_folder_path("Settlement")
    return a


def local_to_world(x, y, z, yaw, lx, ly, lz=0.0):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return x + lx * c - ly * s, y + lx * s + ly * c, z + lz


# ------------------------------------------------------------------ 4. build

def fix_material_usage():
    """The deadfall instances (HISM) use MI_Buildings_Atlas; cooked builds need the usage flag saved on the parent."""
    m = EAL.load_asset("/Game/Materials/Buildings/M_Buildings_Trim")
    if m:
        was = m.get_editor_property("used_with_instanced_static_meshes")
        m.set_editor_property("used_with_instanced_static_meshes", True)
        unreal.MaterialEditingLibrary.recompile_material(m)
        EAL.save_loaded_asset(m, False)  # save even if not dirty: the flag may be set in memory only
        log("M_Buildings_Trim: used with instanced static meshes (was %s in memory), saved" % was)


_wait = {"handle": None, "ticks": 0}


def _camp_ground_ready():
    world = unreal.EditorLevelLibrary.get_editor_world()
    tiles = [a for a in actor_sub.get_all_level_actors() if a.get_actor_label().startswith("SM_Isl") and "Far" not in a.get_actor_label()]
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(0, 0, 4000), unreal.Vector(0, 0, -4000),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True,
                                                 [a for a in actor_sub.get_all_level_actors() if a not in tiles],
                                                 unreal.DrawDebugTrace.NONE, True)
    return bool(hit) and abs(hit.to_tuple()[5].z) < 60.0


def build():
    """Open the map; lay out once the terrain collision answers (it can lag the map load by a few frames)."""
    fix_material_usage()
    les.load_level("/Game/Maps/VerticalSlice")
    if _camp_ground_ready():
        _layout()
        return None
    log("terrain collision not ready yet; waiting on editor ticks")

    def tick(dt):
        _wait["ticks"] += 1
        if not _camp_ground_ready() and _wait["ticks"] < 900:
            return
        unreal.unregister_slate_post_tick_callback(_wait["handle"])
        try:
            log("terrain ready after %d ticks" % _wait["ticks"])
            _layout()
            unreal.log("[runner] build_settlement finished")
        except Exception:
            import traceback
            unreal.log_error("[runner] " + traceback.format_exc())
        finally:
            if os.environ.get("F1650_PY_MODULE"):
                unreal.SystemLibrary.quit_editor()
    _wait["handle"] = unreal.register_slate_post_tick_callback(tick)
    return "deferred"


def _layout():
    split_gate()
    cls = build_blueprints()
    bounds = {n: EAL.load_asset(ART + "/SM_Bld_" + n).get_bounding_box() for n in BUILDINGS}

    actors = actor_sub.get_all_level_actors()
    for a in actors:
        lbl = a.get_actor_label()
        if lbl.startswith("Stl_") or lbl in ("SettlerHouse", "SettlerHouse_Door"):
            actor_sub.destroy_actor(a)
    actors = actor_sub.get_all_level_actors()
    by_label = {a.get_actor_label(): a for a in actors}
    g = Ground()

    sound = find_sound(g)
    if not sound:
        raise RuntimeError("no deep water found within 700 m")
    phi, shore_r = sound
    log("nearest deep water: yaw %d deg at %.0f m" % (phi, shore_r / 100))
    du = (math.cos(math.radians(phi)), math.sin(math.radians(phi)))
    dv = (-du[1], du[0])

    def W(u, v):
        return u * du[0] + v * dv[0], u * du[1] + v * dv[1]

    def ang(u, v):  # world angle (deg) of a fort-frame direction
        x, y = W(u, v)
        return math.degrees(math.atan2(y, x))

    placed = []

    def put(name, label, u, v, face_world_deg, local_axis_deg, sink=3.0, z=None):
        x, y = W(u, v)
        yaw = yaw_for(local_axis_deg, face_world_deg)
        zz = footprint_z(g, bounds[name], x, y, yaw, sink, floor=name in HOUSES) if z is None else z
        a = spawn(cls[name], label, x, y, zz, yaw)
        placed.append(a)
        return a, x, y, zz, yaw

    def toward_centre(u, v):
        return math.degrees(math.atan2(-W(u, v)[1], -W(u, v)[0]))

    # palisade ring: 52 straight 4 m runs (chord 3.86 m, 14 cm overlap), rails (+Y) inside; gate in the +u gap
    n = 52
    da = 360.0 / n
    walls = 0
    ring = []
    for k in range(n):
        rel = da * (k + 0.5)
        rel = (rel + 180.0) % 360.0 - 180.0
        if abs(rel) < 4.0:
            continue
        a_w = phi + rel
        c, s = math.cos(math.radians(a_w)), math.sin(math.radians(a_w))
        x, y = R * c, R * s
        yaw = yaw_for(90.0, a_w + 180.0)
        zs = [g.z(x + t * -s, y + t * c) for t in (-190.0, 0.0, 190.0)]
        ring.append((x, y, min(zs) - 8.0, yaw))
        walls += 1
    # one instance field for the whole ring: 1 draw (+ shadow) per LOD instead of 50 actors
    csv = os.path.join(PROJECT_DIR, RING_CSV)
    os.makedirs(os.path.dirname(csv), exist_ok=True)
    with open(csv, "w", newline="") as f:
        f.write("x_cm,y_cm,z_cm,yaw_deg,scale" + chr(10))
        for (x, y, z, yaw) in ring:
            f.write("%.1f,%.1f,%.1f,%.3f,1.0" % (x, y, z, yaw) + chr(10))
    field = actor_sub.spawn_actor_from_class(unreal.FrontiersInstanceField, unreal.Vector(0, 0, 0))
    field.set_actor_label("Stl_PalisadeRing")
    field.set_folder_path("Settlement")
    st = unreal.FrontiersInstanceSet()
    st.set_editor_property("name", "PalisadeWall")
    st.set_editor_property("mesh", EAL.load_asset(ART + "/SM_Bld_PalisadeWall"))
    st.set_editor_property("csv_path", RING_CSV)
    st.set_editor_property("cull_start", 0.0)
    st.set_editor_property("cull_end", 0.0)
    st.set_editor_property("collision", True)
    st.set_editor_property("cast_shadow", True)
    field.set_editor_property("sets", [st])
    field.set_editor_property("static_shadow_radius", 1.0e9)
    field.set_editor_property("tags", [CLEAR_TAG])
    log("palisade ring: %d instances in one field (%s)" % (field.rebuild(), RING_CSV))
    placed.append(field)
    gate, gx, gy, gz, gyaw = put("PalisadeGate", "Gatehouse", R - 20.0, 0.0, phi + 180.0, 90.0, sink=6.0)
    for side, sx in (("L", -1.0), ("R", 1.0)):
        hx, hy, hz = local_to_world(gx, gy, gz, gyaw, sx * HINGE_X, HINGE_Y)
        leaf = spawn(cls["GateLeaf" + side], "Gate_Leaf" + side, hx, hy, hz, gyaw + (180.0 if sx > 0 else 0.0))
        leaf.set_editor_property("angle", 85.0)  # the fort gate stands open by day
        placed.append(leaf)
    tower_a = phi - 48.0
    tu, tv = 2850.0 * math.cos(math.radians(-48.0)), 2850.0 * math.sin(math.radians(-48.0))
    put("WatchTower", "WatchTower", tu, tv, toward_centre(tu, tv), 90.0, sink=10.0)

    # houses: front (door) is local +Y, facing the fire
    house_spots = {
        "GovernorsHouse": (-2150.0, 150.0),
        "SmallHouse": (-1250.0, 1750.0),
        "MeetingHouse": (650.0, 2150.0),
        "WattleDaubCottage": (1900.0, 1350.0),
    }
    homes = {}
    def house_data(a, h):
        w, dd, hh = HOUSE_DIMS[h]
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        for i, v in enumerate((w / 2.0, dd / 2.0, float(hh))):
            c.set_custom_primitive_data_float(i, v)

    for h, (u, v) in house_spots.items():
        a, x, y, z, yaw = put(h, h, u, v, toward_centre(u, v), 90.0)
        house_data(a, h)
        homes[h] = (x, y, z, yaw)

    # farm outside, flanking the path to the wharf (doors toward the path)
    fu, fv = 5600.0, 2000.0
    a, x, y, z, yaw = put("Farmhouse", "Farmhouse", fu, fv, ang(0, -1), 90.0)
    house_data(a, "Farmhouse")
    homes["Farmhouse"] = (x, y, z, yaw)
    put("FieldBarn", "FieldBarn", 5300.0, -2100.0, ang(0, 1), 90.0)

    # doors at the DoorHinge sockets; Governor's loft ladder at its socket
    for h, (x, y, z, yaw) in homes.items():
        s = EAL.load_asset("%s/SM_Bld_%s" % (ART, h)).find_socket("DoorHinge")
        p = s.get_editor_property("relative_location")
        dx, dy, dz = local_to_world(x, y, z, yaw, p.x, p.y, p.z)
        door = spawn(cls["Door_" + h], h + "_Door", dx, dy, dz, yaw)
        if h == "SmallHouse":
            door.set_editor_property("angle", 65.0)
        placed.append(door)
    x, y, z, yaw = homes["GovernorsHouse"]
    s = EAL.load_asset(ART + "/SM_Bld_GovernorsHouse").find_socket("Ladder")
    if s:
        p = s.get_editor_property("relative_location")
        lx, ly, lz = local_to_world(x, y, z, yaw, p.x, p.y, p.z)
        placed.append(spawn(cls["Ladder"], "GovernorsHouse_Ladder", lx, ly, lz, yaw))
    else:
        log("WARNING: no Ladder socket on SM_Bld_GovernorsHouse")

    # the cook tripod (its mesh carries the hearth: stone ring, ash bed) and the fire in it, then the tents facing it.
    # 0.3.25 (neb: "the fire ... is not in the fire pit, it is a bit away from it"): the Campfire actor stayed where
    # build_vertical_slice put it while the tripod went to W(-250, 420); now the fire is moved to the tripod's centre.
    fx, fy = W(-250.0, 420.0)
    placed.append(spawn(cls["CookTripod"], "CookTripod", fx, fy, g.z(fx, fy) - 2.0, phi))
    fire = by_label.get("Campfire")
    if fire:
        old = fire.get_actor_location()
        fire.set_actor_location(unreal.Vector(fx, fy, g.z(fx, fy)), False, False)
        try:
            fire.rerun_construction_scripts()
        except Exception:  # noqa: BLE001
            pass
        log("Campfire moved %.0f cm into the tripod's hearth" % math.hypot(old.x - fx, old.y - fy))
    else:
        log("WARNING: no Campfire actor; the hearth is empty")
    for i, (u, v) in enumerate(((-450.0, 950.0), (950.0, -850.0))):
        x, y = W(u, v)
        face = math.degrees(math.atan2(fy - y, fx - x))
        yaw = yaw_for(180.0, face)
        placed.append(spawn(cls["Tent"], "Tent_%d" % i, x, y, footprint_z(g, bounds["Tent"], x, y, yaw, 2.0), yaw))

    # the old settler's chest goes just inside the Small house door (front-right corner)
    chest = by_label.get("SettlerHouse_Chest")
    if chest:
        x, y, z, yaw = homes["SmallHouse"]
        cx, cy, cz = local_to_world(x, y, z, yaw, 235.0, 150.0, 3.0)
        chest.set_actor_location_and_rotation(unreal.Vector(cx, cy, cz + 3.0), unreal.Rotator(0, 0, yaw + 180.0), False, False)

    # shooting range along the right-hand wall, shooting from the front toward the back (-u)
    line_u, lane_v = 1500.0, -1750.0
    rng = by_label.get("Range_FiringLine")
    if rng:
        x, y = W(line_u, lane_v)
        rng.set_actor_location_and_rotation(unreal.Vector(x, y, g.z(x, y) + 40.0), unreal.Rotator(0, 0, phi), False, False)
    for lbl, dist in (("Target_15m", 1500.0), ("Target_25m", 2500.0), ("Target_40m", 4000.0)):
        t = by_label.get(lbl)
        if t:
            x, y = W(line_u - dist, lane_v)
            t.set_actor_location_and_rotation(unreal.Vector(x, y, g.z(x, y) + 2.0), unreal.Rotator(0, 0, phi - 180.0), False, False)
    for i in range(6):
        b = by_label.get("Ball_%d" % i)
        if b:
            x, y = W(line_u + 40.0, lane_v - 80.0 + i * 8.0)
            b.set_actor_location(unreal.Vector(x, y, g.z(x, y) + 105.0), False, False)

    # the palisade-building tutorial outline: outside the wall, right of the gate path ("extend the defences")
    outline = by_label.get("Palisade_Outline")
    if outline:
        x, y = W(R + 700.0, -1100.0)
        outline.set_actor_location_and_rotation(unreal.Vector(x, y, g.z(x, y) + 125.0), unreal.Rotator(0, 0, phi + 90.0), False, False)

    # kitchen garden: berry bushes and groundnuts between the Governor's house and the range
    for i in range(6):
        b = by_label.get("BerryBush_%d" % i)
        if b:
            x, y = W(-900.0 - i * 280.0, -850.0 + (110.0 if i % 2 else -110.0))
            b.set_actor_location(unreal.Vector(x, y, g.z(x, y) - 2.0), False, False)
    for i in range(3):
        b = by_label.get("Groundnut_%d" % i)
        if b:
            x, y = W(-1300.0 - i * 160.0, -1250.0)
            b.set_actor_location(unreal.Vector(x, y, g.z(x, y) + 20.0), False, False)

    # choppable trees: a ring just outside the palisade, clear of the gate, path and farm
    trees = sorted([a for a in actors if "ChoppableTree" in a.get_class().get_name()], key=lambda a: a.get_actor_label())
    for a, (rel, rr) in zip(trees, ((65.0, 4200.0), (110.0, 3900.0), (150.0, 4300.0), (-155.0, 4000.0), (-110.0, 4250.0), (-62.0, 3950.0))):
        aw = phi + rel
        x, y = rr * math.cos(math.radians(aw)), rr * math.sin(math.radians(aw))
        a.set_actor_location(unreal.Vector(x, y, g.z(x, y) - 5.0), False, False)

    # wharf: shore end where the ground drops to just below the deck; deck top 0.75 m above the sound
    deck = SEA + 75.0
    c, s = du
    r0 = None  # the waterline: last stretch of dry ground before the deep water, walking in from the sound
    for r in range(int(shore_r), int(shore_r) - 15000, -50):
        if g.z(r * c, r * s) >= SEA - 5.0:
            r0 = r
            break
    r0 = (r0 or shore_r) - 300.0
    wx, wy = r0 * c, r0 * s
    put("Wharf", "Wharf", r0, 0.0, phi, -90.0, z=deck)
    depth_end = g.z((r0 + 1200) * c, (r0 + 1200) * s)
    # boat shed beside the wharf root, open front (+Y) to the water
    bu, bv = r0 - 350.0, 800.0
    put("BoatShed", "BoatShed", bu, bv, phi, 90.0, sink=8.0)
    log("wharf root %.0f m out at (%.0f, %.0f), deck z %.0f, ground at the wharf end %.0f (water depth %.1f m)"
        % (r0 / 100, wx, wy, deck, depth_end, (SEA - depth_end) / 100))

    # menu "Go to" targets (FrontiersSettings::FindWaypoints): empty actors tagged Waypoint.<Name>, on the floor
    for name, (u, v) in (("Fort", (600.0, -500.0)), ("Gate", (R + 600.0, 0.0)), ("Farm", (5450.0, 0.0)),
                         ("Wharf", (r0 - 600.0, -200.0))):
        x, y = W(u, v)
        wp = spawn(unreal.TargetPoint, "Waypoint_" + name, x, y, g.z(x, y), phi + 180.0)
        wp.set_editor_property("tags", ["Waypoint." + name])
        placed.append(wp)

    # vegetation: rebuild with the new clear zones
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and not a.get_actor_label().startswith("Stl_"):
            log("vegetation field %s rebuilt: %d instances" % (a.get_actor_label(), a.rebuild()))

    # screenshot spawns (x_y_yaw): inside the gate, the Small house, its interior, the wharf
    def spot(u, v, face_deg):
        x, y = W(u, v)
        return "%d_%d_%d" % (x, y, face_deg)
    x, y, z, yaw = homes["SmallHouse"]
    fx_, fy_, _ = local_to_world(x, y, z, yaw, 60.0, 650.0)
    ix, iy, _ = local_to_world(x, y, z, yaw, 150.0, 120.0)
    hx, hy, _ = local_to_world(x, y, z, yaw, -330.0, 0.0)
    wx2, wy2 = W(r0 - 900.0, 250.0)
    out = {
        "fort_frame_yaw_deg": phi, "palisade_radius_cm": R, "walls": walls,
        "shots": {
            "inside_gate": spot(R - 700.0, 0.0, (phi + 180.0) % 360),
            "house_close": "%d_%d_%d" % (fx_, fy_, (yaw - 90.0) % 360),
            # 4th value: start the ground trace under the roof (DebugSpawn X_Y_Yaw_Z)
            "house_interior": "%d_%d_%d_%d" % (ix, iy, math.degrees(math.atan2(hy - iy, hx - ix)) % 360, z + 230.0),
            "wharf": "%d_%d_%d" % (wx2, wy2, phi % 360),
            "gate_from_outside": spot(R + 1500.0, 300.0, (phi + 180.0) % 360),
        },
    }
    json.dump(out, open(os.path.join(PROJECT_DIR, "Saved", "settlement_layout.json"), "w"), indent=1)
    les.save_current_level()
    log("placed %d actors (%d palisade runs); shots %s" % (len(placed), walls, out["shots"]))
