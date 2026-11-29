"""
Import the forest-floor leaf-litter patches (SourceArt/Island/Tools/gen_litter.py) into the open island level.
Full editor. build().

1. T_Litter_D (sRGB, alpha kept, alpha-coverage mips at 0.4) and T_Litter_N (normal map, green flipped like the leaf
   atlas) from SourceArt/Trees/Textures, LOD group World (Quest cooks them to 2048).
2. MI_Litter: child of MI_Leaf_Base (masked, two-sided foliage master). The patch meshes carry vertex colour R = G = 0,
   so the wind sway and flutter in the master do nothing on them.
3. SM_Litter_<Oak|Pine|Sweetgum|Mixed> (LOD0 8x8 grid 128 tris, LOD1 8 tris) -> /Game/Art/Island/Litter, no collision.
4. Adds sets "Litter_<Cell>" to Island_Vegetation from Masks/Scatter/Litter/*.csv: cull 22-30 m, no collision, no
   shadows, and rebuilds the field.
"""
import glob
import os

import unreal

import import_island as ii
import import_trees as it

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
TEX = os.path.join(PROJECT_DIR, "SourceArt", "Trees", "Textures")
FBX = os.path.join(PROJECT_DIR, "SourceArt", "Island", "FBX", "Litter")
DEST = "/Game/Art/Island/Litter"
CULL = (2200.0, 3000.0)


def log(m):
    unreal.log("[import_litter] " + m)


def build():
    d = it.import_texture(os.path.join(TEX, "T_Litter_D.png"), DEST)
    n = it.import_texture(os.path.join(TEX, "T_Litter_N.png"), DEST, normal=True)
    try:
        d.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        d.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0.0, 0.0, 0.0, 0.4))
        EAL.save_loaded_asset(d)
    except Exception as e:  # noqa: BLE001
        unreal.log_warning("[import_litter] alpha-coverage mips not set (%s)" % e)
    path = DEST + "/MI_Litter"
    mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else \
        AT.create_asset("MI_Litter", DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", EAL.load_asset(it.LEAF_BASE))
    MEL.set_material_instance_texture_parameter_value(mi, "BaseColor", d)
    try:
        MEL.set_material_instance_texture_parameter_value(mi, "Normal", n)
    except Exception:  # noqa: BLE001
        pass
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    meshes = {}
    for f in sorted(glob.glob(os.path.join(FBX, "SM_Litter_*_LOD0.fbx"))):
        name = os.path.basename(f)[:-len("_LOD0.fbx")]
        m = ii.import_mesh(f, DEST, name)
        if not m:
            continue
        lf = f.replace("_LOD0.fbx", "_LOD1.fbx")
        if os.path.exists(lf):
            sm_sub.import_lod(m, 1, lf)
        try:
            sm_sub.set_lod_screen_sizes(m, [0.25, 0.08][:sm_sub.get_lod_count(m)])
        except Exception:  # noqa: BLE001
            pass
        ii.assign(m, "M_Litter", path)
        try:
            sm_sub.remove_collisions(m)
        except Exception:  # noqa: BLE001
            pass
        EAL.save_loaded_asset(m)
        meshes[name[len("SM_Litter_"):]] = m
    field = None
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            field = a
    if not field:
        unreal.log_warning("[import_litter] no Island_Vegetation field in the open level")
        return
    sets = [s for s in field.get_editor_property("sets") if not str(s.get_editor_property("name")).startswith("Litter_")]
    for cell, m in sorted(meshes.items()):
        st = unreal.FrontiersInstanceSet()
        st.set_editor_property("name", "Litter_" + cell)
        st.set_editor_property("mesh", m)
        st.set_editor_property("csv_path", "SourceArt/Island/Masks/Scatter/Litter/Litter_%s.csv" % cell)
        st.set_editor_property("cull_start", CULL[0])
        st.set_editor_property("cull_end", CULL[1])
        st.set_editor_property("collision", False)
        st.set_editor_property("cast_shadow", False)
        sets.append(st)
    field.set_editor_property("sets", sets)
    log("litter sets %s added; Island_Vegetation rebuilt: %d instances" % (sorted(meshes), field.rebuild()))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
