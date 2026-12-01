"""
Assets for the period menu (UFrontiersMenuWidget, 0.3.22). Full editor. build(). Re-runnable.

  SourceArt/UI/Fonts/IMFeENrm28P.ttf, IMFeENit28P.ttf  IM FELL English Roman / Italic (Igino Marini, SIL OFL 1.1),
      digital revivals of the Fell types cut for Oxford in the 1670s: the closest free face to English printing of
      the period. -> /Game/UI/Fonts/<FontFace> + /Game/UI/Fonts/Font_Fell (runtime UFont, typefaces Regular, Italic)
  SourceArt/UI/Paper/paper.(png|jpg)   a CC0 laid/rag paper photo (ambientCG or Poly Haven), shown as the menu leaf
      -> /Game/UI/T_Paper (UI texture group, no mips, UserInterface2D compression)
  SourceArt/Audio/UI/page, click, hover (.wav/.ogg/.flac)  CC0 recordings: a stiff paper leaf turned, a soft wooden
      knock or quill tap, a faint paper brush -> /Game/Audio/UI/SW_UI_Page, SW_UI_Click, SW_UI_Hover

Missing files are skipped; the widget falls back to flat colours / the default font / silence.
"""
import glob
import os

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT, "SourceArt")


def log(m):
    unreal.log("[setup_ui] " + m)


def import_file(path, dest, name):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", path)
    t.set_editor_property("destination_path", dest)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    AT.import_asset_tasks([t])
    p = "%s/%s" % (dest, name)
    return EAL.load_asset(p) if EAL.does_asset_exist(p) else None


def fonts():
    faces = {}
    for typeface, fname in (("Regular", "IMFeENrm28P.ttf"), ("Italic", "IMFeENit28P.ttf")):
        f = os.path.join(SRC, "UI", "Fonts", fname)
        if not os.path.exists(f):
            log("missing %s" % f)
            continue
        face = import_file(f, "/Game/UI/Fonts", "FF_Fell_" + typeface)
        if face:
            faces[typeface] = face
    if not faces:
        return
    if not hasattr(unreal, "FontData"):
        # 5.7's Python has no FontData / TypefaceEntry, so the UFont can't be filled here; UFrontiersMenuWidget builds
        # the composite font from FF_Fell_Regular / FF_Fell_Italic at runtime instead.
        log("font faces imported: %s; composite font built at runtime by the menu widget" % ", ".join(faces))
        return
    path = "/Game/UI/Fonts/Font_Fell"
    font = EAL.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(
        "Font_Fell", "/Game/UI/Fonts", unreal.Font, unreal.FontFactory())
    font.set_editor_property("font_cache_type", unreal.FontCacheType.RUNTIME)
    entries = []
    for typeface, face in faces.items():
        fd = unreal.FontData()
        fd.set_editor_property("font_face_asset", face)
        e = unreal.TypefaceEntry()
        e.set_editor_property("name", typeface)
        e.set_editor_property("font", fd)
        entries.append(e)
    comp = font.get_editor_property("composite_font")
    tf = comp.get_editor_property("default_typeface")
    tf.set_editor_property("fonts", entries)
    comp.set_editor_property("default_typeface", tf)
    font.set_editor_property("composite_font", comp)
    EAL.save_loaded_asset(font)
    log("Font_Fell: %s" % ", ".join(faces))


def paper():
    files = sorted(glob.glob(os.path.join(SRC, "UI", "Paper", "paper.*")))
    if not files:
        log("no SourceArt/UI/Paper/paper.* yet")
        return
    tex = import_file(files[0], "/Game/UI", "T_Paper")
    if not tex:
        return
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("max_texture_size", 2048)
    EAL.save_loaded_asset(tex)
    log("T_Paper from %s" % os.path.basename(files[0]))


# Quiet by design: the menu should whisper. The OGG sources can't be re-levelled here (no decoder on the PC), so the
# loudness is set on the SoundWave instead of normalising the samples.
UI_VOLUME = {"page": 0.4, "click": 0.35, "hover": 0.15}


def sounds():
    for src, name in (("page", "SW_UI_Page"), ("click", "SW_UI_Click"), ("hover", "SW_UI_Hover")):
        found = [os.path.join(SRC, "Audio", "UI", src + ext) for ext in (".wav", ".ogg", ".flac")]
        found = [f for f in found if os.path.exists(f)]
        if not found:
            log("missing %s.(wav|ogg|flac)" % os.path.join(SRC, "Audio", "UI", src))
            continue
        sw = import_file(found[0], "/Game/Audio/UI", name)
        if sw:
            try:
                sw.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.ADPCM)
            except Exception:  # noqa: BLE001
                pass
            sw.set_editor_property("volume", UI_VOLUME[src])
            EAL.save_loaded_asset(sw)
            log("%s imported from %s (volume %.2f, %.2f s)" % (name, os.path.basename(found[0]), UI_VOLUME[src], sw.get_editor_property("duration")))


def build():
    fonts()
    paper()
    sounds()
    log("done")
