"""
Use the cloud's world-space ground layer weights (SourceArt/Island/Masks/ground_layers.png, 2 m/px, domain-warped
soft edges; RGBA = sand, marsh mud, forest floor, grass/dirt) instead of the 6.4 m vertex colours near the player.
Beyond ~1 km the vertex colours remain (SM_Isl_Far and distant tiles; the blend is per pixel by distance).
The existing HeightBlend (noise break-up, height contrast, smoothstep) runs on top. Edits M_Terrain_VertexBlend in
place. Full editor. build().
"""
import json
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MASKS = os.path.join(PROJECT_DIR, "SourceArt", "Island", "Masks")

SOURCE_HLSL = """
float2 uv = (WP.xy - Origin) / Size;
float f = 1.0 - saturate((D - NearDist) / FadeLen);   // 1 near the player, 0 beyond NearDist + FadeLen
return lerp(VC, Mask, f);
"""


def find_custom(mat, desc):
    seen = set()
    stack = [MEL.get_material_property_input_node(mat, p) for p in
             (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_ROUGHNESS, unreal.MaterialProperty.MP_NORMAL)]
    while stack:
        e = stack.pop()
        if not e or e.get_name() in seen:
            continue
        seen.add(e.get_name())
        if e.get_class().get_name() == "MaterialExpressionCustom" and e.get_editor_property("description") == desc:
            return e
        stack.extend(MEL.get_inputs_for_material_expression(mat, e))
    return None


def build():
    meta = json.load(open(os.path.join(MASKS, "island_meta.json")))["ground_layers"]
    t = unreal.AssetImportTask()
    t.filename = os.path.join(MASKS, meta["file"])
    t.destination_path = "/Game/Art/Island"
    t.destination_name = "T_GroundLayers"
    t.automated = True
    t.replace_existing = True
    AT.import_asset_tasks([t])
    tex = EAL.load_asset("/Game/Art/Island/T_GroundLayers")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    EAL.save_loaded_asset(tex)

    m = EAL.load_asset("/Game/Materials/Island/M_Terrain_VertexBlend")
    blend = find_custom(m, "HeightBlend")
    if not blend:
        raise RuntimeError("HeightBlend not found")
    if find_custom(m, "LayerSource"):
        unreal.log("[ground_layers] already wired; texture re-imported")
        return
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -2600, 1500)
    pd = MEL.create_material_expression(m, unreal.MaterialExpressionPixelDepth, -2600, 1600)
    vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -2600, 1700)
    uvc = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -2400, 1450)
    uvc.set_editor_property("code", "return (WP.xy - Origin) / Size;")
    uvc.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    uvc.set_editor_property("description", "GroundLayersUV")
    o = MEL.create_material_expression(m, unreal.MaterialExpressionConstant2Vector, -2600, 1400)
    o.set_editor_property("r", float(meta["ue_x0_cm"]))
    o.set_editor_property("g", float(meta["ue_y0_cm"]))
    sz = MEL.create_material_expression(m, unreal.MaterialExpressionConstant2Vector, -2600, 1350)
    sz.set_editor_property("r", float(meta["size_x_cm"]))
    sz.set_editor_property("g", float(meta["size_y_cm"]))
    ins = []
    for n in ("WP", "Origin", "Size"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    uvc.set_editor_property("inputs", ins)
    MEL.connect_material_expressions(wp, "", uvc, "WP")
    MEL.connect_material_expressions(o, "", uvc, "Origin")
    MEL.connect_material_expressions(sz, "", uvc, "Size")
    smp = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -2200, 1450)
    smp.set_editor_property("texture", tex)
    smp.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(uvc, "", smp, "UVs")

    src = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -2000, 1550)
    src.set_editor_property("code", "float f = 1.0 - saturate((D - NearDist) / FadeLen); return lerp(float4(VCRGB, VCA), Mask, f);")
    src.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    src.set_editor_property("description", "LayerSource")
    ins = []
    for n in ("VCRGB", "VCA", "Mask", "D", "NearDist", "FadeLen"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    src.set_editor_property("inputs", ins)
    MEL.connect_material_expressions(vc, "", src, "VCRGB")
    MEL.connect_material_expressions(vc, "A", src, "VCA")
    MEL.connect_material_expressions(smp, "RGBA", src, "Mask")
    MEL.connect_material_expressions(pd, "", src, "D")
    for name, val, y in (("LayerMaskNear", 100000.0, 1750), ("LayerMaskFade", 25000.0, 1820)):
        p = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -2200, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", val)
        p.set_editor_property("group", "Layers")
        MEL.connect_material_expressions(p, "", src, "NearDist" if name.endswith("Near") else "FadeLen")
    rgb = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -1850, 1500)
    for ch in "rgba":
        rgb.set_editor_property(ch, ch in "rgb")
    MEL.connect_material_expressions(src, "", rgb, "")
    a = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -1850, 1580)
    for ch in "rgba":
        a.set_editor_property(ch, ch == "a")
    MEL.connect_material_expressions(src, "", a, "")
    MEL.connect_material_expressions(rgb, "", blend, "VCRGB")
    MEL.connect_material_expressions(a, "", blend, "VCA")
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    st = MEL.get_statistics(m)
    unreal.log("[ground_layers] T_GroundLayers wired into HeightBlend within %.0f m (+%.0f m fade); ps %s samplers %s"
               % (100000 / 100, 25000 / 100, st.get_editor_property("num_pixel_shader_instructions"), st.get_editor_property("num_samplers")))
