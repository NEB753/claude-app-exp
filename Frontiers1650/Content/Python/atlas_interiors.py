"""
Frontiers: 1650 - photo building atlas + interior shade + warmer marsh grass (2026-11-29). Full editor. build().

1. Re-import T_Buildings_D / T_Buildings_N (the cloud's 4096 photo atlas) through import_buildings.make_mi(). D is in
   texture group World (alpha = height for PC parallax, BC3), N in WorldNormalMap; Config/DefaultDeviceProfiles.ini caps those at 4096 on PC/Link and 2048
   on Quest. D's alpha (roughness) is not used: the
   material is Fully Rough (neb), so D is compressed without alpha (half the memory on PC).
2. Interiors were lit like outdoors (the movable sky light has no occlusion on mobile/forward). M_Buildings_Trim now
   darkens surfaces inside a house: the pixel is moved into the mesh's local space and tested against the house's wall
   rectangle and wall height, which each house actor carries in Custom Primitive Data (0 = half width, 1 = half depth,
   2 = wall height, cm; set by build_settlement.py). Outside faces of the walls sit on the rectangle's edge, so they
   stay lit; the roof's top (above the walls, facing up) stays lit; floors, furniture, inner walls and the underside of
   the roof get InteriorDim. A handful of ALU instructions, no texture, no extra draw: Quest-safe.
   Meshes without the data (barn, boat shed, tents, doors) are unchanged.
3. Marsh grasses (Spartina, Needlerush) read pale and minty: warmer, less blue tints, a little less desaturation.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
TRIM = "/Game/Materials/Buildings/M_Buildings_Trim"

SHADE_HLSL = """
if (HX <= 0.0) return 1.0;
float inX = 1.0 - saturate((abs(P.x) - (HX - 4.0)) / 4.0);
float inY = 1.0 - saturate((abs(P.y) - (HY - 4.0)) / 4.0);
float underRoof = (P.z < H || N.z < 0.3) ? 1.0 : 0.0;
return lerp(1.0, Dim, inX * inY * underRoof);
"""

MARSH = {  # species: (Desat, InteriorDark, TintA, TintB, TintC)
    "Spartina": (0.30, 0.5, (0.92, 0.86, 0.52), (1.04, 0.90, 0.50), (0.80, 0.78, 0.50)),
    "Needlerush": (0.30, 0.5, (0.70, 0.70, 0.50), (0.78, 0.72, 0.48), (0.62, 0.64, 0.48)),
}


def log(m):
    unreal.log("[atlas_interiors] " + m)


def atlas():
    import import_buildings
    mi = import_buildings.make_mi()
    # D alpha = height since cloud 40a5628 (fieldstone strip, hearth cell; 0.5 = surface); keep it (BC3).
    for name, no_alpha in (("T_Buildings_D", False), ("T_Buildings_N", False)):
        t = EAL.load_asset("/Game/Art/Buildings/Textures/" + name)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if name.endswith("_N") else unreal.TextureGroup.TEXTUREGROUP_WORLD)
        t.set_editor_property("compression_no_alpha", no_alpha)
        EAL.save_loaded_asset(t)
        log("%s: %dx%d, group %s, srgb %s, flip green %s" % (
            name, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("lod_group"), t.get_editor_property("srgb"),
            t.get_editor_property("flip_green_channel")))
    return mi


def find_custom(mat, desc):
    seen = set()
    stack = [MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)]
    while stack:
        e = stack.pop()
        if not e or e.get_name() in seen:
            continue
        seen.add(e.get_name())
        if e.get_class().get_name() == "MaterialExpressionCustom" and e.get_editor_property("description") == desc:
            return e
        stack.extend(MEL.get_inputs_for_material_expression(mat, e))
    return None


def interior_shade():
    m = EAL.load_asset(TRIM)
    if find_custom(m, "InteriorShade"):
        log("InteriorShade already wired")
        return
    base = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    e = lambda cls, x, y: MEL.create_material_expression(m, cls, x, y)
    wp = e(unreal.MaterialExpressionWorldPosition, -1100, 500)
    tp = e(unreal.MaterialExpressionTransformPosition, -900, 500)
    tp.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    tp.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    MEL.connect_material_expressions(wp, "", tp, "")
    vn = e(unreal.MaterialExpressionVertexNormalWS, -1100, 600)
    tv = e(unreal.MaterialExpressionTransform, -900, 600)
    tv.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    tv.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    MEL.connect_material_expressions(vn, "", tv, "")
    params = []
    for i, nm in enumerate(("InteriorHalfX", "InteriorHalfY", "InteriorH")):
        p = e(unreal.MaterialExpressionScalarParameter, -900, 700 + i * 70)
        p.set_editor_property("parameter_name", nm)
        p.set_editor_property("default_value", 0.0)
        p.set_editor_property("use_custom_primitive_data", True)
        p.set_editor_property("primitive_data_index", i)
        p.set_editor_property("group", "Interior")
        params.append(p)
    dim = e(unreal.MaterialExpressionScalarParameter, -900, 920)
    dim.set_editor_property("parameter_name", "InteriorDim")
    dim.set_editor_property("default_value", 0.38)
    dim.set_editor_property("group", "Interior")
    c = e(unreal.MaterialExpressionCustom, -650, 600)
    c.set_editor_property("code", SHADE_HLSL)
    c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    c.set_editor_property("description", "InteriorShade")
    ins = []
    for n in ("P", "N", "HX", "HY", "H", "Dim"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    MEL.connect_material_expressions(tp, "", c, "P")
    MEL.connect_material_expressions(tv, "", c, "N")
    for p, n in zip(params, ("HX", "HY", "H")):
        MEL.connect_material_expressions(p, "", c, n)
    MEL.connect_material_expressions(dim, "", c, "Dim")
    mul = e(unreal.MaterialExpressionMultiply, -300, 0)
    # base is the BaseColor texture sample; its RGB output feeds the multiply
    MEL.connect_material_expressions(base, "RGB", mul, "A")
    MEL.connect_material_expressions(c, "", mul, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    st = MEL.get_statistics(m)
    log("M_Buildings_Trim: InteriorShade wired (dim 0.38); ps instructions %s, samplers %s" % (
        st.get_editor_property("num_pixel_shader_instructions"), st.get_editor_property("num_samplers")))


def marsh():
    import import_trees as it
    for sp, (desat, dark, ta, tb, tc) in MARSH.items():
        mi = EAL.load_asset("%s/MI_Coast_Leaf_%s" % (it.DEST_MAT, sp))
        if not mi:
            log("no MI for " + sp)
            continue
        MEL.set_material_instance_scalar_parameter_value(mi, "Desat", desat)
        MEL.set_material_instance_scalar_parameter_value(mi, "InteriorDark", dark)
        for nme, v in (("TintA", ta), ("TintB", tb), ("TintC", tc)):
            MEL.set_material_instance_vector_parameter_value(mi, nme, unreal.LinearColor(v[0], v[1], v[2], 1))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        log("%s: warmer tints %s / %s / %s, desat %.2f" % (sp, ta, tb, tc, desat))


def build():
    atlas()
    interior_shade()
    marsh()
    import build_settlement
    return build_settlement.build()
