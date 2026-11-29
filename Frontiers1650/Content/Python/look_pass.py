"""
Frontiers: 1650 - look pass after neb's review (2026-11-29): realistic sky, leaf colour variety, matte ground, and
canopy shade beyond the shadow range. Full editor, /Game/Maps/VerticalSlice. Run look_pass.build().

Sky    : CC0 Poly Haven HDRI kloofendal_48d_partly_cloudy_puresky (SourceArt/Sky, prep_sky.py) on the dome via
         M_Sky_HDRI (unlit, one sample, same equirect mapping as prep_sky.py); the sun is aimed at the HDRI's sun;
         the movable sky light recaptures it; height fog lighter, horizon-blue, cut off before the dome.
Leaves : M_Foliage_Master gets a "LeafVariation" Custom node: PerInstanceRandom picks between three tints (+ rare
         sun-bleached/brown), low-frequency world noise varies neighbouring crowns, desaturation, interior/bottom
         darkening from vertex colour R. No extra texture samples. Per-species leaf MIs carry the tints.
Ground : M_Terrain_VertexBlend fully rough (soil, litter, sand, grass are matte; Quest: cheaper); the vertex-colour
         ForestShade is neutralised and replaced by the cloud's canopy_shadow mask, faded in beyond the CSM range.
Props  : M_Prop_PBR gets RoughnessMin (0.8 default, iron 0.35).
"""
import json
import math
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SKY_DIR = os.path.join(PROJECT_DIR, "SourceArt", "Sky")
MASKS = os.path.join(PROJECT_DIR, "SourceArt", "Island", "Masks")
CSM_DISTANCE = 10000.0

LEAF_TINTS = {  # species: (TintA, TintB, TintC, Brown amount, Desat, InteriorDark)
    "LoblollyPine": ((0.82, 0.86, 0.66), (0.9, 0.88, 0.62), (0.7, 0.78, 0.62), 0.6, 0.18, 0.6),
    "LongleafPine": ((0.86, 0.9, 0.66), (0.94, 0.9, 0.6), (0.74, 0.82, 0.64), 0.6, 0.15, 0.6),
    "LiveOak": ((0.62, 0.68, 0.5), (0.7, 0.72, 0.5), (0.55, 0.62, 0.5), 0.25, 0.2, 0.55),
    "RedCedar": ((0.6, 0.72, 0.66), (0.66, 0.74, 0.62), (0.54, 0.66, 0.62), 0.35, 0.15, 0.55),
    "Sweetgum": ((0.98, 1.02, 0.72), (1.06, 0.98, 0.6), (0.88, 0.96, 0.7), 0.4, 0.08, 0.65),
    "WaterOak": ((0.92, 1.0, 0.72), (1.0, 0.98, 0.64), (0.82, 0.92, 0.7), 0.3, 0.1, 0.62),
    "BaldCypress": ((0.98, 1.05, 0.74), (1.02, 1.0, 0.66), (0.9, 1.0, 0.76), 0.3, 0.1, 0.65),
    "BlackGum": ((0.84, 0.92, 0.7), (0.92, 0.92, 0.62), (0.74, 0.86, 0.68), 0.4, 0.12, 0.6),
    "RedBay": ((0.66, 0.74, 0.56), (0.72, 0.76, 0.54), (0.6, 0.7, 0.56), 0.2, 0.15, 0.6),
    "WaxMyrtle": ((0.78, 0.86, 0.64), (0.84, 0.86, 0.6), (0.7, 0.8, 0.62), 0.2, 0.15, 0.62),
    "Yaupon": ((0.66, 0.74, 0.56), (0.72, 0.76, 0.54), (0.6, 0.7, 0.58), 0.2, 0.15, 0.6),
    "Fern": ((0.86, 0.94, 0.72), (0.96, 0.94, 0.66), (0.78, 0.88, 0.7), 0.5, 0.12, 0.7),
    "Spartina": ((0.96, 1.0, 0.72), (1.06, 1.0, 0.64), (0.88, 0.96, 0.7), 0.8, 0.12, 0.75),
    "Needlerush": ((0.74, 0.8, 0.68), (0.8, 0.82, 0.66), (0.68, 0.76, 0.66), 0.6, 0.2, 0.7),
    "SeaOats": ((1.1, 1.04, 0.8), (1.2, 1.08, 0.78), (1.0, 1.0, 0.8), 1.0, 0.2, 0.8),
    "MeadowGrass": ((0.94, 0.98, 0.72), (1.06, 1.0, 0.68), (0.86, 0.94, 0.7), 1.0, 0.15, 0.75),
}

