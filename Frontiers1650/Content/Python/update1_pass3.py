"""
Update 1, editor pass 3 (2026-11-30). Full editor, island open. build().
  1. make_antitile.build()                    MF_AntiTile + T_MacroNoise
  2. anti-tiling on the island terrain       the forest-floor (forest_leaves_04) and grass (sparse_grass) layers, the two
     most visible: each layer's DR and NH TextureSample is replaced by one MF_AntiTile call fed by texture objects of
     the same textures and the same UV; every consumer is re-pointed (RGBA users get the float4, the HeightBlend users
     that read the B channel get a B mask of NH). Edited in place; the old samples are deleted. Quest cost: +2 samples
     per layer + 1 noise sample (the samplers stay the same textures).
  3. campfire at the camp                    the greybox disc (BP_Campfire's StoneRing, an Engine cylinder) is hidden on
     this instance (it keeps its collision); a ring of 9 shore cobbles and a tepee of 3 small split logs are placed
     around it as level actors (folder Camp/FirePit). The greybox flame cone is hidden in C++ when the Niagara fire exists.
"""
import math
import random
import traceback

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MAT = "/Game/Materials/Island/M_Terrain_VertexBlend"
LAYERS = ("forest_leaves_04", "sparse_grass")


def log(m):
    unreal.log("[update1_pass3] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:
        unreal.log_error("[update1_pass3] %s FAILED\n%s" % (name, traceback.format_exc()))


def _walk(mat):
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


def _users(mat, nodes, target):
    out = []
    for u in nodes:
        ins = MEL.get_inputs_for_material_expression(mat, u)
        names = MEL.get_material_expression_input_names(u)
        for n, src in zip(names, ins):
            if src and src.get_name() == target.get_name():
                out.append((u, str(n), str(MEL.get_input_node_output_name_for_material_expression(u, target))))
    return out


def antitile_terrain():
    func = EAL.load_asset("/Game/Materials/Functions/MF_AntiTile")
    mat = EAL.load_asset(MAT)
    nodes = _walk(mat)
    if any(isinstance(e, unreal.MaterialExpressionMaterialFunctionCall) and e.get_editor_property("material_function")
           and e.get_editor_property("material_function").get_name() == "MF_AntiTile" for e in nodes):
        return "already wired"
    samples = [e for e in nodes if isinstance(e, unreal.MaterialExpressionTextureSample) and e.get_editor_property("texture")]
    done = []
    for li, layer in enumerate(LAYERS):
        dr = [s for s in samples if s.get_editor_property("texture").get_name() == "T_%s_DR" % layer]
        nh = [s for s in samples if s.get_editor_property("texture").get_name() == "T_%s_NH" % layer]
        # only the layer samples that read the shared world UV (FeatureLevelSwitch), not the PC breakup / parallax extras
        dr = [s for s in dr if isinstance(MEL.get_inputs_for_material_expression(mat, s)[0], unreal.MaterialExpressionFeatureLevelSwitch)]
        nh = [s for s in nh if isinstance(MEL.get_inputs_for_material_expression(mat, s)[0], unreal.MaterialExpressionFeatureLevelSwitch)]
        if len(dr) != 1 or len(nh) != 1:
            log("%s: expected 1 DR + 1 NH layer sample, found %d + %d; skipped" % (layer, len(dr), len(nh)))
            continue
        dr, nh = dr[0], nh[0]
        uv = MEL.get_inputs_for_material_expression(mat, dr)[0]
        x, y = -2600, -200 + 500 * li
        call = MEL.create_material_expression(mat, unreal.MaterialExpressionMaterialFunctionCall, x, y)
        call.set_editor_property("material_function", func)
        tdr = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureObject, x - 300, y)
        tdr.set_editor_property("texture", dr.get_editor_property("texture"))
        tnh = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureObject, x - 300, y + 150)
        tnh.set_editor_property("texture", nh.get_editor_property("texture"))
        tnh.set_editor_property("sampler_type", nh.get_editor_property("sampler_type"))
        tdr.set_editor_property("sampler_type", dr.get_editor_property("sampler_type"))
        MEL.connect_material_expressions(tdr, "", call, "DR")
        MEL.connect_material_expressions(tnh, "", call, "NH")
        MEL.connect_material_expressions(uv, "", call, "UV")
        moved = []
        for u, inp, out in _users(mat, nodes, dr):
            MEL.connect_material_expressions(call, "DR", u, inp)
            moved.append("%s.%s(%s)" % (u.get_name(), inp, out))
        for u, inp, out in _users(mat, nodes, nh):
            if out in ("B", "b"):
                m = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, x + 300, y + 200)
                for ch, on in (("r", False), ("g", False), ("b", True), ("a", False)):
                    m.set_editor_property(ch, on)
                MEL.connect_material_expressions(call, "NH", m, "")
                MEL.connect_material_expressions(m, "", u, inp)
            else:
                MEL.connect_material_expressions(call, "NH", u, inp)
            moved.append("%s.%s(%s)" % (u.get_name(), inp, out))
        MEL.delete_material_expression(mat, dr)
        MEL.delete_material_expression(mat, nh)
        done.append("%s -> %s" % (layer, moved))
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    for d in done:
        log("anti-tile: " + d)
    return "%d layers" % len(done)


