"""
Re-import the denser shrubs and the upright fern (cloud, 2026-11-29) without touching their materials. Full editor. build().

Why: red bay, wax myrtle and yaupon rendered as bare stems on the PC (KNOWN_ISSUES). Their leaf-atlas cells had ~9 %
leaf cover and the meshes ~90 cards, so at any distance the mipped alpha cut almost everything away. The atlas cells are
now dense sprays (18-23 % cover), the meshes carry ~2x the cards plus a crown-shell fill, and the fern is an upright
vase of 12 fronds ~1 m long instead of 9 low arching ones.

Steps:
1. Re-import T_CoastLeaf_D/_N (realism_pass.import_tex) and turn on alpha-coverage-preserving mips on T_CoastLeaf_D
   (threshold 0.4 in alpha, matching the leaf material's clip), so leaves keep their area in the lower mips.
2. Re-import T_CoastImpostor_D (the four species' far billboards were re-rendered).
3. Re-import SM_RedBay, SM_WaxMyrtle, SM_Yaupon, SM_Fern (LOD0-3) over the existing assets, then put back whatever
   material each slot had before (per-species leaf MIs made on the PC survive).
4. Rebuild Island_Vegetation so the instances pick up the new meshes.
"""
import os

import unreal

import import_trees as it
import realism_pass as rp

EAL = unreal.EditorAssetLibrary
SPECIES = ("RedBay", "WaxMyrtle", "Yaupon", "Fern")


def log(m):
    unreal.log("[reimport_shrubs] " + m)


def alpha_coverage(tex):
    try:
        tex.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        tex.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0.0, 0.0, 0.0, 0.4))
        EAL.save_loaded_asset(tex)
        return True
    except Exception as e:  # noqa: BLE001
        unreal.log_warning("[reimport_shrubs] alpha-coverage mips not set on %s (%s); set 'Scale Mips for Alpha "
                           "Coverage' with threshold A = 0.4 by hand" % (tex.get_name(), e))
        return False


def build():
    d = rp.import_tex("T_CoastLeaf_D", it.DEST_TEX, False)
    rp.import_tex("T_CoastLeaf_N", it.DEST_TEX, True)
    log("leaf atlas re-imported; alpha-coverage mips: %s" % alpha_coverage(d))
    it.import_texture(os.path.join(it.TREE_TEX, "T_CoastImpostor_D.png"), it.DEST_TEX)
    for name in SPECIES:
        path = "%s/%s/SM_%s" % (it.DEST_COAST, name, name)
        mesh = EAL.load_asset(path)
        before = {}
        if mesh:
            for sm in mesh.get_editor_property("static_materials"):
                before[str(sm.get_editor_property("material_slot_name"))] = sm.get_editor_property("material_interface")
        mi = lambda slot: before.get(slot) or EAL.load_asset(it.DEST_MAT + "/" + {"M_TreeBark": "MI_Tree_Bark",  # noqa: E731
                                                                                    "M_TreeLeaf": "MI_Coast_Leaf",
                                                                                    "M_TreeImpostor": "MI_Coast_Impostor"}[slot])
        mesh = it.import_species(name, mi("M_TreeBark"), mi("M_TreeLeaf"), mi("M_TreeImpostor"), it.DEST_COAST)
        if mesh:
            for slot, m in before.items():
                if m:
                    it.set_slot(mesh, slot, m)
            EAL.save_loaded_asset(mesh)
            log("%s re-imported, materials kept: %s" % (name, {k: (v.get_name() if v else None) for k, v in before.items()}))
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            log("Island_Vegetation rebuilt: %d instances" % a.rebuild())
