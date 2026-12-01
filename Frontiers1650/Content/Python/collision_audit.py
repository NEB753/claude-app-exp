"""
Collision audit (neb 2026-11-30: "use simplified convex simple collisions ... for each item", "the collision grab area
is so large"). Full editor. build(fix=True) -> report in Saved/collision_audit.txt.

Hands now only take what the palm touches (UFrontiersHandComponent::TouchDistance against the object's own shapes), and
a mesh with no simple shapes falls back to its bounding box, so every grabbable or bumpable mesh needs real hulls:
  * complex-as-simple on anything but the island terrain -> "simple and complex" (physics and grabs use the hulls)
  * no simple shapes -> convex decomposition sized to the mesh: 1 hull under 40 cm, 4 under 1.5 m, 8 above
    (falls back to one 26-sided hull if decomposition isn't available)
  * meshes that already carry UCX hulls (the generated props, guns, kit, buildings, trees) are left alone
Skipped: /Game/Art/Island (terrain keeps its exact ground), engine content, grass / fern / shrub / leaf cards (no
collision wanted), meshes over 8 m (buildings and terrain pieces: check those by hand).
"""
import os

import unreal

EAL = unreal.EditorAssetLibrary
SM = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
SKIP_PATHS = ("/Game/Art/Island",)
SKIP_WORDS = ("grass", "fern", "shrub", "leaf", "leaves", "card", "decal", "sky", "dome", "water", "ocean", "canopy", "farland")


def log(m):
    unreal.log("[collision_audit] " + m)


def shape_type(name):
    for enum_name in ("ScriptCollisionShapeType", "ScriptingCollisionShapeType"):
        e = getattr(unreal, enum_name, None)
        if e is not None:
            return getattr(e, name)
    return None


def build(fix=True, root="/Game"):
    rows = []
    fixed = 0
    paths = [p for p in EAL.list_assets(root, recursive=True, include_folder=False)]
    for p in paths:
        if p.startswith(SKIP_PATHS):
            continue
        data = EAL.find_asset_data(p)
        if str(data.asset_class_path.asset_name) != "StaticMesh":
            continue
        name = str(data.asset_name)
        if any(w in name.lower() for w in SKIP_WORDS):
            continue
        mesh = EAL.load_asset(p)
        if not mesh:
            continue
        box = mesh.get_bounding_box()
        size = max(box.max.x - box.min.x, box.max.y - box.min.y, box.max.z - box.min.z)
        if size > 800.0:
            rows.append("%-60s %6.0f cm  skipped (large)" % (name, size))
            continue
        body = mesh.get_editor_property("body_setup")
        flag = body.get_editor_property("collision_trace_flag") if body else None
        simple = SM.get_simple_collision_count(mesh)
        hulls = SM.get_convex_collision_count(mesh)
        action = "ok"
        if fix:
            changed = False
            if simple == 0:
                n = 1 if size < 40.0 else (4 if size < 150.0 else 8)
                done = False
                try:
                    done = SM.set_convex_decomposition_collisions(mesh, n, 16, 100000)
                except Exception as e:  # noqa: BLE001
                    log("%s: decomposition unavailable (%s)" % (name, e))
                if not done:
                    SM.add_simple_collisions(mesh, shape_type("NDOP26"))
                simple = SM.get_simple_collision_count(mesh)
                hulls = SM.get_convex_collision_count(mesh)
                action = "added %d hulls" % simple
                changed = True
            if body and flag == unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
                body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
                action += ", complex-as-simple -> simple and complex"
                changed = True
            if changed:
                EAL.save_loaded_asset(mesh)
                fixed += 1
        rows.append("%-60s %6.0f cm  simple %2d (convex %2d)  %-32s %s" % (name, size, simple, hulls, str(flag).split(".")[-1], action))
    out = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "collision_audit.txt")
    with open(out, "w") as fh:
        fh.write("\n".join(rows))
    log("%d meshes checked, %d changed; report %s" % (len(rows), fixed, out))
    return fixed
