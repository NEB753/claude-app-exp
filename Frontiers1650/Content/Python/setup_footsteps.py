"""
Footstep recordings -> BP_FrontiersVRCharacter's Footsteps component (UFrontiersFootstepComponent). Full editor. build().

Source layout (CC0 / CC-BY recordings, each listed in ASSET_ATTRIBUTION.md):
  SourceArt/Audio/Footsteps/<Surface>/<anything>.wav     Surface = Dirt, Leaves, Grass, Sand, Mud, Water, Wood, Stone, Shell
  Files whose name contains "run" go to the Run list, the rest to Walk. 4+ variations per surface sound best.
Imports to /Game/Audio/Footsteps/<Surface>/SW_Step_<Surface>_<n> (ADPCM: Bink isn't enabled in this project),
makes one shared attenuation (ATT_Footstep: 2-18 m, so the player hears their own steps and nobody else's matter),
and fills the component's Sounds map. Surfaces with no files fall back to Dirt at runtime.

Also writes Physical Materials PM_<Surface> (/Game/Materials/Physical) with the matching surface type, for floors,
the wharf, hearths and logs; assign them on materials as needed (the island terrain doesn't need one: the surface map
covers it).
"""
import os

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT_DIR, "SourceArt", "Audio", "Footsteps")
DEST = "/Game/Audio/Footsteps"
PAWN = "/Game/Blueprints/Core/BP_FrontiersVRCharacter"
SURFACES = ["Dirt", "Leaves", "Grass", "Sand", "Mud", "Water", "Wood", "Stone", "Shell"]
# per-surface loudness trims (recordings differ; wading and shells are naturally loud)
VOLUME = {"Water": 0.8, "Shell": 0.85, "Leaves": 0.9}


def log(m):
    unreal.log("[setup_footsteps] " + m)


def ensure_dir(p):
    if not EAL.does_directory_exist(p):
        EAL.make_directory(p)


def import_surface(surface):
    folder = os.path.join(SRC, surface)
    if not os.path.isdir(folder):
        return [], []
    files = sorted(f for f in os.listdir(folder) if os.path.splitext(f)[1].lower() in (".wav", ".ogg", ".flac"))
    dest = "%s/%s" % (DEST, surface)
    ensure_dir(dest)
    tasks = []
    for i, f in enumerate(files):
        t = unreal.AssetImportTask()
        t.filename = os.path.join(folder, f)
        t.destination_path = dest
        t.destination_name = "SW_Step_%s_%s%02d" % (surface, "Run" if "run" in f.lower() else "", i + 1)
        t.automated = True
        t.replace_existing = True
        t.save = True
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    walk, run = [], []
    for t in tasks:
        path = "%s/%s" % (dest, t.destination_name)
        s = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
        if not s:
            log("FAILED " + t.filename)
            continue
        s.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.ADPCM)
        EAL.save_loaded_asset(s)
        (run if "Run" in t.destination_name else walk).append(s)
    return walk, run


def attenuation():
    path = DEST + "/ATT_Footstep"
    ensure_dir(DEST)
    att = EAL.load_asset(path) if EAL.does_asset_exist(path) else \
        AT.create_asset("ATT_Footstep", DEST, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    s = att.get_editor_property("attenuation")
    s.set_editor_property("falloff_distance", 1600.0)
    try:
        s.set_editor_property("attenuation_shape_extents", unreal.Vector(200.0, 0.0, 0.0))
    except Exception:  # noqa: BLE001
        pass
    s.set_editor_property("spatialize", True)
    att.set_editor_property("attenuation", s)
    EAL.save_loaded_asset(att)
    return att


def physical_materials():
    folder = "/Game/Materials/Physical"
    ensure_dir(folder)
    for i, name in enumerate(SURFACES):
        path = "%s/PM_%s" % (folder, name)
        pm = EAL.load_asset(path) if EAL.does_asset_exist(path) else \
            AT.create_asset("PM_" + name, folder, unreal.PhysicalMaterial, unreal.PhysicalMaterialFactoryNew())
        pm.set_editor_property("surface_type", getattr(unreal.PhysicalSurface, "SURFACE_TYPE%d" % (i + 1)))
        EAL.save_loaded_asset(pm)
    log("physical materials PM_<Surface> in " + folder)


def component_template(bp, name):
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)
        if str(unreal.SubobjectDataBlueprintFunctionLibrary.get_variable_name(data)) == name:
            return unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
    return None


def build():
    physical_materials()
    att = attenuation()
    sounds = unreal.Map(unreal.FrontiersSurface, unreal.FrontiersFootstepSounds)
    summary = []
    for i, surface in enumerate(SURFACES):
        walk, run = import_surface(surface)
        if not walk and not run:
            continue
        entry = unreal.FrontiersFootstepSounds()
        entry.set_editor_property("walk", walk or run)
        entry.set_editor_property("run", run)
        entry.set_editor_property("volume", VOLUME.get(surface, 1.0))
        sounds[getattr(unreal.FrontiersSurface, surface.upper())] = entry
        summary.append("%s %d+%d" % (surface, len(walk), len(run)))
    if not summary:
        unreal.log_warning("[setup_footsteps] no recordings under " + SRC)
        return
    bp = EAL.load_asset(PAWN)
    comp = component_template(bp, "Footsteps")
    if not comp:
        unreal.log_warning("[setup_footsteps] BP has no Footsteps component (compile the 0.3.15 C++ first)")
        return
    comp.set_editor_property("sounds", sounds)
    comp.set_editor_property("attenuation", att)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("BP_FrontiersVRCharacter footsteps: " + ", ".join(summary))
