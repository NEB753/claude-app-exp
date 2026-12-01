"""
Tree-chopping sounds -> /Game/Audio/Chop (the names setup_chopping.py looks for). Full editor. build().
Source: SourceArt/Audio/Chop (fetch_footsteps_chop.py; CC0 / CC BY, listed in ASSET_ATTRIBUTION.md):
  Chop_01..08 -> SW_Chop_01..08, Lop -> SW_Lop, TreeCreak -> SW_TreeCreak, TreeFall -> SW_TreeFall,
  TreeImpact -> SW_TreeImpact. ADPCM (Bink isn't enabled in this project). Run setup_chopping.build() afterwards.
"""
import glob
import os

import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJECT_DIR, "SourceArt", "Audio", "Chop")
DEST = "/Game/Audio/Chop"


def build():
    if not EAL.does_directory_exist(DEST):
        EAL.make_directory(DEST)
    tasks = []
    for f in sorted(glob.glob(os.path.join(SRC, "*.*"))):
        if os.path.splitext(f)[1].lower() not in (".wav", ".ogg", ".flac"):
            continue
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
            unreal.log_warning("[import_chop_audio] FAILED " + t.filename)
            continue
        s.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.ADPCM)
        EAL.save_loaded_asset(s)
        done.append("%s %.2fs" % (t.destination_name, s.get_editor_property("duration")))
    unreal.log("[import_chop_audio] %d sounds: %s" % (len(done), ", ".join(done)))
