"""
Musket drill board at the shooting range (neb 2026-11-30). Full editor, open map, after the C++ compile. build().

Spawns one AFrontiersDrillBoard beside the range's firing line (or 4 m in front of the nearest ShootingTarget), facing
the line, with a 240 x 130 cm weathered-board backing (M_DrillBoard: dark oiled wood, fully rough) so no engine grid
shows. Re-running moves the existing board instead of adding another. Check one shot: the text must read from the
firing line; if it is mirrored or faces away, flip FACE_YAW_OFFSET to 180.
"""
import unreal

FACE_YAW_OFFSET = 0.0
MAT = "/Game/Frontiers/Range/M_DrillBoard"


def log(m):
    unreal.log("[setup_drill_board] " + m)


def board_material():
    if unreal.EditorAssetLibrary.does_asset_exist(MAT):
        return unreal.load_asset(MAT)
    at = unreal.AssetToolsHelpers.get_asset_tools()
    m = at.create_asset("M_DrillBoard", "/Game/Frontiers/Range", unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    col = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
    col.set_editor_property("constant", unreal.LinearColor(0.085, 0.058, 0.036, 1.0))
    rough = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 200)
    rough.set_editor_property("r", 1.0)
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m


def build():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = sub.get_all_level_actors()
    cls = unreal.load_class(None, "/Script/Frontiers1650.FrontiersDrillBoard")
    line = next((a for a in actors if "Range_FiringLine" in a.get_actor_label()), None)
    targets = [a for a in actors if a.get_class().get_name().startswith("ShootingTarget") or "ShootingTarget" in a.get_class().get_name()]
    if line:
        base = line.get_actor_location()
        look = targets[0].get_actor_location() if targets else base + unreal.Vector(1000, 0, 0)
    elif targets:
        look = targets[0].get_actor_location()
        base = look - (look - unreal.Vector(0, 0, look.z)).normal() * 400.0
    else:
        log("no range found (no Range_FiringLine and no ShootingTarget); nothing placed")
        return False
    fwd = unreal.Vector(look.x - base.x, look.y - base.y, 0).normal()
    side = unreal.Vector(-fwd.y, fwd.x, 0)
    pos = base + side * 300.0
    # ground under it
    hit = unreal.SystemLibrary.line_trace_single(unreal.EditorLevelLibrary.get_editor_world(), pos + unreal.Vector(0, 0, 3000),
                                                 pos - unreal.Vector(0, 0, 3000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [], unreal.DrawDebugTrace.NONE, True)
    if hit:
        pos.z = hit.to_tuple()[4].z
    pos.z += 140.0
    # the board's +X (text side) faces back toward the firing position
    import math
    yaw = math.degrees(math.atan2((base - pos).y, (base - pos).x)) + FACE_YAW_OFFSET
    board = next((a for a in actors if a.get_actor_label() == "Range_DrillBoard"), None)
    if not board:
        board = sub.spawn_actor_from_class(cls, pos, unreal.Rotator(0, 0, yaw))
        board.set_actor_label("Range_DrillBoard")
    board.set_actor_location_and_rotation(pos, unreal.Rotator(0, 0, yaw), False, False)
    bk = board.get_component_by_class(unreal.StaticMeshComponent)
    bk.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
    bk.set_relative_scale3d(unreal.Vector(0.05, 2.4, 1.3))
    bk.set_material(0, board_material())
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("drill board at %s yaw %.0f" % (pos, yaw))
    return True
