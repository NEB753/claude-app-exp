"""
Anti-tiling for ground, bark and wall textures, so a surface stops reading as a grid (0.3.22). Full editor. build().

Makes, without touching any existing material:
  /Game/Art/Common/T_MacroNoise   SourceArt/Textures/Common/T_MacroNoise.png, a 512 px tileable fBm (R big blobs,
                                  G medium, B small, A another big field), linear, no sRGB
  /Game/Materials/Functions/MF_AntiTile
      in:  DR (Texture2D: albedo RGB + roughness A), NH (Texture2D: normal XY + height), UV (Vector2),
           Strength (0..1, default 0.7), MacroScale (default 0.043: one noise tile per ~23 texture tiles),
           MacroBrightness (default 0.12)
      out: DR (float4), NH (float4)
      Each texture is sampled twice: at UV, and at UV rotated 36.87 deg, scaled 0.71 and offset (so the two grids
      never line up); a low-frequency noise picks between them, so no repeat is visible over a large area. The
      second normal sample is rotated back so lighting stays right. Albedo gets a gentle large-scale brightness
      variation. Cost: 1 extra sample per texture + 1 noise sample.

Wiring it in is a manual step on purpose (the terrain and house materials hold hand tuning): in each material, replace
each layer's DR/NH TextureSample pair with MF_AntiTile fed by the same texture objects and UV. Quest: keep it on the
2-3 most visible terrain layers and the house walls/roofs only.
"""
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())

SAMPLE_HLSL = """
float2 uvB = float2(UV.x * 0.8 - UV.y * 0.6, UV.x * 0.6 + UV.y * 0.8) * 0.71 + float2(0.37, 0.71);
float t = saturate((W.r - 0.5) * 3.0 + 0.5) * Strength;
float4 a = Texture2DSample(Tex, TexSampler, UV);
float4 b = Texture2DSample(Tex, TexSampler, uvB);
if (IsNormal > 0.5)
{
    float2 n = b.rg * 2.0 - 1.0;
    n = float2(n.x * 0.8 + n.y * 0.6, -n.x * 0.6 + n.y * 0.8);
    b.rg = n * 0.5 + 0.5;
}
float4 o = lerp(a, b, t);
if (IsNormal < 0.5)
{
    o.rgb *= 1.0 + Bright * (W.g * 2.0 - 1.0);
}
return o;
"""


def log(m):
    unreal.log("[make_antitile] " + m)


def noise_texture():
    path = "/Game/Art/Common/T_MacroNoise"
    src = os.path.join(PROJECT, "SourceArt", "Textures", "Common", "T_MacroNoise.png")
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", src)
    t.set_editor_property("destination_path", "/Game/Art/Common")
    t.set_editor_property("destination_name", "T_MacroNoise")
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    AT.import_asset_tasks([t])
    tex = EAL.load_asset(path)
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    EAL.save_loaded_asset(tex)
    return tex


def fe(func, cls, x, y):
    return MEL.create_material_expression_in_function(func, cls, x, y)


def finput(func, name, kind, x, y, prio, default=None):
    i = fe(func, unreal.MaterialExpressionFunctionInput, x, y)
    i.set_editor_property("input_name", name)
    i.set_editor_property("input_type", kind)
    i.set_editor_property("sort_priority", prio)
    if default is not None:
        i.set_editor_property("use_preview_value_as_default", True)
        pv = i.get_editor_property("preview_value")   # 5.7: a Vector4f (no-arg constructor only), so edit the existing one
        for ch in ("x", "y", "z", "w"):
            pv.set_editor_property(ch, float(default))
        i.set_editor_property("preview_value", pv)
    return i


def build():
    noise = noise_texture()
    folder, name = "/Game/Materials/Functions", "MF_AntiTile"
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)
    path = folder + "/" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    func = AT.create_asset(name, folder, unreal.MaterialFunction, unreal.MaterialFunctionFactoryNew())
    func.set_editor_property("description", "Two rotated/scaled samples blended by macro noise + brightness variation")
    func.set_editor_property("expose_to_library", True)
    T = unreal.FunctionInputType
    i_dr = finput(func, "DR", T.FUNCTION_INPUT_TEXTURE2D, -900, -200, 0)
    i_nh = finput(func, "NH", T.FUNCTION_INPUT_TEXTURE2D, -900, 0, 1)
    i_uv = finput(func, "UV", T.FUNCTION_INPUT_VECTOR2, -900, 200, 2)
    i_st = finput(func, "Strength", T.FUNCTION_INPUT_SCALAR, -900, 320, 3, 0.7)
    i_ms = finput(func, "MacroScale", T.FUNCTION_INPUT_SCALAR, -900, 440, 4, 0.043)
    i_br = finput(func, "MacroBrightness", T.FUNCTION_INPUT_SCALAR, -900, 560, 5, 0.12)

    mul = fe(func, unreal.MaterialExpressionMultiply, -650, 400)
    MEL.connect_material_expressions(i_uv, "", mul, "A")
    MEL.connect_material_expressions(i_ms, "", mul, "B")
    ns = fe(func, unreal.MaterialExpressionTextureSample, -450, 400)
    ns.set_editor_property("texture", noise)
    ns.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    MEL.connect_material_expressions(mul, "", ns, "UVs")

    outs = []
    for k, (tex_in, is_normal, y) in enumerate(((i_dr, 0.0, -200), (i_nh, 1.0, 100))):
        c = fe(func, unreal.MaterialExpressionCustom, -150, y)
        c.set_editor_property("code", SAMPLE_HLSL)
        c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
        c.set_editor_property("description", "AntiTile" + ("NH" if is_normal else "DR"))
        ins = []
        for n in ("Tex", "UV", "W", "Strength", "Bright", "IsNormal"):
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", n)
            ins.append(ci)
        c.set_editor_property("inputs", ins)
        MEL.connect_material_expressions(tex_in, "", c, "Tex")
        MEL.connect_material_expressions(i_uv, "", c, "UV")
        MEL.connect_material_expressions(ns, "", c, "W")
        MEL.connect_material_expressions(i_st, "", c, "Strength")
        MEL.connect_material_expressions(i_br, "", c, "Bright")
        cn = fe(func, unreal.MaterialExpressionConstant, -400, y + 150)
        cn.set_editor_property("r", is_normal)
        MEL.connect_material_expressions(cn, "", c, "IsNormal")
        o = fe(func, unreal.MaterialExpressionFunctionOutput, 200, y)
        o.set_editor_property("output_name", "NH" if is_normal else "DR")
        o.set_editor_property("sort_priority", k)
        MEL.connect_material_expressions(c, "", o, "")
        outs.append(o)
    MEL.update_material_function(func)
    EAL.save_loaded_asset(func)
    log("MF_AntiTile + T_MacroNoise ready; wire into the terrain / house materials by hand (see docstring)")
    return func
