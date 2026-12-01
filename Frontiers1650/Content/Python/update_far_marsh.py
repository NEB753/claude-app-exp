"""
Update 1 (2026-11-30): far coastline + marsh colour at distance. Full editor. build().

1. Re-imports SM_Isl_Far and SM_FarLand in place from SourceArt/Island/FBX (regenerated in 29048a0: 25.6 m far grid with
   slope-aware sink, natural far shore). The actors are untouched; logs their collision / shadow / material afterwards.
2. M_Terrain_VertexBlend: the marsh layer's albedo+roughness sample (T_brown_mud_02_DR) is routed through a Custom node
   "MarshDistanceTint" that blends it toward cordgrass / needlerush colours (olive to straw, keyed on the mud's own
   brightness so it keeps its variation) and fully rough with camera distance, starting at TintStart (about where the
   Spartina / Needlerush instances fade out) and complete by TintEnd. Up close nothing changes; from afar the marsh
   reads as grass instead of bare grey mud. SM_Isl_Far uses MI_Terrain_Island, so it gets the same. Idempotent: an
   existing MarshDistanceTint node just gets its code and parameters refreshed.
"""
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MAT = "/Game/Materials/Island/M_Terrain_VertexBlend"          # the island tiles' material (MI_Terrain_Island's parent)
OLD_MAT = "/Game/Materials/Terrain/M_Terrain_VertexBlend"      # older flat-ground copy (build_terrain_materials.py)
MARSH_TEX = "T_brown_mud_02_DR"
DESC = "MarshDistanceTint"

TINT_HLSL = """
// Marsh at distance: autumn cordgrass / needlerush instead of bare mud (the grass instances fade out around TintStart).
// W = HeightBlend weights (g = marsh); Base = the material's final base colour. Keeps the ground's own light/dark
// variation (so it isn't a flat lawn) and tops out at 85 %.
float t = saturate((Depth - TintStart) / max(TintEnd - TintStart, 1.0)) * Strength * saturate(W.g) * 0.85;
float lum = dot(Base, float3(0.299, 0.587, 0.114));
float v = saturate(lum / 0.16);
float3 olive = float3(0.090, 0.095, 0.040);   // linear: olive green Spartina
float3 straw = float3(0.260, 0.200, 0.085);   // linear: autumn straw / tan tips
float3 grass = lerp(olive, straw, saturate(v * 0.9 + 0.15)) * (0.65 + 0.7 * v);
return lerp(Base, grass, t);
"""
ROUGH_HLSL = """
float t = saturate((Depth - TintStart) / max(TintEnd - TintStart, 1.0)) * Strength * saturate(W.g);
return lerp(Rough, 1.0, t);
"""


def log(m):
    unreal.log("[update_far_marsh] " + m)


def reimport_far():
    import import_island as ii
    done = []
    for name, slot, mi in (("SM_Isl_Far", "M_Terrain", "MI_Terrain_Island"), ("SM_FarLand", "M_FarLand", "MI_FarLand")):
        f = os.path.join(ii.FBX, name + ".fbx")
        m = ii.import_mesh(f, ii.DEST, name, collision_complex=False)
        if m:
            ii.assign(m, slot, ii.MAT_DIR + "/" + mi)
            EAL.save_loaded_asset(m)
            done.append("%s (%d LODs, %d tris LOD0)" % (name, unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_lod_count(m),
                                                         unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_number_verts(m, 0)))
    log("re-imported: %s" % done)
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label() in ("SM_Isl_Far", "SM_FarLand"):
            c = a.static_mesh_component
            log("%s actor: collision %s, cast_shadow %s, material %s" % (a.get_actor_label(), c.get_collision_enabled(),
                                                                         c.get_editor_property("cast_shadow"), c.get_material(0).get_name()))


def _walk(mat):
    seen, out = set(), []
    stack = [MEL.get_material_property_input_node(mat, p) for p in
             (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_ROUGHNESS, unreal.MaterialProperty.MP_NORMAL,
              unreal.MaterialProperty.MP_SPECULAR, unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)]
    while stack:
        e = stack.pop()
        if not e or e.get_name() in seen:
            continue
        seen.add(e.get_name())
        out.append(e)
        stack.extend(MEL.get_inputs_for_material_expression(mat, e))
    return out


def _out_name(mat, prop):
    try:
        return str(MEL.get_material_property_input_node_output_name(mat, prop))
    except Exception:  # noqa: BLE001
        return ""


def _custom(mat, code, out_type, names, x, y, desc):
    c = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, x, y)
    c.set_editor_property("code", code)
    c.set_editor_property("description", desc)
    c.set_editor_property("output_type", out_type)
    ins = []
    for n in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    return c


