"""Re-import the composited coastal leaf atlas (T_CoastLeaf_D/_N) and verify the island terrain material assignment
and compile state. Full editor. build()."""
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def log(m):
    unreal.log("[reimport_leaf] " + m)


def build():
    import import_trees as it
    import realism_pass as rp
    rp.import_tex("T_CoastLeaf_D", it.DEST_TEX, False)
    rp.import_tex("T_CoastLeaf_N", it.DEST_TEX, True)
    log("T_CoastLeaf_D/_N re-imported (grass blades tip-up)")
    les.load_level("/Game/Maps/VerticalSlice")
    want = "MI_Terrain_Island"
    bad = []
    n = 0
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if isinstance(a, unreal.StaticMeshActor) and lbl.startswith("SM_Isl_"):
            c = a.static_mesh_component
            mats = [c.get_material(i) for i in range(c.get_num_materials())]
            names = [m.get_name() if m else "None" for m in mats]
            n += 1
            if want not in names:
                bad.append((lbl, names))
                mi = EAL.load_asset("/Game/Materials/Island/" + want)
                for i in range(len(mats)):
                    c.set_material(i, mi)
    log("terrain actors checked: %d; fixed %d without %s: %s" % (n, len(bad), want, bad[:5]))
    t = EAL.load_asset("/Game/Materials/Island/M_Terrain_VertexBlend")
    MEL.recompile_material(t)
    st = MEL.get_statistics(t)
    log("M_Terrain_VertexBlend stats: vs %s ps %s samplers %s" % (st.get_editor_property("num_vertex_shader_instructions"),
                                                               st.get_editor_property("num_pixel_shader_instructions"),
                                                               st.get_editor_property("num_samplers")))
    les.save_current_level()
