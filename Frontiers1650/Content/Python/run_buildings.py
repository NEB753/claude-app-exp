"""
Author M_Buildings_Trim (the parent the building importer expects), then run import_buildings.main() with the island
map open (it appends the deadfall sets to Island_Vegetation). Full editor. build().
M_Buildings_Trim: opaque, Fully Rough (neb: everything matte), BaseColor = "BaseColor".rgb, Normal = "Normal".
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
PATH = "/Game/Materials/Buildings/M_Buildings_Trim"


def trim_material():
    if EAL.does_asset_exist(PATH):
        return EAL.load_asset(PATH)
    if not EAL.does_directory_exist("/Game/Materials/Buildings"):
        EAL.make_directory("/Game/Materials/Buildings")
    m = AT.create_asset("M_Buildings_Trim", "/Game/Materials/Buildings", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("fully_rough", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)  # deadfall HISMs use it
    d = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, -100)
    d.set_editor_property("parameter_name", "BaseColor")
    d.set_editor_property("texture", EAL.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    n = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, 200)
    n.set_editor_property("parameter_name", "Normal")
    n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    n.set_editor_property("texture", EAL.load_asset("/Engine/EngineMaterials/DefaultNormal"))
    MEL.connect_material_property(d, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    unreal.log("[run_buildings] M_Buildings_Trim created (opaque, fully rough)")
    return m


def build():
    trim_material()
    les.load_level("/Game/Maps/VerticalSlice")
    import import_buildings
    import_buildings.main()
    les.save_current_level()
    unreal.log("[run_buildings] saved")
