"""Diagnose M_Terrain_VertexBlend: what feeds HeightBlend's VC, and does the material compile without the marsh tint.
build(remove_tint=True): reconnects Base Color / Roughness to what fed the MarshDistanceTint nodes and deletes them
(not saved unless save=True). Full editor."""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
MAT = "/Game/Materials/Terrain/M_Terrain_VertexBlend"


def log(m):
    unreal.log("[diag_terrain_mat] " + m)


def walk(mat):
    seen, out = set(), []
    stack = [MEL.get_material_property_input_node(mat, p) for p in
             (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_ROUGHNESS, unreal.MaterialProperty.MP_NORMAL)]
    while stack:
        e = stack.pop()
        if not e or e.get_name() in seen:
            continue
        seen.add(e.get_name())
        out.append(e)
        stack.extend(MEL.get_inputs_for_material_expression(mat, e))
    return out


def build(remove_tint=True, save=False, path=MAT):
    mat = EAL.load_asset(path)
    nodes = walk(mat)
    for e in nodes:
        if isinstance(e, unreal.MaterialExpressionCustom):
            ins = MEL.get_inputs_for_material_expression(mat, e)
            names = [str(i.get_editor_property("input_name")) for i in e.get_editor_property("inputs")]
            log("%s '%s' out=%s inputs=%s" % (e.get_name(), e.get_editor_property("description"), e.get_editor_property("output_type"),
                                              [(n, (i.get_name() if i else None)) for n, i in zip(names, ins)]))
    if remove_tint:
        tint = [e for e in nodes if isinstance(e, unreal.MaterialExpressionCustom) and str(e.get_editor_property("description")).startswith("MarshDistanceTint")]
        for t in tint:
            ins = MEL.get_inputs_for_material_expression(mat, t)
            src = ins[0]
            prop = unreal.MaterialProperty.MP_ROUGHNESS if str(t.get_editor_property("description")).endswith("Rough") else unreal.MaterialProperty.MP_BASE_COLOR
            MEL.connect_material_property(src, "", prop)
            log("reconnected %s to %s" % (src.get_name(), prop))
        for t in tint:
            MEL.delete_material_expression(mat, t)
        log("removed %d tint nodes" % len(tint))
    MEL.recompile_material(mat)
    if save:
        EAL.save_loaded_asset(mat)
        log("saved")
    log("recompiled")


def inspect_island():
    """Read-only: list the Custom nodes of the island terrain material and what feeds them."""
    build(remove_tint=False, save=False, path="/Game/Materials/Island/M_Terrain_VertexBlend")
