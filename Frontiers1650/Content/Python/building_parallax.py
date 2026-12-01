"""
Frontiers: 1650 - PC-only parallax on the building stone (2026-11-29). Full editor. build().

T_Buildings_D's alpha holds height since cloud 40a5628 (fieldstone strip from the photo height map, hearth cell from
luminance, 0.5 = surface everywhere else). It is re-imported with alpha (BC3). M_Buildings_Trim gets a bump offset on
its atlas UVs behind a Feature Level Switch: ES3_1 (Quest) samples the plain UVs, SM5/SM6 (PC, Link) the offset ones.
The material is Fully Rough and never read the alpha as roughness; it still doesn't. The offset is small because the
atlas strips sit next to each other in V (a big offset would sample the neighbouring strip at grazing angles).
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
TRIM = "/Game/Materials/Buildings/M_Buildings_Trim"


def log(m):
    unreal.log("[building_parallax] " + m)


def graph(m):
    seen = {}
    stack = [MEL.get_material_property_input_node(m, p) for p in
             (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_NORMAL)]
    while stack:
        e = stack.pop()
        if not e or e.get_name() in seen:
            continue
        ins = MEL.get_inputs_for_material_expression(m, e)
        seen[e.get_name()] = (e, ins)
        stack.extend(ins)
    return seen


def build():
    import atlas_interiors
    atlas_interiors.atlas()
    d = EAL.load_asset("/Game/Art/Buildings/Textures/T_Buildings_D")
    log("T_Buildings_D compression_no_alpha=%s (alpha = height)" % d.get_editor_property("compression_no_alpha"))
    m = EAL.load_asset(TRIM)
    g = graph(m)
    if any(e.get_class().get_name() == "MaterialExpressionBumpOffset" for e, _ in g.values()):
        log("parallax already wired")
        return
    samplers = [e for e, _ in g.values() if e.get_class().get_name() == "MaterialExpressionTextureSampleParameter2D"]
    names = [str(s.get_editor_property("parameter_name")) for s in samplers]
    roughness_in = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_ROUGHNESS)
    log("atlas samplers: %s; roughness input: %s; fully rough: %s" % (
        names, roughness_in.get_name() if roughness_in else None, m.get_editor_property("fully_rough")))
    st0 = MEL.get_statistics(m)
    tc = MEL.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -1500, 300)
    h = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -1300, 420)
    h.set_editor_property("parameter_name", "BaseColor")  # same parameter: the MI's atlas feeds it
    h.set_editor_property("texture", d)
    MEL.connect_material_expressions(tc, "", h, "UVs")
    bo = MEL.create_material_expression(m, unreal.MaterialExpressionBumpOffset, -1050, 300)
    bo.set_editor_property("height_ratio", 0.012)
    bo.set_editor_property("reference_plane", 0.5)
    MEL.connect_material_expressions(tc, "", bo, "Coordinate")
    MEL.connect_material_expressions(h, "A", bo, "Height")
    sw = MEL.create_material_expression(m, unreal.MaterialExpressionFeatureLevelSwitch, -850, 300)
    for pin in ("Default", "ES3_1"):
        MEL.connect_material_expressions(tc, "", sw, pin)
    for pin in ("SM5", "SM6"):
        MEL.connect_material_expressions(bo, "", sw, pin)
    for s in samplers:
        MEL.connect_material_expressions(sw, "", s, "UVs")
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    st = MEL.get_statistics(m)
    log("PC bump offset on %d atlas samplers; SM5 PS instructions %s -> %s, samplers %s -> %s" % (
        len(samplers), st0.get_editor_property("num_pixel_shader_instructions"), st.get_editor_property("num_pixel_shader_instructions"),
        st0.get_editor_property("num_samplers"), st.get_editor_property("num_samplers")))
