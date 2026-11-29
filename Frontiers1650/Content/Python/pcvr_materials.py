"""
Frontiers: 1650 - PC / Link material upgrade for the island ground (neb: "outstanding" PCVR materials), Quest untouched.
Full editor. build().

1. The four terrain layers (forest floor, beach sand, marsh mud, grass/dirt) are re-imported from 4K Poly Haven
   sources (SourceArt/PBR/fetch_pbr.py now pulls them at 4k; pack_pbr.py takes the highest resolution). The device
   profiles cap them at 2048 on Quest and keep 4096 on PC.
2. M_Terrain_VertexBlend gets a Feature Level Switch on BaseColor and Normal: ES3_1 (Quest, mobile preview) keeps the
   existing graph exactly; SM5/SM6 (PC, Link) adds
   - a close-range detail normal (beach-sand micro relief at 0.37 m, full strength within 6 m, gone by 22 m), and
   - a mid-scale tiling break-up (the grass/dirt colour sampled at 17 m, used as a +-12 % brightness drift),
   both still fully rough.
   Parallax occlusion is NOT added: the ground blends four layers per pixel, so POM would multiply the 6 samplers by
   the step count; a single-height bump offset would need the layer UVs re-plumbed. Left for a later pass.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
TERRAIN = "/Game/Materials/Island/M_Terrain_VertexBlend"
PBR = "/Game/Art/PBR"
LAYERS = ("forest_leaves_04", "coast_sand_01", "brown_mud_02", "sparse_grass")

DETAIL_HLSL = """
float2 xy = NH.rg * 2.0 - 1.0;
xy.y = -xy.y;
float k = Strength * (1.0 - saturate((D - FadeStart) / max(FadeLen, 1.0)));
float3 n = normalize(float3(N.xy + xy * k, N.z));
return n;
"""
BREAKUP_HLSL = """
float l = dot(C, float3(0.3, 0.59, 0.11));
return Base * lerp(1.0 - Amount, 1.0 + Amount, saturate((l - 0.18) * 3.0));
"""


def log(m):
    unreal.log("[pcvr_materials] " + m)


def reimport():
    import build_terrain_materials as btm
    for aid in LAYERS:
        for kind in ("DR", "NH"):
            t = btm.import_tex("T_%s_%s" % (aid, kind), kind)
            log("T_%s_%s %dx%d" % (aid, kind, t.blueprint_get_size_x(), t.blueprint_get_size_y()))


def custom(m, code, desc, out_type, ins, x, y):
    c = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, x, y)
    c.set_editor_property("code", code)
    c.set_editor_property("output_type", out_type)
    c.set_editor_property("description", desc)
    arr = []
    for n in ins:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        arr.append(ci)
    c.set_editor_property("inputs", arr)
    return c


def scalar(m, name, val, x, y):
    p = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", val)
    p.set_editor_property("group", "PCVR")
    return p


def world_uv(m, scale_cm, x, y):
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, x - 300, y)
    c = custom(m, "return WP.xy / S;", "WorldUV", unreal.CustomMaterialOutputType.CMOT_FLOAT2, ("WP", "S"), x - 120, y)
    s = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, x - 300, y + 70)
    s.set_editor_property("r", scale_cm)
    MEL.connect_material_expressions(wp, "", c, "WP")
    MEL.connect_material_expressions(s, "", c, "S")
    return c


def fls(m, orig, enhanced, prop, x, y):
    f = MEL.create_material_expression(m, unreal.MaterialExpressionFeatureLevelSwitch, x, y)
    pins = [str(n) for n in MEL.get_material_expression_input_names(f)] if hasattr(MEL, "get_material_expression_input_names") else []
    for pin in ("Default", "ES3_1"):
        MEL.connect_material_expressions(orig, "", f, pin)
    for pin in ("SM5", "SM6"):
        try:
            MEL.connect_material_expressions(enhanced, "", f, pin)
        except Exception:
            pass
    MEL.connect_material_property(f, "", prop)
    return f, pins


def upgrade_terrain():
    m = EAL.load_asset(TERRAIN)
    base = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    nrm = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_NORMAL)
    if base.get_class().get_name() == "MaterialExpressionFeatureLevelSwitch":
        log("terrain already upgraded")
        return m
    st0 = MEL.get_statistics(m)
    # detail normal (SM5 only)
    nh = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, 400, 900)
    nh.set_editor_property("texture", EAL.load_asset(PBR + "/T_coast_sand_01_NH"))
    nh.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    MEL.connect_material_expressions(world_uv(m, 37.0, 400, 1050), "", nh, "UVs")
    pd = MEL.create_material_expression(m, unreal.MaterialExpressionPixelDepth, 400, 1150)
    det = custom(m, DETAIL_HLSL, "PCVR_DetailNormal", unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                 ("N", "NH", "D", "Strength", "FadeStart", "FadeLen"), 700, 900)
    MEL.connect_material_expressions(nrm, "", det, "N")
    MEL.connect_material_expressions(nh, "RGB", det, "NH")
    MEL.connect_material_expressions(pd, "", det, "D")
    MEL.connect_material_expressions(scalar(m, "DetailNormalStrength", 0.55, 400, 1250), "", det, "Strength")
    MEL.connect_material_expressions(scalar(m, "DetailFadeStart", 600.0, 400, 1320), "", det, "FadeStart")
    MEL.connect_material_expressions(scalar(m, "DetailFadeLength", 1600.0, 400, 1390), "", det, "FadeLen")
    # tiling break-up (SM5 only)
    c = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, 400, -900)
    c.set_editor_property("texture", EAL.load_asset(PBR + "/T_sparse_grass_DR"))
    MEL.connect_material_expressions(world_uv(m, 1700.0, 400, -750), "", c, "UVs")
    bk = custom(m, BREAKUP_HLSL, "PCVR_TilingBreakup", unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                ("Base", "C", "Amount"), 700, -900)
    MEL.connect_material_expressions(base, "", bk, "Base")
    MEL.connect_material_expressions(c, "RGB", bk, "C")
    MEL.connect_material_expressions(scalar(m, "BreakupAmount", 0.12, 400, -650), "", bk, "Amount")
    f1, pins = fls(m, base, bk, unreal.MaterialProperty.MP_BASE_COLOR, 1000, -900)
    f2, _ = fls(m, nrm, det, unreal.MaterialProperty.MP_NORMAL, 1000, 900)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    st = MEL.get_statistics(m)
    log("terrain: feature-level switch on BaseColor/Normal (pins %s); SM5 PS instructions %s -> %s, samplers %s -> %s"
        % (pins, st0.get_editor_property("num_pixel_shader_instructions"), st.get_editor_property("num_pixel_shader_instructions"),
           st0.get_editor_property("num_samplers"), st.get_editor_property("num_samplers")))
    return m


def build():
    reimport()
    upgrade_terrain()
