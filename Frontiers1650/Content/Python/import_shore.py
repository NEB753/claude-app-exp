"""
Roanoke's shore "stones" (SourceArt/Island/Tools/gen_shore.py): oyster reefs, shell drifts, shell middens, peat blocks
and ballast cobbles, plus beached logs and stumps on the eroding forest shores. Full editor, island level open. build().

1. T_ShoreProps_D/_N (2x2 atlas: oyster shell, peat, ballast cobbles, midden ground) and T_ShellHash_D/_N (masked
   1.6 m shell drift) -> /Game/Art/Island/Shore. Alpha-coverage mips on the shell drift.
2. MI_ShoreProps: child of /Game/Materials/Buildings/M_Buildings_Trim (opaque, BaseColor + Normal), the same master the
   buildings use. MI_ShellHash: child of MI_Leaf_Base (masked, two-sided), like the leaf litter.
3. SM_Shore_<Name> with LODs. Simple collision: middens (complex as simple, walkable) and peat blocks; none on the
   small things.
4. One FFrontiersInstanceSet per set and 800 m cell, "Shore_<Set>__<cx>_<cy>", in Island_Vegetation (cull distances
   from shore_summary.json; needs the 0.3.12 C++ so far cells cost nothing). Earlier Shore_ sets are replaced.
remove() takes the sets out again.
"""
import json
import os

import unreal

import import_island as ii
import import_trees as it

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)

PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT_DIR, "SourceArt", "Island")
SHORE_DIR = "SourceArt/Island/Masks/Scatter/Shore"
DEST = "/Game/Art/Island/Shore"
PROP_PARENT = "/Game/Materials/Buildings/M_Buildings_Trim"
LOD_SCREEN = {2: [0.3, 0.06], 3: [0.3, 0.1, 0.03]}
COLLIDE = {"ShellMidden": "complex", "PeatBlockA": "simple", "PeatBlockB": "simple"}


def log(m):
    unreal.log("[import_shore] " + m)


def _mi(name, parent_path, d, n):
    path = DEST + "/" + name
    mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else \
        AT.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    parent = EAL.load_asset(parent_path)
    if not parent:
        raise RuntimeError(parent_path + " missing")
    mi.set_editor_property("parent", parent)
    MEL.set_material_instance_texture_parameter_value(mi, "BaseColor", d)
    try:
        MEL.set_material_instance_texture_parameter_value(mi, "Normal", n)
    except Exception:  # noqa: BLE001
        pass
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return path


def materials():
    tex = os.path.join(SRC, "Textures")
    d = it.import_texture(os.path.join(tex, "T_ShoreProps_D.png"), DEST)
    n = it.import_texture(os.path.join(tex, "T_ShoreProps_N.png"), DEST, normal=True)
    hd = it.import_texture(os.path.join(tex, "T_ShellHash_D.png"), DEST)
    hn = it.import_texture(os.path.join(tex, "T_ShellHash_N.png"), DEST, normal=True)
    try:
        hd.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        hd.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0.0, 0.0, 0.0, 0.4))
        EAL.save_loaded_asset(hd)
    except Exception as e:  # noqa: BLE001
        unreal.log_warning("[import_shore] alpha-coverage mips not set (%s)" % e)
    return _mi("MI_ShoreProps", PROP_PARENT, d, n), _mi("MI_ShellHash", it.LEAF_BASE, hd, hn)


def meshes(mi_props, mi_hash):
    out = {}
    fbx = os.path.join(SRC, "FBX", "Shore")
    for f in sorted(os.listdir(fbx)):
        if not f.endswith("_LOD0.fbx"):
            continue
        base = f[:-len("_LOD0.fbx")]
        short = base[len("SM_Shore_"):]
        m = ii.import_mesh(os.path.join(fbx, f), DEST, base, collision_complex=(COLLIDE.get(short) == "complex"))
        if not m:
            continue
        lod = 1
        while os.path.exists(os.path.join(fbx, "%s_LOD%d.fbx" % (base, lod))):
            sm_sub.import_lod(m, lod, os.path.join(fbx, "%s_LOD%d.fbx" % (base, lod)))
            lod += 1
        try:
            n = sm_sub.get_lod_count(m)
            if n in LOD_SCREEN:
                sm_sub.set_lod_screen_sizes(m, [1.0] + LOD_SCREEN[n][:n - 1])
        except Exception:  # noqa: BLE001
            pass
        ii.assign(m, "M_ShellHash" if short == "ShellHash" else "M_ShoreProps", mi_hash if short == "ShellHash" else mi_props)
        if short not in COLLIDE:
            try:
                sm_sub.remove_collisions(m)
            except Exception:  # noqa: BLE001
                pass
        elif COLLIDE[short] == "simple":
            try:
                sm_sub.remove_collisions(m)
                sm_sub.set_convex_decomposition_collisions(m, 2, 16, 100000)
            except Exception:  # noqa: BLE001
                sm_sub.add_simple_collisions(m, unreal.ScriptCollisionShapeType.BOX)
        EAL.save_loaded_asset(m)
        out[short] = m
    log("meshes: %s" % sorted(out))
    return out


def field():
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            return a
    raise RuntimeError("no Island_Vegetation field in the open level")


def _save():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()


def remove():
    f = field()
    f.set_editor_property("sets", [s for s in f.get_editor_property("sets") if not str(s.get_editor_property("name")).startswith("Shore_")])
    log("Shore sets removed; Island_Vegetation rebuilt: %d instances" % f.rebuild())
    _save()


def build():
    mi_props, mi_hash = materials()
    meshes(mi_props, mi_hash)
    summary = json.load(open(os.path.join(PROJECT_DIR, SHORE_DIR, "shore_summary.json")))
    f = field()
    sets = [s for s in f.get_editor_property("sets") if not str(s.get_editor_property("name")).startswith("Shore_")]
    added = 0
    for name, info in sorted(summary["sets"].items()):
        mesh = EAL.load_asset(info["mesh"])
        if not mesh:
            unreal.log_warning("[import_shore] no mesh %s for %s" % (info["mesh"], name))
            continue
        for fn in sorted(info["files"]):
            st = unreal.FrontiersInstanceSet()
            st.set_editor_property("name", fn[:-4])
            st.set_editor_property("mesh", mesh)
            st.set_editor_property("csv_path", SHORE_DIR + "/" + fn)
            st.set_editor_property("cull_start", float(info["cull_start"]))
            st.set_editor_property("cull_end", float(info["cull_end"]))
            st.set_editor_property("collision", bool(info["collision"]))
            st.set_editor_property("cast_shadow", name in ("ShellMidden", "BeachLog", "PeatBlockA", "PeatBlockB"))
            sets.append(st)
            added += 1
    f.set_editor_property("sets", sets)
    log("%d Shore cell sets (%d instances); Island_Vegetation rebuilt: %d instances; middens at %s; ballast heap at %s"
        % (added, summary["total"], f.rebuild(), summary.get("middens_ue_cm"), summary.get("ballast_heap_ue_cm")))
    _save()
