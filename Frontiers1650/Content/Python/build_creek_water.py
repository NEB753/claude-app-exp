"""
Flowing creek water. Full editor (or -run=pythonscript). build().

The creek first used MI_Creek_Water as a child of M_Water, whose ripples pan in world space, so the water looked the same
everywhere and never ran downhill. This makes a separate M_CreekWater (M_Water and the sound's MI_Water_* are left
alone) and re-parents MI_Creek_Water onto it.

How it flows: the ribbon SM_Creek_Water (gen_creek.py) has UV U = across the stream and UV V = distance downstream, both
in metres / 4, and vertex colour R = depth (1 = 0.5 m or more), G = flow speed 0-1 (from the bed gradient), B = 1 on
the centre line, 0 at the banks. The ripple normal T_Water_N is sampled in that UV space, so it lies along the channel
round every bend. It pans downstream with a two-phase flow-map scheme: two copies of each ripple layer, half a period
apart, each panning for one period and then fading out while the other one is at full weight, restarting at a jittered
offset. Speed can then change along the creek (faster riffles, slow pools, slower at the banks) without the texture
stretching over time. Two layers (0.9 m and 2.6 m tiles, different periods) hide the cycle.

Cost: 4 normal samples + 2 small Custom nodes, translucent, on one 6k-tri ribbon. No scene-depth read, so the Quest
path is the same as PC.

Look (PC report 2026-11-29, creek on the old M_Water): grey-silver with bright ripple blobs instead of dark tea. A shaded
forest creek mostly reflects canopy, but the reflection captures hold open sky, so specular is kept low (0.25), roughness
a little higher (0.14) and the ripples gentle (0.45): the water reads as dark brown glass with soft movement. If it is
still uniformly near-black, check SM_Creek_Water kept its vertex colours on import (R = depth drives the tea shallows).

Parameters (group Creek): SlowSpeed / FastSpeed (m/s at flow 0 / 1), BankSpeed (fraction of speed at the banks),
RippleStrength, ShallowColor, DeepColor, Roughness, Specular, ShoreOpacity, DeepOpacity.
"""
import unreal

import build_terrain_materials as tm

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()

WATER_DIR = "/Game/Materials/Water"
MAT = WATER_DIR + "/M_CreekWater"
CREEK_MI = "/Game/Materials/Island/MI_Creek_Water"
WATER_N = "/Game/Art/PBR/T_Water_N"

# One per ripple layer. UV is the ribbon's (metres / 4). Returns (uv of copy A, uv of copy B) in texture tiles.
UV_HLSL = """
float spd = lerp(Slow, Fast, VC.g) * lerp(Bank, 1.0, VC.b);   // m/s
float2 p = UV * (4.0 / Scale);                                 // one texture tile = Scale metres
float a = Time / Period;
float pa = frac(a);
float pb = frac(a + 0.5);
float2 ja = float2(0.37, 0.21) * floor(a);                     // new offset each restart, so no visible loop
float2 jb = float2(0.37, 0.21) * floor(a + 0.5) + 0.5;
float d = spd * Period / Scale;                                // tiles travelled in one period
return float4(p + ja - float2(0.0, pa * d), p + jb - float2(0.0, pb * d));
"""

# Weights the A/B copies of both layers, adds the layers, scales the ripple by flow (pools are glassier).
NORMAL_HLSL = """
float wa1 = 1.0 - abs(1.0 - 2.0 * frac(Time / P1));
float wa2 = 1.0 - abs(1.0 - 2.0 * frac(Time / P2));
float3 n1 = NA1 * wa1 + NB1 * (1.0 - wa1);
float3 n2 = NA2 * wa2 + NB2 * (1.0 - wa2);
float3 n = float3(n1.xy + n2.xy, 1.0);
n.xy *= Strength * lerp(0.45, 1.0, VC.g);
return normalize(n);
"""

LAYERS = [(0.9, 1.7), (2.6, 3.1)]  # (tile metres, period seconds)


def log(m):
    unreal.log("[build_creek_water] " + m)


