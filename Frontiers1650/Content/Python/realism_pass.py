"""
Frontiers: 1650 - realism + performance pass on /Game/Maps/VerticalSlice (Roanoke Island). Full editor (texture import).

1. Leaves: re-import T_CoastLeaf_D (CC0 photo leaves, SourceArt/Trees/Tools/composite_leaf_atlas.py) and its new
   normal map T_CoastLeaf_N; leaf MI gets the normal, a slight albedo lift and a transmission-style emissive term
   (leaf colour x Transmission) added to M_Foliage_Master in place (children keep their parent).
   Tree meshes: recompute normals OFF on every LOD so the crown-bent normals from the generator survive.
2. Tree lighting: sun becomes Stationary (per-pixel sun on leaves, one 20 m dynamic shadow cascade, baked shadow
   maps beyond); all vegetation instances movable (no per-instance lightmaps, which made near leaves black);
   a hidden, opaque copy of the canopy shell bakes forest shade onto the ground.
3. Sky: M_Sky_Roanoke (blue gradient, pale horizon, warm sun glow + disc aligned to the sun), lighter height fog
   with warm directional inscatter, sky light lifted.
4. House: BP_SettlerHouse walls daub, sill/lintel timber, roof planks (clapboard), chimney rock.
5. Draw calls: shorter cull distances for ground cover/shrubs/trees, near tiles drawn to 700 m (SM_Isl_Far beyond),
   canopy shell fades in from 300 m to match the new tree cull.
Run: realism_pass.build()   (then run_build_lighting.build() to re-bake).
"""
import math
import os

import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
TREE_TEX = os.path.join(PROJECT_DIR, "SourceArt", "Trees", "Textures")

# name -> (cull start m, cull end m)
CULL = {"Fern": (22, 28), "MeadowGrass": (20, 25), "SeaOats": (30, 38), "Spartina": (30, 40), "Needlerush": (30, 40),
        "RedBay": (55, 70), "WaxMyrtle": (50, 65), "Yaupon": (45, 60), "RedCedar": (280, 320)}
TREE_CULL = (300, 340)
TILE_DRAW = 70000.0


def log(m):
    unreal.log("[realism_pass] " + m)


def import_tex(fname, dest, normal):
    t = unreal.AssetImportTask()
    t.filename = os.path.join(TREE_TEX, fname + ".png")
    t.destination_path = dest
    t.destination_name = fname
    t.automated = True
    t.replace_existing = True
    AT.import_asset_tasks([t])
    tex = EAL.load_asset(dest + "/" + fname)
    if normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", True)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    EAL.save_loaded_asset(tex)
    return tex


def leaves():
    import import_trees as it
    dest = it.DEST_TEX
    d = import_tex("T_CoastLeaf_D", dest, False)
    n = import_tex("T_CoastLeaf_N", dest, True)
    mi = EAL.load_asset(it.DEST_MAT + "/MI_Coast_Leaf")
    MEL.set_material_instance_texture_parameter_value(mi, "BaseColor", d)
    MEL.set_material_instance_texture_parameter_value(mi, "Normal", n)
    MEL.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(1.12, 1.12, 1.05, 1))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)

    # Transmission-style term on the shared master, edited in place.
    m = EAL.load_asset("/Game/Materials/Foliage/M_Foliage_Master")
    if not MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        base = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
        tr = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -300, -700)
        tr.set_editor_property("parameter_name", "Transmission")
        tr.set_editor_property("default_value", 0.0)
        tr.set_editor_property("group", "Surface")
        mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -100, -650)
        MEL.connect_material_expressions(base, "", mul, "A")
        MEL.connect_material_expressions(tr, "", mul, "B")
        MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.recompile_material(m)
        EAL.save_loaded_asset(m)
        log("M_Foliage_Master: added Transmission emissive term")
    leaf_base = EAL.load_asset("/Game/Materials/Foliage/MI_Leaf_Base")
    MEL.set_material_instance_scalar_parameter_value(leaf_base, "Transmission", 0.18)
    MEL.update_material_instance(leaf_base)
    EAL.save_loaded_asset(leaf_base)

    fixed = 0
    for sp in it.SPECIES_COAST:
        mesh = EAL.load_asset("%s/%s/SM_%s" % (it.DEST_COAST, sp, sp))
        if not mesh:
            continue
        for i in range(sm_sub.get_lod_count(mesh)):
            bs = sm_sub.get_lod_build_settings(mesh, i)
            if bs.get_editor_property("recompute_normals"):
                bs.set_editor_property("recompute_normals", False)
                sm_sub.set_lod_build_settings(mesh, i, bs)
                fixed += 1
        EAL.save_loaded_asset(mesh)
    log("leaves: photo atlas + normal imported; recompute-normals turned off on %d tree LODs" % fixed)