def _find(name):
    for p in EAL.list_assets("/Game/Art", recursive=True, include_folder=False):
        if p.split(".")[-1] == name or p.split("/")[-1].split(".")[0] == name:
            return EAL.load_asset(p)
    return None


def campfire():
    fire = [a for a in actor_sub.get_all_level_actors() if a.get_actor_label() == "Campfire"]
    if not fire:
        return "no Campfire actor"
    fire = fire[0]
    for a in actor_sub.get_all_level_actors():
        if a.get_folder_path() and str(a.get_folder_path()) == "Camp/FirePit":
            actor_sub.destroy_actor(a)
    ring = fire.get_component_by_class(unreal.StaticMeshComponent)
    for c in fire.get_components_by_class(unreal.StaticMeshComponent):
        if c.get_name() == "StoneRing":
            c.set_visibility(False)
            ring = c
    c0 = fire.get_actor_location()
    random.seed(1650)
    cobbles = [m for m in (_find("SM_Shore_Cobble%s" % k) for k in "ABCD") if m]
    log_mesh = _find("SM_Bld_DeadfallLogSmall")
    placed = 0
    for i in range(9):
        m = cobbles[i % len(cobbles)]
        a = math.radians(i * 40 + random.uniform(-8, 8))
        r = 46.0 + random.uniform(-3, 3)
        b = m.get_bounding_box()
        size = max(b.max.x - b.min.x, b.max.y - b.min.y, 1.0)
        s = 20.0 / size * random.uniform(0.85, 1.15)
        act = actor_sub.spawn_actor_from_object(m, unreal.Vector(c0.x + r * math.cos(a), c0.y + r * math.sin(a), c0.z - 2.0),
                                               unreal.Rotator(random.uniform(-6, 6), random.uniform(-6, 6), random.uniform(0, 360)))
        act.set_actor_scale3d(unreal.Vector(s, s, s * 0.8))
        act.set_actor_label("FirePit_Stone_%d" % i)
        act.set_folder_path("Camp/FirePit")
        act.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        placed += 1
    if log_mesh:
        b = log_mesh.get_bounding_box()
        length = max(b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z, 1.0)
        s = 58.0 / length
        for i in range(3):
            yaw = i * 120 + 15
            a = math.radians(yaw)
            # lean each split log in toward the centre: foot 26 cm out, top meeting ~34 cm up
            pos = unreal.Vector(c0.x + 13 * math.cos(a), c0.y + 13 * math.sin(a), c0.z + 18)
            act = actor_sub.spawn_actor_from_object(log_mesh, pos, unreal.Rotator(0, 0, 0))
            act.set_actor_rotation(unreal.Rotator(pitch=55.0, yaw=yaw + 180.0, roll=0.0), False)
            act.set_actor_scale3d(unreal.Vector(s, s, s))
            act.set_actor_label("FirePit_Log_%d" % i)
            act.set_folder_path("Camp/FirePit")
            act.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            placed += 1
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return "StoneRing hidden on the instance; %d fire-pit pieces placed (cobbles %s, log %s)" % (
        placed, [m.get_name() for m in cobbles], log_mesh.get_name() if log_mesh else None)


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    import make_antitile
    step("make_antitile", make_antitile.build)
    step("anti-tile terrain", antitile_terrain)
    step("campfire", campfire)
    log("done")
