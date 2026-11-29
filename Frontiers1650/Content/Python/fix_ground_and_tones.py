"""
Frontiers: 1650 - ground + tone fixes (2026-11-29, neb asked twice for the ground). Full editor. build().

- M_Terrain_VertexBlend failed to compile ("Sampler type is Grayscale, should be Linear Grayscale" on the canopy
  mask) so the whole island fell back to the engine grid. Fix the sampler; add a large-scale macro variation tint
  (two low-frequency sines in world space, no texture) so tiling doesn't read; keep it fully rough.
- Grass/leaf tones were too saturated and bright: more desaturation and darker interiors per species, the common
  leaf MI's tint lift removed.
- The placed settler's house still showed default grey: set its part materials on the placed actor too.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

MACRO_HLSL = """
float a = sin(WP.x * 0.00021 + 1.3) * sin(WP.y * 0.00017 - 0.7);
float b = sin(WP.x * 0.00071 - WP.y * 0.00053);
float v = 0.5 + 0.35 * a + 0.15 * b;              // 0.0 .. 1.0, features ~30-150 m
return lerp(float3(0.82, 0.80, 0.76), float3(1.10, 1.06, 1.0), v);
"""

TONES = {  # species: (Desat, InteriorDark, TintA, TintB, TintC)
    "Spartina": (0.38, 0.55, (0.86, 0.88, 0.62), (0.98, 0.92, 0.6), (0.76, 0.82, 0.6)),
    "Needlerush": (0.35, 0.55, (0.66, 0.72, 0.6), (0.72, 0.74, 0.58), (0.6, 0.68, 0.58)),
    "SeaOats": (0.4, 0.6, (1.0, 0.94, 0.72), (1.08, 0.98, 0.7), (0.92, 0.9, 0.72)),
    "MeadowGrass": (0.38, 0.55, (0.84, 0.86, 0.62), (0.96, 0.9, 0.6), (0.76, 0.8, 0.6)),
    "Fern": (0.25, 0.6, (0.78, 0.86, 0.66), (0.86, 0.86, 0.6), (0.7, 0.8, 0.64)),
    "Sweetgum": (0.22, 0.6, (0.86, 0.92, 0.66), (0.94, 0.9, 0.58), (0.78, 0.88, 0.64)),
    "WaterOak": (0.22, 0.58, (0.82, 0.9, 0.66), (0.9, 0.9, 0.6), (0.74, 0.84, 0.64)),
    "BaldCypress": (0.22, 0.6, (0.86, 0.94, 0.68), (0.92, 0.92, 0.62), (0.8, 0.9, 0.7)),
    "BlackGum": (0.22, 0.58, (0.78, 0.86, 0.64), (0.86, 0.86, 0.58), (0.7, 0.8, 0.62)),
    "LoblollyPine": (0.28, 0.55, (0.76, 0.8, 0.62), (0.84, 0.82, 0.58), (0.66, 0.74, 0.58)),
    "LongleafPine": (0.26, 0.55, (0.8, 0.84, 0.62), (0.88, 0.84, 0.58), (0.7, 0.78, 0.6)),
    "LiveOak": (0.25, 0.5, (0.58, 0.64, 0.48), (0.66, 0.68, 0.48), (0.52, 0.58, 0.48)),
    "RedCedar": (0.22, 0.5, (0.56, 0.68, 0.62), (0.62, 0.7, 0.58), (0.5, 0.62, 0.58)),
}


def log(m):
    unreal.log("[fix_ground] " + m)


def ground():
    t = EAL.load_asset("/Game/Materials/Island/M_Terrain_VertexBlend")
    base = MEL.get_material_property_input_node(t, unreal.MaterialProperty.MP_BASE_COLOR)
    fixed = False
    if base.get_class().get_name() == "MaterialExpressionMultiply" and base.get_editor_property("desc") == "CanopyShade":
        for e in MEL.get_inputs_for_material_expression(t, base):
            if e and e.get_class().get_name() == "MaterialExpressionCustom":
                for s in MEL.get_inputs_for_material_expression(t, e):
                    if s and s.get_class().get_name() == "MaterialExpressionTextureSample":
                        s.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
                        fixed = True
    log("canopy mask sampler -> Linear Grayscale: %s" % fixed)
    if base.get_editor_property("desc") != "MacroVar":
        wp = MEL.create_material_expression(t, unreal.MaterialExpressionWorldPosition, -300, -1450)
        mv = MEL.create_material_expression(t, unreal.MaterialExpressionCustom, -100, -1450)
        mv.set_editor_property("code", MACRO_HLSL)
        mv.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        mv.set_editor_property("description", "MacroVariation")
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", "WP")
        mv.set_editor_property("inputs", [ci])
        MEL.connect_material_expressions(wp, "", mv, "WP")
        mul = MEL.create_material_expression(t, unreal.MaterialExpressionMultiply, 150, -1000)
        mul.set_editor_property("desc", "MacroVar")
        MEL.connect_material_expressions(base, "", mul, "A")
        MEL.connect_material_expressions(mv, "", mul, "B")
        MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    t.set_editor_property("fully_rough", True)
    MEL.recompile_material(t)
    EAL.save_loaded_asset(t)
    log("terrain recompiled (macro variation, fully rough)")


def tones():
    import import_trees as it
    common = EAL.load_asset(it.DEST_MAT + "/MI_Coast_Leaf")
    MEL.set_material_instance_vector_parameter_value(common, "Tint", unreal.LinearColor(1, 1, 1, 1))
    MEL.update_material_instance(common)
    EAL.save_loaded_asset(common)
    n = 0
    for sp, (desat, dark, ta, tb, tc) in TONES.items():
        p = "%s/MI_Coast_Leaf_%s" % (it.DEST_MAT, sp)
        if not EAL.does_asset_exist(p):
            continue
        mi = EAL.load_asset(p)
        MEL.set_material_instance_scalar_parameter_value(mi, "Desat", desat)
        MEL.set_material_instance_scalar_parameter_value(mi, "InteriorDark", dark)
        for nme, v in (("TintA", ta), ("TintB", tb), ("TintC", tc)):
            MEL.set_material_instance_vector_parameter_value(mi, nme, unreal.LinearColor(v[0], v[1], v[2], 1))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        n += 1
    log("leaf/grass tones calmed on %d species" % n)


def house_instance():
    mats = {k: EAL.load_asset("/Game/Materials/Props/MI_Prop_" + k) for k in ("Daub", "Bark", "Planks", "Rock")}
    n = 0
    for a in actor_sub.get_all_level_actors():
        if "SettlerHouse" not in a.get_class().get_name():
            continue
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            nm = c.get_name()
            mi = mats["Planks"] if "Roof" in nm else mats["Rock"] if "Chimney" in nm else \
                mats["Bark"] if any(k in nm for k in ("Sill", "Lintel", "Gable")) else mats["Daub"]
            c.set_material(0, mi)
            n += 1
    log("placed settler's house: %d parts textured" % n)


def build():
    les.load_level("/Game/Maps/VerticalSlice")
    ground()
    tones()
    house_instance()
    les.save_current_level()
    log("saved")
