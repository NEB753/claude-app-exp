"""
Textured preview of the guns from gen_guns.py's FBX files (Blender, Cycles CPU): each gun assembled as AFrontiersFirearm
places the parts (serpentine / cock at the pivot, pan cover / frizzen at the pan), seen from the lock side, plus
close-ups of each lock at rest and at fire, and the kit. Writes ../Previews/guns_preview.jpg.

  python3 preview_guns.py
"""
import json
import math
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
FBX = os.path.join(ROOT, "FBX")
ATLAS = os.path.join(ROOT, "Textures", "T_NebAtlas_2K.png")
ATLAS_D = os.path.join(ROOT, "Textures", "T_NebAtlas_D_2K.png")
ATLAS_N = os.path.join(ROOT, "Textures", "T_NebAtlas_N_2K.png")
META = json.load(open(os.path.join(FBX, "guns_meta.json")))


def ue(p):
    return (p[0] / 100.0, -p[1] / 100.0, p[2] / 100.0)


def material():
    m = bpy.data.materials.new("Atlas")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(ATLAS_D if os.path.exists(ATLAS_D) else ATLAS)
    if os.path.exists(ATLAS_N):                       # the engine's normal map, so previews show the same relief
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(ATLAS_N)
        ntex.image.colorspace_settings.name = "Non-Color"
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.uv_map = "UVMap"
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        uvn2 = nt.nodes.new("ShaderNodeUVMap")
        uvn2.uv_map = "UVMap"
        nt.links.new(uvn2.outputs["UV"], ntex.inputs["Vector"])
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 1.0       # neb: all materials fully rough (M_NebAtlas too)
    return m


def load(name, loc=(0, 0, 0), pitch=0.0, yaw=0.0, mat=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(FBX, name + ".fbx"))
    for ob in set(bpy.data.objects) - before:
        if ob.name.startswith("UCX_"):
            bpy.data.objects.remove(ob, do_unlink=True)
            continue
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        ob.rotation_mode = "XYZ"
        ob.rotation_euler = (0.0, -math.radians(pitch), -math.radians(yaw))
        ob.location = ue(loc)
        ob.scale = (1, 1, 1)


def scene(cam_loc, cam_target, ortho, res):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.device = "CPU"
    sc.render.resolution_x, sc.render.resolution_y = res
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.78, 0.74, 0.66, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    sc.world = w
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(200))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho
    cam.location = cam_loc
    d = [cam_target[k] - cam_loc[k] for k in range(3)]
    cam.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]), 0.0, math.atan2(d[1], d[0]) - math.pi / 2)
    sc.collection.objects.link(cam)
    sc.camera = cam


def render(path, setup, cam_loc, cam_target, ortho, res):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material()
    setup(mat)
    scene(cam_loc, cam_target, ortho, res)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    out = os.path.join(ROOT, "Previews")
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    piv, pan = META["pivot"], META["pan"]
    shots = []

    def gun(kind, sp, fire):
        def f(mat):
            if kind == "m":
                load("SM_Gun_Matchlock_Stock", mat=mat)
                load("SM_Gun_Matchlock_Serpentine", piv, -50.0 if fire else 0.0, mat=mat)
                load("SM_Gun_Matchlock_PanCover", (pan[0] + 1.6, pan[1], pan[2] + 0.35), 0.0, -80.0 if fire else 0.0, mat=mat)
            else:
                load("SM_Gun_Flintlock_Stock", mat=mat)
                load("SM_Gun_Flintlock_Cock", piv, -45.0 if fire else 0.0, mat=mat)
                load("SM_Gun_Flintlock_Frizzen", (pan[0] + 2.2, pan[1], pan[2] - 0.6), -70.0 if fire else 0.0, mat=mat)
        return f
    # whole guns from the lock side (camera at -Blender Y = +UE Y)
    for kind in ("m", "f"):
        p = os.path.join(tmp, "%s_full.png" % kind)
        render(p, gun(kind, piv, False), (0.5, -2.0, 0.05), (0.5, 0.0, 0.0), 1.62, (1600, 420))
        shots.append(p)
    for kind in ("m", "f"):
        for fire in (False, True):
            p = os.path.join(tmp, "%s_lock_%d.png" % (kind, fire))
            render(p, gun(kind, piv, fire), (0.10, -0.6, 0.12), (0.10, 0.0, 0.03), 0.26, (520, 420))
            shots.append(p)

    def kit(mat):
        load("SM_Kit_Ramrod", (0, 0, 0), 90.0, mat=mat)
        load("SM_Kit_PowderHorn", (-20.0, 0, 8.0), mat=mat)
        load("SM_Kit_ShotBag", (10.0, 0, -5.0), mat=mat)
        load("SM_Kit_ApostleCharge", (25.0, 0, -5.0), mat=mat)
        load("SM_Kit_Bandolier", (60.0, 0, -25.0), mat=mat)
    p = os.path.join(tmp, "kit.png")
    render(p, kit, (0.25, -2.0, 0.1), (0.25, 0.0, 0.05), 1.3, (1600, 560))
    shots.append(p)
    from PIL import Image
    ims = [Image.open(s).convert("RGB") for s in shots]
    W = 1600
    locks = Image.new("RGB", (W, 420), "white")
    for i, im in enumerate(ims[2:6]):
        locks.paste(im.resize((400, 323)), (i * 400, 40))
    sheet = Image.new("RGB", (W, 420 + 420 + 420 + 560), "white")
    sheet.paste(ims[0], (0, 0))
    sheet.paste(ims[1], (0, 420))
    sheet.paste(locks, (0, 840))
    sheet.paste(ims[6], (0, 1260))
    sheet.save(os.path.join(out, "guns_preview.jpg"), quality=88)
    for s in shots:
        os.remove(s)
    os.rmdir(tmp)
    print("wrote", os.path.join(out, "guns_preview.jpg"))


if __name__ == "__main__":
    main()
