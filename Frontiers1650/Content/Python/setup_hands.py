"""
Frontiers: 1650 - VR hands on BP_FrontiersVRCharacter (UFrontiersHandVisualComponent, procedural finger curls).
Full editor. build().

- Meshes: the VR Template hands (SKM_MannyXR_left/right, Epic content, free for UE projects) copied from
  Engine/Templates/TemplateResources/Standard/XRMannequins to /Game/XRMannequins (same package paths, so their
  references hold).
- Finger curl axes are read from the reference pose, not guessed: the template holds the fingers relaxed (slightly
  flexed), so each finger joint's local rotation is a small turn about its flexion axis in the flexing direction.
  The dominant signed axis over all finger joints is the curl axis; thumb_02/03 give the thumb's.
  (A palm-frame displacement test is also logged in hands_report.json; it disagreed, see KNOWN_ISSUES.)
- Wrist offset: the hand is turned so the knuckle line points along the controller's forward (+X) with the palm facing
  inward (right hand -Y, left hand +Y) and the palm centre on the grip origin.
- Skin: M_Skin (default lit, roughness 0.6, specular 0.35, no textures) with a weathered settler tone.
Writes Saved/hands_report.json. Not checked in VR yet: the offsets may need a few degrees of tuning on a headset.
"""
import json
import math
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
XR = "/Game/XRMannequins/Meshes"
PAWN = "/Game/Blueprints/Core/BP_FrontiersVRCharacter"
FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def log(m):
    unreal.log("[setup_hands] " + m)


def v3(v):
    return (v.x, v.y, v.z)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    l = math.sqrt(dot(a, a)) or 1.0
    return mul(a, 1.0 / l)


def length(a):
    return math.sqrt(dot(a, a))


AXES = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}


def qrot(q, v):
    return v3(q.rotate_vector(unreal.Vector(*v)))


def axis_quat(axis, deg):
    h = math.radians(deg) * 0.5
    sn = math.sin(h)
    return unreal.Quat(axis[0] * sn, axis[1] * sn, axis[2] * sn, math.cos(h))


class Pose:
    def __init__(self, mesh):
        skel = mesh.get_editor_property("skeleton")
        self.pose = unreal.AnimPoseExtensions.get_reference_pose(skel)

    def world(self, bone):
        return unreal.AnimPoseExtensions.get_bone_pose(self.pose, bone, unreal.AnimPoseSpaces.WORLD)

    def local(self, bone):
        return unreal.AnimPoseExtensions.get_bone_pose(self.pose, bone, unreal.AnimPoseSpaces.LOCAL)

    def pos(self, bone):
        return v3(self.world(bone).translation)


def analyse(side):
    s = "_" + side
    mesh = EAL.load_asset("%s/SKM_MannyXR_%s" % (XR, "left" if side == "l" else "right"))
    P = Pose(mesh)
    hand = P.pos("hand" + s)
    k = {f: P.pos("%s_01%s" % (f, s)) for f in FINGERS}
    tips = {f: P.pos("%s_03%s" % (f, s)) for f in FINGERS}
    F = norm(sub(k["middle"], hand))
    S = sub(k["index"], k["pinky"])
    S = norm(sub(S, mul(F, dot(S, F))))
    N = norm(cross(F, S))
    # palm side: the relaxed reference fingers bend toward the palm, and the thumb sits on the palm side
    cue = dot(sub(tips["middle"], k["middle"]), N) + dot(sub(tips["index"], k["index"]), N) + 0.5 * dot(sub(tips["thumb"], hand), N)
    if cue < 0:
        N = mul(N, -1.0)

    def finger_score(axis, f, j=1, deg=60.0):
        b = "%s_0%d%s" % (f, j, s)
        nb = "%s_0%d%s" % (f, j + 1, s)
        rw = P.world(b).rotation
        t = v3(P.local(nb).translation)
        d = sub(qrot(rw, qrot(axis_quat(axis, deg), t)), qrot(rw, t))
        l = length(d) or 1.0
        return dot(d, N) / l - abs(dot(d, S)) / l

    scores = {n: sum(finger_score(a, f) for f in ("index", "middle", "ring", "pinky")) / 4.0 for n, a in AXES.items()}

    def flex_axis(bones):
        """The reference pose holds the fingers relaxed, i.e. slightly flexed: each joint's local rotation is a small
        turn about the flexion axis, in the flexing direction. Sum the quaternion vector parts over the joints and
        take the dominant signed axis (the same frame the component applies its curl in)."""
        acc = [0.0, 0.0, 0.0]
        for b in bones:
            q = P.local(b).rotation
            sg = 1.0 if q.w >= 0 else -1.0
            acc[0] += q.x * sg
            acc[1] += q.y * sg
            acc[2] += q.z * sg
        i = max(range(3), key=lambda k: abs(acc[k]))
        return ("+" if acc[i] > 0 else "-") + "XYZ"[i], [round(c, 3) for c in acc]

    best, flex_acc = flex_axis(["%s_0%d%s" % (f, j, s) for f in ("index", "middle", "ring", "pinky") for j in (1, 2, 3)])
    per_finger = {f: round(finger_score(AXES[best], f), 2) for f in ("index", "middle", "ring", "pinky")}
    per_joint = {j: round(finger_score(AXES[best], "middle", j), 2) for j in (1, 2)}
    # thumb: bring the tip toward the base of the little finger (across the palm)
    target = add(mul(add(k["pinky"], hand), 0.5), mul(N, 2.0))
    t1 = "thumb_01" + s
    rw1 = P.world(t1).rotation
    p1 = P.pos(t1)
    v = v3(rw1.unrotate_vector(unreal.Vector(*sub(tips["thumb"], p1))))
    d0 = length(sub(tips["thumb"], target))
    tscores = {}
    for n, a in AXES.items():
        p = add(p1, qrot(rw1, qrot(axis_quat(a, 45.0), v)))
        tscores[n] = d0 - length(sub(p, target))
    tbest, thumb_acc = flex_axis(["thumb_02" + s, "thumb_03" + s])
    # palm centre (grip point): a little in from the knuckles, on the palm side
    palm = add(add(mul(hand, 0.45), mul(k["middle"], 0.55)), mul(N, 3.0))
    return {"mesh": mesh, "F": F, "S": S, "N": N, "palm": palm, "curl_axis": best, "curl_scores": scores,
            "per_finger": per_finger, "per_joint": per_joint, "thumb_axis": tbest, "thumb_scores": tscores,
            "flex_acc": flex_acc, "thumb_acc": thumb_acc}


