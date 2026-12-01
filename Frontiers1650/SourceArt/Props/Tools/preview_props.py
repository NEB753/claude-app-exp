"""Contact sheet of gen_props.py's FBX files on neb's atlas (Blender, Cycles CPU) -> ../Previews/props_preview.jpg"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "Weapons", "Tools")))
import bpy  # noqa: E402
import preview_guns as pg  # noqa: E402
from mathutils import Vector  # noqa: E402

pg.FBX = os.path.normpath(os.path.join(HERE, "..", "FBX"))
OUT = os.path.normpath(os.path.join(HERE, "..", "Previews"))
import gen_props  # noqa: E402


def shot(name, path, res=(400, 320)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = pg.material()
    pg.load(name, mat=mat)
    pts = [ob.matrix_world @ Vector(c) for ob in bpy.data.objects if ob.type == "MESH" for c in ob.bound_box]
    lo = Vector([min(p[k] for p in pts) for k in range(3)])
    hi = Vector([max(p[k] for p in pts) for k in range(3)])
    c = (lo + hi) / 2
    size = max(hi - lo)
    d = Vector((0.55, -0.75, 0.42)).normalized() * (size * 3 + 1)
    pg.scene(tuple(c + d), tuple(c), size * 1.25, res)
    bpy.context.scene.cycles.samples = 16
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    from PIL import Image, ImageDraw
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    names = list(gen_props.PROPS)
    cols = 5
    rows = math.ceil(len(names) / cols)
    sheet = Image.new("RGB", (cols * 400, rows * 340), "white")
    dr = ImageDraw.Draw(sheet)
    for i, n in enumerate(names):
        p = os.path.join(tmp, n + ".png")
        shot(n, p)
        sheet.paste(Image.open(p).convert("RGB"), ((i % cols) * 400, (i // cols) * 340))
        dr.text(((i % cols) * 400 + 6, (i // cols) * 340 + 322), n.replace("SM_Prop_", ""), fill=(0, 0, 0))
        os.remove(p)
    os.rmdir(tmp)
    sheet.save(os.path.join(OUT, "props_preview.jpg"), quality=86)
    print("wrote", os.path.join(OUT, "props_preview.jpg"))


if __name__ == "__main__":
    main()
