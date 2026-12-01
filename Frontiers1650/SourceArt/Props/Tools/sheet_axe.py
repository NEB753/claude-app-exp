"""
Contact sheet for the Roanoke axe: hero + the five views from render_axe.py, the three 1024 maps and the UV0 layout
(drawn from the exported FBX), with the triangle counts from FBX/<tool>_meta.json.  Output: Previews/<Tool>_Sheet.jpg
Run: python3 sheet_axe.py [hatchet|felling|pickaxe]

Run (Blender 5.x bpy + Pillow):  python3 sheet_axe.py
"""
import json
import os
import sys

import bpy  # noqa: I001
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PROPS = os.path.dirname(HERE)
PREV = os.path.join(PROPS, "Previews")
TEX = os.path.join(PROPS, "Textures")
FBX = os.path.join(PROPS, "FBX")
TOOL = sys.argv[1] if len(sys.argv) > 1 else "hatchet"
# tool -> mesh, texture prefix, preview prefix, meta, title, notes
TOOLS = {
    "hatchet": ("SM_Tool_RoanokeAxe", "T_RoanokeAxe", "RoanokeAxe", "axe_meta.json", "Roanoke Ax",
                ["Hickory haft: oiled, hand-polished at the grip, grime under the head, wedge in the top.",
                 "Forged iron head: mill scale, hammer dents, rust in the pits, honed steel edge band."]),
    "felling": ("SM_Tool_FellingAxe", "T_FellingAxe", "FellingAxe", "felling_meta.json", "Roanoke Felling Axe",
                ["Long hickory haft with a swelled knob: oiled, hand-polished at the grip, wedge in the top.",
                 "Heavy forged head: flared bit, hammer dents, mill scale and rust, honed steel edge band."]),
    "pickaxe": ("SM_Tool_Pickaxe", "T_Pickaxe", "Pickaxe", "pickaxe_meta.json", "Roanoke Pickaxe",
                ["Straight hickory haft through a square eye boss, end grain showing on top.",
                 "Forged head: drooping pick point and chisel arms, hammer dents, rust, tips worn bright."]),
}
MESH, TEXP, PREFIX, META, TITLE, NOTES = TOOLS[TOOL]
BG = (186, 178, 170)
INK = (34, 30, 27)
RUST = (138, 62, 36)


def font(size, bold=False):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def uv_layout(size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(FBX, MESH + ".fbx"))
    ob = next(o for o in bpy.context.scene.objects if not o.name.startswith("UCX_"))
    me = ob.data
    uv = me.uv_layers["UVMap"].data
    im = Image.new("RGB", (size, size), (20, 20, 20))
    d = ImageDraw.Draw(im)
    for p in me.polygons:
        pts = [(uv[li].uv.x * size, (1 - uv[li].uv.y) * size) for li in p.loop_indices]
        d.polygon(pts, outline=(210, 210, 210))
    return im


def main():
    meta = json.load(open(os.path.join(FBX, META)))
    W, H = 3200, 2000
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    d.text((70, 40), TITLE, font=font(110, True), fill=INK)
    d.text((74, 170), "1650s", font=font(70, True), fill=RUST)
    hero = Image.open(os.path.join(PREV, PREFIX + "_Hero.jpg")).resize((1100, 1100), Image.LANCZOS)
    sheet.paste(hero, (60, 260))
    x = 1200
    for name in ("Front", "Back", "Side", "Top", "Bottom"):
        im = Image.open(os.path.join(PREV, "%s_%s.jpg" % (PREFIX, name))).resize((380, 380), Image.LANCZOS)
        if name in ("Front", "Back", "Side"):
            sheet.paste(im, (x, 260))
            d.text((x + 120, 650), name.upper(), font=font(36, True), fill=INK)
            x += 400
        else:
            d.text((1200 + (0 if name == "Top" else 400) + 120, 1110), name.upper(), font=font(36, True), fill=INK)
            sheet.paste(im, (1200 + (0 if name == "Top" else 400), 720))
    tx = 2440
    d.text((tx, 60), "GAME SCALE", font=font(44, True), fill=INK)
    L = round(meta.get("length_cm", 55))
    d.text((tx, 120), "%d cm overall (%d UE units)" % (L, L), font=font(32), fill=INK)
    d.text((tx, 200), "TRIANGLES", font=font(44, True), fill=INK)
    for i, lod in enumerate(("LOD0", "LOD1", "LOD2")):
        tgt = meta.get("targets", (1200, 600, 240))[i]
        d.text((tx, 260 + i * 46), "%s   %5d  (target %d)" % (lod, meta[lod]["tris"], tgt), font=font(32), fill=INK)
    d.text((tx, 420), "Collision: %d convex hulls (UCX)" % len(meta["collision"]), font=font(30), fill=INK)
    d.text((tx, 480), "TEXTURE ATLAS", font=font(44, True), fill=INK)
    d.text((tx, 540), "1024 x 1024, 1 material", font=font(32), fill=INK)
    maps = [("Base Color", Image.open(os.path.join(TEX, TEXP + "_BC.png")).convert("RGB")),
            ("Normal", Image.open(os.path.join(TEX, TEXP + "_N.png")).convert("RGB")),
            ("Packed ORM", Image.open(os.path.join(TEX, TEXP + "_ORM.png")).convert("RGB")),
            ("UV0 Layout", uv_layout(1024))]
    for i, (label, im) in enumerate(maps):
        mx, my = tx + (i % 2) * 370, 610 + (i // 2) * 420
        sheet.paste(im.resize((350, 350), Image.LANCZOS), (mx, my))
        d.text((mx + 70, my + 358), label, font=font(30, True), fill=INK)
    d.text((tx, 1470), "R: AO   G: Roughness   B: Metallic", font=font(28), fill=INK)
    d.text((tx, 1515), "UV0: atlas   /   UV1: lightmap", font=font(28), fill=INK)
    d.text((tx, 1560), "Normal: OpenGL (flip green in UE)", font=font(28), fill=INK)
    d.line((60, 1440, 2380, 1440), fill=RUST, width=3)
    d.text((70, 1470), "Rendered in Cycles from the exported game files (LOD0 mesh + the three 1024 maps).",
           font=font(30), fill=INK)
    d.text((70, 1515), NOTES[0],
           font=font(30), fill=INK)
    d.text((70, 1560), NOTES[1],
           font=font(30), fill=INK)
    sheet = sheet.crop((0, 0, W, 1640))
    sheet.save(os.path.join(PREV, PREFIX + "_Sheet.jpg"), quality=92)
    print("sheet written")


if __name__ == "__main__":
    main()
