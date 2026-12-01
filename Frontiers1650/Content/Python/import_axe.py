"""
Import the cloud-made hand tools (SourceArt/Props/Tools/gen_axe.py, neb's 2026-12-01 sheets) and put each on its melee
Blueprint (AMeleeTool children):

  tool      mesh                       LOD0/1/2 tris     hulls  Blueprint
  hatchet   SM_Tool_RoanokeAxe (55 cm)  1196 / 560 / 208  2      BP_Hatchet (existing)
  felling   SM_Tool_FellingAxe (85 cm)  1392 / 700 / 280  2      BP_FellingAxe (created if missing)
  pickaxe   SM_Tool_Pickaxe (80 cm)     1196 / 584 / 240  3      BP_Pickaxe (created if missing; "Axe" tag removed so
                                                                 it does not fell trees)

Per tool, in /Game/Art/Props/Tools: the mesh with LOD1/LOD2 and its UCX hulls (UV1 lightmap, no generated UVs),
T_<Tool>_BC (sRGB) / _N (OpenGL: flip green) / _ORM (linear masks), and M_<Tool> (BaseColor, Normal, ORM: R AO,
G roughness, B metallic). On the Blueprint: Haft = the tool at scale 1 (one mesh, one material), HeadMesh hidden,
HeadZone moved onto the bit / pick point (from FBX/<tool>_meta.json).

Frame: haft along +Z, bit (or pick point) toward +Y, origin at the middle of the length: AMeleeTool's frame.
Editor:  py import_axe.py            (all three)   or   import import_axe; import_axe.build(["pickaxe"])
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
BPDIR = "/Game/Blueprints/Weapons"

# tool -> mesh, texture prefix, meta, Blueprint, keep the "Axe" tag (fells trees)
TOOLS = {
    "hatchet": ("SM_Tool_RoanokeAxe", "T_RoanokeAxe", "axe_meta.json", "BP_Hatchet", True),
    "felling": ("SM_Tool_FellingAxe", "T_FellingAxe", "felling_meta.json", "BP_FellingAxe", True),
    "pickaxe": ("SM_Tool_Pickaxe", "T_Pickaxe", "pickaxe_meta.json", "BP_Pickaxe", False),
}


def log(m):
    unreal.log("[import_axe] " + m)


def warn(m):
    unreal.log_warning("[import_axe] " + m)


def material(tex_prefix):
    tex = os.path.join(SRC, "Textures")
    bc = it.import_texture(os.path.join(tex, tex_prefix + "_BC.png"), DEST, srgb=True)
    n = it.import_texture(os.path.join(tex, tex_prefix + "_N.png"), DEST, normal=True)
    orm = it.import_texture(os.path.join(tex, tex_prefix + "_ORM.png"), DEST, srgb=False)
    if orm:
        orm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        EAL.save_loaded_asset(orm)
    mname = "M_" + tex_prefix[2:]
    path = DEST + "/" + mname
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = AT.create_asset(mname, DEST, unreal.Material, unreal.MaterialFactoryNew())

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


def import_mesh(name, mat, want_hulls):
    fbx = os.path.join(SRC, "FBX")
    AT.import_asset_tasks([it.fbx_task(os.path.join(fbx, name + ".fbx"), DEST, name)])
    mesh = EAL.load_asset(DEST + "/" + name)
    if not mesh:
        warn("import failed: " + name)
        return None
    for lod in (1, 2):
        if sm_sub.import_lod(mesh, lod, os.path.join(fbx, "%s_LOD%d.fbx" % (name, lod))) < 0:
            warn("%s: LOD%d import failed" % (name, lod))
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
        warn("%s: no UCX hulls came in; adding a box" % name)
        sm_sub.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
    EAL.save_loaded_asset(mesh)
    log("%s: %d LODs, LOD0 %d verts, %d UV channels (want 2), %d convex hulls (want %d)" % (
        name, sm_sub.get_lod_count(mesh), sm_sub.get_number_verts(mesh, 0), sm_sub.get_num_uv_channels(mesh, 0),
        hulls, want_hulls))
    return mesh


def put_on_blueprint(bp_name, mesh, mat, meta, keep_axe_tag):
    path = BPDIR + "/" + bp_name
    if not EAL.does_asset_exist(path):
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.MeleeTool)
        AT.create_asset(bp_name, BPDIR, unreal.Blueprint, f)
        log("created " + path)
    bp = EAL.load_asset(path)
    if not bp:
        warn("no " + path)
        return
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
    grip = comps.get("Grip")
    if grip and "grip_ue" in meta:
        g = meta["grip_ue"]
        grip.set_editor_property("relative_location", unreal.Vector(g[0], g[1], g[2]))
    cdo = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))
    if not keep_axe_tag:
        cdo.set_editor_property("tags", [t for t in cdo.get_editor_property("tags") if str(t) != "Axe"])
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("%s now uses %s (head zone on the bit, grip at Z %.1f)" % (bp_name, mesh.get_name(), meta["grip_ue"][2]))


def build(tools=None):
    out = {}
    for tool in tools or list(TOOLS):
        name, tex, meta_file, bp_name, keep_tag = TOOLS[tool]
        meta_path = os.path.join(SRC, "FBX", meta_file)
        if not os.path.exists(meta_path):
            warn("missing " + meta_path)
            continue
        meta = json.load(open(meta_path))
        mat = material(tex)
        mesh = import_mesh(name, mat, len(meta.get("collision", [])))
        if mesh:
            put_on_blueprint(bp_name, mesh, mat, meta, keep_tag)
            out[tool] = mesh
    return out


if __name__ == "__main__":
    build()
