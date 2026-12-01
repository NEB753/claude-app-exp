"""
Handling / drop sounds -> /Game/Audio/Impact (the names UFrontiersImpactAudioSubsystem loads). Full editor. build().
Source: SourceArt/Audio/Impact (gen_impacts.py, made in-project by modal synthesis; no third-party audio):
  Impact_Wood_01..03, Impact_Metal_01..03, Impact_Soft_01..02 -> SW_Impact_*. ADPCM, 3D: ATT_Impact (full volume to
  2 m, gone by 18 m) so a dropped cup is heard where it lands. /Game/Audio/Impact is in DirectoriesToAlwaysCook.
"""
import glob
import os

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT_DIR, "SourceArt", "Audio", "Impact")
DEST = "/Game/Audio/Impact"


def attenuation():
    path = DEST + "/ATT_Impact"
    att = EAL.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset("ATT_Impact", DEST, unreal.SoundAttenuation, None)
    s = att.get_editor_property("attenuation")
    s.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
    s.set_editor_property("attenuation_shape_extents", unreal.Vector(200.0, 0.0, 0.0))
    s.set_editor_property("falloff_distance", 1600.0)
    s.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)
    att.set_editor_property("attenuation", s)
    EAL.save_loaded_asset(att)
    return att


def build():
    if not EAL.does_directory_exist(DEST):
        EAL.make_directory(DEST)
    att = attenuation()
    tasks = []
    for f in sorted(glob.glob(os.path.join(SRC, "*.wav"))):
        t = unreal.AssetImportTask()
        t.filename = f
        t.destination_path = DEST
        t.destination_name = "SW_" + os.path.splitext(os.path.basename(f))[0]
        t.automated = True
        t.replace_existing = True
        t.save = True
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    done = []
    for t in tasks:
        p = "%s/%s" % (DEST, t.destination_name)
        s = EAL.load_asset(p) if EAL.does_asset_exist(p) else None
        if not s:
            unreal.log_warning("[import_impact_audio] FAILED " + t.filename)
            continue
        s.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.ADPCM)
        s.set_editor_property("attenuation_settings", att)
        EAL.save_loaded_asset(s)
        done.append(t.destination_name)
    unreal.log("[import_impact_audio] %d sounds: %s" % (len(done), ", ".join(done)))
    return len(done)
