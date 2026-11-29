"""
Frontiers: 1650 - materials for the half-scale Roanoke Island (SourceArt/Island). Quest-first: mobile forward,
no Lumen/Nanite, few samples, ASTC via the texture LOD group. Textures: CC0 Poly Haven sets in /Game/Art/PBR
(see SourceArt/PBR/sources.json, ASSET_ATTRIBUTION.md), imported by build_terrain_materials.py.

Run in a full editor:  Tools > Execute Python Script...   (call build())
Creates (overwrites) in /Game/Materials/Island:
  M_Terrain_VertexBlend / MI_Terrain_Island
      vertex colour layers over a base: base = forest soil (mud_forest), R = beach sand (coast_sand_01),
      G = marsh mud (brown_mud_02), B = forest floor (forest_leaves_04), A = grass over dirt (sparse_grass).
      UV0 is tile-local metres: TileMeters sets the repeat (default 3 m). Height-blended transitions.
      8 samples: 5 albedo+roughness, normals+height for sand / forest floor / grass (soil and marsh use a flat normal).
  M_Canopy_Far / MI_Canopy_Far   masked dark canopy shell, dithered OUT inside ~450 m of the camera
  M_FarLand / MI_FarLand          unlit, vertex colour R sand, G marsh, B canopy, hazed toward the horizon
  MI_Water_Sound                  child of /Game/Materials/Water/M_Water: brackish green-brown, depth-faded
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
DIR = "/Game/Materials/Island"
PBR = "/Game/Art/PBR"

BLEND_HLSL = """
// Height blend over the base: a layer shows where (paint + its height relief) wins. VC = R sand, G marsh, B forest, A grass.
float4 VC = float4(VCRGB, VCA);
float4 h = float4(HSand, 0.5, HForest, HGrass);
float4 a = saturate(((VC - 0.5) * 2.0 + (h - 0.5) * Depth) * Sharpness + 0.5);
return a * step(0.001, VC);
"""
NORMAL_HLSL = """
float2 xy = NXY * 2.0 - 1.0;
xy.y = -xy.y;
return float3(xy, sqrt(saturate(1.0 - dot(xy, xy))));
"""


def log(m):
    unreal.log("[F1650 island mats] " + m)


def fresh(name, cls, factory):
    if not EAL.does_directory_exist(DIR):
        EAL.make_directory(DIR)
    p = DIR + "/" + name
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    return AT.create_asset(name, DIR, cls, factory)


class G:
    """Tiny graph helper bound to one material."""

    def __init__(self, mat):
        self.m = mat

    def n(self, cls, x, y, **props):
        e = MEL.create_material_expression(self.m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def link(self, a, a_out, b, b_in):
        MEL.connect_material_expressions(a, a_out, b, b_in)

    def out(self, e, pin, prop):
        MEL.connect_material_property(e, pin, prop)

    def scalar(self, name, v, x, y, group="Layers"):
        return self.n(unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=v, group=group)

    def vec(self, name, rgba, x, y, group="Colour"):
        return self.n(unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
                      default_value=unreal.LinearColor(*rgba), group=group)

    def mask(self, src, chans, x, y, src_out=""):
        e = self.n(unreal.MaterialExpressionComponentMask, x, y)
        for ch in "rgba":
            e.set_editor_property(ch, ch in chans)
        self.link(src, src_out, e, "")
        return e

    def lerp(self, a, b, alpha, x, y, a_out="", b_out="", al_out=""):
        e = self.n(unreal.MaterialExpressionLinearInterpolate, x, y)
        self.link(a, a_out, e, "A")
        self.link(b, b_out, e, "B")
        self.link(alpha, al_out, e, "Alpha")
        return e

    def custom(self, code, out_type, inputs, x, y, desc):
        c = self.n(unreal.MaterialExpressionCustom, x, y, code=code, output_type=out_type, description=desc)
        ins = []
        for name in inputs:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", name)
            ins.append(ci)
        c.set_editor_property("inputs", ins)
        return c

    def tex(self, asset, uv, x, y, masks=False):
        t = EAL.load_asset(PBR + "/" + asset)
        if not t:
            raise RuntimeError("missing texture %s/%s (run build_terrain_materials.py / build_blueprints.py first)" % (PBR, asset))
        e = self.n(unreal.MaterialExpressionTextureSample, x, y, texture=t,
                   sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if masks:
            e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        self.link(uv, "", e, "UVs")
        return e


def build_terrain():
    mat = fresh("M_Terrain_VertexBlend", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_static_lighting", True)
    g = G(mat)
    uv0 = g.n(unreal.MaterialExpressionTextureCoordinate, -2700, 0)
    uv = g.n(unreal.MaterialExpressionDivide, -2500, 0)
    g.link(uv0, "", uv, "A")
    g.link(g.scalar("TileMeters", 3.0, -2700, 120), "", uv, "B")
    vc = g.n(unreal.MaterialExpressionVertexColor, -2700, 1000)

    # (key, DR asset, NH asset or None)
    L = [("Soil", "T_mud_forest_DR", None), ("Sand", "T_coast_sand_01_DR", "T_coast_sand_01_NH"),
         ("Marsh", "T_brown_mud_02_DR", None), ("Forest", "T_forest_leaves_04_DR", "T_forest_leaves_04_NH"),
         ("Grass", "T_sparse_grass_DR", "T_sparse_grass_NH")]
    dr, nh = {}, {}
    for i, (k, d, n) in enumerate(L):
        y = -1000 + i * 380
        dr[k] = g.tex(d, uv, -2200, y)
        if n:
            nh[k] = g.tex(n, uv, -2200, y + 180, masks=True)

    blend = g.custom(BLEND_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT4,
                     ["VCRGB", "VCA", "HSand", "HForest", "HGrass", "Depth", "Sharpness"], -1800, 1000, "HeightBlend")
    g.link(vc, "", blend, "VCRGB")
    g.link(vc, "A", blend, "VCA")
    g.link(nh["Sand"], "B", blend, "HSand")
    g.link(nh["Forest"], "B", blend, "HForest")
    g.link(nh["Grass"], "B", blend, "HGrass")
    g.link(g.scalar("BlendHeightInfluence", 1.2, -2000, 1200), "", blend, "Depth")
    g.link(g.scalar("BlendSharpness", 3.0, -2000, 1280), "", blend, "Sharpness")
    a = {k: g.mask(blend, ch, -1550, 900 + j * 80) for j, (k, ch) in enumerate([("Sand", "r"), ("Marsh", "g"), ("Forest", "b"), ("Grass", "a")])}

    # Albedo + roughness
    cur = g.lerp(dr["Soil"], dr["Sand"], a["Sand"], -1300, -600, "RGBA", "RGBA")
    cur = g.lerp(cur, dr["Marsh"], a["Marsh"], -1100, -600, "", "RGBA")
    cur = g.lerp(cur, dr["Forest"], a["Forest"], -900, -600, "", "RGBA")
    cur = g.lerp(cur, dr["Grass"], a["Grass"], -700, -600, "", "RGBA")
    g.out(g.mask(cur, "rgb", -450, -650), "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(g.mask(cur, "a", -450, -550), "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Normal XY: flat (0.5, 0.5) for soil and marsh.
    flat = g.n(unreal.MaterialExpressionConstant2Vector, -1300, 300, r=0.5, g=0.5)
    xy = {k: g.mask(nh[k], "rg", -1500, 200 + j * 80, "RGBA") for j, k in enumerate(["Sand", "Forest", "Grass"])}
    ncur = g.lerp(flat, xy["Sand"], a["Sand"], -1100, 300)
    ncur = g.lerp(ncur, flat, a["Marsh"], -900, 300)
    ncur = g.lerp(ncur, xy["Forest"], a["Forest"], -700, 300)
    ncur = g.lerp(ncur, xy["Grass"], a["Grass"], -500, 300)
    nrm = g.custom(NORMAL_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3, ["NXY"], -300, 300, "UnpackNormal")
    g.link(ncur, "", nrm, "NXY")
    g.out(nrm, "", unreal.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    mi = fresh("MI_Terrain_Island", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", mat)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    log("M_Terrain_VertexBlend: %d expressions" % MEL.get_num_material_expressions(mat))


def build_canopy():
    mat = fresh("M_Canopy_Far", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    g = G(mat)
    # Fade in only beyond ~450 m: real trees (culled at 420-460 m) own the near field.
    depth = g.n(unreal.MaterialExpressionPixelDepth, -1200, 300)
    sub = g.n(unreal.MaterialExpressionSubtract, -1000, 300)
    g.link(depth, "", sub, "A")
    g.link(g.scalar("FadeStart", 42000.0, -1200, 400, "Fade"), "", sub, "B")
    div = g.n(unreal.MaterialExpressionDivide, -850, 300)
    g.link(sub, "", div, "A")
    g.link(g.scalar("FadeLength", 6000.0, -1000, 420, "Fade"), "", div, "B")
    sat = g.n(unreal.MaterialExpressionSaturate, -700, 300)
    g.link(div, "", sat, "")
    # Screen-space dither (interleaved gradient noise): stable on mobile, no TAA needed.
    sp = g.n(unreal.MaterialExpressionScreenPosition, -700, 450)
    dith = g.custom("float d = frac(52.9829189 * frac(dot(floor(PP), float2(0.06711056, 0.00583715)))); return step(d, Alpha);",
                    unreal.CustomMaterialOutputType.CMOT_FLOAT1, ["Alpha", "PP"], -550, 300, "Dither")
    g.link(sat, "", dith, "Alpha")
    g.link(sp, "PixelPosition", dith, "PP")
    g.out(dith, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    # Colour: mixed pine / oak greens, varied by world position (no texture).
    wp = g.n(unreal.MaterialExpressionWorldPosition, -1200, -100)
    noise = g.custom("return 0.5 + 0.5 * sin(P.x * 0.0031) * sin(P.y * 0.0027 + P.x * 0.0009);",
                     unreal.CustomMaterialOutputType.CMOT_FLOAT1, ["P"], -1000, -100, "Variation")
    g.link(wp, "", noise, "P")
    col = g.lerp(g.vec("PineGreen", (0.035, 0.055, 0.028, 1), -800, -250), g.vec("OakGreen", (0.06, 0.08, 0.035, 1), -800, -150),
                 noise, -600, -150)
    g.out(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(g.scalar("Roughness", 0.9, -600, 0, "Colour"), "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    mi = fresh("MI_Canopy_Far", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", mat)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    log("M_Canopy_Far: %d expressions" % MEL.get_num_material_expressions(mat))


def build_farland():
    mat = fresh("M_FarLand", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    g = G(mat)
    vc = g.n(unreal.MaterialExpressionVertexColor, -1200, 0)
    land = g.vec("Soil", (0.20, 0.18, 0.12, 1), -1000, -300)
    sand = g.vec("Sand", (0.55, 0.50, 0.38, 1), -1000, -200)
    marsh = g.vec("Marsh", (0.22, 0.24, 0.12, 1), -1000, -100)
    canopy = g.vec("Canopy", (0.05, 0.08, 0.04, 1), -1000, 0)
    c = g.lerp(land, sand, vc, -800, -250, al_out="R")
    c = g.lerp(c, marsh, vc, -650, -200, al_out="G")
    c = g.lerp(c, canopy, vc, -500, -150, al_out="B")
    # Brightness stands in for lighting (unlit), then haze toward the horizon colour with distance.
    lit = g.n(unreal.MaterialExpressionMultiply, -350, -150)
    g.link(c, "", lit, "A")
    g.link(g.scalar("Brightness", 1.6, -500, -50, "Colour"), "", lit, "B")
    depth = g.n(unreal.MaterialExpressionPixelDepth, -700, 200)
    hz = g.n(unreal.MaterialExpressionDivide, -550, 200)
    g.link(depth, "", hz, "A")
    g.link(g.scalar("HazeDistance", 1200000.0, -700, 300, "Haze"), "", hz, "B")
    hzs = g.n(unreal.MaterialExpressionSaturate, -400, 200)
    g.link(hz, "", hzs, "")
    out = g.lerp(lit, g.vec("HazeColor", (0.62, 0.66, 0.70, 1), -350, 300, "Haze"), hzs, -200, -50)
    g.out(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    mi = fresh("MI_FarLand", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", mat)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    log("M_FarLand: %d expressions" % MEL.get_num_material_expressions(mat))


def build_water():
    parent = EAL.load_asset("/Game/Materials/Water/M_Water")
    if not parent:
        raise RuntimeError("M_Water missing: run build_terrain_materials.py first")
    mi = fresh("MI_Water_Sound", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    MEL.set_material_instance_static_switch_parameter_value(mi, "UseDepthFade", True)
    # Brackish, tannin-stained sound water: green-brown shallows, dark olive depths.
    MEL.set_material_instance_vector_parameter_value(mi, "ShallowColor", unreal.LinearColor(0.26, 0.25, 0.15, 1))
    MEL.set_material_instance_vector_parameter_value(mi, "DeepColor", unreal.LinearColor(0.035, 0.055, 0.04, 1))
    MEL.set_material_instance_scalar_parameter_value(mi, "DepthFadeDistance", 160.0)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    log("MI_Water_Sound (M_Water, depth fade on)")


def build():
    build_terrain()
    build_canopy()
    build_farland()
    build_water()
    log("done")


if __name__ == "__main__":
    build()
