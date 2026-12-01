"""
2K studio previews of the Roanoke axe, rendered from the exported game files (FBX/SM_Tool_RoanokeAxe.fbx + the three
1024 maps), so what you see is what Unreal gets: LOD0 mesh, baked BaseColor / Normal / ORM, nothing else.

  Previews/RoanokeAxe_{Hero,Front,Back,Side,Top,Bottom}.jpg   2048 x 2048, Cycles, seamless warm-grey studio sweep
  Previews/RoanokeAxe_Sheet.jpg                              all views + the maps and the UV0 layout

Run (Blender 5.x bpy):  python3 render_axe.py [samples] [all|Hero,Front,...] [hatchet|felling|pickaxe]      (~2 min per view on 4 cores at 128 samples)
"""
import json
import math
import os
import sys

import bpy  # noqa: I001
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROPS = os.path.dirname(HERE)
# tool -> (mesh, texture prefix, preview prefix)
TOOLS = {"hatchet": ("SM_Tool_RoanokeAxe", "T_RoanokeAxe", "RoanokeAxe"),
         "felling": ("SM_Tool_FellingAxe", "T_FellingAxe", "FellingAxe"),
         "pickaxe": ("SM_Tool_Pickaxe", "T_Pickaxe", "Pickaxe")}
TOOL = sys.argv[3] if len(sys.argv) > 3 else "hatchet"
MESH, TEXP, PREFIX = TOOLS[TOOL]
FBX = os.path.join(PROPS, "FBX", MESH + ".fbx")
TEX = os.path.join(PROPS, "Textures")
OUT = os.path.join(PROPS, "Previews")
RES = int(os.environ.get("AXE_RES", 2048))
SAMPLES = int(sys.argv[1]) if len(sys.argv) > 1 else 128
ONLY = sys.argv[2].split(",") if len(sys.argv) > 2 and sys.argv[2] != "all" else None


def load_axe():
    bpy.ops.import_scene.fbx(filepath=FBX, axis_forward="-Y", axis_up="Z")
    axe = None
    for ob in list(bpy.context.selected_objects):
        if ob.name.startswith("UCX_"):
            bpy.data.objects.remove(ob, do_unlink=True)
        else:
            axe = ob
    axe.data.uv_layers["UVMap"].active_render = True
    m = bpy.data.materials.new("Axe")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    def img(name, cs):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(TEX, name))
        n.image.colorspace_settings.name = cs
        n.interpolation = "Cubic"
        return n
    bc, nm, orm = img(TEXP + "_BC.png", "sRGB"), img(TEXP + "_N.png", "Non-Color"), img(TEXP + "_ORM.png", "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(orm.outputs[0], sep.inputs[0])
    # AO darkens the albedo lightly (Unreal applies it to indirect light; Cycles already shades the rest)
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    mul.inputs[0].default_value = 0.5
    nt.links.new(bc.outputs[0], mul.inputs[6])
    nt.links.new(sep.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.uv_map = "UVMap"
    nt.links.new(nm.outputs[0], nmap.inputs["Color"])
    nt.links.new(nmap.outputs[0], bsdf.inputs["Normal"])
    axe.data.materials.clear()
    axe.data.materials.append(m)
    return axe


def studio():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 93
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    w = bpy.data.worlds.new("Studio")
    sc.world = w
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.20, 0.19, 0.18, 1)
    bg.inputs["Strength"].default_value = 0.15
    # seamless sweep: back wall curving into a floor, well behind the floating axe
    bpy.ops.mesh.primitive_plane_add(size=1)
    sweep = bpy.context.object
    me = sweep.data
    import bmesh
    bm = bmesh.new()
    prof = []
    for i in range(25):
        a = math.pi / 2 * i / 24
        prof.append((0.9 - 0.6 * math.sin(a), -1.0 + 0.6 * (1 - math.cos(a))))   # (y, z)
    prof = [(0.9, 3.0)] + prof[::-1] + [(-3.0, -1.0)]
    prof = sorted(set(prof), key=lambda p: -p[1])
    rows = []
    for x in (-3.0, 3.0):
        rows.append([bm.verts.new((x, y, z)) for y, z in prof])
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    sweep.location = (0, 0, 0)
    mat = bpy.data.materials.new("Sweep")
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.36, 0.33, 0.30, 1)
    b.inputs["Roughness"].default_value = 0.95
    me.materials.append(mat)

    def area(name, loc, size, power, color=(1, 1, 1), target=(0, 0, 0)):
        L = bpy.data.lights.new(name, "AREA")
        L.shape = "DISK"
        L.size = size
        L.energy = power
        L.color = color
        o = bpy.data.objects.new(name, L)
        sc.collection.objects.link(o)
        o.location = loc
        d = Vector(target) - Vector(loc)
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return o
    area("Key", (-1.3, -1.4, 1.5), 1.6, 110, (1.0, 0.96, 0.9))
    area("Fill", (1.6, -1.2, 0.4), 2.2, 35, (0.92, 0.95, 1.0))
    area("Rim", (0.6, 1.0, 1.6), 1.0, 70, (1.0, 0.97, 0.93))
    area("Kick", (-1.2, 0.6, -0.6), 1.0, 20)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def orient(axe, up, bit, extra_rot=None):
    """Rotate the axe so its haft (+Z) points along `up` and its bit (Blender -Y) along `bit` (world vectors)."""
    u, b = Vector(up).normalized(), Vector(bit).normalized()
    y = -b
    x = y.cross(u)
    R = Matrix((x, y, u)).transposed().to_4x4()
    if extra_rot is not None:
        R = extra_rot.to_4x4() @ R
    axe.matrix_world = R
    bpy.context.view_layer.update()
    # centre the bounding box on the origin
    pts = [axe.matrix_world @ Vector(c) for c in axe.bound_box]
    mid = sum(pts, Vector()) / 8
    axe.matrix_world = Matrix.Translation(-mid) @ axe.matrix_world
    bpy.context.view_layer.update()


