"""
Frontiers: 1650 - foliage master material with cheap vertex-colour wind.

Run inside the Unreal Editor (Tools > Execute Python Script...) or headless:
    UnrealEditor-Cmd.exe <path>/Frontiers1650.uproject -run=pythonscript -script=<path>/build_foliage_materials.py -unattended -nullrhi

Creates (overwrites) in /Game/Materials/Foliage:
  MPC_Wind              global wind: WindDirection (xyz), WindStrength (0..2). Levels/weather drive these.
  M_Foliage_Master      one master for bark and leaves. Opaque by default; leaf instances override to Masked.
  MI_Bark_Base          opaque, one-sided.
  MI_Leaf_Base          masked (alpha-test from BaseColor alpha), two-sided cards.
Per-species instances should be children of MI_Bark_Base / MI_Leaf_Base that only swap textures and tint.

Wind (World Position Offset), all from vertex colour so it costs a few ALU ops and no textures:
  R = trunk/branch sway weight (0 at the base, 1 at branch tips)
  G = leaf flutter weight
  B = per-branch phase offset (0..1)
  sway    = sin(Time*SwaySpeed + B + world-position phase) * R * SwayAmount * WindStrength, along WindDirection
  flutter = sin(Time*FlutterSpeed + 3B + world-position phase) * G * FlutterAmount * WindStrength, along the vertex normal
Quest notes: DefaultLit (not the Two Sided Foliage shading model), dithered LOD transitions on, used with instanced
static meshes, no pixel-depth offset, no translucency. Masked leaves are still the most expensive thing in the scene:
keep cards few and large and the opacity mask tight.
"""

import unreal

FOLDER = "/Game/Materials/Foliage"
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
ASSETS = unreal.AssetToolsHelpers.get_asset_tools()


def log(msg):
    unreal.log("[F1650 foliage] " + msg)


def fresh_asset(name, cls, factory):
    path = "%s/%s" % (FOLDER, name)
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    return ASSETS.create_asset(name, FOLDER, cls, factory)


