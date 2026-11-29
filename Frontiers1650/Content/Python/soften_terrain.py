"""
Smooth, natural terrain layer transitions (neb 2026-11-29: "harsh boundaries ... I want smooth material falloffs").
Edits M_Terrain_VertexBlend in place (tile meshes keep referencing MI_Terrain_Island):
- HeightBlend node: the vertex-colour masks are perturbed by two octaves of cheap world-space noise before the
  height blend (irregular, organic edges instead of the 6.4 m vertex grid), and the hard step at zero paint becomes
  a smoothstep;
- MI_Terrain_Island: softer blend (sharpness 3 -> 1.1, height influence 1.2 -> 0.7), Breakup 0.28.
Full editor. build().
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary

BLEND_HLSL = """
float4 VC = float4(VCRGB, VCA);
float n1 = sin(WP.x * 0.0021 + sin(WP.y * 0.0017) * 1.7) * sin(WP.y * 0.0019 + sin(WP.x * 0.0023) * 1.3);
float n2 = sin(WP.x * 0.0093 + WP.y * 0.0071) * sin(WP.y * 0.0087 - WP.x * 0.0059);
float nz = n1 * 0.6 + n2 * 0.4;
float4 m = saturate(VC + nz * Breakup * float4(1.0, 0.8, 1.0, 1.2));
float4 h = float4(HSand, 0.5, HForest, HGrass);
float4 a = saturate(((m - 0.5) * 2.0 + (h - 0.5) * Depth) * Sharpness + 0.5);
return a * smoothstep(0.0, 0.15, m);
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
    m = EAL.load_asset("/Game/Materials/Island/M_Terrain_VertexBlend")
    blend = find_custom(m, "HeightBlend")
    if not blend:
        raise RuntimeError("HeightBlend node not found")
    ins = list(blend.get_editor_property("inputs"))
    names = [str(i.get_editor_property("input_name")) for i in ins]
    for extra in ("WP", "Breakup"):
        if extra not in names:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", extra)
            ins.append(ci)
    blend.set_editor_property("inputs", ins)
    blend.set_editor_property("code", BLEND_HLSL)
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -2100, 1400)
    MEL.connect_material_expressions(wp, "", blend, "WP")
    br = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -2100, 1500)
    br.set_editor_property("parameter_name", "Breakup")
    br.set_editor_property("default_value", 0.28)
    br.set_editor_property("group", "Layers")
    MEL.connect_material_expressions(br, "", blend, "Breakup")
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    st = MEL.get_statistics(m)
    mi = EAL.load_asset("/Game/Materials/Island/MI_Terrain_Island")
    MEL.set_material_instance_scalar_parameter_value(mi, "BlendSharpness", 1.1)
    MEL.set_material_instance_scalar_parameter_value(mi, "BlendHeightInfluence", 0.7)
    MEL.set_material_instance_scalar_parameter_value(mi, "Breakup", 0.28)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    unreal.log("[soften_terrain] HeightBlend: noise breakup + smoothstep; sharpness 1.1, height 0.7, breakup 0.28; "
               "ps instructions %s" % st.get_editor_property("num_pixel_shader_instructions"))
