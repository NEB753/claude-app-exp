"""
Import the island ambience recordings (SourceArt/Audio/Ambience, made by SourceArt/Audio/fetch_ambience.py) into
/Game/Audio/Ambience under their asset names, then run setup_ambience.main() on VerticalSlice and save.
Full editor. build().
"""
import os

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT_DIR, "SourceArt", "Audio", "Ambience")
DEST = "/Game/Audio/Ambience"


def log(m):
    unreal.log("[import_ambience] " + m)


def build():
    tasks = []
    for f in sorted(os.listdir(SRC)):
        name, ext = os.path.splitext(f)
        if ext.lower() not in (".wav", ".ogg", ".flac"):
            continue
        t = unreal.AssetImportTask()
        t.filename = os.path.join(SRC, f)
        t.destination_path = DEST
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        t.save = True
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    for t in tasks:
        path = "%s/%s" % (DEST, t.destination_name)
        s = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
        if not s:
            log("FAILED " + t.filename)
            continue
        if t.destination_name.startswith("A_"):
            s.set_editor_property("looping", True)
        # Bink Audio's decoder isn't enabled in this project (import ensure: "Decoder for AudioFormat 'BINKA' not
        # found"); ADPCM decodes everywhere (PC and Quest) and is cheap on the CPU.
        s.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.ADPCM)
        EAL.save_loaded_asset(s)
        log("%s: %.1f s%s" % (t.destination_name, s.get_editor_property("duration"),
                              " (loop)" if t.destination_name.startswith("A_") else ""))
    les.load_level("/Game/Maps/VerticalSlice")
    import setup_ambience
    setup_ambience.main()
    les.save_current_level()
    log("level saved")
