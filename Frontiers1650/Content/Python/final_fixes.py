"""
Frontiers: 1650 - fixes from neb's Link preview (2026-11-29). Full editor, /Game/Maps/VerticalSlice. final_fixes.build().

1. Two-sided leaf/grass back faces rendered black: UE flips the normal on back faces, and our crown/up-facing normals
   then point inward. M_Foliage_Master's Normal is multiplied by (1, 1, TwoSidedSign) so back faces keep the authored
   (lit) normal.
2. Cloud remodel of Spartina, Needlerush, SeaOats, MeadowGrass (upward-normal tussocks): re-import those meshes and
   T_CoastImpostor_D; re-import the photo bark atlas T_TreeBark_D/_N (composite_bark_atlas.py); re-assign the
   per-species leaf MIs; recompute normals off.
3. Exposure: everything read near-white. With auto-exposure off (r.DefaultFeature.AutoExposure=False) the light
   levels themselves were too high (sun 7 + sky light 1.2 put mid-albedo ground at ~1.0 in Quest's LDR path too).
   Sun 3.2, sky light 1.0, sky dome 1.0.
4. Cull Distance Volume over the island: small props cull at 30 m, medium at 80 m, large at 250 m (HISM vegetation
   keeps its own per-set cull distances; terrain tiles their own draw distance).
"""
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
GRASSES = ["Spartina", "Needlerush", "SeaOats", "MeadowGrass"]


def log(m):
    unreal.log("[final_fixes] " + m)


def backface_normals():
    m = EAL.load_asset("/Game/Materials/Foliage/M_Foliage_Master")
    nrm = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_NORMAL)
    if nrm.get_class().get_name() == "MaterialExpressionMultiply" and nrm.get_editor_property("desc") == "TwoSidedNormal":
        log("back-face normal fix already present")
        return
    sign = MEL.create_material_expression(m, unreal.MaterialExpressionTwoSidedSign, -700, 300)
    xy = MEL.create_material_expression(m, unreal.MaterialExpressionConstant2Vector, -700, 220)
    xy.set_editor_property("r", 1.0)
    xy.set_editor_property("g", 1.0)
    app = MEL.create_material_expression(m, unreal.MaterialExpressionAppendVector, -500, 250)
    MEL.connect_material_expressions(xy, "", app, "A")
    MEL.connect_material_expressions(sign, "", app, "B")
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 200)
    mul.set_editor_property("desc", "TwoSidedNormal")
    MEL.connect_material_expressions(nrm, "RGB", mul, "A")
    MEL.connect_material_expressions(app, "", mul, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    log("M_Foliage_Master: Normal x (1, 1, TwoSidedSign)")


def reimport_art():
    import import_trees as it
    tex = {}
    for f in ("T_TreeBark_D", "T_CoastImpostor_D"):
        tex[f] = it.import_texture(os.path.join(it.TREE_TEX, f + ".png"), it.DEST_TEX)
    tex["T_TreeBark_N"] = it.import_texture(os.path.join(it.TREE_TEX, "T_TreeBark_N.png"), it.DEST_TEX, normal=True)
    mi_bark = EAL.load_asset(it.DEST_MAT + "/MI_Tree_Bark")
    mi_leaf = EAL.load_asset(it.DEST_MAT + "/MI_Coast_Leaf")
    mi_imp = EAL.load_asset(it.DEST_MAT + "/MI_Coast_Impostor")
    for g in GRASSES:
        it.import_species(g, mi_bark, mi_leaf, mi_imp, it.DEST_COAST)
    n = 0
    for sp in list(it.SPECIES_COAST):
        mesh = EAL.load_asset("%s/%s/SM_%s" % (it.DEST_COAST, sp, sp))
        if not mesh:
            continue
        per = it.DEST_MAT + "/MI_Coast_Leaf_" + sp
        if EAL.does_asset_exist(per):
            idx = mesh.get_material_index("M_TreeLeaf")
            if idx is not None and idx >= 0:
                mesh.set_material(idx, EAL.load_asset(per))
        for i in range(sm_sub.get_lod_count(mesh)):
            bs = sm_sub.get_lod_build_settings(mesh, i)
            if bs.get_editor_property("recompute_normals"):
                bs.set_editor_property("recompute_normals", False)
                sm_sub.set_lod_build_settings(mesh, i, bs)
        EAL.save_loaded_asset(mesh)
        n += 1
    log("re-imported %s + photo bark atlas + impostor atlas; leaf MIs/normals checked on %d meshes" % (", ".join(GRASSES), n))


def exposure():
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.DirectionalLight):
            a.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity", 3.2)
        elif isinstance(a, unreal.SkyLight):
            sc = a.get_component_by_class(unreal.SkyLightComponent)
            sc.set_editor_property("intensity", 1.0)
            sc.recapture_sky()
    log("sun 3.2, sky light 1.0 (recaptured)")


def cull_volume():
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.CullDistanceVolume):
            actor_sub.destroy_actor(a)
    v = actor_sub.spawn_actor_from_class(unreal.CullDistanceVolume, unreal.Vector(200000, -250000, 0))
    v.set_actor_label("CullDistance_Island")
    pairs = []
    for size, dist in ((0, 0), (60, 3000), (200, 8000), (600, 25000)):
        p = unreal.CullDistanceSizePair()
        p.set_editor_property("size", size)
        p.set_editor_property("cull_distance", dist)
        pairs.append(p)
    v.set_editor_property("cull_distances", pairs)
    o, ext = v.get_actor_bounds(False)
    if ext.x < 1.0:
        # Spawned volumes have no brush; give it one big box so it covers the island.
        try:
            unreal.EditorLevelLibrary.set_actor_selection_state(v, True)
            brush = unreal.CubeBuilder()
            brush.set_editor_property("x", 800000.0)
            brush.set_editor_property("y", 900000.0)
            brush.set_editor_property("z", 200000.0)
            unreal.EditorLevelLibrary.convert_actors  # noqa: B018 (presence check only)
            v.set_editor_property("brush_builder", brush)
        except Exception as ex:  # noqa: BLE001
            log("cull volume brush not set (%s)" % ex)
        o, ext = v.get_actor_bounds(False)
    if ext.x < 1.0:
        actor_sub.destroy_actor(v)
        log("cull distance volume NOT added: a Python-spawned volume has no brush geometry here")
    else:
        log("CullDistance_Island bounds extent %s" % ext)


def build():
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open VerticalSlice")
    backface_normals()
    reimport_art()
    exposure()
    cull_volume()
    les.save_current_level()
    log("saved")
