"""
/Game/Materials/FX/M_HoverOutline (0.3.38): the faint white outline on a grabbable when a hand is near it (neb: "a faded
in white outline around the item"). Used as a mesh overlay material by UFrontiersHandComponent. It was referenced but
missing in the build, and the failed load on every hover caused hitches. Translucent, unlit, two-sided off: a white
fresnel rim (edges bright, faces clear), opacity 0.65 at the rim. Cheap (no textures). run() creates it and saves.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
DIR = "/Game/Materials/FX"


def log(m):
    unreal.log("[make_hover_outline] " + m)


def run():
    path = DIR + "/M_HoverOutline"
    if EAL.does_asset_exist(path):
        m = EAL.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        if not EAL.does_directory_exist(DIR):
            EAL.make_directory(DIR)
        m = AT.create_asset("M_HoverOutline", DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    fr = MEL.create_material_expression(m, unreal.MaterialExpressionFresnel, -500, 0)
    fr.set_editor_property("exponent", 3.0)
    col = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, -150)
    col.set_editor_property("constant", unreal.LinearColor(1.0, 0.97, 0.9, 1.0))
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, -100)
    MEL.connect_material_expressions(col, "", mul, "A")
    MEL.connect_material_expressions(fr, "", mul, "B")
    op = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 100)
    k = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 150)
    k.set_editor_property("r", 0.65)
    MEL.connect_material_expressions(fr, "", op, "A")
    MEL.connect_material_expressions(k, "", op, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    log("M_HoverOutline made")
