"""
Camp fire that burns down (0.3.23). Full editor, island level open, after make_fire_fx.py and the 0.3.23 C++.
build(). Re-runnable.

  /Game/FX/M_FireLog   the split logs. Bark (DR + NH params; defaults are the deadfall log's own textures) that chars
                       as the wood burns: scalar "Char" 0..1 spreads black charcoal in patches with alligator cracking
                       (Voronoi edges); scalar "Glow" 0..1 lights the cracks orange-red, each cell breathing on its
                       own; cooling charcoal gets a grey ash skin. Fully rough.
  /Game/FX/M_CoalBed   the low ash-and-coal mound under the logs (an Engine sphere squashed flat by ACampfire).
                       Lumps of black charcoal 3-4 cm across in grey-white ash, scorched dirt at the rim, an irregular
                       masked edge. "Radius" (cm) is set by ACampfire. "Glow" lights the coals from the centre out (deep red to orange, ash-covered
                       patches dimmer, slow breathing); "Ash" 0..1 grows the white-ash centre as more wood is burned.

Then on the Campfire actor at the camp: LogMesh (SM_Bld_DeadfallLogSmall), LogMaterial, CoalMaterial, FlameMaterial
set; the separate FirePit_Log_* level actors removed (the fire owns its logs now, so they can burn down); the camp
starts as last night's fire: no wood, coals at 0.6 under the ash, 40 min of wood burned. Level saved.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
DIR = "/Game/FX"

VORONOI_T = """
float2 cellP{s} = floor(P{s}), cellF{s} = frac(P{s});
float d1{s} = 8.0, d2{s} = 8.0; float2 id{s} = 0;
for (int j{s} = -1; j{s} <= 1; j{s}++)
for (int i{s} = -1; i{s} <= 1; i{s}++)
{{
    float2 g = float2(i{s}, j{s});
    float2 o = frac(sin(float2(dot(cellP{s} + g, float2(127.1, 311.7)), dot(cellP{s} + g, float2(269.5, 183.3)))) * 43758.5453);
    float2 rv = g + o - cellF{s};
    float d = dot(rv, rv);
    if (d < d1{s}) {{ d2{s} = d1{s}; d1{s} = d; id{s} = cellP{s} + g; }}
    else if (d < d2{s}) {{ d2{s} = d; }}
}}
float edge{s} = sqrt(d2{s}) - sqrt(d1{s});                // 0 on a crack between cells
float cellH{s} = frac(sin(dot(id{s}, float2(12.9898, 78.233))) * 43758.5453);
"""

VNOISE_T = """
float2 ni{s} = floor(Q{s}), nf{s} = frac(Q{s}); nf{s} = nf{s} * nf{s} * (3.0 - 2.0 * nf{s});
#ifndef H2
#define H2(q) frac(sin(dot(q, float2(127.1, 311.7))) * 43758.5453)
#endif
float vn{s} = lerp(lerp(H2(ni{s}), H2(ni{s} + float2(1, 0)), nf{s}.x), lerp(H2(ni{s} + float2(0, 1)), H2(ni{s} + float2(1, 1)), nf{s}.x), nf{s}.y);
"""
VORONOI, VORONOI2 = VORONOI_T.format(s=""), VORONOI_T.format(s="2")
VNOISE, VNOISE2 = VNOISE_T.format(s=""), VNOISE_T.format(s="2")

# M_FireLog: Mode 0 -> base colour, Mode 1 -> emissive
LOG_HLSL = """
float2 P = UV * 14.0;
""" + VORONOI + """
float2 Q = UV * 3.0;
""" + VNOISE + """
float2 Q2 = UV * 11.0;
""" + VNOISE2 + """
// char spreads in patches (the noise sets where it starts), with a scorched brown band ahead of it
float front = Char * 1.35 - 0.2;
float charMask = smoothstep(vn - 0.12, vn + 0.12, front);
float scorch = smoothstep(vn - 0.45, vn - 0.05, front);
float crack = 1.0 - smoothstep(0.015, 0.06, edge);
float3 bark = Bark * 0.7 * lerp(1.0, 0.35, scorch);   // the atlas bark (and its pale end grain) read too light by the fire
float3 charcoal = float3(0.03, 0.027, 0.024) * (0.75 + cellH * 0.5) * (0.85 + 0.3 * vn2);
charcoal *= lerp(0.45, 1.0, smoothstep(0.0, 0.1, edge));             // grooves darker
// cooling charcoal greys over in patches (never the whole log)
float ashSkin = charMask * saturate(1.0 - Glow * 1.6) * smoothstep(0.08, 0.3, edge) * smoothstep(0.55, 0.85, vn2) * step(0.35, cellH) * 0.4;
float3 base = lerp(bark, charcoal, charMask);
base = lerp(base, float3(0.34, 0.33, 0.31), ashSkin);
if (Mode < 0.5) return base;
float pulse = 0.7 + 0.3 * sin(Time * (0.6 + cellH * 0.9) + cellH * 6.283);
float heat = Glow * pulse;
float3 hot = lerp(float3(0.9, 0.06, 0.01), float3(4.0, 1.1, 0.18), saturate(heat * heat));
float e = charMask * (crack * (0.6 + 0.4 * vn2) + 0.025 * (1.0 - ashSkin)) * heat;
return hot * e;
"""

# M_CoalBed: D = pixel offset from the mound centre (cm), R = mound radius (cm, scalar "Radius" set by ACampfire).
# Mode 0 base colour, 1 emissive, 2 opacity mask. Preview: Tools/preview_fire_shaders.py (numpy port, same maths).
COAL_HLSL = """
float r = length(D.xy) / max(R, 1.0);
float a = atan2(D.y, D.x);
float wob = sin(a * 3.0 + 1.3) * 0.08 + sin(a * 7.0 + 0.4) * 0.06 + sin(a * 17.0 + 2.0) * 0.03;   // ragged outline, not a plate
float2 P = D.xy / 2.4;                                                 // charcoal lumps ~2.4 cm
""" + VORONOI + """
float2 P2 = D.xy / 1.1;                                                // charcoal grit ~1 cm
""" + VORONOI2 + """
float2 Q = D.xy / 9.0;
""" + VNOISE + """
float2 Q2 = D.xy / 2.5;
""" + VNOISE2 + """
float rr = r + wob + (vn - 0.5) * 0.2;
if (Mode > 1.5) return float3(1.0 - smoothstep(0.7, 0.78, rr + (cellH - 0.5) * 0.06), 0, 0);   // cut well inside the mesh so its round silhouette never shows
// pale ash in the middle grows with the wood burned; charcoal lumps and grit sit in it; sooty dirt at the rim
float ashDisc = 1.0 - smoothstep(0.12 + 0.42 * Ash, 0.3 + 0.42 * Ash, rr);
float coalChance = lerp(0.5, 0.3, ashDisc) * (1.0 - smoothstep(0.6, 0.85, rr));   // scattered lumps; a full cover read as a tiled mosaic (2026-11-30)
float isCoal = step(cellH, coalChance) * smoothstep(0.04, 0.3, edge + (vn2 - 0.5) * 0.12);    // rounded lumps, soft into the ash
float grit = step(cellH2, lerp(0.38, 0.12, ashDisc)) * smoothstep(0.0, 0.12, edge2) * (1.0 - smoothstep(0.8, 0.95, rr));
float3 ash = float3(0.15, 0.138, 0.122) * (0.7 + 0.35 * vn + 0.25 * vn2) * lerp(0.8, 1.1, ashDisc);   // warm mid grey (0.30 white read as a plate; cool grey went blue under the sky)
float3 coal = float3(0.03, 0.027, 0.025) * (0.8 + cellH * 0.6) * lerp(0.5, 1.4, smoothstep(0.0, 0.4, edge));   // lit tops, dark seams
coal = lerp(coal, ash, 0.45 * smoothstep(0.5, 0.85, vn2));                          // ash dusting over the lumps
float3 dirt = float3(0.055, 0.042, 0.032) * (0.75 + vn2 * 0.5);                   // sooty scorched soil
float3 base = lerp(ash, ash * 0.25, grit * 0.85);
base = lerp(base, coal, isCoal);
base = lerp(base, dirt, smoothstep(0.35, 0.72, rr));                                  // wide scorched rim
if (Mode < 0.5) return base;
// glow: hottest in the middle, each lump breathing slowly, patches under an ash skin dimmer
float centre = 1.0 - smoothstep(0.05, 0.85, rr);
float heat = Glow * centre;
float pulse = 0.65 + 0.35 * sin(Time * (0.35 + cellH * 0.6) + cellH * 6.283);
float skin = smoothstep(0.35, 0.75, vn + (1.0 - Glow) * 0.5);
float coalE = isCoal * (1.0 - 0.75 * skin) * (0.55 + 0.45 * vn2) * smoothstep(0.05, 0.35, edge);   // glow in the lump, not to its corners
float gritE = grit * 0.35 * (1.0 - skin);
float h = saturate(heat * pulse * 1.3);
float3 col = lerp(float3(0.7, 0.04, 0.008), float3(5.0, 1.4, 0.22), h * h);
return col * h * (coalE + gritE);
"""

NORMAL_HLSL = """
float2 xy = NXY * 2.0 - 1.0;
xy.y = -xy.y;
return float3(xy, sqrt(saturate(1.0 - dot(xy, xy))));
"""


def log(m):
    unreal.log("[make_fire_burndown] " + m)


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


def scalar(mat, name, value, x, y):
    p = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", value)
    return p


def const(mat, value, x, y):
    c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", value)
    return c


def find_asset(name, root="/Game/Art"):
    for p in EAL.list_assets(root, recursive=True, include_folder=False):
        if p.split("/")[-1].split(".")[0] == name:
            return EAL.load_asset(p)
    return None


def log_textures(mesh):
    """The deadfall log's own bark textures (packed DR / NH where the project's importer made them)."""
    dr = nh = None
    mat = mesh.get_material(0) if mesh else None
    texs = []
    if mat:
        # 5.7: get_used_textures takes a base Material only; read an instance's texture parameters, then its parent's
        if isinstance(mat, unreal.MaterialInstance):
            base = mat.get_base_material()
            try:
                for pn in MEL.get_texture_parameter_names(base):
                    v = MEL.get_material_instance_texture_parameter_value(mat, pn)
                    if v:
                        texs.append(v)
            except Exception as e:  # noqa: BLE001
                log("could not read instance texture parameters: %s" % e)
            if not texs and base:
                texs = list(MEL.get_used_textures(base))
        else:
            texs = list(MEL.get_used_textures(mat))
    for t in texs:
        n = t.get_name().upper()
        if dr is None and (n.endswith("_DR") or "BASECOLOR" in n or "ALBEDO" in n or n.endswith("_D")):
            dr = t
        elif nh is None and (n.endswith("_NH") or "NORMAL" in n or n.endswith("_N")):
            nh = t
    if dr is None and texs:
        dr = texs[0]
    if dr is None:
        dr = EAL.load_asset("/Game/Art/PBR/T_pine_bark_DR") if EAL.does_asset_exist("/Game/Art/PBR/T_pine_bark_DR") else None
    if nh is None and EAL.does_asset_exist("/Game/Art/PBR/T_pine_bark_NH"):
        nh = EAL.load_asset("/Game/Art/PBR/T_pine_bark_NH")
    log("log textures: %s, %s (from %s)" % (dr and dr.get_name(), nh and nh.get_name(), [t.get_name() for t in texs]))
    return dr, nh


def log_material(dr_tex, nh_tex):
    m = fresh("M_FireLog", unreal.Material, unreal.MaterialFactoryNew())
    e = lambda cls, x, y: MEL.create_material_expression(m, cls, x, y)
    uv = e(unreal.MaterialExpressionTextureCoordinate, -1400, 0)
    dr = e(unreal.MaterialExpressionTextureSampleParameter2D, -1150, -250)
    dr.set_editor_property("parameter_name", "DR")
    if dr_tex:
        dr.set_editor_property("texture", dr_tex)
    MEL.connect_material_expressions(uv, "", dr, "UVs")
    tm = e(unreal.MaterialExpressionTime, -1150, 300)
    ch = scalar(m, "Char", 0.0, -1150, 380)
    gl = scalar(m, "Glow", 0.0, -1150, 460)
    outs = []
    for mode, y in ((0.0, -150), (1.0, 150)):
        c = custom(m, LOG_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3, ["Bark", "UV", "Char", "Glow", "Time", "Mode"],
                   -700, y, "FireLog" + ("Emissive" if mode else "Base"))
        MEL.connect_material_expressions(dr, "RGB", c, "Bark")
        MEL.connect_material_expressions(uv, "", c, "UV")
        MEL.connect_material_expressions(ch, "", c, "Char")
        MEL.connect_material_expressions(gl, "", c, "Glow")
        MEL.connect_material_expressions(tm, "", c, "Time")
        MEL.connect_material_expressions(const(m, mode, -950, y + 120), "", c, "Mode")
        outs.append(c)
    MEL.connect_material_property(outs[0], "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(outs[1], "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(const(m, 1.0, -400, 300), "", unreal.MaterialProperty.MP_ROUGHNESS)   # fully rough
    # (Specular 0 here made a pixel/vertex pair D3D12 refused to build into a PSO: editor fatal, 2026-11-30)
    if nh_tex:
        nh = e(unreal.MaterialExpressionTextureSampleParameter2D, -1150, 600)
        nh.set_editor_property("parameter_name", "NH")
        nh.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        nh.set_editor_property("texture", nh_tex)
        MEL.connect_material_expressions(uv, "", nh, "UVs")
        mask = e(unreal.MaterialExpressionComponentMask, -900, 600)
        for c in "rgba":
            mask.set_editor_property(c, c in "rg")
        MEL.connect_material_expressions(nh, "RGBA", mask, "")
        n = custom(m, NORMAL_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3, ["NXY"], -650, 600, "UnpackNormal")
        MEL.connect_material_expressions(mask, "", n, "NXY")
        MEL.connect_material_property(n, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def coal_material():
    m = fresh("M_CoalBed", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("opacity_mask_clip_value", 0.5)
    e = lambda cls, x, y: MEL.create_material_expression(m, cls, x, y)
    wp = e(unreal.MaterialExpressionWorldPosition, -1400, -100)
    op = e(unreal.MaterialExpressionObjectPositionWS, -1400, 0)
    sub = e(unreal.MaterialExpressionSubtract, -1200, -50)
    MEL.connect_material_expressions(wp, "", sub, "A")
    MEL.connect_material_expressions(op, "", sub, "B")
    rad = scalar(m, "Radius", 42.0, -1400, 100)   # cm; ACampfire sets it to the mound's radius
    tm = e(unreal.MaterialExpressionTime, -1400, 200)
    gl = scalar(m, "Glow", 0.6, -1400, 300)
    ash = scalar(m, "Ash", 0.6, -1400, 400)
    outs = []
    for mode, y in ((0.0, -250), (1.0, 50), (2.0, 350)):
        c = custom(m, COAL_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3, ["D", "R", "Glow", "Ash", "Time", "Mode"],
                   -800, y, "CoalBed" + ("Base", "Emissive", "Mask")[int(mode)])
        MEL.connect_material_expressions(sub, "", c, "D")
        MEL.connect_material_expressions(rad, "", c, "R")
        MEL.connect_material_expressions(gl, "", c, "Glow")
        MEL.connect_material_expressions(ash, "", c, "Ash")
        MEL.connect_material_expressions(tm, "", c, "Time")
        MEL.connect_material_expressions(const(m, mode, -1050, y + 120), "", c, "Mode")
        outs.append(c)
    MEL.connect_material_property(outs[0], "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(outs[1], "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mask = e(unreal.MaterialExpressionComponentMask, -500, 350)
    for c in "rgba":
        mask.set_editor_property(c, c == "r")
    MEL.connect_material_expressions(outs[2], "", mask, "")
    MEL.connect_material_property(mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    MEL.connect_material_property(const(m, 1.0, -400, 500), "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(const(m, 0.0, -400, 600), "", unreal.MaterialProperty.MP_SPECULAR)    # ash went silver-blue with sky specular
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def setp(obj, prop, value):
    try:
        obj.set_editor_property(prop, value)
        return True
    except Exception as ex:  # noqa: BLE001
        log("could not set %s (%s)" % (prop, ex))
        return False


def build():
    mesh = find_asset("SM_Bld_DeadfallLogSmall")
    dr, nh = log_textures(mesh)
    lm = log_material(dr, nh)
    cm = coal_material()
    log("M_FireLog + M_CoalBed made")

    fires = [a for a in actor_sub.get_all_level_actors() if isinstance(a, unreal.Campfire)]
    if not fires:
        log("no Campfire in this level")
        return 0
    flame = EAL.load_asset("/Game/FX/M_FlameCard") if EAL.does_asset_exist("/Game/FX/M_FlameCard") else None
    removed = 0
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label().startswith("FirePit_Log_"):
            actor_sub.destroy_actor(a)
            removed += 1
    for f in fires:
        setp(f, "log_mesh", mesh)
        setp(f, "log_material", lm)
        setp(f, "coal_material", cm)
        if flame:
            setp(f, "flame_material", flame)
        # last night's fire: no wood left, coals still warm under the ash
        setp(f, "fuel_seconds", 0.0)
        setp(f, "ember_heat", 0.6)
        setp(f, "burned_seconds", 2400.0)
        setp(f, "wood_char", 1.0)
        setp(f, "light_intensity", 1300.0)
        # 5.7's Python Actor has no rerun_construction_scripts; ACampfire applies these at BeginPlay / on fuel changes
        if hasattr(f, "rerun_construction_scripts"):
            f.rerun_construction_scripts()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("%d campfire(s) set to embers; %d FirePit_Log actors removed (the fire owns its logs); level saved" % (len(fires), removed))
    return len(fires)


def build_all():
    """Flame card + log/coal materials + campfire setup in one editor session."""
    import make_fire_fx
    make_fire_fx.flame_only()
    build()
