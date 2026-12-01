"""Update 1, editor pass 2: setup_ui, make_antitile, and read-only probes (campfire components, terrain layer samples)."""
import traceback

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log("[update1_pass2] " + m)


def step(name, fn):
    try:
        r = fn()
        log("%s OK%s" % (name, "" if r is None else " (%s)" % (r,)))
    except Exception:
        unreal.log_error("[update1_pass2] %s FAILED\n%s" % (name, traceback.format_exc()))


def campfire():
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label() == "Campfire":
            for c in a.get_components_by_class(unreal.SceneComponent):
                extra = ""
                if isinstance(c, unreal.StaticMeshComponent):
                    m = c.get_editor_property("static_mesh")
                    extra = " mesh %s scale %s rel %s" % (m.get_name() if m else None, c.get_editor_property("relative_scale3d"),
                                                          c.get_editor_property("relative_location"))
                log("campfire comp %s [%s] visible %s%s" % (c.get_name(), c.get_class().get_name(), c.is_visible(), extra))
            log("campfire class %s" % a.get_class().get_path_name())


def layer_samples():
    mat = EAL.load_asset("/Game/Materials/Island/M_Terrain_VertexBlend")
    log("API: get_input_node_output_name_for_material_expression %s, get_material_expression_input_names %s" % (
        hasattr(MEL, "get_input_node_output_name_for_material_expression"), hasattr(MEL, "get_material_expression_input_names")))
    seen, nodes = set(), []
    stack = [MEL.get_material_property_input_node(mat, p) for p in
             (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_ROUGHNESS, unreal.MaterialProperty.MP_NORMAL)]
    while stack:
        e = stack.pop()
        if not e or e.get_name() in seen:
            continue
        seen.add(e.get_name())
        nodes.append(e)
        stack.extend(MEL.get_inputs_for_material_expression(mat, e))
    for e in nodes:
        if isinstance(e, unreal.MaterialExpressionTextureBase):
            t = e.get_editor_property("texture")
            users = []
            for u in nodes:
                ins = MEL.get_inputs_for_material_expression(mat, u)
                try:
                    names = MEL.get_material_expression_input_names(u)
                except Exception:  # noqa: BLE001
                    names = [str(i) for i in range(len(ins))]
                for n, src in zip(names, ins):
                    if src and src.get_name() == e.get_name():
                        out = ""
                        try:
                            out = MEL.get_input_node_output_name_for_material_expression(u, e)
                        except Exception:  # noqa: BLE001
                            out = "?"
                        users.append("%s.%s<-%s" % (u.get_name(), n, out))
            uv = MEL.get_inputs_for_material_expression(mat, e)
            log("sample %s tex %s uv %s users %s" % (e.get_name(), t.get_name() if t else None, [x.get_name() if x else None for x in uv], users))


def build():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/VerticalSlice")
    import setup_ui
    step("setup_ui", setup_ui.build)
    import make_antitile
    step("make_antitile", make_antitile.build)
    step("campfire probe", campfire)
    step("terrain samples probe", layer_samples)
    log("done")
