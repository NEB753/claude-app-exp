"""
Chop down any island tree (AFrontiersTree, 0.3.16 C++). Full editor, island level open. build().

1. Allow CPU Access on every canopy tree mesh: felling copies the mesh into a procedural mesh and slices it at the
   notch; a cooked build can only read the vertices with CPU access on (+~1x the mesh's vertex memory, 16 meshes).
2. M_EndGrain (/Game/Materials/Wood): the cut faces. No texture or UVs needed: rings come from the distance to the
   trunk's axis in object space (the cut pieces keep the tree's local space, trunk on local Z), with noise-wobbled
   rings, a darker heartwood, radial checking cracks and a little roughness variation. One Custom node, opaque.
3. BP_FrontiersTree (/Game/Blueprints/World): child of AFrontiersTree with the end-grain cut material, the deadfall
   branch/twig meshes, and chop/creak/fall/impact sounds and chips/leaves FX if they exist under /Game/Audio/Chop and
   /Game/FX (names below; missing ones are skipped and can be set later).
4. Marks the canopy sets of every AFrontiersInstanceField as choppable with a hardness per species, sets TreeClass to
   BP_FrontiersTree, and saves the level. No rebuild needed.
"""
import unreal

import build_terrain_materials as tm

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

HARDNESS = {"LoblollyPine": 0.8, "LongleafPine": 0.9, "LiveOak": 1.4, "WaterOak": 1.2, "RedCedar": 1.1,
            "Sweetgum": 1.0, "BlackGum": 1.1, "BaldCypress": 1.0}
BP_PATH = "/Game/Blueprints/World/BP_FrontiersTree"
SOUNDS = {"chop_sounds": "/Game/Audio/Chop/SW_Chop_", "creak_sound": "/Game/Audio/Chop/SW_TreeCreak",
          "fall_sound": "/Game/Audio/Chop/SW_TreeFall", "impact_sound": "/Game/Audio/Chop/SW_TreeImpact",
          "lop_sound": "/Game/Audio/Chop/SW_Lop"}
FX = {"chips_fx": "/Game/FX/NS_WoodChips", "leaves_fx": "/Game/FX/NS_LeafBurst"}

RINGS_HLSL = """
float r = length(P.xy);                                   // cm from the trunk axis
float a = atan2(P.y, P.x);
float wob = sin(a * 5.0 + r * 0.05) * 0.35 + sin(a * 11.0 - r * 0.11) * 0.15;
float rr = r + wob;
float ring = frac(rr / RingCm);
float late = smoothstep(0.62, 0.78, ring) * (1.0 - smoothstep(0.9, 1.0, ring));   // dark latewood band
float heart = 1.0 - smoothstep(0.35, 0.6, r / max(HeartCm, 1.0));
float crack = pow(saturate(1.0 - abs(sin(a * 3.0 + 1.3)) * 18.0), 3.0) * smoothstep(2.0, 6.0, r);
float3 sap = Sap.rgb;
float3 col = lerp(sap, Heart.rgb, heart);
col *= 1.0 - 0.28 * late;
col *= 1.0 - 0.6 * crack;
return float4(col, crack);
"""


def log(m):
    unreal.log("[setup_chopping] " + m)


def end_grain():
    mat = tm.fresh("/Game/Materials/Wood", "M_EndGrain", unreal.Material, unreal.MaterialFactoryNew())
    e, link, scalar = tm.e, tm.link, tm.scalar
    pos = e(mat, unreal.MaterialExpressionLocalPosition, -900, 0)
    c = tm.custom(mat, RINGS_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT4,
                  ["P", "RingCm", "HeartCm", "Sap", "Heart"], -500, 0, "EndGrain")
    link(pos, "", c, "P")
    link(scalar(mat, "RingCm", 0.55, -900, 120, "Wood"), "", c, "RingCm")
    link(scalar(mat, "HeartCm", 9.0, -900, 200, "Wood"), "", c, "HeartCm")
    for name, col, y in (("Sap", (0.62, 0.50, 0.34), 280), ("Heart", (0.42, 0.28, 0.16), 380)):
        v = e(mat, unreal.MaterialExpressionVectorParameter, -900, y)
        v.set_editor_property("parameter_name", name)
        v.set_editor_property("group", "Wood")
        v.set_editor_property("default_value", unreal.LinearColor(col[0], col[1], col[2], 1))
        link(v, "", c, name)
    rgb = tm.mask(mat, c, "rgb", -250, 0)
    MEL.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    crack = tm.mask(mat, c, "a", -250, 120)
    rough = tm.lerp(mat, scalar(mat, "Roughness", 0.85, -400, 200, "Wood"), scalar(mat, "CrackRoughness", 1.0, -400, 280, "Wood"),
                    crack, -150, 200)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("M_EndGrain: %d expressions" % MEL.get_num_material_expressions(mat))
    return mat


def load(path):
    return EAL.load_asset(path) if EAL.does_asset_exist(path) else None


def tree_blueprint(cut, branch, twig):
    bp = load(BP_PATH)
    if not bp:
        tm.ensure_dir("/Game/Blueprints/World")
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.FrontiersTree)
        bp = AT.create_asset("BP_FrontiersTree", "/Game/Blueprints/World", unreal.Blueprint, f)
    cdo = unreal.get_default_object(unreal.EditorAssetLibrary.load_blueprint_class(BP_PATH))
    cdo.set_editor_property("cut_material", cut)
    if branch:
        cdo.set_editor_property("branch_mesh", branch)
    if twig:
        cdo.set_editor_property("twig_mesh", twig)
    found = []
    chops = [load("%s%02d" % (SOUNDS["chop_sounds"], i)) for i in range(1, 9)]
    chops = [s for s in chops if s]
    if chops:
        cdo.set_editor_property("chop_sounds", chops)
        found.append("%d chops" % len(chops))
    for prop, path in list(SOUNDS.items())[1:] + list(FX.items()):
        a = load(path)
        if a:
            cdo.set_editor_property(prop, a)
            found.append(prop)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("BP_FrontiersTree: cut material + %s" % (", ".join(found) or "no sounds/FX yet"))
    return unreal.EditorAssetLibrary.load_blueprint_class(BP_PATH)


def build():
    cut = end_grain()
    fields = [a for a in actor_sub.get_all_level_actors() if isinstance(a, unreal.FrontiersInstanceField)]
    branch = twig = None
    meshes = set()
    for f in fields:
        for st in f.get_editor_property("sets"):
            n = str(st.get_editor_property("name"))
            if n == "DeadfallBranch":
                branch = st.get_editor_property("mesh")
            elif n == "DeadfallTwigs":
                twig = st.get_editor_property("mesh")
            elif n in HARDNESS and st.get_editor_property("mesh"):
                meshes.add(st.get_editor_property("mesh"))
    for m in meshes:
        m.set_editor_property("allow_cpu_access", True)
        EAL.save_loaded_asset(m)
    log("Allow CPU Access on %d tree meshes" % len(meshes))
    cls = tree_blueprint(cut, branch, twig)
    marked = 0
    for f in fields:
        sets = list(f.get_editor_property("sets"))
        changed = False
        for st in sets:
            n = str(st.get_editor_property("name"))
            if n in HARDNESS:
                st.set_editor_property("collision", True)
                st.set_editor_property("choppable", True)
                st.set_editor_property("chop_hardness", HARDNESS[n])
                changed = True
                marked += 1
        if changed:
            f.set_editor_property("sets", sets)
            f.set_editor_property("tree_class", cls)
            log("%s: %d choppable sets" % (f.get_actor_label(), marked))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("%d sets choppable; level saved" % marked)
