"""
Campfire look (2026-11-30 review): a flickering flame and an earthen hearth instead of greybox shapes. Full editor. build().

  /Game/FX/M_FlameCard    unlit, additive, two-sided. A procedural flame (no texture): a tongue that narrows upward,
                          two octaves of value noise scrolling up for the flicker, white-yellow core to orange to red
                          tips. Used by ACampfire's three crossed FlameCard quads (loaded by path).
  /Game/FX/M_HearthDecal  deferred decal, translucent: an earthen hearth: grey-white ash at the centre, black charcoal
                          and charred bits around it, a scorched dirt ring fading out, irregular edges. Fully rough.
build() also replaces the camp fire pit's cobble ring (FirePit_Stone_*, from update 1: they read as white eggs; Roanoke
has no native rock) with that decal (FirePit_Hearth), keeps the three split logs, and saves the level.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
DIR = "/Game/FX"

NOISE = """
float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
"""

FLAME_HLSL = """
// UV: (0,0) top-left of the card. y = 0 at the bottom of the flame, 1 at the top.
float2 uv = float2(UV.x, 1.0 - UV.y);
float t = Time;
// value noise, two octaves, scrolling upward
float2 p1 = float2(uv.x * 3.0, uv.y * 4.0 - t * 2.3);
float2 p2 = float2(uv.x * 7.0 + 3.1, uv.y * 9.0 - t * 3.9);
float2 i1 = floor(p1), f1 = frac(p1); f1 = f1 * f1 * (3.0 - 2.0 * f1);
float2 i2 = floor(p2), f2 = frac(p2); f2 = f2 * f2 * (3.0 - 2.0 * f2);
#define HSH(q) frac(sin(dot(q, float2(127.1, 311.7))) * 43758.5453)
float n1 = lerp(lerp(HSH(i1), HSH(i1 + float2(1, 0)), f1.x), lerp(HSH(i1 + float2(0, 1)), HSH(i1 + float2(1, 1)), f1.x), f1.y);
float n2 = lerp(lerp(HSH(i2), HSH(i2 + float2(1, 0)), f2.x), lerp(HSH(i2 + float2(0, 1)), HSH(i2 + float2(1, 1)), f2.x), f2.y);
float n = n1 * 0.65 + n2 * 0.35;
// tongue: wide at the base, narrowing to the tip, wavering sideways
float sway = (n1 - 0.5) * 0.18 * uv.y;
float x = abs(uv.x - 0.5 - sway) * 2.0;
float width = lerp(1.0, 0.12, pow(saturate(uv.y), 0.7));
float body = saturate(1.0 - x / max(width, 0.02));
float f = saturate(body * (0.7 + n * 0.9) - uv.y * 0.35) * smoothstep(0.0, 0.06, uv.y);
float3 hot = float3(1.7, 0.78, 0.13);    // orange-yellow core (2.4/1.15 still burned out to white on screen)
float3 mid = float3(1.9, 0.46, 0.06);   // orange
float3 tip = float3(0.95, 0.13, 0.02);  // dull red tips
float3 col = lerp(tip, mid, saturate(f * 2.2));
col = lerp(col, hot, saturate(f * 2.0 - 1.3));
return col * f * Intensity;
"""

HEARTH_HLSL = """
// UV across the decal's projection square; r = 0 centre, 1 edge.
float2 d = UV - 0.5;
float a = atan2(d.y, d.x);
float r = length(d) * 2.0;
float wob = sin(a * 5.0 + 1.3) * 0.05 + sin(a * 11.0 + 0.4) * 0.03 + sin(a * 23.0) * 0.015;
r += wob;
float2 g = floor(UV * 48.0);
float speck = frac(sin(dot(g, float2(12.9898, 78.233))) * 43758.5453);
float3 ash = float3(0.42, 0.41, 0.39) * (0.85 + speck * 0.3);           // grey-white ash
float3 coal = float3(0.025, 0.022, 0.02) + speck * 0.03;                 // charcoal
float3 scorch = float3(0.11, 0.075, 0.05) * (0.8 + speck * 0.4);         // scorched dirt
float3 c = lerp(ash, coal, smoothstep(0.18, 0.42, r + (speck - 0.5) * 0.12));
c = lerp(c, scorch, smoothstep(0.45, 0.75, r));
float op = 1.0 - smoothstep(0.78, 1.0, r + (speck - 0.5) * 0.08);
return float4(c, op);
"""


def log(m):
    unreal.log("[make_fire_fx] " + m)


def fresh(name, cls, factory):
    path = "%s/%s" % (DIR, name)
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    if not EAL.does_directory_exist(DIR):
        EAL.make_directory(DIR)
    return AT.create_asset(name, DIR, cls, factory)


def custom(mat, code, out_type, names, x, y, desc):
    c = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, x, y)
    c.set_editor_property("code", code)
    c.set_editor_property("output_type", out_type)
    c.set_editor_property("description", desc)
    ins = []
    for n in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    return c


def flame_material():
    path = "%s/M_FlameCard" % DIR
    if EAL.does_asset_exist(path):
        # edit in place: the camp fire's cards reference it, so a delete fails while the map is loaded (2026-11-30)
        m = EAL.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        m = fresh("M_FlameCard", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    uv = MEL.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -700, 0)
    tm = MEL.create_material_expression(m, unreal.MaterialExpressionTime, -700, 120)
    inten = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 220)
    inten.set_editor_property("parameter_name", "Intensity")
    inten.set_editor_property("default_value", 1.0)
    c = custom(m, FLAME_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3, ["UV", "Time", "Intensity"], -400, 0, "Flame")
    MEL.connect_material_expressions(uv, "", c, "UV")
    MEL.connect_material_expressions(tm, "", c, "Time")
    MEL.connect_material_expressions(inten, "", c, "Intensity")
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def hearth_material():
    m = fresh("M_HearthDecal", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    uv = MEL.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -700, 0)
    c = custom(m, HEARTH_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT4, ["UV"], -400, 0, "Hearth")
    MEL.connect_material_expressions(uv, "", c, "UV")
    rgb = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -150, 0)
    for ch, on in (("r", True), ("g", True), ("b", True), ("a", False)):
        rgb.set_editor_property(ch, on)
    MEL.connect_material_expressions(c, "", rgb, "")
    al = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -150, 120)
    for ch, on in (("r", False), ("g", False), ("b", False), ("a", True)):
        al.set_editor_property(ch, on)
    MEL.connect_material_expressions(c, "", al, "")
    one = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -150, 240)
    one.set_editor_property("r", 1.0)
    MEL.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(al, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.connect_material_property(one, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def hearth(decal_mat):
    fire = [a for a in actor_sub.get_all_level_actors() if a.get_actor_label() == "Campfire"]
    if not fire:
        return "no Campfire"
    c0 = fire[0].get_actor_location()
    removed = 0
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl.startswith("FirePit_Stone_") or lbl == "FirePit_Hearth":
            actor_sub.destroy_actor(a)
            removed += 1
    d = actor_sub.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(c0.x, c0.y, c0.z + 10.0), unreal.Rotator(-90.0, 0.0, 0.0))
    d.set_actor_label("FirePit_Hearth")
    d.set_folder_path("Camp/FirePit")
    dc = d.get_component_by_class(unreal.DecalComponent)
    dc.set_editor_property("decal_material", decal_mat)
    dc.set_editor_property("decal_size", unreal.Vector(40.0, 85.0, 85.0))   # 40 cm deep, 1.7 m across
    # the split logs: sink their feet a little into the ash
    logs = 0
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label().startswith("FirePit_Log_"):
            p = a.get_actor_location()
            a.set_actor_location(unreal.Vector(p.x, p.y, c0.z + 15.0), False, False)
            logs += 1
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return "removed %d stones, hearth decal placed, %d logs kept" % (removed, logs)


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    flame_material()
    log("M_FlameCard made")
    dm = hearth_material()
    log("M_HearthDecal made")
    log(hearth(dm))


def fix_fire():
    """Second look: the hearth decal drew as a striped grey square (its projection UVs aren't what the shader expects),
    so remove it; rebuild the wider, brighter flame; lower the fire light, which blew the logs out to white."""
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    flame_material()
    n = 0
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label() == "FirePit_Hearth":
            actor_sub.destroy_actor(a)
            n += 1
        if a.get_actor_label() == "Campfire":
            a.set_editor_property("light_intensity", 1300.0)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("flame rebuilt (wider, orange, intensity 1.0); hearth decal removed (%d); Campfire light 2500 -> 1300" % n)


def flame_only():
    flame_material()
    log("M_FlameCard rebuilt")
