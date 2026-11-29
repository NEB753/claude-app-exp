"""Re-import the 4K coastal leaf atlas (cloud e3d317a) with reimport_leaf_atlas.build() and log what landed:
size, LOD group, sRGB, flip green, compression, and which leaf MIs reference the textures. Full editor. build()."""
import unreal

EAL = unreal.EditorAssetLibrary


def log(m):
    unreal.log("[leaf4k] " + m)


def build():
    import reimport_leaf_atlas
    reimport_leaf_atlas.build()
    import import_trees as it
    for n in ("T_CoastLeaf_D", "T_CoastLeaf_N"):
        t = EAL.load_asset("%s/%s" % (it.DEST_TEX, n))
        log("%s %dx%d group=%s srgb=%s flip_green=%s compression=%s" % (
            n, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("lod_group"),
            t.get_editor_property("srgb"), t.get_editor_property("flip_green_channel"),
            t.get_editor_property("compression_settings")))
    for p in EAL.list_assets(it.DEST_MAT, recursive=False, include_folder=False):
        if "MI_Coast_Leaf" not in p:
            continue
        mi = EAL.load_asset(p)
        if not isinstance(mi, unreal.MaterialInstanceConstant):
            continue
        tex = [str(v.get_editor_property("parameter_value").get_name()) for v in mi.get_editor_property("texture_parameter_values")
               if v.get_editor_property("parameter_value")]
        par = mi.get_editor_property("parent")
        log("%s parent=%s textures=%s" % (mi.get_name(), par.get_name() if par else None, tex))
