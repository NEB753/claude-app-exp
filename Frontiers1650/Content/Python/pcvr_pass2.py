"""
Frontiers: 1650 - PC/Link detail pass 2 (2026-11-29). Full editor. build().

1. 4K bark atlas: T_TreeBark_D/_N re-imported from SourceArt/Trees/Textures (composite_bark_atlas.py at 4096; the
   device profiles cap Quest at 2048).
2. Marsh ambience bed: SourceArt/Audio/Ambience/A_Marsh.wav (CC0 chorus frogs) imported, then setup_ambience.
3. Ground parallax, PC only: a bump offset on the island terrain's layer UVs behind a Feature Level Switch (ES3_1 keeps
   the plain UVs). One extra sample: the height comes from the grass/dirt layer (the ground in and around the fort),
   so on sand and mud the relief follows that pattern rather than their own. Parallax occlusion (multi-step) is
   not used: with four layers it would multiply 8 samplers by the step count.
"""
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
TERRAIN = "/Game/Materials/Island/M_Terrain_VertexBlend"


def log(m):
    unreal.log("[pcvr_pass2] " + m)


def bark():
    import import_trees as it
    d = it.import_texture(os.path.join(it.TREE_TEX, "T_TreeBark_D.png"), it.DEST_TEX)
    n = it.import_texture(os.path.join(it.TREE_TEX, "T_TreeBark_N.png"), it.DEST_TEX, normal=True)
    log("T_TreeBark_D %dx%d, T_TreeBark_N %dx%d" % (d.blueprint_get_size_x(), d.blueprint_get_size_y(),
                                                   n.blueprint_get_size_x(), n.blueprint_get_size_y()))


def graph(m):
    seen = {}
    stack = [MEL.get_material_property_input_node(m, p) for p in
             (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_NORMAL, unreal.MaterialProperty.MP_ROUGHNESS)]
    while stack:
        e = stack.pop()
        if not e or e.get_name() in seen:
            continue
        ins = MEL.get_inputs_for_material_expression(m, e)
        seen[e.get_name()] = (e, ins)
        stack.extend(ins)
    return seen


def parallax():
    m = EAL.load_asset(TERRAIN)
    g = graph(m)
    if any(e.get_class().get_name() == "MaterialExpressionBumpOffset" for e, _ in g.values()):
        log("terrain parallax already wired")
        return
    uv = g["MaterialExpressionDivide_0"][0] if "MaterialExpressionDivide_0" in g else None
    if not uv:
        raise RuntimeError("layer UV node (TexCoord / Tiling) not found")
    users = [e for e, ins in g.values() if e.get_class().get_name() == "MaterialExpressionTextureSample"
             and ins and ins[0] is not None and ins[0].get_name() == uv.get_name()]
    st0 = MEL.get_statistics(m)
    h = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -1800, 2200)
    h.set_editor_property("texture", EAL.load_asset("/Game/Art/PBR/T_sparse_grass_NH"))
    h.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    MEL.connect_material_expressions(uv, "", h, "UVs")
    bo = MEL.create_material_expression(m, unreal.MaterialExpressionBumpOffset, -1500, 2200)
    bo.set_editor_property("height_ratio", 0.03)
    bo.set_editor_property("reference_plane", 0.5)
    MEL.connect_material_expressions(uv, "", bo, "Coordinate")
    MEL.connect_material_expressions(h, "B", bo, "Height")
    sw = MEL.create_material_expression(m, unreal.MaterialExpressionFeatureLevelSwitch, -1300, 2200)
    for pin in ("Default", "ES3_1"):
        MEL.connect_material_expressions(uv, "", sw, pin)
    for pin in ("SM5", "SM6"):
        MEL.connect_material_expressions(bo, "", sw, pin)
    for s in users:
        MEL.connect_material_expressions(sw, "", s, "UVs")
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    st = MEL.get_statistics(m)
    log("terrain bump offset (PC only) on %d layer samples; SM5 PS instructions %s -> %s, samplers %s -> %s" % (
        len(users), st0.get_editor_property("num_pixel_shader_instructions"), st.get_editor_property("num_pixel_shader_instructions"),
        st0.get_editor_property("num_samplers"), st.get_editor_property("num_samplers")))


def build():
    bark()
    parallax()
    import import_ambience
    import_ambience.build()