VARIATION_HLSL = """
float r = frac(PIR * 7.13 + dot(floor(WP.xy / 900.0), float2(0.173, 0.271)));
float n = 0.5 + 0.5 * sin(WP.x * 0.0011 + WP.y * 0.0007) * sin(WP.y * 0.0013 - WP.x * 0.0005);
float3 t = (r < 0.45) ? lerp(TintA, TintB, r / 0.45) : lerp(TintB, TintC, (r - 0.45) / 0.55);
t = lerp(t, TintBrown, step(0.92, frac(r * 13.7)) * BrownAmount);
float3 c = Col * t * lerp(0.88, 1.08, n);
float l = dot(c, float3(0.299, 0.587, 0.114));
c = lerp(c, l.xxx, Desat);
return c * lerp(InteriorDark, 1.0, saturate(VCR));
"""

SKY_HLSL = """
float3 d = normalize(N);
float2 uv = float2(0.5 + atan2(d.y, d.x) / 6.2831853, 0.5 - asin(clamp(d.z, -1.0, 1.0)) / 3.1415927);
return uv;
"""


def log(m):
    unreal.log("[look_pass] " + m)


def import_tex(src, dest_dir, name, srgb=True, group=None, mips=True, clamp=False, gray=False):
    t = unreal.AssetImportTask()
    t.filename = src
    t.destination_path = dest_dir
    t.destination_name = name
    t.automated = True
    t.replace_existing = True
    AT.import_asset_tasks([t])
    tex = EAL.load_asset(dest_dir + "/" + name)
    tex.set_editor_property("srgb", srgb)
    if gray:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
    if group is not None:
        tex.set_editor_property("lod_group", group)
    if not mips:
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    if clamp:
        tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    EAL.save_loaded_asset(tex)
    return tex


def custom(mat, code, out_type, inputs, x, y, desc):
    c = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, x, y)
    c.set_editor_property("code", code)
    c.set_editor_property("output_type", out_type)
    c.set_editor_property("description", desc)
    ins = []
    for nme in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nme)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    return c


def vparam(mat, name, val, x, y, group):
    v = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
    v.set_editor_property("parameter_name", name)
    v.set_editor_property("default_value", unreal.LinearColor(val[0], val[1], val[2], 1))
    v.set_editor_property("group", group)
    return v


def sparam(mat, name, val, x, y, group):
    s = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
    s.set_editor_property("parameter_name", name)
    s.set_editor_property("default_value", val)
    s.set_editor_property("group", group)
    return s


# ------------------------------------------------------------------ sky
def sky():
    meta = json.load(open(os.path.join(SKY_DIR, "sky_meta.json")))
    tex = import_tex(os.path.join(SKY_DIR, "T_Sky_Kloofendal48d.jpg"), "/Game/Art/Sky", "T_Sky_Kloofendal48d",
                     srgb=True, group=unreal.TextureGroup.TEXTUREGROUP_SKYBOX, mips=False)
    path = "/Game/Materials/Sky/M_Sky_HDRI"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = AT.create_asset("M_Sky_HDRI", "/Game/Materials/Sky", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    n = MEL.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -900, 0)
    uv = custom(m, SKY_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT2, ["N"], -700, 0, "EquirectUV")
    MEL.connect_material_expressions(n, "", uv, "N")
    s = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -450, 0)
    s.set_editor_property("texture", tex)
    MEL.connect_material_expressions(uv, "", s, "UVs")
    b = sparam(m, "SkyBrightness", 1.15, -450, 250, "Sky")
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -200, 50)
    MEL.connect_material_expressions(s, "RGB", mul, "A")
    MEL.connect_material_expressions(b, "", mul, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)

    to_sun = meta["to_sun_ue"]
    el = math.degrees(math.asin(to_sun[2]))
    az = math.degrees(math.atan2(to_sun[1], to_sun[0]))
    sky_comp = None
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl == "SkyDome":
            a.static_mesh_component.set_material(0, m)
        elif isinstance(a, unreal.DirectionalLight):
            a.set_actor_rotation(unreal.Rotator(0.0, -el, az + 180.0), False)  # light travels away from the sun
            lc = a.get_component_by_class(unreal.DirectionalLightComponent)
            lc.set_editor_property("intensity", 7.0)
            lc.set_editor_property("light_color", unreal.Color(255, 246, 232, 255))
        elif isinstance(a, unreal.SkyLight):
            sky_comp = a.get_component_by_class(unreal.SkyLightComponent)
            sky_comp.set_editor_property("intensity", 1.2)
        elif isinstance(a, unreal.ExponentialHeightFog):
            fc = a.get_component_by_class(unreal.ExponentialHeightFogComponent)
            fc.set_editor_property("fog_density", 0.0016)
            fc.set_editor_property("fog_height_falloff", 0.15)
            fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.50, 0.62, 0.78, 1))
            fc.set_editor_property("directional_inscattering_luminance", unreal.LinearColor(0.35, 0.30, 0.22, 1))
            fc.set_editor_property("start_distance", 3000.0)
            fc.set_editor_property("fog_cutoff_distance", 2000000.0)  # the 25 km dome stays unfogged
    if sky_comp:
        sky_comp.recapture_sky()
    log("sky: %s on dome; sun aimed at HDRI sun (elevation %.1f, azimuth %.1f); fog 0.0016, cut off at 20 km" % (meta["id"], el, az))