def basis_rotator(x_axis, y_axis):
    """Rotator whose X and Y axes are the given world (component) directions."""
    return unreal.MathLibrary.make_rot_from_xy(unreal.Vector(*x_axis), unreal.Vector(*y_axis))


def grip_offset(a, side):
    """Relative transform of the hand mesh in the motion-controller (grip) frame.
    Want: S (pinky->index) -> +X (forward), N (palm normal) -> -Y right hand / +Y left hand, palm centre -> origin."""
    want_n = (0, -1, 0) if side == "r" else (0, 1, 0)
    want_s = (1, 0, 0)
    # mesh-space basis (S, N, S x N) must map onto (X, want_n, X x want_n)
    S, N = a["S"], a["N"]
    M = [S, N, cross(S, N)]
    W = [want_s, want_n, cross(want_s, want_n)]
    # R = W^T * M  (rows of M are mesh-space directions; maps mesh vector v -> sum_i dot(v, M_i) * W_i)
    R = [[sum(W[i][r] * M[i][c] for i in range(3)) for c in range(3)] for r in range(3)]
    def apply(v):
        return tuple(sum(R[r][c] * v[c] for c in range(3)) for r in range(3))
    xa, ya = apply((1, 0, 0)), apply((0, 1, 0))
    rot = basis_rotator(xa, ya)
    loc = mul(apply(a["palm"]), -1.0)
    return rot, unreal.Vector(*loc)


def skin_material():
    path = "/Game/Materials/Characters/MI_Skin_Settler"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    if not EAL.does_directory_exist("/Game/Materials/Characters"):
        EAL.make_directory("/Game/Materials/Characters")
    m = AT.create_asset("M_Skin", "/Game/Materials/Characters", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    bc = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -500, -100)
    bc.set_editor_property("parameter_name", "SkinTone")
    bc.set_editor_property("default_value", unreal.LinearColor(0.50, 0.27, 0.18, 1.0))
    r = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -500, 100)
    r.set_editor_property("parameter_name", "Roughness")
    r.set_editor_property("default_value", 0.6)
    sp = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -500, 200)
    sp.set_editor_property("parameter_name", "Specular")
    sp.set_editor_property("default_value", 0.35)
    MEL.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    mi = AT.create_asset("MI_Skin_Settler", "/Game/Materials/Characters", unreal.MaterialInstanceConstant,
                         unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, m)
    EAL.save_loaded_asset(mi)
    return mi


def component_templates(bp):
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    out = {}
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)
        obj = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        if obj:
            out[str(unreal.SubobjectDataBlueprintFunctionLibrary.get_variable_name(data))] = obj
    return out


def build():
    skin = skin_material()
    bp = EAL.load_asset(PAWN)
    comps = component_templates(bp)
    report = {}
    for side, cname in (("l", "LeftHandVisual"), ("r", "RightHandVisual")):
        a = analyse(side)
        c = comps[cname]
        try:
            c.set_editor_property("skinned_asset", a["mesh"])
        except Exception:
            c.set_editor_property("skeletal_mesh", a["mesh"])
        rot, loc = grip_offset(a, side)
        c.set_editor_property("relative_location", loc)
        c.set_editor_property("relative_rotation", rot)
        c.set_editor_property("curl_axis", unreal.Vector(*AXES[a["curl_axis"]]))
        c.set_editor_property("thumb_curl_axis", unreal.Vector(*AXES[a["thumb_axis"]]))
        c.set_editor_property("curl_sign", 1.0)
        c.set_editor_property("bone_suffix", "_" + side)
        n = max(1, len(a["mesh"].get_editor_property("materials")))
        c.set_editor_property("override_materials", [skin] * n)
        report[cname] = {"flex_acc": a["flex_acc"], "thumb_acc": a["thumb_acc"], "curl_axis": a["curl_axis"], "curl_scores": {k: round(v, 2) for k, v in a["curl_scores"].items()},
                         "per_finger": a["per_finger"], "per_joint": a["per_joint"], "thumb_axis": a["thumb_axis"],
                         "thumb_scores": {k: round(v, 1) for k, v in a["thumb_scores"].items()},
                         "relative_location": [round(loc.x, 1), round(loc.y, 1), round(loc.z, 1)],
                         "relative_rotation": [round(rot.roll, 1), round(rot.pitch, 1), round(rot.yaw, 1)]}
        log("%s: curl %s (index/middle/ring/pinky %s), thumb %s, offset %s rot %s" % (
            cname, a["curl_axis"], a["per_finger"], a["thumb_axis"], report[cname]["relative_location"],
            report[cname]["relative_rotation"]))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    json.dump(report, open(os.path.join(PROJECT_DIR, "Saved", "hands_report.json"), "w"), indent=1)
    log("BP_FrontiersVRCharacter saved with VR Template hands and M_Skin")
