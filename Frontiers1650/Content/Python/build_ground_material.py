"""
Frontiers: 1650 - ground material for the vertical slice (no landscape: one big plane).

Run in the editor (Tools > Execute Python Script...) or via a full-editor runner; creates (overwrites)
/Game/Materials/Ground/M_Ground_Clearing and MI_Ground_VerticalSlice.

Layers (textures from SourceArt/Ground, imported by import_trees.py to /Game/Art/Ground/Textures):
  grass/moss   inside the clearing
  leaf litter  under the trees (outside the clearing)
  dirt path    worn patches around the camp and the cabin door
Masks are computed from world position in one small Custom node (a couple of sines to wobble the edges), so they
cost a few ALU ops and no mask texture. UVs are world-space (TileSize cm per repeat).
Cost: 3 colour + 3 normal samples per pixel. The ground covers a lot of the screen; if Quest GPU time is tight,
drop the grass normal first (it is the least visible).
"""
import unreal

FOLDER = "/Game/Materials/Ground"
TEX = "/Game/Art/Ground/Textures/T_Ground_%s_%s"
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
ASSETS = unreal.AssetToolsHelpers.get_asset_tools()

# Must match build_vertical_slice.py (clearing centre = origin).
CAMP = (0.0, -300.0)
CABIN = (-1500.0, 900.0)

MASK_HLSL = """
float2 p = WP.xy;
float wob = sin(p.x * 0.0031) * sin(p.y * 0.0027) * 350.0 + sin(p.x * 0.011 + p.y * 0.007) * 90.0;
float grass = 1.0 - saturate((length(p) + wob - (ClearingRadius - Softness)) / (2.0 * Softness));
float dc = length(p - Camp.xy) + wob * 0.3;
float dk = length(p - Cabin.xy) + wob * 0.3;
float dirt = max(1.0 - saturate((dc - CampRadius) / 250.0), 1.0 - saturate((dk - CabinRadius) / 250.0));
return float2(grass, dirt);
"""


def log(msg):
    unreal.log("[F1650 ground] " + msg)


def fresh(name, cls, factory):
    path = "%s/%s" % (FOLDER, name)
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    return ASSETS.create_asset(name, FOLDER, cls, factory)


def e(mat, cls, x, y):
    return MEL.create_material_expression(mat, cls, x, y)


