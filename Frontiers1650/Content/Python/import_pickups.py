"""
Grabbable deadfall: fallen branches and twig bundles the player can pick up, with a faded white outline on hover and a
magnetic pull into the hand. Needs the C++ from 0.3.9 compiled (AFrontiersPickup, FFrontiersInstanceSet.bPickup,
UFrontiersHandComponent hover/magnet). Full editor, island level open. build().

1. M_HoverOutline (/Game/Materials/FX): unlit translucent rim, soft white, opacity from a tight fresnel (exponent 6,
   max 0.4, no fill; tuned on the PC 2026-11-30) with a slow breath, the shell pushed out 0.25 cm along the normal. The first version (exponent 2.2, 0.75)
   turned whole thin branches white on the PC, because almost all of a thin cylinder is seen at a grazing angle. Used by the hands as a UMeshComponent overlay material, so it costs
   one extra translucent draw of the hovered object only. No post-process or custom depth (Quest has neither here).
2. Simple collision on SM_Bld_DeadfallBranch / SM_Bld_DeadfallTwigs (convex decomposition, a box if that is not
   available), so the spawned pickups can be found by the hand and simulate. The instances in the field stay
   collision-free (their sets keep bCollision off).
3. Marks the DeadfallBranch and DeadfallTwigs sets of Island_Vegetation as pickups (branch trails the hand a little,
   twigs are rigid) and saves the level. No rebuild needed: the field finds its pickup components by mesh at BeginPlay.
"""
import unreal

import build_terrain_materials as tm

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

FX_DIR = "/Game/Materials/FX"
MESH_DIR = "/Game/Art/Buildings"
# set name, convex hulls, follow speed (0 = rigid in the hand)
PICKUPS = [("DeadfallBranch", 4, 22.0), ("DeadfallTwigs", 1, 0.0)]


def log(m):
    unreal.log("[import_pickups] " + m)


def outline_material():
    mat = tm.fresh(FX_DIR, "M_HoverOutline", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    e, link, scalar = tm.e, tm.link, tm.scalar

    fres = e(mat, unreal.MaterialExpressionFresnel, -900, 0)
    fres.set_editor_property("exponent", 6.0)   # PC check 2026-11-30: 4.0/0.45 still glazed a whole thin branch
    fres.set_editor_property("base_reflect_fraction", 0.0)
    t = e(mat, unreal.MaterialExpressionTime, -1300, 250)
    speed = scalar(mat, "BreathSpeed", 2.4, -1300, 330, "Outline")
    tmul = e(mat, unreal.MaterialExpressionMultiply, -1100, 250)
    link(t, "", tmul, "A")
    link(speed, "", tmul, "B")
    sine = e(mat, unreal.MaterialExpressionSine, -950, 250)
    link(tmul, "", sine, "")
    breath = e(mat, unreal.MaterialExpressionLinearInterpolate, -800, 250)   # 0.8 .. 1.0
    breath.set_editor_property("const_a", 0.8)
    breath.set_editor_property("const_b", 1.0)
    half = e(mat, unreal.MaterialExpressionConstantBiasScale, -900, 330)
    half.set_editor_property("bias", 1.0)
    half.set_editor_property("scale", 0.5)
    link(sine, "", half, "")
    link(half, "", breath, "Alpha")

    rim = e(mat, unreal.MaterialExpressionMultiply, -650, 0)
    link(fres, "", rim, "A")
    link(scalar(mat, "RimOpacity", 0.4, -900, 120, "Outline"), "", rim, "B")
    base = e(mat, unreal.MaterialExpressionAdd, -500, 0)
    link(rim, "", base, "A")
    link(scalar(mat, "FillOpacity", 0.0, -650, 120, "Outline"), "", base, "B")
    op = e(mat, unreal.MaterialExpressionMultiply, -350, 0)
    link(base, "", op, "A")
    link(breath, "", op, "B")
    sat = e(mat, unreal.MaterialExpressionSaturate, -220, 0)
    link(op, "", sat, "")
    MEL.connect_material_property(sat, "", unreal.MaterialProperty.MP_OPACITY)

    col = e(mat, unreal.MaterialExpressionVectorParameter, -500, -200)
    col.set_editor_property("parameter_name", "Color")
    col.set_editor_property("group", "Outline")
    col.set_editor_property("default_value", unreal.LinearColor(0.7, 0.7, 0.66, 1))   # soft white, not blue-white
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    nrm = e(mat, unreal.MaterialExpressionVertexNormalWS, -650, 500)
    wpo = e(mat, unreal.MaterialExpressionMultiply, -450, 500)
    link(nrm, "", wpo, "A")
    link(scalar(mat, "Inflate", 0.25, -650, 600, "Outline"), "", wpo, "B")
    MEL.connect_material_property(wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("M_HoverOutline: %d expressions" % MEL.get_num_material_expressions(mat))
    return mat


def collisions():
    for name, hulls, _ in PICKUPS:
        path = "%s/SM_Bld_%s" % (MESH_DIR, name)
        mesh = EAL.load_asset(path)
        if not mesh:
            unreal.log_warning("[import_pickups] missing " + path)
            continue
        try:
            sm_sub.remove_collisions(mesh)
        except Exception:  # noqa: BLE001
            pass
        how = "convex x%d" % hulls
        try:
            if not sm_sub.set_convex_decomposition_collisions(mesh, hulls, 12, 100000):
                raise RuntimeError("returned false")
        except Exception as ex:  # noqa: BLE001
            sm_sub.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
            how = "box (convex failed: %s)" % ex
        EAL.save_loaded_asset(mesh)
        # get_simple_collision_count counts boxes/spheres/capsules only; convex hulls are counted separately
        log("%s collision: %s, %d convex hulls + %d simple shapes" % (
            name, how, sm_sub.get_convex_collision_count(mesh), sm_sub.get_simple_collision_count(mesh)))


def mark_sets():
    n = 0
    for a in actor_sub.get_all_level_actors():
        if not isinstance(a, unreal.FrontiersInstanceField):
            continue
        sets = list(a.get_editor_property("sets"))
        changed = False
        for st in sets:
            for name, _, follow in PICKUPS:
                if str(st.get_editor_property("name")) == name:
                    st.set_editor_property("pickup", True)
                    st.set_editor_property("pickup_follow_speed", follow)
                    changed = True
                    n += 1
        if changed:
            a.set_editor_property("sets", sets)
            log("%s: pickup sets marked" % a.get_actor_label())
    if not n:
        unreal.log_warning("[import_pickups] no DeadfallBranch/DeadfallTwigs sets found in the open level")
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return n


def outline_only():
    """Rebuild just M_HoverOutline (after changing its look)."""
    return outline_material()


def build():
    outline_material()
    collisions()
    log("%d pickup sets marked" % mark_sets())