def frame(cam, axe, ortho=True, margin=1.18, loc=(0, -2.0, 0), lens=85):
    cam.location = loc
    cam.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    me = axe.data
    pts = [inv @ (axe.matrix_world @ v.co) for v in me.vertices]
    if ortho:
        cam.data.type = "ORTHO"
        w = max(p.x for p in pts) - min(p.x for p in pts)
        h = max(p.y for p in pts) - min(p.y for p in pts)
        cam.data.ortho_scale = max(w, h) * margin
        cx = (max(p.x for p in pts) + min(p.x for p in pts)) / 2
        cy = (max(p.y for p in pts) + min(p.y for p in pts)) / 2
        cam.data.shift_x = cx / cam.data.ortho_scale
        cam.data.shift_y = cy / cam.data.ortho_scale
    else:
        # perspective: slide the camera along its view line until the whole axe fits with the margin, then centre it
        from bpy_extras.object_utils import world_to_camera_view
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.data.shift_x = cam.data.shift_y = 0
        d = Vector(loc).normalized()
        wpts = [axe.matrix_world @ v.co for v in me.vertices]
        lo, hi = 0.2, 10.0
        for _ in range(40):
            mid = (lo + hi) / 2
            cam.location = d * mid
            bpy.context.view_layer.update()
            ps = [world_to_camera_view(bpy.context.scene, cam, p) for p in wpts]
            span = max(max(p.x for p in ps) - min(p.x for p in ps), max(p.y for p in ps) - min(p.y for p in ps))
            if span * margin > 1.0:
                lo = mid
            else:
                hi = mid
        cam.location = d * hi
        bpy.context.view_layer.update()
        ps = [world_to_camera_view(bpy.context.scene, cam, p) for p in wpts]
        cam.data.shift_x = ((max(p.x for p in ps) + min(p.x for p in ps)) / 2 - 0.5)
        cam.data.shift_y = ((max(p.y for p in ps) + min(p.y for p in ps)) / 2 - 0.5)
    cam.data.clip_start, cam.data.clip_end = 0.01, 20


VIEWS = {
    # name: (haft direction, bit direction, camera, ortho, extra)
    "Front": ((0, 0, 1), (-1, 0, 0), (0, -2.0, 0), True),
    "Back": ((0, 0, 1), (1, 0, 0), (0, -2.0, 0), True),
    "Side": ((0, 0, 1), (0, -1, 0), (0, -2.0, 0), True),
    "Top": ((0, -1, 0), (1, 0, 0), (0, -2.0, 0), True),
    "Bottom": ((0, 1, 0), (1, 0, 0), (0, -2.0, 0), True),
}


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)
    axe = load_axe()
    cam = studio()
    sc = bpy.context.scene
    jobs = list(VIEWS.items()) + [("Hero", None)]
    for name, v in jobs:
        if ONLY and name not in ONLY:
            continue
        if name == "Hero":
            # lying across the frame like the sheet's hero: butt lower left, head upper right, a little toward us
            rot = Matrix.Rotation(math.radians(58), 3, "Y") @ Matrix.Rotation(math.radians(-18), 3, "X")
            orient(axe, (0, 0, 1), (1, 0, 0), rot)
            frame(cam, axe, ortho=False, margin=1.12, loc=(0.25, -1.55, 0.55), lens=85)
        else:
            up, bit, loc, ortho = v
            orient(axe, up, bit)
            margin = 1.5 if name in ("Top", "Bottom") else 1.16
            frame(cam, axe, ortho, margin, loc)
        sc.render.filepath = os.path.join(OUT, "%s_%s.jpg" % (PREFIX, name))
        bpy.ops.render.render(write_still=True)
        print("rendered", name)


if __name__ == "__main__":
    main()