def scalar(mat, name, v, x, y):
    n = e(mat, unreal.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", v)
    return n


def vec(mat, name, xy, x, y):
    n = e(mat, unreal.MaterialExpressionVectorParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", unreal.LinearColor(xy[0], xy[1], 0.0, 0.0))
    return n


def tex(mat, layer, kind, uv, x, y):
    t = unreal.load_asset(TEX % (layer, kind))
    if not t:
        raise RuntimeError("missing texture " + TEX % (layer, kind))
    n = e(mat, unreal.MaterialExpressionTextureSample, x, y)
    n.set_editor_property("texture", t)
    if kind == "N":
        n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    MEL.connect_material_expressions(uv, "", n, "UVs")
    return n


def lerp(mat, a, b, alpha, x, y, a_out="", b_out="", alpha_out=""):
    n = e(mat, unreal.MaterialExpressionLinearInterpolate, x, y)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    MEL.connect_material_expressions(alpha, alpha_out, n, "Alpha")
    return n


def build():
    if not EAL.does_directory_exist(FOLDER):
        EAL.make_directory(FOLDER)
    mat = fresh("M_Ground_Clearing", unreal.Material, unreal.MaterialFactoryNew())

    wp = e(mat, unreal.MaterialExpressionWorldPosition, -1800, 0)
    wp2 = e(mat, unreal.MaterialExpressionComponentMask, -1600, 0)
    for ch, on in (("r", True), ("g", True), ("b", False), ("a", False)):
        wp2.set_editor_property(ch, on)
    MEL.connect_material_expressions(wp, "", wp2, "")
    tile = scalar(mat, "TileSize", 300.0, -1600, 120)
    uv = e(mat, unreal.MaterialExpressionDivide, -1400, 40)
    MEL.connect_material_expressions(wp2, "", uv, "A")
    MEL.connect_material_expressions(tile, "", uv, "B")

    # Masks
    cust = e(mat, unreal.MaterialExpressionCustom, -1400, 600)
    cust.set_editor_property("code", MASK_HLSL)
    cust.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    cust.set_editor_property("description", "ClearingMasks")
    names = ["WP", "ClearingRadius", "Softness", "Camp", "Cabin", "CampRadius", "CabinRadius"]
    ins = []
    for n in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)
    MEL.connect_material_expressions(wp, "", cust, "WP")
    MEL.connect_material_expressions(scalar(mat, "ClearingRadius", 3400.0, -1700, 400), "", cust, "ClearingRadius")
    MEL.connect_material_expressions(scalar(mat, "Softness", 700.0, -1700, 480), "", cust, "Softness")
    MEL.connect_material_expressions(vec(mat, "Camp", CAMP, -1700, 560), "", cust, "Camp")
    MEL.connect_material_expressions(vec(mat, "Cabin", CABIN, -1700, 720), "", cust, "Cabin")
    MEL.connect_material_expressions(scalar(mat, "CampRadius", 420.0, -1700, 880), "", cust, "CampRadius")
    MEL.connect_material_expressions(scalar(mat, "CabinRadius", 520.0, -1700, 960), "", cust, "CabinRadius")
    grass_m = e(mat, unreal.MaterialExpressionComponentMask, -1150, 600)
    grass_m.set_editor_property("r", True)
    for ch in ("g", "b", "a"):
        grass_m.set_editor_property(ch, False)
    MEL.connect_material_expressions(cust, "", grass_m, "")
    dirt_m = e(mat, unreal.MaterialExpressionComponentMask, -1150, 700)
    dirt_m.set_editor_property("g", True)
    for ch in ("r", "b", "a"):
        dirt_m.set_editor_property(ch, False)
    MEL.connect_material_expressions(cust, "", dirt_m, "")

    # Layers
    litter_d = tex(mat, "LeafLitter", "D", uv, -1100, -600)
    grass_d = tex(mat, "GrassMoss", "D", uv, -1100, -350)
    dirt_d = tex(mat, "DirtPath", "D", uv, -1100, -100)
    litter_n = tex(mat, "LeafLitter", "N", uv, -1100, 150)
    grass_n = tex(mat, "GrassMoss", "N", uv, -1100, 300)
    dirt_n = tex(mat, "DirtPath", "N", uv, -1100, 450)

    c1 = lerp(mat, litter_d, grass_d, grass_m, -700, -500, "RGB", "RGB")
    c2 = lerp(mat, c1, dirt_d, dirt_m, -500, -450, "", "RGB")
    tint = e(mat, unreal.MaterialExpressionVectorParameter, -500, -650)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    col = e(mat, unreal.MaterialExpressionMultiply, -300, -500)
    MEL.connect_material_expressions(c2, "", col, "A")
    MEL.connect_material_expressions(tint, "", col, "B")
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    r1 = lerp(mat, litter_d, grass_d, grass_m, -700, -200, "A", "A")
    r2 = lerp(mat, r1, dirt_d, dirt_m, -500, -200, "", "A")
    MEL.connect_material_property(r2, "", unreal.MaterialProperty.MP_ROUGHNESS)

    n1 = lerp(mat, litter_n, grass_n, grass_m, -700, 250, "RGB", "RGB")
    n2 = lerp(mat, n1, dirt_n, dirt_m, -500, 300, "", "RGB")
    MEL.connect_material_property(n2, "", unreal.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)

    mi = fresh("MI_Ground_VerticalSlice", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", mat)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    log("built %s/M_Ground_Clearing (%d expressions) + MI_Ground_VerticalSlice" % (FOLDER, MEL.get_num_material_expressions(mat)))


if __name__ == "__main__":
    build()