def sky_material(sun_dir):
    path = "/Game/Materials/Sky/M_Sky_Roanoke"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = AT.create_asset("M_Sky_Roanoke", "/Game/Materials/Sky", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    c = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -400, 0)
    c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("description", "Sky")
    c.set_editor_property("code", """
float3 d = normalize(N);
float h = saturate(d.z);
float3 sky = lerp(Horizon, Zenith, pow(h, 0.42));
sky = lerp(Ground, sky, saturate(d.z * 8.0 + 1.0));            // below the horizon: hazy ground colour
float s = saturate(dot(d, normalize(SunDir)));
sky += SunGlow * pow(s, 8.0) * 0.35 + SunGlow * pow(s, 64.0) * 0.6; // warm glow around the sun
sky += SunDisc * smoothstep(0.99955, 0.9998, s);               // ~1.5 degree disc
return sky;
""")
    ins = []
    for nme in ("N", "Horizon", "Zenith", "Ground", "SunDir", "SunGlow", "SunDisc"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nme)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    n = MEL.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -700, -200)
    MEL.connect_material_expressions(n, "", c, "N")
    y = -100
    for nme, col in (("Horizon", (0.66, 0.74, 0.84)), ("Zenith", (0.13, 0.30, 0.66)), ("Ground", (0.55, 0.58, 0.60)),
                     ("SunGlow", (1.0, 0.78, 0.52)), ("SunDisc", (6.0, 5.4, 4.6))):
        v = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -700, y)
        v.set_editor_property("parameter_name", nme)
        v.set_editor_property("default_value", unreal.LinearColor(col[0], col[1], col[2], 1))
        MEL.connect_material_expressions(v, "", c, nme)
        y += 100
    sd = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -700, y)
    sd.set_editor_property("parameter_name", "SunDir")
    sd.set_editor_property("default_value", unreal.LinearColor(sun_dir.x, sun_dir.y, sun_dir.z, 0))
    MEL.connect_material_expressions(sd, "", c, "SunDir")
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def sky_and_light():
    sun = sky = fog = dome = None
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl == "Sun_Static":
            sun = a
        elif lbl == "SkyLight_Static":
            sky = a
        elif lbl == "Fog":
            fog = a
        elif lbl == "SkyDome":
            dome = a
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.STATIONARY)
    lc.set_editor_property("dynamic_shadow_distance_stationary_light", 2000.0)
    lc.set_editor_property("dynamic_shadow_cascades", 1)
    lc.set_editor_property("intensity", 6.5)
    to_sun = sun.get_actor_forward_vector() * -1.0
    m = sky_material(to_sun)
    dome.static_mesh_component.set_material(0, m)
    sc = sky.get_component_by_class(unreal.SkyLightComponent)
    sc.set_editor_property("intensity", 1.25)
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.0022)
    fc.set_editor_property("fog_height_falloff", 0.12)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.40, 0.50, 0.66, 1))
    fc.set_editor_property("directional_inscattering_luminance", unreal.LinearColor(0.55, 0.42, 0.28, 1))
    fc.set_editor_property("directional_inscattering_exponent", 6.0)
    fc.set_editor_property("start_distance", 2500.0)
    log("sun stationary (20 m CSM, 1 cascade, intensity 6.5); sky M_Sky_Roanoke; fog 0.0022; sky light 1.25")


