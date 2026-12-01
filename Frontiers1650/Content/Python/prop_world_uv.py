"""
M_Prop_PBR: world-space projection instead of UV0, so scaled engine cubes (the settler's house, chest, target)
show the photo texture at real size instead of one copy stretched over a 6 m wall. One sample: the projection plane
is picked from the world normal's dominant axis. TileCm sets the texture's real-world size. Full editor. build().
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary

HLSL = """
float3 n = abs(N);
float2 uv = (n.z >= max(n.x, n.y)) ? WP.xy : ((n.x >= n.y) ? WP.yz : WP.xz);
return uv / TileCm;
"""
SETTINGS = {  # MI: (TileCm, tint)
    "MI_Prop_Daub": (180.0, (1.0, 0.92, 0.80)),     # lime-washed clay daub, warm off-white
    "MI_Prop_Planks": (120.0, (0.78, 0.64, 0.50)),  # weathered riven boards, brown-grey
    "MI_Prop_Bark": (90.0, (1.0, 1.0, 1.0)),
    "MI_Prop_Rock": (120.0, (0.9, 0.9, 0.88)),
    "MI_Prop_Walnut": (60.0, (0.55, 0.38, 0.26)),
    "MI_Prop_Iron": (40.0, (0.35, 0.33, 0.31)),
    "MI_Prop_Mud": (150.0, (1.0, 1.0, 1.0)),
}


def build():
    m = EAL.load_asset("/Game/Materials/Props/M_Prop_PBR")
    dr = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)  # Multiply(DR.rgb, Tint)
    tex_nodes = []
    for e in MEL.get_inputs_for_material_expression(m, dr):
        if e and "TextureSample" in e.get_class().get_name():
            tex_nodes.append(e)
    nrm_root = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_NORMAL)  # Custom(unpack)
    for e in MEL.get_inputs_for_material_expression(m, nrm_root):
        if e:
            for e2 in MEL.get_inputs_for_material_expression(m, e):
                if e2 and "TextureSample" in e2.get_class().get_name():
                    tex_nodes.append(e2)
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -1700, -300)
    nw = MEL.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -1700, -200)
    c = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -1450, -250)
    c.set_editor_property("code", HLSL)
    c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    c.set_editor_property("description", "WorldUV")
    ins = []
    for nme in ("WP", "N", "TileCm"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nme)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    tile = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -1700, -100)
    tile.set_editor_property("parameter_name", "TileCm")
    tile.set_editor_property("default_value", 120.0)
    MEL.connect_material_expressions(wp, "", c, "WP")
    MEL.connect_material_expressions(nw, "", c, "N")
    MEL.connect_material_expressions(tile, "", c, "TileCm")
    for t in tex_nodes:
        MEL.connect_material_expressions(c, "", t, "UVs")
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    unreal.log("[prop_world_uv] M_Prop_PBR: %d texture samples now use world projection" % len(tex_nodes))
    for name, (tcm, tint) in SETTINGS.items():
        p = "/Game/Materials/Props/" + name
        if not EAL.does_asset_exist(p):
            continue
        mi = EAL.load_asset(p)
        MEL.set_material_instance_scalar_parameter_value(mi, "TileCm", tcm)
        MEL.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(tint[0], tint[1], tint[2], 1))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
    unreal.log("[prop_world_uv] prop MIs: real-world tile sizes + warmer daub/plank tints")