# ------------------------------------------------------------------ leaves
def leaves():
    m = EAL.load_asset("/Game/Materials/Foliage/M_Foliage_Master")
    base = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    if base.get_class().get_name() == "MaterialExpressionCustom" and base.get_editor_property("description") == "LeafVariation":
        log("leaf variation already present")
    else:
        pir = MEL.create_material_expression(m, unreal.MaterialExpressionPerInstanceRandom, -700, -1100)
        wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -700, -1000)
        vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -700, -900)
        c = custom(m, VARIATION_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                   ["Col", "PIR", "WP", "VCR", "TintA", "TintB", "TintC", "TintBrown", "BrownAmount", "Desat", "InteriorDark"],
                   -350, -900, "LeafVariation")
        MEL.connect_material_expressions(base, "", c, "Col")
        MEL.connect_material_expressions(pir, "", c, "PIR")
        MEL.connect_material_expressions(wp, "", c, "WP")
        MEL.connect_material_expressions(vc, "R", c, "VCR")
        for i, (nme, val) in enumerate((("TintA", (1, 1, 1)), ("TintB", (1, 1, 1)), ("TintC", (1, 1, 1)), ("TintBrown", (0.78, 0.62, 0.42)))):
            MEL.connect_material_expressions(vparam(m, nme, val, -650, -800 + i * 90, "Variation"), "", c, nme)
        MEL.connect_material_expressions(sparam(m, "BrownAmount", 0.0, -650, -420, "Variation"), "", c, "BrownAmount")
        MEL.connect_material_expressions(sparam(m, "Desat", 0.0, -650, -340, "Variation"), "", c, "Desat")
        MEL.connect_material_expressions(sparam(m, "InteriorDark", 1.0, -650, -260, "Variation"), "", c, "InteriorDark")
        MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
        em = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        if em:
            MEL.connect_material_expressions(c, "", em, "A")  # transmission term follows the varied colour
        MEL.recompile_material(m)
        EAL.save_loaded_asset(m)
        log("M_Foliage_Master: LeafVariation node added")

    import import_trees as it
    parent = EAL.load_asset(it.DEST_MAT + "/MI_Coast_Leaf")
    n = 0
    for sp, (ta, tb, tc, brown, desat, dark) in LEAF_TINTS.items():
        mesh = EAL.load_asset("%s/%s/SM_%s" % (it.DEST_COAST, sp, sp))
        if not mesh:
            continue
        path = "%s/MI_Coast_Leaf_%s" % (it.DEST_MAT, sp)
        mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(
            "MI_Coast_Leaf_%s" % sp, it.DEST_MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        for nme, val in (("TintA", ta), ("TintB", tb), ("TintC", tc)):
            MEL.set_material_instance_vector_parameter_value(mi, nme, unreal.LinearColor(val[0], val[1], val[2], 1))
        MEL.set_material_instance_scalar_parameter_value(mi, "BrownAmount", brown)
        MEL.set_material_instance_scalar_parameter_value(mi, "Desat", desat)
        MEL.set_material_instance_scalar_parameter_value(mi, "InteriorDark", dark)
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", 0.82)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        idx = mesh.get_material_index("M_TreeLeaf")
        if idx is not None and idx >= 0:
            mesh.set_material(idx, mi)
            EAL.save_loaded_asset(mesh)
            n += 1
    log("per-species leaf MIs assigned: %d" % n)


# ------------------------------------------------------------------ ground + props
def ground_and_props():
    t = EAL.load_asset("/Game/Materials/Island/M_Terrain_VertexBlend")
    t.set_editor_property("fully_rough", True)
    mi = EAL.load_asset("/Game/Materials/Island/MI_Terrain_Island")
    MEL.set_material_instance_scalar_parameter_value(mi, "ForestShade", 1.0)  # replaced by the canopy mask below
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)

    cm_png = os.path.join(MASKS, "canopy_shadow.png")
    meta = json.load(open(os.path.join(MASKS, "island_meta.json")))
    if os.path.exists(cm_png) and "canopy_shadow" in meta:
        cs = meta["canopy_shadow"]
        base = MEL.get_material_property_input_node(t, unreal.MaterialProperty.MP_BASE_COLOR)
        if not (base.get_class().get_name() == "MaterialExpressionMultiply" and base.get_editor_property("desc") == "CanopyShade"):
            tex = import_tex(cm_png, "/Game/Art/Island", "T_CanopyShadow", srgb=False, clamp=True, gray=True)
            wp = MEL.create_material_expression(t, unreal.MaterialExpressionWorldPosition, -800, -1300)
            pd = MEL.create_material_expression(t, unreal.MaterialExpressionPixelDepth, -800, -1150)
            uv = custom(t, "return (WP.xy - Origin) / Size;", unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                        ["WP", "Origin", "Size"], -600, -1300, "CanopyUV")
            MEL.connect_material_expressions(wp, "", uv, "WP")
            o = MEL.create_material_expression(t, unreal.MaterialExpressionConstant2Vector, -800, -1220)
            o.set_editor_property("r", float(cs["ue_x0_cm"]))
            o.set_editor_property("g", float(cs["ue_y0_cm"]))
            sz = MEL.create_material_expression(t, unreal.MaterialExpressionConstant2Vector, -800, -1180)
            sz.set_editor_property("r", float(cs["size_x_cm"]))
            sz.set_editor_property("g", float(cs["size_y_cm"]))
            MEL.connect_material_expressions(o, "", uv, "Origin")
            MEL.connect_material_expressions(sz, "", uv, "Size")
            smp = MEL.create_material_expression(t, unreal.MaterialExpressionTextureSample, -400, -1300)
            smp.set_editor_property("texture", tex)
            smp.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE)
            MEL.connect_material_expressions(uv, "", smp, "UVs")
            fade = custom(t, "float f = saturate((D - Dist * 0.8) / (Dist * 0.4)); return lerp(1.0, M, f);",
                          unreal.CustomMaterialOutputType.CMOT_FLOAT1, ["D", "Dist", "M"], -200, -1200, "CanopyFade")
            MEL.connect_material_expressions(pd, "", fade, "D")
            MEL.connect_material_expressions(sparam(t, "CSMDistance", CSM_DISTANCE, -400, -1100, "Lighting"), "", fade, "Dist")
            MEL.connect_material_expressions(smp, "R", fade, "M")
            mul = MEL.create_material_expression(t, unreal.MaterialExpressionMultiply, 0, -900)
            mul.set_editor_property("desc", "CanopyShade")
            MEL.connect_material_expressions(base, "", mul, "A")
            MEL.connect_material_expressions(fade, "", mul, "B")
            MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
            log("terrain: canopy_shadow mask multiplied in beyond %.0f m" % (CSM_DISTANCE * 0.8 / 100))
    else:
        log("canopy_shadow.png not merged yet: skipped the far canopy shade")
    MEL.recompile_material(t)
    EAL.save_loaded_asset(t)

    p = EAL.load_asset("/Game/Materials/Props/M_Prop_PBR")
    rough = MEL.get_material_property_input_node(p, unreal.MaterialProperty.MP_ROUGHNESS)
    if rough.get_class().get_name() != "MaterialExpressionMax":
        mx = MEL.create_material_expression(p, unreal.MaterialExpressionMax, -300, 0)
        MEL.connect_material_expressions(rough, "A", mx, "A")
        MEL.connect_material_expressions(sparam(p, "RoughnessMin", 0.8, -500, 80, "Surface"), "", mx, "B")
        MEL.connect_material_property(mx, "", unreal.MaterialProperty.MP_ROUGHNESS)
        MEL.recompile_material(p)
        EAL.save_loaded_asset(p)
    iron = EAL.load_asset("/Game/Materials/Props/MI_Prop_Iron")
    MEL.set_material_instance_scalar_parameter_value(iron, "RoughnessMin", 0.35)
    MEL.update_material_instance(iron)
    EAL.save_loaded_asset(iron)
    for nm in ("MI_Bark_Base", "MI_Tree_Bark"):
        for path in ("/Game/Materials/Foliage/" + nm, "/Game/Art/Trees/Materials/" + nm):
            if EAL.does_asset_exist(path):
                b = EAL.load_asset(path)
                MEL.set_material_instance_scalar_parameter_value(b, "Roughness", 1.0)
                MEL.update_material_instance(b)
                EAL.save_loaded_asset(b)
    log("ground fully rough; props roughness >= 0.8 (iron 0.35); bark roughness 1.0")


def build():
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open VerticalSlice")
    sky()
    leaves()
    ground_and_props()
    les.save_current_level()
    log("saved")
