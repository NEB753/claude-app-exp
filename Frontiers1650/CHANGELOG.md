# Changelog — Frontiers: 1650

## 0.1.0-dev — 2026-11-28 — project scaffold (uncompiled)
Environment: cloud Linux sandbox. **No Unreal Engine, Windows toolchain, Android SDK/NDK or headset available.**
Nothing below has been compiled, run, packaged or measured.

Added
- UE 5.5 project `Frontiers1650` with OpenXR, Enhanced Input, Niagara, Python (editor) plugins; Android arm64/Vulkan/ASTC Quest packaging config; mobile forward, multiview, no Mobile HDR; Quest 2 / Quest 3 / PCVR device profiles.
- C++ module (~7,300 lines): VR character and locomotion; grab/two-hand/throw/climb/haptics framework; holsters; constrained door/drawer/lever; item registry, inventory, physical item actors and inventory zones; survival (health, hunger, thirst, stamina, warmth); matchlock + flintlock muzzle-loader state machine with physical reload tools; point-mass ballistics subsystem; melee hatchet; buildable structure base + palisade section with snapping, staged damage, pooled debris; save/load subsystem; forest scatter, harvestables, berry bushes, campfire, shooting targets, stream, settler's house greybox, storage chest; game mode with starting kit and autosave.
- `Content/Python/build_vertical_slice.py` level builder.
- `Tools/static_check.py` structural lint (run: 62 files, 0 errors, 0 warnings). This is not a compile.
- Project documentation set.

## 0.1.1-dev — 2026-11-28 — retarget to UE 5.7.4
- `EngineAssociation` 5.7; targets use `BuildSettingsVersion.Latest` and `EngineIncludeOrderVersion.Latest`. Still uncompiled at this commit.

## 0.1.2-dev — 2026-11-29 — first successful compile (Win64 editor)
Environment: creator's PC. Windows 11, UE 5.7.4 (CL 51494982, installed build), VS 2022 Build Tools 17.14 with MSVC 14.44.35207 (toolchain 14.44.35228), Windows SDK 10.0.22621.0.
Command: `Engine\Build\BatchFiles\Build.bat Frontiers1650Editor Win64 Development -Project=<path>\Frontiers1650.uproject -WaitMutex -NoUBA -MaxParallelActions=1`. `-NoUBA -MaxParallelActions=1` were only there because the PC was short of RAM (a UE 5.1 Lightmass job was running at the same time). They change how the build is scheduled, not what it compiles.

First compile: UHT passed (68 files written). C++ failed with **2 errors**:
1. `Construction/BuildableStructure.cpp(26)` C2248: `UShapeComponent::LineThickness` is protected in 5.7. **Fix:** call `Footprint->SetLineThickness(1.5f)` instead.
2. `World/ProceduralForest.cpp(19)` C4459 (warnings-as-errors): the HISM local `H` hid the anonymous-namespace constant `H` from `World/PlaceholderCabin.cpp`. Both files were in the same unity file. **Fix:** renamed the cabin's one-letter dimension constants `L/D/H/T` to `CabinLength/CabinDepth/CabinWallH/CabinWallT`. The values are the same, so the geometry doesn't change.

Rebuild: `Result: Succeeded` with 0 warnings. Output: `Binaries/Win64/UnrealEditor-Frontiers1650.dll`.
None of the spots `KNOWN_ISSUES.md` predicted would break produced errors: `EHMDTrackingOrigin::LocalFloor`, interface `_Implementation`s, `UTickableWorldSubsystem` overrides, `RemoveAt(…, EAllowShrinking::No)` and the `UInventorySlotZone` constructor all compiled.
Not done yet: the `Frontiers1650` game target (Win64/Android), opening the editor, the level script, PIE/VR Preview, and any device test.

## 0.1.3-dev — 2026-11-29 — vertical slice map generated; headless smoke tests
Environment: same PC and toolchain as 0.1.2-dev. The user's UE 5.7 editor was open on the project during these runs. Everything below ran in separate headless processes (`UnrealEditor-Cmd.exe`, `-nullrhi`), not in that editor.
- **Level script:** `-run=pythonscript -script=Content/Python/build_vertical_slice.py -unattended -nosplash -nullrhi`. Result: `Python script executed successfully`, `Success - 0 error(s), 1 warning(s)`. The one warning is the OpenXR runtime message below, not from our code. There were no `could not set` warnings, so every Pythonized property name in the script was correct. The forest generated 1805 trees. `/Game/Maps/VerticalSlice` was saved (`Content/Maps/VerticalSlice.umap`, 906 KB). I committed the map so the slice opens without re-running the script. Re-running the script rebuilds it from scratch.
- **Map load (editor, Python):** 58 actors. BerryBush 6, Campfire 1, ConstrainedInteractable 1, FrontiersFirearm 1, FrontiersItemActor 9 (log ×4, fish_raw ×2, groundnut ×3), HarvestableResource 8, MeleeTool 1, MusketBallTool 6, PalisadeSection 1, PlaceholderCabin 1, PlayerStart 1, PrimingFlaskTool 1, ProceduralForest 1, RamrodTool 1, ShootingTarget 3, StorageChest 1, WaterSource 9, plus the ground, rail and lighting actors. 0 errors.
- **Game run:** `/Game/Maps/VerticalSlice -game -nullrhi -nohmd`. `Game class is 'FrontiersGameMode'`, `Item registry: 10 items`, and no errors or warnings from our classes during BeginPlay. A 200 s run autosaved: `Save 'Auto': ok (36 placed, 0 dynamic, 0 consumed)`. The next run loaded that save: `Loaded 'Auto' (36 placed, 0 dynamic)`. I deleted the test `Auto.sav` afterwards so the first real play starts fresh.
- **OpenXR warning on this PC:** the active runtime (SteamVR) supports OpenXR 1.0 only, and UE 5.7 asks for 1.1 (`Instance is not viable`). Recorded in KNOWN_ISSUES.
- Not done: building lighting, looking at the level in a viewport, PIE/VR Preview, controller input, the game target, Android, anything on a headset. The headless game run says nothing about frame rate.

