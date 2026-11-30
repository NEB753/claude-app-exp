"""
One Foliage Type asset per plant and stone set: /Game/Foliage/Types/FT_<Name>. Full editor, island level open, after
the island imports. build(); build(rebuild=True) also rebuilds every instance field (slow: ~600k instances).

Each FoliageType_InstancedStaticMesh gets the set's mesh, cull distances (start/end) and shadow setting as they are
now, so linking them changes nothing on screen. From then on the asset is where the looks are tuned: AFrontiersInstanceField
.Rebuild reads mesh, material overrides, cull distances, shadow and decals from it, for every map-cell copy of the set
("CobbleA__3_-2" uses FT_CobbleA). Collision, pickup and chopping stay on the set. The same assets paint with the
Foliage tool (painting settings below: random yaw, slope limits, align-to-normal for low things, density scaling on
grass/ferns/litter so Quest scalability can thin them).

Re-runnable: an existing FT_ asset is linked as it is (your tuning is kept); build(reset=True) re-copies the set values.
"""
import re

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
DIR = "/Game/Foliage/Types"

# low things lie along the ground and thin with scalability; trees stand upright
LOW = re.compile(r"(Grass|Fern|Litter|Leaf|Leaves|Needle|Twig|Moss|Shell|Cobble|Pebble|Oyster|Peat|Spartina|Rush|Sedge|Tussock|Deadfall|Midden)", re.I)
DENSITY_SCALED = re.compile(r"(Grass|Fern|Litter|Leaf|Leaves|Needle|Twig|Moss|Spartina|Rush|Sedge|Tussock|Pebble)", re.I)


def log(m):
    unreal.log("[make_foliage_types] " + m)


def base_name(n):
    n = re.sub(r"__-?\d+_-?\d+$", "", n)
    return n[len("Shore_"):] if n.startswith("Shore_") else n


def try_set(obj, prop, value):
    try:
        obj.set_editor_property(prop, value)
        return True
    except Exception as ex:  # noqa: BLE001
        log("  %s: could not set %s (%s)" % (obj.get_name(), prop, ex))
        return False


def get_or_make(name):
    path = "%s/FT_%s" % (DIR, name)
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path), False
    if not EAL.does_directory_exist(DIR):
        EAL.make_directory(DIR)
    factory = None
    if hasattr(unreal, "FoliageType_InstancedStaticMeshFactory"):
        factory = unreal.FoliageType_InstancedStaticMeshFactory()
    ft = AT.create_asset("FT_" + name, DIR, unreal.FoliageType_InstancedStaticMesh, factory)
    return ft, True


def configure(ft, name, st):
    try_set(ft, "mesh", st.get_editor_property("mesh"))
    cs, ce = float(st.get_editor_property("cull_start")), float(st.get_editor_property("cull_end"))
    iv = unreal.Int32Interval()
    iv.set_editor_property("min", int(round(cs)))
    iv.set_editor_property("max", int(round(ce)))
    try_set(ft, "cull_distance", iv)
    try_set(ft, "cast_shadow", bool(st.get_editor_property("cast_shadow")))
    low = bool(LOW.search(name))
    try_set(ft, "receives_decals", not low or "Cobble" in name)
    # painting settings (Foliage tool); the instance fields ignore these
    try_set(ft, "random_yaw", True)
    try_set(ft, "align_to_normal", low)
    try_set(ft, "ground_slope_angle", unreal.FloatInterval(0.0, 25.0 if not low else 40.0))
    try_set(ft, "enable_density_scaling", bool(DENSITY_SCALED.search(name)))
    EAL.save_loaded_asset(ft)


def build(rebuild=False, reset=False):
    made, updated, linked = 0, 0, 0
    fts = {}
    fields = [a for a in actor_sub.get_all_level_actors() if isinstance(a, unreal.FrontiersInstanceField)]
    for f in fields:
        sets = list(f.get_editor_property("sets"))
        changed = False
        for st in sets:
            if not st.get_editor_property("mesh"):
                continue
            b = base_name(str(st.get_editor_property("name")))
            if b not in fts:
                ft, new = get_or_make(b)
                if not ft:
                    log("could not create FT_%s" % b)
                    fts[b] = None
                    continue
                if new or reset:
                    configure(ft, b, st)
                fts[b] = ft
                made += new
                updated += not new
            if fts[b] and st.get_editor_property("foliage_type") != fts[b]:
                st.set_editor_property("foliage_type", fts[b])
                changed = True
                linked += 1
        if changed:
            f.set_editor_property("sets", sets)
            if rebuild:
                n = f.rebuild()
                log("%s rebuilt: %d instances" % (f.get_actor_label(), n))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("%d Foliage Types made, %d existing reused, %d sets linked across %d fields; level saved" % (made, updated, linked, len(fields)))
    return made + updated