def marsh_tint(start_cm, end_cm, strength=1.0, path=MAT):
    mat = EAL.load_asset(path)
    nodes = _walk(mat)
    by_desc = {str(e.get_editor_property("description")): e for e in nodes if isinstance(e, unreal.MaterialExpressionCustom)}
    params = {"TintStart": start_cm, "TintEnd": end_cm, "Strength": strength}
    if DESC in by_desc:
        by_desc[DESC].set_editor_property("code", TINT_HLSL)
        if DESC + "Rough" in by_desc:
            by_desc[DESC + "Rough"].set_editor_property("code", ROUGH_HLSL)
        for e in nodes:
            if isinstance(e, unreal.MaterialExpressionScalarParameter) and str(e.get_editor_property("parameter_name")) in params:
                e.set_editor_property("default_value", params[str(e.get_editor_property("parameter_name"))])
        log("refreshed the existing tint nodes")
    else:
        blend = by_desc.get("HeightBlend")
        if not blend:
            raise RuntimeError("HeightBlend custom node not found")
        base_node = MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)
        base_out = _out_name(mat, unreal.MaterialProperty.MP_BASE_COLOR)
        rough_node = MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_ROUGHNESS)
        rough_out = _out_name(mat, unreal.MaterialProperty.MP_ROUGHNESS)
        log("base colour from %s[%s], roughness from %s[%s], weights from %s" % (
            base_node.get_name() if base_node else None, base_out, rough_node.get_name() if rough_node else None, rough_out, blend.get_name()))
        depth = MEL.create_material_expression(mat, unreal.MaterialExpressionPixelDepth, 200, 1300)
        pn = {}
        for i, (n, v) in enumerate(params.items()):
            p = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, 200, 1380 + 70 * i)
            p.set_editor_property("parameter_name", n)
            p.set_editor_property("default_value", v)
            p.set_editor_property("group", "Marsh distance tint")
            pn[n] = p
        tint = _custom(mat, TINT_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                       ["Base", "W", "Depth", "TintStart", "TintEnd", "Strength"], 500, 1300, DESC)
        MEL.connect_material_expressions(base_node, base_out, tint, "Base")
        MEL.connect_material_expressions(blend, "", tint, "W")
        MEL.connect_material_expressions(depth, "", tint, "Depth")
        for n, p in pn.items():
            MEL.connect_material_expressions(p, "", tint, n)
        MEL.connect_material_property(tint, "", unreal.MaterialProperty.MP_BASE_COLOR)
        if rough_node:
            rough = _custom(mat, ROUGH_HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT1,
                            ["Rough", "W", "Depth", "TintStart", "TintEnd", "Strength"], 500, 1500, DESC + "Rough")
            MEL.connect_material_expressions(rough_node, rough_out, rough, "Rough")
            MEL.connect_material_expressions(blend, "", rough, "W")
            MEL.connect_material_expressions(depth, "", rough, "Depth")
            for n, p in pn.items():
                MEL.connect_material_expressions(p, "", rough, n)
            MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
        log("tint inserted before Base Color and Roughness")
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("%s saved (TintStart" % path + " %.0f cm, TintEnd %.0f cm, Strength %.2f)" % (start_cm, end_cm, strength))


def fix_vc(path=OLD_MAT):
    """HeightBlend reads VC.a (grass layer). In 5.7 the VertexColor node's default output reaches the Custom node as a
    float3, so the material failed to compile ("vector swizzle 'a' is out of bounds"; also in older logs). Feed it an
    explicit float4: append(VertexColor.RGB, VertexColor.A)."""
    mat = EAL.load_asset(path)
    blend = None
    for e in _walk(mat):
        if isinstance(e, unreal.MaterialExpressionCustom) and str(e.get_editor_property("description")) == "HeightBlend":
            blend = e
    names = [str(i.get_editor_property("input_name")) for i in blend.get_editor_property("inputs")]
    if "VC" not in names:
        log("HeightBlend has no VC input in %s; nothing to fix" % path)
        return
    src = MEL.get_inputs_for_material_expression(mat, blend)[names.index("VC")]
    if not isinstance(src, unreal.MaterialExpressionVertexColor):
        log("HeightBlend.VC already fed by %s; left as is" % (src.get_name() if src else None))
        return
    rgb = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -2450, 820)
    for ch, on in (("r", True), ("g", True), ("b", True), ("a", False)):
        rgb.set_editor_property(ch, on)
    MEL.connect_material_expressions(src, "", rgb, "")
    app = MEL.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -2300, 860)
    MEL.connect_material_expressions(rgb, "", app, "A")
    MEL.connect_material_expressions(src, "A", app, "B")
    MEL.connect_material_expressions(app, "", blend, "VC")
    log("HeightBlend.VC now append(VertexColor.RGB, VertexColor.A)")


def far_no_collision():
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label() in ("SM_Isl_Far", "SM_FarLand", "SM_Canopy"):
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            log("%s: collision off (distance mesh below the walkable tiles)" % a.get_actor_label())
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()


def build(reimport=True):
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    if reimport:
        reimport_far()
    far_no_collision()
    fix_vc()
    cull = None
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField) and a.get_actor_label() == "Island_Vegetation":
            for s in a.get_editor_property("sets"):
                if str(s.get_editor_property("name")) in ("Spartina", "Needlerush"):
                    cull = (s.get_editor_property("cull_start"), s.get_editor_property("cull_end"))
    log("Spartina/Needlerush cull (start, end) cm: %s" % (cull,))
    start = float(cull[0]) if cull else 4500.0
    marsh_tint(start, start * 2.5, 1.0)


def build_fix():
    """Collision off on the distance meshes, the VC fix and the tint refresh, without re-importing the meshes."""
    build(reimport=False)


def build_island_tint():
    """Marsh distance tint on the island material (the first run put it on the older copy by mistake)."""
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    marsh_tint(4500.0, 11250.0, 1.0, path=MAT)


def refresh_island_tint():
    marsh_tint(4500.0, 11250.0, 1.0, path=MAT)