def build_mpc():
    mpc = fresh_asset("MPC_Wind", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    s = unreal.CollectionScalarParameter()
    s.set_editor_property("parameter_name", "WindStrength")
    s.set_editor_property("default_value", 1.0)
    v = unreal.CollectionVectorParameter()
    v.set_editor_property("parameter_name", "WindDirection")
    v.set_editor_property("default_value", unreal.LinearColor(0.8, 0.6, 0.0, 0.0))
    mpc.set_editor_property("scalar_parameters", [s])
    mpc.set_editor_property("vector_parameters", [v])
    EAL.save_loaded_asset(mpc)
    return mpc


def expr(mat, cls, x, y):
    return MEL.create_material_expression(mat, cls, x, y)


def scalar(mat, name, value, x, y, group="Wind"):
    e = expr(mat, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", value)
    e.set_editor_property("group", group)
    return e


def const3(mat, v, x, y):
    e = expr(mat, unreal.MaterialExpressionConstant3Vector, x, y)
    e.set_editor_property("constant", unreal.LinearColor(v[0], v[1], v[2], 0.0))
    return e


def binop(mat, cls, a, b, x, y, a_out="", b_out=""):
    e = expr(mat, cls, x, y)
    MEL.connect_material_expressions(a, a_out, e, "A")
    MEL.connect_material_expressions(b, b_out, e, "B")
    return e


def mpc_param(mat, mpc, name, x, y):
    e = expr(mat, unreal.MaterialExpressionCollectionParameter, x, y)
    e.set_editor_property("collection", mpc)
    e.set_editor_property("parameter_name", name)
    return e


def build_master(mpc):
    mat = fresh_asset("M_Foliage_Master", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("dithered_lod_transition", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.4)

    # ---- Surface ----
    base = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -900, -400)
    base.set_editor_property("parameter_name", "BaseColor")
    base.set_editor_property("group", "Surface")
    base.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    tint = expr(mat, unreal.MaterialExpressionVectorParameter, -900, -180)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("group", "Surface")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    col = binop(mat, unreal.MaterialExpressionMultiply, base, tint, -600, -300, "RGB", "")
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(base, "A", unreal.MaterialProperty.MP_OPACITY_MASK)

    normal = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -900, 40)
    normal.set_editor_property("parameter_name", "Normal")
    normal.set_editor_property("group", "Surface")
    normal.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    normal.set_editor_property("texture", unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"))
    MEL.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)

    rough = scalar(mat, "Roughness", 0.85, -600, 160, "Surface")
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # ---- Wind ----
    vc = expr(mat, unreal.MaterialExpressionVertexColor, -1800, 500)
    t = expr(mat, unreal.MaterialExpressionTime, -1800, 700)
    wp = expr(mat, unreal.MaterialExpressionWorldPosition, -1800, 880)
    strength = mpc_param(mat, mpc, "WindStrength", -1800, 1060)
    direction = mpc_param(mat, mpc, "WindDirection", -1800, 1220)
    dir3 = expr(mat, unreal.MaterialExpressionComponentMask, -1600, 1220)  # collection vectors are float4
    for ch, on in (("r", True), ("g", True), ("b", True), ("a", False)):
        dir3.set_editor_property(ch, on)
    MEL.connect_material_expressions(direction, "", dir3, "")

    sway_speed = scalar(mat, "SwaySpeed", 0.35, -1550, 620)
    sway_amount = scalar(mat, "SwayAmount", 10.0, -1550, 760)
    flutter_speed = scalar(mat, "FlutterSpeed", 2.2, -1550, 1300)
    flutter_amount = scalar(mat, "FlutterAmount", 1.6, -1550, 1440)

    # Sway: one sine per vertex, phase from branch (B) and world position so neighbouring trees differ.
    sway_t = binop(mat, unreal.MaterialExpressionMultiply, t, sway_speed, -1300, 620)
    wp_phase = expr(mat, unreal.MaterialExpressionDotProduct, -1300, 880)
    MEL.connect_material_expressions(wp, "", wp_phase, "A")
    MEL.connect_material_expressions(const3(mat, (0.0007, 0.0005, 0.0), -1550, 960), "", wp_phase, "B")
    sway_p1 = binop(mat, unreal.MaterialExpressionAdd, sway_t, vc, -1100, 620, "", "B")
    sway_p2 = binop(mat, unreal.MaterialExpressionAdd, sway_p1, wp_phase, -950, 640)
    sway_sin = expr(mat, unreal.MaterialExpressionSine, -800, 640)  # period 1: sin(2*pi*x)
    MEL.connect_material_expressions(sway_p2, "", sway_sin, "")
    sway_w = binop(mat, unreal.MaterialExpressionMultiply, sway_sin, vc, -650, 640, "", "R")
    sway_a = binop(mat, unreal.MaterialExpressionMultiply, sway_w, sway_amount, -500, 660)
    sway_s = binop(mat, unreal.MaterialExpressionMultiply, sway_a, strength, -350, 680)
    sway_v = binop(mat, unreal.MaterialExpressionMultiply, sway_s, dir3, -200, 700)

    # Flutter: faster, along the normal, weighted by G.
    nrm = expr(mat, unreal.MaterialExpressionVertexNormalWS, -1300, 1560)
    fl_t = binop(mat, unreal.MaterialExpressionMultiply, t, flutter_speed, -1300, 1300)
    b3 = expr(mat, unreal.MaterialExpressionMultiply, -1300, 1160)  # B * 3 (B input left unconnected)
    MEL.connect_material_expressions(vc, "B", b3, "A")
    b3.set_editor_property("const_b", 3.0)
    fl_wp = expr(mat, unreal.MaterialExpressionDotProduct, -1300, 1420)
    MEL.connect_material_expressions(wp, "", fl_wp, "A")
    MEL.connect_material_expressions(const3(mat, (0.013, 0.011, 0.017), -1550, 1600), "", fl_wp, "B")
    fl_p1 = binop(mat, unreal.MaterialExpressionAdd, fl_t, b3, -1100, 1300)
    fl_p2 = binop(mat, unreal.MaterialExpressionAdd, fl_p1, fl_wp, -950, 1320)
    fl_sin = expr(mat, unreal.MaterialExpressionSine, -800, 1320)
    MEL.connect_material_expressions(fl_p2, "", fl_sin, "")
    fl_w = binop(mat, unreal.MaterialExpressionMultiply, fl_sin, vc, -650, 1320, "", "G")
    fl_a = binop(mat, unreal.MaterialExpressionMultiply, fl_w, flutter_amount, -500, 1340)
    fl_s = binop(mat, unreal.MaterialExpressionMultiply, fl_a, strength, -350, 1360)
    fl_v = binop(mat, unreal.MaterialExpressionMultiply, fl_s, nrm, -200, 1380)

    wpo = binop(mat, unreal.MaterialExpressionAdd, sway_v, fl_v, 0, 1000)
    MEL.connect_material_property(wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    return mat


def build_instance(name, parent, masked, two_sided):
    mi = fresh_asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    o = mi.get_editor_property("base_property_overrides")
    o.set_editor_property("override_blend_mode", True)
    o.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED if masked else unreal.BlendMode.BLEND_OPAQUE)
    o.set_editor_property("override_two_sided", True)
    o.set_editor_property("two_sided", two_sided)
    mi.set_editor_property("base_property_overrides", o)
    if not masked:
        # Bark: trunks barely flutter; keep sway (driven by R in the mesh).
        MEL.set_material_instance_scalar_parameter_value(mi, "FlutterAmount", 0.0)
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", 0.9)
    else:
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", 0.75)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


def build():
    if not EAL.does_directory_exist(FOLDER):
        EAL.make_directory(FOLDER)
    mpc = build_mpc()
    mat = build_master(mpc)
    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("master: %d expressions" % MEL.get_num_material_expressions(mat))
    build_instance("MI_Bark_Base", mat, masked=False, two_sided=False)
    build_instance("MI_Leaf_Base", mat, masked=True, two_sided=True)
    log("done: %s/{MPC_Wind, M_Foliage_Master, MI_Bark_Base, MI_Leaf_Base}" % FOLDER)


if __name__ == "__main__":
    build()