def vegetation_and_canopy():
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.FrontiersInstanceField):
            a.set_editor_property("static_shadow_radius", 0.0)  # everything movable, VLM/dynamic lit
            sets = a.get_editor_property("sets")
            for s in sets:
                nm = str(s.get_editor_property("name"))
                cs, ce = CULL.get(nm, TREE_CULL if s.get_editor_property("collision") else (s.get_editor_property("cull_start") / 100.0, s.get_editor_property("cull_end") / 100.0))
                s.set_editor_property("cull_start", cs * 100.0)
                s.set_editor_property("cull_end", ce * 100.0)
                s.set_editor_property("cast_shadow", False)
            a.set_editor_property("sets", sets)
            log("vegetation rebuilt: %d instances, all movable, no foliage shadows" % a.rebuild())
        elif isinstance(a, unreal.StaticMeshActor):
            lbl = a.get_actor_label()
            if lbl.startswith("SM_Isl_") and lbl != "SM_Isl_Far":
                a.static_mesh_component.set_editor_property("ld_max_draw_distance", TILE_DRAW)
            elif lbl == "Canopy_ShadowProxy":
                actor_sub.destroy_actor(a)
    canopy = EAL.load_asset("/Game/Art/Island/SM_Canopy")
    proxy = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    proxy.set_actor_label("Canopy_ShadowProxy")
    c = proxy.static_mesh_component
    c.set_static_mesh(canopy)
    c.set_mobility(unreal.ComponentMobility.STATIC)
    c.set_material(0, EAL.load_asset("/Engine/EngineMaterials/DefaultMaterial"))  # opaque: the far material dithers away
    c.set_visibility(False)
    c.set_editor_property("cast_hidden_shadow", True)
    c.set_editor_property("cast_shadow", True)
    c.set_editor_property("override_light_map_res", True)
    c.set_editor_property("overridden_light_map_res", 4)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    proxy.set_folder_path("Island")
    mi = EAL.load_asset("/Game/Materials/Island/MI_Canopy_Far")
    MEL.set_material_instance_scalar_parameter_value(mi, "FadeStart", 30000.0)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    log("tiles drawn to %.0f m; canopy shadow proxy added; far canopy fades in from 300 m" % (TILE_DRAW / 100))


def house():
    bp = EAL.load_asset("/Game/Blueprints/World/BP_SettlerHouse")
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    mats = {k: EAL.load_asset("/Game/Materials/Props/MI_Prop_" + k) for k in ("Daub", "Bark", "Planks", "Rock")}
    n = 0
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)
        obj = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        if not isinstance(obj, unreal.StaticMeshComponent):
            continue
        nm = obj.get_name()
        if "Roof" in nm:
            mi = mats["Planks"]      # riven clapboard roof
        elif "Chimney" in nm:
            mi = mats["Rock"]
        elif any(k in nm for k in ("Sill", "Lintel", "Gable")):
            mi = mats["Bark"]        # hewn timber
        else:
            mi = mats["Daub"]        # wattle-and-daub panels
        obj.set_material(0, mi)
        n += 1
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    door = EAL.load_asset("/Game/Blueprints/Interaction/BP_Door")
    log("BP_SettlerHouse: %d parts textured (daub walls, timber, plank roof, stone chimney)" % n)


def build():
    if not les.load_level("/Game/Maps/VerticalSlice"):
        raise RuntimeError("could not open VerticalSlice")
    leaves()
    sky_and_light()
    vegetation_and_canopy()
    house()
    les.save_current_level()
    log("saved")
