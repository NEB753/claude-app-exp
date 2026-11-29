"""
Report on the imported tree set: LODs, triangles per LOD, material slots and what is assigned, vertex colours,
convex collision, lightmap UV index and LOD screen sizes. Read-only.
Headless: UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script=<path>/verify_trees.py -unattended -nullrhi
"""
import unreal

SPECIES = ["WhitePine", "Hemlock", "RedOak", "WhiteOak", "Chestnut", "SugarMaple", "RedMaple", "Beech",
           "YellowBirch", "Hickory", "StripedMaple", "WitchHazel", "Serviceberry", "Laurel", "Sumac", "Fern"]
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def log(msg):
    unreal.log("[verify_trees] " + msg)


def main():
    problems = 0
    for s in SPECIES:
        path = "/Game/Art/Trees/%s/SM_%s" % (s, s)
        m = unreal.load_asset(path)
        if not m:
            log("%s: MISSING" % s)
            problems += 1
            continue
        lods = sm_sub.get_lod_count(m)
        tris = []
        for i in range(lods):
            try:
                tris.append(m.get_num_triangles(i))
            except Exception:
                tris.append(-1)
        slots = []
        for sm in m.get_editor_property("static_materials"):
            mi = sm.get_editor_property("material_interface")
            slots.append("%s=%s" % (sm.get_editor_property("material_slot_name"), mi.get_name() if mi else "NONE"))
        try:
            vc = sm_sub.has_vertex_colors(m)
        except Exception as e:
            vc = "n/a (%s)" % e
        try:
            hulls = sm_sub.get_convex_collision_count(m)
        except Exception:
            hulls = "n/a"
        try:
            sizes = [round(x, 3) for x in sm_sub.get_lod_screen_sizes(m)]
        except Exception as e:
            sizes = "n/a (%s)" % e
        try:
            ag = m.get_editor_property("body_setup").get_editor_property("agg_geom")
            shapes = "cvx%d/box%d/sph%d/cap%d" % (len(ag.get_editor_property("convex_elems")), len(ag.get_editor_property("box_elems")),
                                                  len(ag.get_editor_property("sphere_elems")), len(ag.get_editor_property("sphyl_elems")))
        except Exception as e:
            shapes = "n/a (%s)" % e
        lm = m.get_editor_property("light_map_coordinate_index")
        try:
            uvs = sm_sub.get_num_uv_channels(m, 0)
        except Exception:
            uvs = "n/a"
        log("%-12s LODs=%d tris=%s slots=[%s] vcol=%s hulls=%s shapes=%s uv0ch=%s lmUV=%s screen=%s" %
            (s, lods, tris, ", ".join(slots), vc, hulls, shapes, uvs, lm, sizes))
        if lods != 4 or (vc is not True) or any("NONE" in x for x in slots):
            problems += 1
    log("done: %d species with problems" % problems)


main()
