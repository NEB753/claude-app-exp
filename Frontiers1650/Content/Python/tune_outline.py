"""
Set M_HoverOutline's look in place (no asset re-create), so it can run as a commandlet while the editor is open:
    UnrealEditor-Cmd <project> -run=pythonscript -script="import tune_outline; tune_outline.build()"
Values come from import_pickups.OUTLINE (the same numbers outline_material() builds with). Edits: the Fresnel node's
exponent and the scalar-parameter defaults (RimOpacity, FillOpacity, Inflate) and the Color vector.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
PATH = "/Game/Materials/FX/M_HoverOutline"

# keep in step with import_pickups.outline_material()
OUTLINE = {"Exponent": 6.0, "RimOpacity": 0.4, "FillOpacity": 0.0, "Inflate": 0.25, "Color": (0.7, 0.7, 0.66)}


def build(values=None):
    v = dict(OUTLINE, **(values or {}))
    m = EAL.load_asset(PATH)
    if not m:
        raise RuntimeError("missing " + PATH)
    seen = set()
    stack = [MEL.get_material_property_input_node(m, p) for p in
             (unreal.MaterialProperty.MP_OPACITY, unreal.MaterialProperty.MP_EMISSIVE_COLOR,
              unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)]
    done = []
    while stack:
        e = stack.pop()
        if not e or e.get_name() in seen:
            continue
        seen.add(e.get_name())
        cls = e.get_class().get_name()
        if cls == "MaterialExpressionFresnel":
            e.set_editor_property("exponent", v["Exponent"])
            done.append("Exponent")
        elif cls == "MaterialExpressionScalarParameter":
            n = str(e.get_editor_property("parameter_name"))
            if n in v:
                e.set_editor_property("default_value", v[n])
                done.append(n)
        elif cls == "MaterialExpressionVectorParameter" and str(e.get_editor_property("parameter_name")) == "Color":
            c = v["Color"]
            e.set_editor_property("default_value", unreal.LinearColor(c[0], c[1], c[2], 1.0))
            done.append("Color")
        stack.extend(MEL.get_inputs_for_material_expression(m, e))
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    unreal.log("[tune_outline] M_HoverOutline set %s: %s" % (sorted(done), v))