## 0.1.4-dev — 2026-11-29 — trees in, VR menu seen, spawn bug fixed
Environment: creator's PC (UE 5.7.4). Runs were desktop `-game` windows without a headset, plus headless commandlets. Nothing has run on a headset yet.
- Merged the cloud-generated tree set (fc99fb1). `import_trees.py` ran in a full editor and imported 16 species with 4 LODs each. Fix: `auto_generate_collision` must be True under Interchange, or the UCX trunk hulls are dropped. `verify_trees.py` checks every mesh: LOD counts, triangles per LOD, material slots, vertex colours, UV1 and collision. Result: 0 problems.
- ProceduralForest now uses real species. 10 canopy species with the weights from the brief give 1796 trees. 6 understory species give 7,160 instances, mostly ferns.
- Ground material `M_Ground_Clearing`: grass and moss in the clearing, leaf litter under the trees, dirt around the camp and cabin. Unlit gradient sky dome. Sun lower and warmer.
- Bugs found by playing in a desktop window, all fixed:
  - The ground had no collision.
  - The sky dome had a 1.5 km collision sphere that flung the player.
  - The desktop camera sat at floor height.
- Verified: the editor target compiles. In a desktop `-game` window, the title menu renders, New Game spawns you at the camp with the intro card, and the trees render. Camp view stats: 327 draw calls, 7.2 ms frame (desktop SM5; not a Quest figure).
- Not verified: VR laser clicking, pause and settings pages, Continue, death and respawn, wind motion, lighting build, anything on Quest.

## 0.2.0-dev — 2026-11-29 — half-scale Roanoke Island in the level (PC side)
Environment: creator's PC (UE 5.7.4, RTX 4050 laptop, 15 GB RAM). Runs were full-editor Python runners and desktop `-game` windows without a headset.
- **Textures:** 12 CC0 Poly Haven PBR sets downloaded (`SourceArt/PBR/fetch_pbr.py`, `sources.json`, ASSET_ATTRIBUTION.md) and packed for mobile (`pack_pbr.py`: albedo+roughness, normal XY+height). The water normal is self-generated, because no CC0 one was available.
- **Materials:**
  - `/Game/Materials/Island`: M_Terrain_VertexBlend (base soil plus vertex-colour sand, marsh, forest floor and grass; height-blended; 8 samples; UV0 tile-local metres), M_Canopy_Far (dithered out within about 450 m), M_FarLand (unlit, hazed) and MI_Water_Sound (brackish, depth fade).
  - Also built: M_Water, M_Prop_PBR and its MI_Prop_* instances.
- **Blueprints:** 23 BP children of the gameplay classes, plus BP_ChoppableTree_LoblollyPine and BP_ChoppableTree_LiveOak. The map now places only BPs; 33 raw C++ actors were replaced. HarvestableResource gained StandingMesh, StumpMesh and StumpMaterial, plus a timer-driven felling motion.
- **Island import** (`import_island.py`):
  - 141 tiles, the four distance meshes, and 16 coastal species with 4 LODs each.
  - AFrontiersInstanceField compiled on the first try and built **154,973** instances. They split into a static set within 120 m of camp (tiny lightmaps, baked shadows) and a movable set beyond.
  - The editor crashed twice during the import: the RHI thread during a save, after 54 tiles, and then a divide-by-zero under `-nullrhi` at placement. Both were worked around: the tile import is now resumable, and placement runs as a separate stage.
- **Camp:** the old flat ground, ProceduralForest scatter, blocky streams and grey pines are removed. Props now sit on the island ground. Six choppable loblolly pines and live oaks stand 26–33 m out. The sky dome is now 25 km, and the map game mode is BP_FrontiersGameMode.
- **Lighting (Preview):**
  - The full-island bake crashed Lightmass (Embree assertion) with all ~97k trees as shadow casters. A second try, with 350 m near sets and default lightmaps, ran over 30 min with no end in sight and was cancelled.
  - The camp-only setup baked in **233 s**: importance volume ±300 m, 4 near tiles at 512 lightmap, far tiles at 16, distance meshes and far vegetation movable.
- **Desktop measurements** (`-game` window, 1920x1080 at 72.9% render res, SM5; not Quest numbers):

| View | Frame | GPU | Draws | Tris |
|---|---|---|---|---|
| Camp toward island interior | 4.6 ms | 3.8 ms | 493 | 298k |
| Camp toward the sound | 4.9 ms | 4.1 ms | 331 | 200k |
| Marsh, about 240 m W of camp | 4.7 ms | 3.8 ms | 240 | 235k |

- Screenshots: `Saved/Screenshots/{camp_interior,camp_sound,marsh_to_water}[_stats].png`.
- **Not realistic yet (observed in those screenshots):** see KNOWN_ISSUES "Realism gaps".
