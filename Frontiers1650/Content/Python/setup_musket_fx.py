"""
Musket loading FX (neb 2026-11-30: "unscrew the cap ... particles for the gunpowder falling in ... animations filling it
up"). Full editor. build(). Run before compiling the C++ that loads it (or the loader falls back to tinted shapes).

M_PowderGrain (/Game/Frontiers/FX, always cooked): near-black, fully rough, used by UPowderStreamComponent's falling
grains and the pan's priming heap (AFrontiersFirearm::PanPowderMesh). Also imports the split charger art
(SM_Kit_ApostleBody + SM_Kit_ApostleCap from SourceArt/Weapons/FBX) so the cap can slide up its cords.
"""
import unreal

PATH = "/Game/Frontiers/FX"


def log(m):
    unreal.log("[setup_musket_fx] " + m)


def grain_material():
    eal = unreal.EditorAssetLibrary
    full = PATH + "/M_PowderGrain"
    if eal.does_asset_exist(full):
        return unreal.load_asset(full)
    if not eal.does_directory_exist(PATH):
        eal.make_directory(PATH)
    at = unreal.AssetToolsHelpers.get_asset_tools()
    m = at.create_asset("M_PowderGrain", PATH, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    col = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
    col.set_editor_property("constant", unreal.LinearColor(0.028, 0.026, 0.024, 1.0))
    rough = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 200)
    rough.set_editor_property("r", 1.0)
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    # instanced grains use this too
    m.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    log("made " + full)
    return m


def build():
    grain_material()
    import import_guns as g
    g.import_meshes(g.material(), names=["SM_Kit_ApostleBody", "SM_Kit_ApostleCap"])
    for n in ("SM_Kit_ApostleBody", "SM_Kit_ApostleCap"):
        log("%s: %s" % (n, "ok" if unreal.EditorAssetLibrary.does_asset_exist("/Game/Art/Weapons/" + n) else "MISSING"))
