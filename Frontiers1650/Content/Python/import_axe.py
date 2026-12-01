"""
Import the Roanoke axe (SourceArt/Props/Tools/gen_axe.py, neb's 2026-12-01 sheet) and put it on BP_Hatchet.

  /Game/Art/Props/Tools/SM_Tool_RoanokeAxe      LOD0 1196 / LOD1 560 / LOD2 208 tris, 2 UCX hulls, UV1 lightmap
  /Game/Art/Props/Tools/T_RoanokeAxe_BC|N|ORM    1024 maps (N is OpenGL: flip green on import; ORM linear)
  /Game/Art/Props/Tools/M_RoanokeAxe            BaseColor, Normal, ORM (R AO, G roughness, B metallic)
  BP_Hatchet: Haft = the axe at scale 1 (one mesh, one material), HeadMesh hidden, HeadZone moved onto the new bit.

Frame: haft along +Z, bit toward +Y, origin at the middle of the 55 cm, so it drops straight into AMeleeTool.
Editor:  py import_axe.py     (or import import_axe; import_axe.build())
"""
import json
import os

import unreal

import import_trees as it

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT_DIR, "SourceArt", "Props")
DEST = "/Game/Art/Props/Tools"
NAME = "SM_Tool_RoanokeAxe"
BP = "/Game/Blueprints/Weapons/BP_Hatchet"


def log(m):
    unreal.log("[import_axe] " + m)


def warn(m):
    unreal.log_warning("[import_axe] " + m)


def material():
    tex = os.path.join(SRC, "Textures")
    bc = it.import_texture(os.path.join(tex, "T_RoanokeAxe_BC.png"), DEST, srgb=True)
    n = it.import_texture(os.path.join(tex, "T_RoanokeAxe_N.png"), DEST, normal=True)
    orm = it.import_texture(os.path.join(tex, "T_RoanokeAxe_ORM.png"), DEST, srgb=False)
    if orm:
        orm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        EAL.save_loaded_asset(orm)
    path = DEST + "/M_RoanokeAxe"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = AT.create_asset("M_RoanokeAxe", DEST, unreal.Material, unreal.MaterialFactoryNew())

    def sample(name, t, x, y, kind):
        s = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
        s.set_editor_property("parameter_name", name)
        s.set_editor_property("sampler_type", kind)
        if t:
            s.set_editor_property("texture", t)
        return s
    s_bc = sample("BaseColor", bc, -600, -200, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_n = sample("Normal", n, -600, 100, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    s_orm = sample("ORM", orm, -600, 400, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    MEL.connect_material_property(s_bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(s_n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(s_orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(s_orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(s_orm, "B", unreal.MaterialProperty.MP_METALLIC)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def import_mesh(mat):
    fbx = os.path.join(SRC, "FBX")
    AT.import_asset_tasks([it.fbx_task(os.path.join(fbx, NAME + ".fbx"), DEST, NAME)])
    mesh = EAL.load_asset(DEST + "/" + NAME)
    if not mesh:
        warn("import failed")
        return None
    for lod in (1, 2):
        if sm_sub.import_lod(mesh, lod, os.path.join(fbx, "%s_LOD%d.fbx" % (NAME, lod))) < 0:
            warn("LOD%d import failed" % lod)
    for lod in range(sm_sub.get_lod_count(mesh)):
        bs = sm_sub.get_lod_build_settings(mesh, lod)
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("recompute_normals", False)
        bs.set_editor_property("recompute_tangents", True)
        bs.set_editor_property("use_mikk_t_space", True)
        bs.set_editor_property("use_full_precision_u_vs", True)
        sm_sub.set_lod_build_settings(mesh, lod, bs)
    try:
        sm_sub.set_lod_screen_sizes(mesh, [1.0, 0.12, 0.04])
    except Exception as e:  # noqa: BLE001
        warn("LOD screen sizes left automatic (%s)" % e)
    mesh.set_editor_property("light_map_coordinate_index", 1)
    mesh.set_editor_property("light_map_resolution", 64)
    mesh.set_material(0, mat)
    hulls = sm_sub.get_convex_collision_count(mesh)
    if hulls == 0:
        warn("no UCX hulls came in; adding a box")
        sm_sub.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
    EAL.save_loaded_asset(mesh)
    log("%s: %d LODs, LOD0 %d verts, %d UV channels (want 2), %d convex hulls (want 2)" % (
        NAME, sm_sub.get_lod_count(mesh), sm_sub.get_number_verts(mesh, 0), sm_sub.get_num_uv_channels(mesh, 0), hulls))
    return mesh


def put_on_hatchet(mesh, mat):
    bp = EAL.load_asset(BP)
    if not bp:
        warn("no " + BP)
        return
    meta = json.load(open(os.path.join(SRC, "FBX", "axe_meta.json")))
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    comps = {}
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        d = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(d)
        if o:
            comps[str(unreal.SubobjectDataBlueprintFunctionLibrary.get_variable_name(d))] = o
    haft, head, zone = comps.get("Haft"), comps.get("HeadMesh"), comps.get("HeadZone")
    if haft:
        haft.set_editor_property("static_mesh", mesh)
        haft.set_editor_property("relative_location", unreal.Vector(0, 0, 0))
        haft.set_editor_property("relative_scale3d", unreal.Vector(1, 1, 1))
        haft.set_material(0, mat)
    if head:
        head.set_editor_property("visible", False)
        head.set_editor_property("hidden_in_game", True)
    if zone:
        e = meta["edge_centre_ue"]
        zone.set_editor_property("relative_location", unreal.Vector(0.0, e[1] - 4.0, e[2]))
        zone.set_box_extent(unreal.Vector(2.5, 5.0, 6.5))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("BP_Hatchet now uses %s (head zone on the bit)" % NAME)


def build():
    mat = material()
    mesh = import_mesh(mat)
    if mesh:
        put_on_hatchet(mesh, mat)
    return mesh


if __name__ == "__main__":
    build()
