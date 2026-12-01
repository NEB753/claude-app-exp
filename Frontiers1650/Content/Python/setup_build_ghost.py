"""
Build-mode ghost material (neb 2026-11-30: "place down buildings with ghost opacities, like Green Hell / The Forest").
Full editor. build(). Run before packaging; /Game/Frontiers/Build is cooked because the C++ loads it by path.

M_BuildGhost: translucent, unlit, one vector parameter "Color" (ABuildableStructure::ApplyGhost sets green when the spot
is clear and red when blocked). Opacity 0.35 plus a fresnel rim so the outline reads against bright sky and dark forest.
"""
import unreal

PATH = "/Game/Frontiers/Build"
NAME = "M_BuildGhost"


def log(m):
    unreal.log("[setup_build_ghost] " + m)


def build():
    eal = unreal.EditorAssetLibrary
    full = "%s/%s" % (PATH, NAME)
    if eal.does_asset_exist(full):
        eal.delete_asset(full)
    if not eal.does_directory_exist(PATH):
        eal.make_directory(PATH)
    at = unreal.AssetToolsHelpers.get_asset_tools()
    m = at.create_asset(NAME, PATH, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    mel = unreal.MaterialEditingLibrary

    col = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -600, 0)
    col.set_editor_property("parameter_name", "Color")
    col.set_editor_property("default_value", unreal.LinearColor(0.25, 0.9, 0.35, 1.0))
    fres = mel.create_material_expression(m, unreal.MaterialExpressionFresnel, -600, 250)
    fres.set_editor_property("exponent", 3.0)
    base_op = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -600, 400)
    base_op.set_editor_property("r", 0.35)
    rim = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -350, 300)
    rim.set_editor_property("const_b", 0.45)
    mel.connect_material_expressions(fres, "", rim, "A")
    op = mel.create_material_expression(m, unreal.MaterialExpressionAdd, -150, 350)
    mel.connect_material_expressions(base_op, "", op, "A")
    mel.connect_material_expressions(rim, "", op, "B")
    glow = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 0)
    glow.set_editor_property("const_b", 1.6)
    mel.connect_material_expressions(col, "", glow, "A")

    mel.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    log("saved %s" % full)
    return m