def material():
    water_n = EAL.load_asset(WATER_N)
    if not water_n:
        raise RuntimeError(WATER_N + " missing: run build_terrain_materials.py first")
    mat = tm.fresh(WATER_DIR, "M_CreekWater", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    mat.set_editor_property("two_sided", False)
    e, link, scalar = tm.e, tm.link, tm.scalar

    uv = e(mat, unreal.MaterialExpressionTextureCoordinate, -2400, 0)
    vc = e(mat, unreal.MaterialExpressionVertexColor, -2400, 300)
    t = e(mat, unreal.MaterialExpressionTime, -2400, 600)
    slow = scalar(mat, "SlowSpeed", 0.06, -2400, 800, "Creek")
    fast = scalar(mat, "FastSpeed", 0.35, -2400, 900, "Creek")
    bank = scalar(mat, "BankSpeed", 0.3, -2400, 1000, "Creek")

    comb = tm.custom(mat, NORMAL_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                     ["NA1", "NB1", "NA2", "NB2", "Time", "P1", "P2", "VC", "Strength"], -700, 300, "CreekNormal")
    for k, (scale, period) in enumerate(LAYERS):
        y = k * 500
        c = tm.custom(mat, UV_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT4,
                      ["UV", "VC", "Time", "Slow", "Fast", "Bank", "Scale", "Period"], -2000, y, "CreekFlowUV%d" % (k + 1))
        link(uv, "", c, "UV")
        link(vc, "", c, "VC")
        link(t, "", c, "Time")
        link(slow, "", c, "Slow")
        link(fast, "", c, "Fast")
        link(bank, "", c, "Bank")
        sc = e(mat, unreal.MaterialExpressionConstant, -2200, y + 200)
        sc.set_editor_property("r", scale)
        pc = e(mat, unreal.MaterialExpressionConstant, -2200, y + 280)
        pc.set_editor_property("r", period)
        link(sc, "", c, "Scale")
        link(pc, "", c, "Period")
        link(pc, "", comb, "P%d" % (k + 1))
        for j, chans in enumerate(("rg", "ba")):
            m = tm.mask(mat, c, chans, -1700, y + j * 220)
            s = e(mat, unreal.MaterialExpressionTextureSample, -1450, y + j * 220)
            s.set_editor_property("texture", water_n)
            s.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            link(m, "", s, "UVs")
            link(s, "RGB", comb, ("NA%d" if j == 0 else "NB%d") % (k + 1))
    link(t, "", comb, "Time")
    link(vc, "", comb, "VC")
    link(scalar(mat, "RippleStrength", 0.45, -1000, 700, "Creek"), "", comb, "Strength")
    MEL.connect_material_property(comb, "", unreal.MaterialProperty.MP_NORMAL)

    # Colour and opacity from depth (vertex R): amber-tea shallows, near-black pools; the shoreline fades out softly.
    depth = tm.mask(mat, vc, "r", -1000, 1000)
    sq = e(mat, unreal.MaterialExpressionSquareRoot, -850, 1000)
    link(depth, "", sq, "")
    shallow = e(mat, unreal.MaterialExpressionVectorParameter, -850, 1150)
    shallow.set_editor_property("parameter_name", "ShallowColor")
    shallow.set_editor_property("group", "Creek")
    shallow.set_editor_property("default_value", unreal.LinearColor(0.30, 0.19, 0.08, 1))
    deep = e(mat, unreal.MaterialExpressionVectorParameter, -850, 1250)
    deep.set_editor_property("parameter_name", "DeepColor")
    deep.set_editor_property("group", "Creek")
    deep.set_editor_property("default_value", unreal.LinearColor(0.025, 0.016, 0.008, 1))
    MEL.connect_material_property(tm.lerp(mat, shallow, deep, sq, -600, 1150), "", unreal.MaterialProperty.MP_BASE_COLOR)
    op = tm.lerp(mat, scalar(mat, "ShoreOpacity", 0.12, -850, 1400, "Creek"),
                 scalar(mat, "DeepOpacity", 0.93, -850, 1480, "Creek"), sq, -600, 1400)
    MEL.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.connect_material_property(scalar(mat, "Roughness", 0.14, -600, 1600, "Creek"), "",
                                  unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(scalar(mat, "Specular", 0.25, -600, 1680, "Creek"), "",
                                  unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("M_CreekWater: %d expressions" % MEL.get_num_material_expressions(mat))
    return mat


def creek_instance(mat):
    """MI_Creek_Water re-parented onto M_CreekWater (made if missing). Colours carry over by parameter name."""
    folder, name = CREEK_MI.rsplit("/", 1)
    tm.ensure_dir(folder)
    mi = EAL.load_asset(CREEK_MI) if EAL.does_asset_exist(CREEK_MI) else \
        AT.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", mat)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


def build():
    mat = material()
    mi = creek_instance(mat)
    log("%s now a child of M_CreekWater" % mi.get_path_name())
    return mi
