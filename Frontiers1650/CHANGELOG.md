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

## 0.3.0-dev — 2026-11-29 — realism pass for PC/Link testing
Environment: creator's PC. Runs were desktop `-game` windows (SM5) and ES3.1 mobile-preview windows. Nothing has run on a Quest yet.
- **Lighting is fully dynamic (neb):**
  - movable sun with CSM: 2 cascades out to 100 m, 2° source angle, sharpen 0;
  - movable sky light, recaptured;
  - no precomputed lighting (built data deleted).
  - Only the 8 canopy species and the choppable trees cast shadows. The shadow pass uses lower LODs (`r.Shadow.LODDistanceFactor=3`, CascadeScale 2).
  - Beyond ~80 m the cloud's `canopy_shadow` mask shades the forest floor.
- **Sky:** CC0 Poly Haven HDRI `kloofendal_48d_partly_cloudy_puresky` on the dome (`M_Sky_HDRI`, one sample). The sun is aimed at the HDRI's sun, found from the .hdr by `SourceArt/Sky/prep_sky.py` (elevation 47.3°, azimuth 34.4°). Height fog is lighter and horizon-blue, cut off before the dome.
- **Leaves:**
  - Atlas rebuilt from CC0 ambientCG photo leaves and grass, keeping the same cells (`composite_leaf_atlas.py`). Grass blades were first composited upside down (tips down); now fixed.
  - Normal map added.
  - Back faces no longer go black (Normal × (1, 1, TwoSidedSign)).
  - Per-instance and per-species colour variation (LeafVariation node, 16 per-species MIs), desaturated.
  - Fully rough, alpha-to-coverage.
- **Bark:** atlas rebuilt from CC0 Poly Haven bark photos (pine, Japanese cedar, two furrowed browns, smooth grey) at a realistic albedo, 0.085–0.15 linear for the coastal strips (`composite_bark_atlas.py`).
- **Grass:** the cloud's tussock remodel of Spartina, Needlerush, SeaOats and MeadowGrass is re-imported. Recompute-normals is off on every tree LOD.
- **Ground:**
  - M_Terrain_VertexBlend had been **failing to compile** (canopy mask sampler should be Linear Grayscale), so the island showed the engine grid. Now fixed.
  - It is now fully rough, with macro variation and the canopy-shade fade.
  - Cost: 832 PS instructions and 5 samplers on SM5, heavy for Quest (see KNOWN_ISSUES).
- **Light levels:** lowered (sun 3.2, sky light 1.0). With auto-exposure off, the old 7 + 1.2 put mid-albedo ground near white.
- **Props:** M_Prop_PBR uses world-space projection, so the scaled cubes show textures at real size. The settler's house is textured (daub walls, timber, plank roof, stone chimney).
- **Culling:**
  - Cull Distance Volume over the island: 60 cm → 30 m, 200 cm → 80 m, 600 cm → 250 m.
  - Vegetation cull: ground cover 20–40 m, shrubs 45–70 m, trees 300–340 m, far canopy from 300 m.
  - Near tiles drawn to 700 m.
  - Precomputed visibility is not used: it needs a static lighting build, and HISM vegetation isn't covered.
- **Config:**
  - `r.Mobile.AllowMovableDirectionalLights=True` and `r.Mobile.AllowDitheredLODTransition=True`.
  - New `[Windows DeviceProfile]` for PC/Link: shadow distance ×1.5, 3 cascades, 2048 CSM, view distance ×1.3, material quality 1.
  - MSAA 4× and forward shading were already set.
- **Building sources:** 12 CC0 photo PBR sets in `SourceArt/Buildings/Photo/` for the cloud's building trim atlas.
- **Desktop measurements** (SM5 `-game`, 1920x1080 at 72.9%; not Quest):

| View | Draws | Tris | GPU ms |
|---|---|---|---|
| Camp toward island interior | 492 | 321k | 6.9 |
| Camp toward the sound | 336 | 243k | 8.0 |

  Earlier mobile-preview (ES3.1) baseline, before culling and lighting changes: camp→sound 1,505 draws / 701k tris; marsh 537 / 456k. That needs re-measuring on this build and on a Quest.
- Screenshots: `Saved/Screenshots/link_ready3/`.

## 0.1.4-dev — 2026-11-29 — swinging doors (cloud; compiled on the PC in a later entry)
- `AFrontiersHingedDoor`: a door, gate leaf or lid that swings with momentum. Grab the pull ring or latch and the leaf follows the hand through a critically damped spring; let go mid-swing and it keeps the hand's angular speed, slows with hinge friction, bounces off the stops and catches on the latch when closed slowly (a slam bounces). Two hands hand over cleanly; a blocked leaf slips out of the hand past 45 cm. Ticks only while held or moving (120 Hz sub-steps). Events for latch/unlatch/bump/creak sounds. `Angle` and `bLocked` saved.
- `Tools/static_check.py`: 66 files, 0 errors, 0 warnings (not a compile).

## 0.1.5-dev — 2026-11-29 — house interiors
- Furnished interiors for SmallHouse, WattleDaubCottage, Farmhouse, GovernorsHouse and MeetingHouse inside each house mesh (still one draw call): open fireboxes with hearthstones, tables and forms, bedsteads, chests, casks, shelves, firewood; Governor's house loft with a hatch and a separate climbable `SM_Bld_Ladder`; meeting house forms, table and pulpit. LOD0 1.5k–2.6k tris. Regenerated in Blender 5.3 and previewed in Cycles only; not imported into Unreal yet.

## 0.3.1-dev — 2026-11-29 — fortified settlement at the camp (PC)
Environment: creator's PC, UE 5.7.4. `Build.bat Frontiers1650Editor Win64 Development`: **Result: Succeeded**, run three times (after merging the cloud's `AFrontiersHingedDoor`, after the vegetation clear zones, after the DebugSpawn change). No compile errors; no source changes were needed for the cloud's door class.
- **Buildings imported** (`run_buildings.py` → `import_buildings.py`): M_Buildings_Trim (opaque, fully rough), 20 meshes + 5 door leaves, including the cloud's furnished interiors and SM_Bld_Ladder. Deadfall sets (logs, branches, twigs, stumps) are in the island vegetation field.
- **Settlement** (`build_settlement.py`, re-runnable). It traced the terrain to find the nearest deep water of the sound: yaw 265°, 380 m from the camp. The fort faces it:
  - palisade ring of 50 SM_Bld_PalisadeWall runs (R 32 m, rails inside) with the gatehouse facing the wharf and a watch tower inside the front-right wall;
  - Governor's house, Small house (replaces the placeholder settler house), Meeting house and Wattle-and-daub cottage around the fire, doors toward the fire;
  - two tents and the cook tripod by the campfire;
  - the shooting range moved along the right-hand wall (15/25/40 m);
  - berry bushes and groundnuts as a kitchen garden;
  - Farmhouse (with its fence) and Field barn outside, flanking the path to the wharf;
  - Wharf (deck top 0.75 m above the sound) and Boat shed at the shore;
  - the choppable trees moved to a ring just outside the palisade, and the palisade tutorial outline moved outside the wall next to the gate.
  - Spawn point, campfire and menu are unchanged.
- **Blueprints for everything placed** (`/Game/Blueprints/Buildings`):
  - `BP_Bld_<Name>`: StaticMeshActor children tagged `F1650.ClearsVegetation`;
  - `BP_Door_<House>` ×5 and `BP_Door_GateLeafL/R`: AFrontiersHingedDoor children, leaf mesh at 0/1, pull ring outside, latch inside near the free edge at ~1 m;
  - `BP_Ladder`: component tag `Climbable`, placed at the Governor's house `Ladder` socket.
  - Doors sit at each house's DoorHinge socket. The Small house door is set to 65° open, the gate leaves to 85° (the gate stands open).
- **Gate leaves:** the gatehouse mesh had both leaves baked in and closed, which shut the fort. They are cut out of SM_Bld_PalisadeGate in all 3 LODs (308 triangles); the passage now uses complex collision. They became SM_Bld_PalisadeGate_LeafL/R, with the pivot on the hinge and a box collision.
- **AFrontiersInstanceField clear zones:** on Rebuild, actors tagged `F1650.ClearsVegetation` remove the instances inside their local bounds plus 1.5 m. 63 zones removed 57 instances; the field now holds 171,353.
- **DebugSpawn** takes an optional 4th value, the trace start height, so a test can spawn under a roof: `?DebugSpawn=X_Y_Yaw_Z`.
- **Seen** in desktop `-game` windows (SM5, 1920×1080), screenshots in `Saved/Screenshots/settlement/`:
  - `inside_gate`, `gate_from_outside` (gate open, leaves swung inward), `house_close` and `door_oblique` (Small house door hinged open into the house);
  - `house_interior` (hearth, barrel, stool, woodpile, table, bench, shelf);
  - `wharf` (wharf, crane and boat shed at the water);
  - `camp_start_stats`: 593 draws, 320k triangles, 7.3 ms frame on desktop.
- Houses are seated on the highest ground under their inner footprint, so the plank floor (2 cm above the origin) is no longer buried by terrain. `house_interior` shows the floor and the cobbled hearthstone.
- `M_Buildings_Trim` is saved with *used with instanced static meshes*: the deadfall HISMs use it, and cooked builds need the flag.
- **Not tested:** swinging a door or gate leaf by hand (needs VR or PIE with motion controllers), climbing the ladder, Quest.

## 0.1.6-dev — 2026-11-29 — photo building atlas
- `T_Buildings_D/N` rebuilt at 4096 from the CC0 photo sets in `SourceArt/Buildings/Photo` (listed in ASSET_ATTRIBUTION.md). Colour now keeps each photo's light/dark detail but takes its hue from neb's swatch at weathered, darker values (thatch and canvas were over-bright; the painted siding and blue/red stone photos no longer show their paint). Checked in Cycles previews only; needs re-import in Unreal.

## 0.1.7-dev — 2026-11-29 — menu settings, hands, ambience (uncompiled)
- Menu (left controller menu button): new Graphics and World & Sound pages. Quest options stop at its budget (2K textures, 4x MSAA, 120 % resolution); PC/Link offers 4K textures, 8x MSAA, up to 150 % resolution and 4K shadows. Settings persist in their own save slot.
- `UFrontiersHandVisualComponent`: skinned hands posed procedurally (no animation assets): trigger curls the index, grip the other fingers, thumb follows capacitive touch; held items blend to their grip pose.
- `AFrontiersAmbience` + `setup_ambience.py` + `SourceArt/Island/Masks/shore_points.csv` (1,668 points; nearest shore to camp 373 m).
- Device profiles cap world/character/weapon textures at 2048 on Quest 2/3 and 4096 on Windows.
- `Tools/static_check.py`: 76 files, 0 errors, 0 warnings (not a compile).

## 0.3.2-dev — 2026-11-29 — photo building atlas, interiors, palisade merge, hands, ambience (PC)
- **Build:** `Build.bat Frontiers1650Editor Win64 Development` gives **Result: Succeeded** after two fixes to the cloud's dc905c7:
  - `AFrontiersAmbience::Layers` shadowed `AActor::Layers` (UHT error); renamed to `SoundLayers`, and setup_ambience.py follows.
  - `UFrontiersSettingsSubsystem`: `static const FName A, B, ...;` in a DLL-exported class is MSVC C2487; now one declaration per line.
- **Photo building atlas** (cloud 4756f3e) re-imported at 4096 (`atlas_interiors.py`). D: World group, no alpha (the material is fully rough), DXT1. N: WorldNormalMap, flip green.
  - Before/after shots are in `Saved/Screenshots/atlas/`. The thatch is no longer blotchy and the tent canvas no longer glares; the daub still reads cool/blue-grey.
- **Texture caps checked** with `ListTextures` in `-game`:
  - default (WindowsEditor) profile: T_Buildings_D/N at 4096;
  - `-DeviceProfile=Oculus_Quest2`: both at 2048.
- **Interiors darker:** `M_Buildings_Trim` InteriorShade.
  - Pixels inside a house's wall rectangle and under its roof get BaseColor x 0.38. Each house carries Custom Primitive Data: half width, half depth, wall height.
  - Outside faces of the walls and the roof top stay lit. No texture and no extra draw.
  - The interior screenshot shows a dark interior where it was lit like outdoors.
- **Palisade merged:** the 50 wall actors became one `AFrontiersInstanceField` (`Stl_PalisadeRing`, CSV `SourceArt/Buildings/Layout/palisade_ring.csv`).
  - A tagged instance field now clears vegetation per instance (C++), so the ring still clears its strip: 63 zones, 57 instances, as before.
  - Desktop draws at the spawn: 594 to 590. SM5 already auto-instances identical meshes, so the real saving is on Quest (no GPUScene), where it wasn't measured.
  - The frame time isn't comparable: the cloud's new settings apply 100 % screen percentage (was 72.9 %), so 12.1 ms vs 7.0 ms.
- **Marsh grass warmer:** Spartina and Needlerush tints shifted to straw/olive (less blue), desaturation 0.30.
- **Menu waypoints:** TargetPoints tagged `Waypoint.Fort`, `Waypoint.Gate`, `Waypoint.Farm` and `Waypoint.Wharf`, on the ground.
- **Layout robustness:** `build_settlement.py` waits on editor ticks until the terrain collision answers at the camp (it answered after 1 tick). The runner supports a "deferred" return.
- **Hands** (`setup_hands.py`): BP_FrontiersVRCharacter Left/RightHandVisual use the VR Template hands (copied to `/Game/XRMannequins`) with `M_Skin`/`MI_Skin_Settler` (roughness 0.6, specular 0.35).
  - The curl axis is read from the relaxed reference pose: finger joints flex about local +X on both hands (summed quaternion X 1.83, Y/Z at most 0.14); the thumb also flexes about +X.
  - Wrist offset: knuckle line along the grip's +X, palm facing inward, palm centre on the grip origin.
  - **Not seen in VR**, and no "hands gripping" screenshot: desktop `-game` has no tracked controllers.
- **Ambience** (`SourceArt/Audio/fetch_ambience.py`, `import_ambience.py`, `setup_ambience.py`): 6 recordings from Wikimedia Commons, CC0 / public domain / CC BY only (listed in ASSET_ATTRIBUTION).
  - Beds: wind in forest, forest birds, cicadas, waves. Each is a 48 s (birds 26 s) mono crossfaded loop, ADPCM (Bink's decoder isn't enabled here).
  - Calls: NPS western gull, woodpecker drumming.
  - No marsh bed yet: no permissive clip long enough to loop.
  - `au.Debug.Sounds` in `-game`:
    - at the wharf: the waves 12.7 m away (nearest shore point) and a gull call;
    - at the camp, 380 m inland: no waves, only wind, birds and insects.
  - The indoor muffle (low-pass and volume) can't be shown by that display, so it isn't verified.
- **Frame-time regression fixed** (`UI/FrontiersSettings.cpp`):
  - The Quality preset no longer changes render scale: ResolutionQuality is saved before `SetFromSingleQualityLevel` and restored after.
  - PC defaults: Quality High, Shadows High (2048; a new PC-only Ultra uses 4096), View distance Far (1.0).
  - At the spawn on desktop: RenderRes back to 72.9 % (1400x788), frame **6.3 ms** (GPU 5.4), 586 draws, 319k triangles. It was 12.1 ms at 100 %.
  - The cvars at that point: r.ScreenPercentage 0 (engine default, display-based), sg.ResolutionQuality 0, r.Shadow.MaxCSMResolution 2048, r.ViewDistanceScale 1.
  - The earlier 7.0 ms run was also 72.9 %. Its cvars weren't logged.
  - Not measured in VR over Link: no headset run here.
- **Graphics menu tested without a headset** through new dev console commands (`f1650.Menu.Open <Page> [delay]`, `f1650.Settings.Cycle <Id>`, `f1650.Settings.TestGraphics`; not in Shipping).
  - All 33 option clicks across the 8 Graphics rows applied without a crash: MSAA 1/2/4/8, r.ShadowQuality 0/2/3/4/5, view distance 0.6/0.8/1.0/1.4, foliage density 0.5/0.75/1, sg.TextureQuality 0-3, FPS counter on/off.
  - The Quality row's preset changes no watched cvar, because the other rows set those at code priority. It only moves the scalability groups that no row overrides.
  - Screenshot: `Saved/Screenshots/menu/menu_graphics.png`.
- **Menu pages after cloud 390e39f (compact rows):** Graphics (8 rows + Back) and World & Sound (4 rows, 4 waypoints, Return to camp, Back) both fit the board (`Saved/Screenshots/pcvr/menu_*2.png`).
- **PCVR ground upgrade** (`pcvr_materials.py`, PC only):
  - The four terrain layers (forest floor, sand, marsh mud, grass/dirt) were re-fetched from Poly Haven at 4K and re-imported (4096; the Quest profile caps them at 2048).
  - `M_Terrain_VertexBlend` (Island) got a Feature Level Switch on BaseColor and Normal. The ES3_1 path (Quest, mobile preview) is the old graph unchanged.
  - The SM5/SM6 path adds a close-range detail normal (sand micro relief at 0.37 m; full within 6 m, gone by 22 m) and a 17 m tiling break-up (±12 % brightness drift). Still fully rough.
  - SM5 PS instructions 856 → 878, samplers 6 → 8.
  - **Cost at the spawn** (desktop SM5, 72.9 %): frame 6.3 → 6.6 ms, GPU 5.4 → 5.6 ms; texture memory 154 → 242 MB.
  - Not done: parallax occlusion (see KNOWN_ISSUES), 4K bark and leaf atlases.

## 0.3.3-dev — 2026-11-29 — draw-call breakdown, 4K bark, ground parallax, marsh bed (PC)
- **Draw calls at the spawn**, measured with `ProfileGPU` + `r.EmitMeshDrawEvents` (`f1650.Delay 25 ProfileGPU`):
  - **Desktop SM5:** 589 draws. 301 are meshes: depth prepass 111 (forced by forward shading), shadow depths 85, base pass 112. The rest are 209 HZB occlusion queries and 63 debug canvas.
    - Base pass by source: trees (HISM) 52, ground cover 21, deadfall 12, settlement 9, terrain tiles 5, other 13.
  - **ES3.1 mobile preview, `-DeviceProfile=Oculus_Quest2`:** 2980 draws and 3.66M triangles. MobileRenderPrePass 1086, MobileBasePass 1086, ShadowDepths 590, occlusion queries 210.
    - Base pass: trees 790 (drawn 1–2 instances per draw, because mobile has no GPUScene and HISM batches per cluster), ground cover 63, deadfall 18, settlement 11, terrain 5, other 199.
  - **Cut:** terrain tiles no longer cast shadows. Desktop shadow pass: 85 → 78 draws, 73k → 8.8k triangles.
  - **Tried and reverted:** bigger HISM leaf clusters for trees. On mobile, LOD is picked per cluster, so far trees got near LODs:
    - 16 per leaf: 1675 draws, 8.6M triangles;
    - 128 per leaf: 934 draws, 32M triangles, GPU 16 ms.
    - The engine default stays (`TreeInstancesPerLeaf` left at 0, documented in the header).
  - **Also tried:** `r.Mobile.DBuffer=False` (command-line ini) didn't remove the mobile depth prepass.
  - **After** (default clusters, no terrain shadows): desktop 520 draws / 258k triangles; ES3.1 2973 draws / 3.6M triangles.
- **Clearing fields:** an instance field that is itself tagged `F1650.ClearsVegetation` (the palisade ring) is no longer cleared by other buildings. One rebuild had dropped 4 wall sections.
- **4K bark (PC):** `composite_bark_atlas.py` now builds the bark atlas at 4096 (512 px strip tiles from the 1k/2k photos; was 256), re-imported. The Quest profile caps it at 2048.
- **Ground parallax (PC only):** a bump offset on the island terrain's layer UVs behind a Feature Level Switch; ES3_1 keeps the plain UVs.
  - The height comes from the grass/dirt layer, so it is one extra sample. SM5 PS instructions 878 → 887, samplers 8 → 9.
  - Not true multi-step POM, and stone walls aren't done.
- **Marsh bed:** `A_Marsh`, a CC0 chorus-frog recording (Pseudacris triseriata, close relative of NC's upland chorus frog), as a 24 s crossfaded loop. There are now 5 beds.
- **Daub:** the warmer daub atlas from cloud 91d16eb is re-imported.
- **At the spawn now** (desktop SM5, 72.9 %): frame 7.4 ms, GPU 5.9 ms, 579 draws, 254k triangles, texture memory 266 MB.

## 0.3.4-dev — 2026-11-29 — Quest tree draw cuts (measured in the ES3.1 preview on the PC)
All numbers are at the spawn, from `ProfileGPU` with `-FeatureLevelES31 -DeviceProfile=Oculus_Quest2`. Not measured on a Quest.

| Step | Total draws | Mesh draws (prepass / base / shadow) | Occlusion queries | Triangles | GPU (PC iGPU) |
|---|---|---|---|---|---|
| Before | 2,973 | 1086 / 1086 / 583 | 209 | 3.60M | 4.9 ms |
| 1. `r.Mobile.SupportGPUScene=True` | 521 | 111 / 114 / 78 | 209 | 256k | 5.2 ms |
| 2. Quest view distance 0.5 + tree shadows to ~40 m | 486 | 111 / 114 / 43 | 209 | 253k | 4.4 ms |
| Test only: + dithered LOD off + occlusion queries off | 216 | 82 / 86 / 39 | 0 | 252k | 3.1 ms |

- **Step 1** (DefaultEngine.ini): HISM trees are now drawn instanced per LOD. The mobile shader warm-up afterwards took about 136 s on this PC (DDC partly warm).
- **Step 2:**
  - Quest-only values in `UI/FrontiersSettings.cpp`:
    - View distance Near/Medium/Far/Max = 0.35/0.5/0.65/0.8 (Medium is the default);
    - Shadows Low/Medium/High = 0.25/0.4/0.6 × the 100 m sun CSM, so Medium casts tree shadows within ~40 m.
  - Matching `Oculus_Quest2` profile cvars: r.ViewDistanceScale 0.5, r.Shadow.DistanceScale 0.4.
  - PC values are unchanged.
  - The preview applied them through `f1650.Delay` console overrides, because the C++ Quest branch only compiles for Android.
  - The view distance didn't lower the tree draw count: with GPUScene, draws are per LOD bucket, not per instance.
- **Test row:** `r.Mobile.AllowDitheredLODTransition=False` (command-line ini) plus `r.AllowOcclusionQueries 0`. These were **not adopted**: dithered LOD is the smooth LOD fade, and occlusion queries save GPU work on Quest. That's a decision for neb.
- Still over the 150 budget: 268 mesh draws plus 209 queries. Stopped before impostors, as agreed.
- **Not verified:** mobile GPUScene on the Quest itself (Vulkan); the full depth prepass on mobile (cause still unknown).

## 0.3.5-dev — 2026-11-29 — Quest occlusion queries off (neb), PC stone parallax
- **Quest:** `r.AllowOcclusionQueries=0` on the Oculus_Quest2 and Oculus_Quest3 device profiles only. This is neb's option (b); the dithered LOD fade is kept and PC/Link is unchanged.
  - Quest preview at the spawn: 486 → **280 draws**, 252k triangles, 4.2 ms on the PC iGPU.
  - The log confirms the profile pushed it: `r.AllowOcclusionQueries = "false" LastSetBy: DeviceProfile`.
  - Numbers, and the note that the mobile depth prepass is a distance-field preview artifact (inferred, not measured on a device), are in PERFORMANCE_BUDGET.md.
- **PC stone parallax:**
  - Cloud 40a5628 put height in T_Buildings_D's alpha: the fieldstone strip from the photo height map, the hearth cell from luminance, 0.5 = surface elsewhere. Re-imported as BC3 (alpha kept), World group.
  - `M_Buildings_Trim` got a bump offset on the atlas UVs (height ratio 0.012, reference plane 0.5) behind a Feature Level Switch; ES3_1 keeps the plain UVs.
  - The material is Fully Rough and never read the alpha as roughness. The script checked: no roughness input.
  - SM5 PS instructions 835 → 845, samplers 5 → 6.
  - At the spawn on PC: frame 6.6 ms / GPU 5.7 ms (previous run 7.4 / 5.9, so the cost is within run-to-run noise), 579 draws, texture memory 266 → 277 MB.
  - Chimney close-up: `Saved/Screenshots/pcvr/chimney_close_pc.png`.

## 0.3.6-dev — 2026-11-29 — 4K leaves for PC (cloud, not yet imported)
- `composite_leaf_atlas.py` now builds the coastal leaf atlas at **4096²** (`LEAF_ATLAS_SIZE` env var, default 4096). Every pixel constant was written for a 512 px cell and is now scaled by the cell size, so the composition matches the 2K atlas; leaves are drawn from the 2K photo sources at most 0.8× (nothing upsampled). Quest still gets 2048 through the World/WorldNormalMap `MaxLODSize` in the Quest device profiles.
- **Bug fixed:** LeafSet005 (water oak, red bay, wax myrtle) is a 2048×1024 source and was cropped with one shared scale, so its leaf sprites were twice as tall as the leaf with empty space below, and the leaves hung away from their twigs. Crops now use separate x/y scales and are trimmed to the leaf.
- **Fern cell:** was the generated (non-photo) fern; now a frond of narrowed LeafSet005 photo leaves as pinnae on a curved rachis (Christmas/cinnamon-fern habit).
- Not imported or seen in the engine yet.

## 0.3.6-dev — 2026-11-29 — 4K coastal leaf atlas imported (PC)
- **Re-import:** cloud e3d317a's `T_CoastLeaf_D/_N` re-imported with `reimport_leaf_atlas.build()`. Both are 4096×4096.
  - D: sRGB, TC_Default (DXT5 with alpha).
  - N: TC_Normalmap (BC5), flip green on.
  - Both are in LOD group **World**: `realism_pass.import_tex` sets World for the normal map too, not WorldNormalMap. Both groups are capped at 2048 on Quest.
  - `MI_Coast_Leaf` (parent MI_Leaf_Base) still references both textures, and the 16 species MIs inherit them unchanged.
- **Quest cap checked:** `-DeviceProfile=Oculus_Quest2` + `ListTextures` shows T_CoastLeaf_D at 2048×2048 (DXT5, 5.5 MB) and T_CoastLeaf_N at 2048×2048 (BC5, 5.5 MB).
- **PC desktop at the spawn**, before → after, both runs with the editor closed:

  | | Frame | GPU | Draws | Triangles | Texture 2D memory | Streaming wanted |
  |---|---|---|---|---|---|---|
  | Before | 6.6 ms | 5.71 ms | 581 | 254k | 276.8 MB | 224.2 MB |
  | After | 6.5 ms | 5.67 ms | 580 | 254k | 308.8 MB (+32) | 256.2 MB (+32) |

  The frame change is within noise.
- **Screenshots** (`Saved/Screenshots/pcvr/leaves4k_*.png`; JPGs in `Docs/Screenshots/`): water oak and black gum canopy, ferns, wax myrtle.
  - Canopy leaves read crisp, with no visible halos or dark alpha fringes at this distance.
  - The ferns show as low, flat fronds on the forest floor. They're small and lie close to the ground, which reads more like ground leaves than an upright fern.
- **Found (pre-existing, not caused by this atlas):** the understory shrubs (wax myrtle, yaupon and the like) render as bare stems with no leaf cards, near and far. A screenshot from before this import (`Docs/Screenshots/shrubs_bare_stems_before_4k.jpg`) shows the same, and the atlas cells for those species still have alpha coverage similar to before (wax myrtle 8.9 % → 8.3 %). See KNOWN_ISSUES.

## 0.3.7-dev — 2026-11-29 — creek (cloud, not yet imported)
- New `SourceArt/Island/Tools/gen_creek.py`: a 380 m blackwater creek from a seep ~340 m east-southeast of the camp down to the south-west marsh. It is 1.1–3.4 m wide and 0.12–0.57 m deep, with banks up to ~1.3 m (cut banks outside bends, point bars inside). The water falls 3.0 m to 6 cm above mean sea level.
- **Terrain:** the 284 terrain cells it touches (126 carved plus a ring) are cut out of `SM_Isl_02_12` LOD0 and filled by 10 creek chunks, LOD0–3 at 0.4–3.2 m. LOD0 totals 72928 tris across all chunks. Tile LOD1–3 are lowered under the channel. The seam was checked in a Blender render (no gaps) and numerically (0 carve on the ring cells).
  - `gen_island.build_tile_mesh` takes an optional LOD0 `hole` mask.
- **Vegetation:** 170 instances in the channel or on its banks were removed from the island scatter CSVs. Bank planting goes in `Masks/Scatter/Creek/`: 507 ferns, 48 wax myrtle, 37 red bay, 54 needlerush, 16 trees, and 2 fallen pines across the creek.
- **UE:** `Content/Python/import_creek.py` does the import:
  - re-imports the cut tile;
  - creates `MI_Terrain_Creek` (vertex-colour layers) and `MI_Creek_Water` (M_Water, vertex depth, tannin colours);
  - places the chunks, 63 `AWaterSource` drink volumes along the water and `Waypoint_Creek` (menu Go to);
  - adds the `Creek_*` vegetation sets.
- Not imported or seen in the engine yet.

## 0.3.8-dev — 2026-11-29 — leafier shrubs, upright fern, leaf-litter patches (cloud, not yet imported)
- **Bare-stem shrubs (PC report):**
  - The red bay, wax myrtle and yaupon atlas cells had ~9 % leaf cover. They are now dense sprays: red bay 23 %, wax myrtle 22 %, yaupon 18 % (darker green).
  - The meshes have ~2x the leaf cards (230-260) and a crown-shell fill, which broadleaf trees already had.
  - LOD0 tris: red bay 732 → 1,012, wax myrtle 1,290 → 1,630, yaupon 1,512 → 1,852.
  - Blender previews of the old and new shrubs: `SourceArt/Trees/Previews/<Species>.png`.
  - `reimport_shrubs.py` re-imports them and keeps each slot's material. It also turns on alpha-coverage mips on T_CoastLeaf_D so small leaves survive the lower mips.
- **Fern:** 12 upright fronds ~1 m long in a vase shape (was 9 low arching fronds that read as flat). 48 tris.
- The far billboards of those four species were re-rendered. `gen_trees.compose_impostor_atlas` now starts from the existing atlas, so species that weren't rebuilt keep their cells.
- **Leaf litter (neb's ground "decals"):** `SourceArt/Island/Tools/gen_litter.py`.
  - Quest forward has no deferred decals, so these are 1.6 m ground-hugging masked patches (128 tris, 8 at LOD1) with drooped edges.
  - Atlas `T_Litter_D/_N` 4096² has four cells built from the CC0 leaf scans recoloured to dry browns: oak leaves, pine straw, sweetgum leaves with gumballs, and mixed.
  - ~22,500 patches within 350 m of the camp on forest floor, typed by the nearest tree, kept off the camp, the creek and slopes.
  - `import_litter.py` adds them to Island_Vegetation, culled at 22-30 m with no shadows.

## 0.3.7 / 0.3.8 (imported on the PC) — 2026-11-29 — creek, leafy shrubs, litter
- **Ran** (via `run_creek_shrubs_litter.py`, VerticalSlice open): `import_creek.build()`, `reimport_shrubs.build()`, `import_litter.build()`. All three completed without script changes.
  - **Creek:** SM_Isl_02_12 re-imported (4 LODs); 10 creek chunks + SM_Creek_Water; 63 drink volumes; Waypoint_Creek; Creek_* vegetation sets added. Island_Vegetation 171,847 instances. Creek 380 m; water 6,072 tris; chunk LOD0 5.3k–9.1k tris.
  - **Shrubs:** leaf atlas re-imported with alpha-coverage mips. RedBay, WaxMyrtle, Yaupon and Fern re-imported with their existing materials.
  - **Litter:** 4 sets (Mixed, Oak, Pine, Sweetgum) added; Island_Vegetation 194,295 instances.
  - The editor crashed on quit, *after* the level was saved (level-editor mode-manager ensure, then "Object is not packaged: ModeManagerInteractiveToolsContext"). The assets and map were saved before it.
- **Seen** (desktop `-game`; `Docs/Screenshots/creek_*`, `shrubs_*`, `litter_*`):
  - **Creek:** no cracks or seams between the creek mesh and the terrain in the bank and log views.
    - The water reads grey-silver with bright ripple blobs, not dark tea-coloured blackwater.
    - The banks are dark mud with forest-floor litter on top.
    - The ground on the creek chunks looks smeared and stretched on the slopes.
    - The log crossings are present. I didn't walk across: the desktop pawn can't be driven from these scripted runs.
  - **Shrubs:** wax myrtle, yaupon and red bay are leafy close up and at ~30 m (bare-stem issue fixed). The fern stands upright.
  - **Litter:** soft, pale oval patches on the forest floor. No floating edges or z-fighting seen; at a distance the patches look slightly regular.
  - **DebugSpawn note:** in dense forest the default high trace lands on the tree canopy, so the creek shots use the trace-height option (`X_Y_Yaw_300`).
- **Measured** (desktop SM5, 72.9 %):

  | Where | Frame | GPU | Draws | Tris | Texture 2D |
  |---|---|---|---|---|---|
  | Spawn, before (0.3.6) | 6.5 ms | 5.67 | 580 | 254k | 309 MB |
  | Spawn, after | 6.5 ms | 5.62 | 620 | 260k | 351 MB |
  | Creek | 8.1 ms | 7.24 | 502 | 320k | 348 MB |

- **Quest ES3.1 preview** (Quest 2 profile; GPU = PC iGPU):

  | Where | Draws | Prepass / base / shadow | Tris | GPU |
  |---|---|---|---|---|
  | Spawn | 282 (was 280) | 113 / 117 / 43 | 251k | 4.3 ms |
  | Creek | 323 | 129 / 129 / 55 | 238k | 6.1 ms |

  No material compile errors in the ES3.1 warm-up or profile logs.

## 0.3.9-dev — 2026-11-29 — flowing creek water, grabbable deadfall with hover outline and magnetic grab (cloud, uncompiled)
Environment: cloud Linux sandbox. `Tools/static_check.py`: 80 files, 0 errors, 0 warnings. That is not a compile. Nothing here has been compiled, run or seen in the engine.
- **Creek water flows downstream:** new `Content/Python/build_creek_water.py` makes `M_CreekWater`. `M_Water` and the sound's instances are not changed.
  - Ripples are sampled in the ribbon's own UVs, so they follow the channel round bends.
  - They pan downstream with a two-phase flow-map blend, so speed can vary without the texture stretching: faster on riffles (vertex G), slower at the banks (vertex B).
  - Two layers (0.9 m and 2.6 m tiles), 4 normal samples, no scene-depth read, so Quest uses the same path as PC.
  - `MI_Creek_Water` is re-parented onto it. `import_creek.py` now builds it too.
- **Grabbable deadfall (neb's "interactable twigs/branches with a faded white outline and magnetic grab"):**
  - `FFrontiersInstanceSet.bPickup` / `PickupFollowSpeed`. When an empty hand comes within ~60 cm, an instance of a pickup set becomes an `AFrontiersPickup` actor (new; `World/FrontiersPickup.*`). The actor simulates physics but starts asleep where the instance lay. Until touched, the ~12,800 branches and twig bundles cost what they did before.
  - Taken instances are saved on the field (`IFrontiersSaveable`). The pickups are saved as dynamic actors. Loading reconciles both ways.
  - New `UFrontiersPickupSubsystem` (world subsystem) lists the fields that have pickup sets.
- **Hover outline:** an empty hand checks 15 times a second (`HoverRate`) for what it would take. That actor gets `HoverOverlayMaterial` as a mesh overlay material, plus a faint haptic tick.
  - The material is `M_HoverOutline`, made by `import_pickups.py`: an unlit soft white fresnel rim on a shell pushed out 0.35 cm, with a slow breath.
  - It works on every grabbable (`bHighlightOnHover`, default on). It uses no post-process or custom depth.
- **Magnetic grab:** new `UGrabbableComponent.bMagnetic`. If nothing is in normal reach, closing the hand within `MagnetRadius` (45 cm, palm to the collision surface) pulls the object in over 0.14 s. The touched point lands in the palm. Rigid objects then attach.
  - New `bSurfaceDistance`: long Free-grip things are taken where the hand touches them, not only near their grip point.
- `Content/Python/import_pickups.py` does three things:
  - builds `M_HoverOutline`;
  - gives the branch and twig meshes convex collision;
  - marks the `DeadfallBranch` (trails the hand a little) and `DeadfallTwigs` (rigid) sets as pickups.

## 0.3.10-dev — 2026-11-29 — fixes from the PC's creek/litter look (cloud, not imported)
- **Creek water:** the PC saw grey-silver water with bright ripple blobs on the old M_Water. `M_CreekWater` now defaults to Specular 0.25, Roughness 0.14 and RippleStrength 0.45, so it should read as dark brown glass with soft movement.
- **Creek banks:** the terrain material projects straight down, so forest litter and grass smeared on the steep cut banks. `gen_creek.steep_bank` now blends steep carved faces (normal z 0.88 to 0.62) to dark bank mud.
  - The chunks were regenerated. Scatter and bank planting are byte-identical.
  - On a re-run, `creek.json` keeps the first run's `scatter_removed` record.
- **Leaf litter:**
  - Palette 26 % darker (straw 20 %).
  - Each patch outline is a union of 3–5 noisy lobes with feathered density and stray leaves beyond the rim.
  - Patch scale ranges 0.6–1.45, up from 0.75–1.3.
  - New optional CSV columns `sx, sy` give each instance its own stretch (±35 % aspect). `AFrontiersInstanceField::LoadCsv` reads them; 5-column CSVs work as before.
  - Cell cover is now 28–35 %.

## 0.3.9 (compiled and run on the PC) — 2026-11-30 — flowing creek water, grabbable deadfall
- **Compile:** `Build.bat Frontiers1650Editor Win64 Development` failed once on ba74416. The fix:
  - `UFrontiersPickupSubsystem::Register/Unregister` were defined inline in the header against a forward-declared `AFrontiersInstanceField`. `TWeakObjectPtr` needs the complete type (MSVC C2338, "TWeakObjectPtr can only be constructed with UObject types").
  - Both moved to `FrontiersPickupSubsystem.cpp`; same behaviour.
  - Then **Result: Succeeded**, again after merging d89bf9d.
- **Dev commands added** (not in Shipping), to test pickups without a headset: `f1650.Pickups.Wake [radius x y z]`, `f1650.Pickups.Report`, `f1650.Pickups.Outline`.
- **Ran:**
  - `build_creek_water.build()`: M_CreekWater 32 expressions; MI_Creek_Water re-parented.
  - `import_pickups.build()`: M_HoverOutline 17 expressions. **DeadfallBranch: convex ×4. DeadfallTwigs: convex ×1** (no box fallback). 2 pickup sets marked.
    - The script's log said "0 shapes" because `get_simple_collision_count` doesn't count convex hulls. It now logs both counts.
  - After d89bf9d: `build_creek_water`, `import_creek` and `import_litter` re-run.
    - Litter HISMs total **22,448** (Mixed 3,298, Oak 5,204, Pine 9,452, Sweetgum 4,494); the field total is 194,295.
    - SM_Creek_Water still has vertex colours (`has_vertex_colors` = True).
- **Material compile:** no errors for M_CreekWater or M_HoverOutline in the SM5 editor or the ES3.1 preview.
  - The old unused `/Game/Materials/Terrain/M_Terrain_VertexBlend` still fails on SM5, as already in KNOWN_ISSUES.
- **Creek water** (desktop; `Docs/Screenshots/creek_water_*.jpg`):
  - After d89bf9d it reads as dark tea-brown water with soft ripples, instead of grey-silver blobs.
  - The steep cut banks are dark mud; the stretched litter look is gone.
  - Pulse check: water brightness was steady within 0.4/255 across 12 frames at 0.33 s, so no visible pulse.
  - The ripple pattern changes between frames (mean change ~6/255 per step), but phase correlation found no consistent translation. Downstream motion can't be confirmed from stills; needs a look in the editor or VR.
- **Pickups** (desktop `-game`):
  - `f1650.Pickups.Wake` near a DeadfallBranch and a DeadfallTwigs instance turned each into an AFrontiersPickup actor (1 each).
  - Both stayed exactly in place, simulating and asleep: speed 0.0 cm/s at +2 s, +11 s and +25 s, no hopping.
  - `f1650.Pickups.Outline` applied M_HoverOutline. It shows, but on these thin branches the whole branch turns near-white instead of a faint rim (`Docs/Screenshots/pickup_outline_before_after.jpg`: left before, right after).
  - Magnetic grab and the hand's own hover were not tested: they need motion controllers, so neb has to try them in VR.
- **Measured** (desktop SM5, 72.9 %), at the creek: before ba74416 8.1 ms / GPU 7.24 / 502 draws / 320k tris; after d89bf9d **8.1 ms / GPU 7.06 / 501 draws / 320k tris**, texture 348 MB.
- **Litter after d89bf9d:** the patches show at the same spot. At this distance they still read as soft oval patches; no floating seen. The 20 m shot was blocked by a bush and isn't usable.

## 0.3.11-dev — 2026-11-29 — softer hover outline (cloud)
- On the PC, `M_HoverOutline` turned whole thin branches near-white, because almost all of a thin cylinder is seen at a grazing angle.
- The rim is now tighter and fainter: fresnel exponent 2.2 → 4, rim opacity 0.75 → 0.45, fill 0.05 → 0.02, shell 0.35 → 0.25 cm, colour 0.85 → 0.7.
- New `import_pickups.outline_only()` rebuilds just this material.

## 0.3.10 — 2026-11-30 — softer hover outline (tuned on the PC), Quest draw-call breakdown
- **Hover outline:**
  - Applied cloud 1c345f5's values (exponent 4, RimOpacity 0.45, Fill 0.02, Inflate 0.25). At 6 m the branch still read as glazed light grey all over: `Docs/Screenshots/pickup_outline_v2_before_after.jpg`.
  - Tuned further to **exponent 6, RimOpacity 0.4, FillOpacity 0**. At ~3 m the branch keeps its bark colour with a faint pale edge glow, still visible (`pickup_outline_v3_close.jpg`; left before, right after).
  - Values written back into `import_pickups.outline_material()`.
  - New `tune_outline.py` sets them on the existing asset in place. It runs as a commandlet while the editor stays open; `import_pickups` can't run headless because it imports `import_trees`, which needs Slate.
  - Not checked in VR at real arm's length.
- **Quest draw calls at the spawn** (ES3.1 preview, Quest 2 profile): 282 total = prepass 113 + base 117 + shadow 43 + misc 9.
  - The prepass comes from distance fields and is most likely preview-only, so on the device it's expected at ~169 (not measured on a Quest).
  - **Base pass by source:**

    | Source | Draws |
    |---|---|
    | Canopy trees (9 species) | ~56 (5–11 each: bark + leaf + impostor sections × LOD buckets; 7–37 instances per draw) |
    | Shrubs (yaupon, red bay) | 14 (2 instances per draw) |
    | Ground cover (fern, spartina, meadow grass, needlerush) | 16 (1–2 instances per draw) |
    | Deadfall | 12 |
    | Litter | ~8 |
    | Settlement | 9 |
    | Terrain | 5 |
    | Other (campfire cylinders, far canopy, sky) | ~5 |

  - **Shadow pass:** trees 26, settlement and props 17.
  - Nothing changed yet: every cut that's left changes the look a little or needs new assets. Proposals are in KNOWN_ISSUES.
- **HISM leaf sizes for low-poly sets** (cloud suggestion; `set_leaf_sizes.py`): ground cover 64, shrubs 32, deadfall 32, Litter_* 64; trees left at 0. Island_Vegetation was rebuilt and measured in the ES3.1 / Quest 2 preview:

  | Where | Before: draws (pre / base / shadow) | After: draws (pre / base / shadow) | Tris | GPU |
  |---|---|---|---|---|
  | Spawn | 282 (113 / 117 / 43) | 284 (114 / 118 / 43) | 250.9k → 251.4k | 4.0 → 4.0 ms |
  | Creek | 323 (129 / 129 / 55) | 323 (129 / 129 / 55) | 237.9k → 237.9k | 6.0 → 6.2 ms |

  **No effect.** With `r.Mobile.SupportGPUScene` on, instanced draws are made per mesh LOD section after GPU culling, not per HISM cluster, so cluster size no longer sets the draw count. That's different from the 2026-11-29 test, which ran without GPUScene.
  - The level was **reset to the engine default** (`set_leaf_sizes.reset()`), so culling stays fine-grained.
  - The script is kept, with the result recorded in its docstring.

## 0.3.12-dev — 2026-11-29 — island-wide detail (cloud, uncompiled)
- **neb: "finish the rest of the island".** Understory, ground cover and deadfall existed only within 1.3 km of the camp, and leaf litter within 350 m, so about 81 % of the island's 8.3 km² of land was canopy over bare ground.
- New `SourceArt/Island/Tools/gen_outer.py` applies the same plant-community rules (copied from gen_scatter, gen_deadfall and gen_litter) outside those radii, so there is no seam at the old edge. Output goes to `Masks/Scatter/Outer/<Set>__<cx>_<cy>.csv` in 800 m cells: 417,517 instances, 507 cell sets.
  - Marsh grass is coarser out here (3.6 m grid, bigger clumps), and litter uses a 6 m grid. At camp densities the island would hold ~760k instances, 360k of them cordgrass.
- `AFrontiersInstanceField` changes:
  - each set's component now gets `SetCullDistance(CullEnd)`, so a cell set is skipped whole until the player is within its cull distance (the spawn sees none of them);
  - pickup waking skips components whose bounds are far from the hand.
- `Content/Python/import_outer.py` adds the cell sets to Island_Vegetation, copying mesh, culls, collision, shadows and pickup flags from the level's existing set of the same name. `remove()` undoes it.

## 0.3.13-dev — 2026-11-29 — Roanoke's shore "stones" (cloud, not imported)
- neb asked for "stones like Roanoke actually looked like". Roanoke has no native rock (see HISTORICAL_REFERENCES, "Stone and shell"), so the stones are what really lies there. `SourceArt/Island/Tools/gen_shore.py` builds them:
  - **Oyster reef clumps:** 3 meshes of 12-20 cupped, ruffle-edged valves standing upright, 2.1-3k tris at LOD0. 13.2k clumps in reef patches on the shallow sound flats, mostly off the marsh edges.
  - **Shell drifts:** masked 1.6 m patches of broken oyster and quahog shell with a purple edge. 4,034 of them on the sound beaches' swash line and around middens.
  - **Shell middens:** low mounds 5 x 3.5 m, 0.35-0.55 m tall, 884 tris, walkable. 19 of them on the upland edge just above the water, 250 m apart or more, weighted toward the south end. Each has oyster clumps and drifts around it.
  - **Eroding shores:** where the forest runs to the water, there are 114 peat blocks (rounded slabs of fibrous peat with roots), 56 stumps and 45 fallen logs on the beach. The logs and stumps reuse the deadfall meshes.
  - **Ballast cobbles:** 4 rounded stones (flint, granite, sandstone, greenstone), 80 tris each. About 200 of them in the swash zone at the wharf landing plus a small dumped heap. This is plausible but not attested for Roanoke.
- **Textures** are procedural and original, so there's nothing to attribute: `T_ShoreProps_D/N` (4096 2x2 atlas) and `T_ShellHash_D/N` (2048 RGBA).
- **Placement** is in `Masks/Scatter/Shore/`, in 800 m cells (17,673 instances).
- **Preview:** a Cycles render, `SourceArt/Island/Previews/Shore_Props.png`.
- `Content/Python/import_shore.py` imports the textures, MI_ShoreProps (M_Buildings_Trim) and MI_ShellHash (MI_Leaf_Base), the meshes with collision on middens and peat, and the cell sets. `remove()` undoes it.

## 0.3.12 / 0.3.13 imported on the PC — 2026-11-30 — island-wide detail, Roanoke shore (before the 0.3.14 terrain)
- **Compile:** 9ed0da6 changes FrontiersInstanceField.cpp: Result Succeeded, no changes needed. Also added a dev command `f1650.Fly X Y Z Yaw [Pitch]` for inspection shots.
- **Ran:**
  - `import_outer.build()`: 507 outer cell sets (417,517 instances), Island_Vegetation 611,812.
  - `import_shore.build()`: 11 meshes, 295 shore cell sets (17,673 instances), Island_Vegetation **629,466** in 835 HISM components. 19 middens; ballast heap at (-1400, -36960).
  - No sets skipped.
- **Map file:** VerticalSlice.umap 34.5 MB → **100.0 MB**, because the instance data is saved in the map.
- **Survey, before → after** (desktop SM5, 72.9 %, eye height; `Docs/Screenshots/survey_*_before.jpg`, `survey_*_outer.jpg`, sheet `island_before_after_outer.jpg`):

  | Spot | Before: frame / draws / tris | After: frame / draws / tris |
  |---|---|---|
  | 1 Forest mid | 8.2 / 250 / 189k | 8.0 / 338 / 189k |
  | 2 Forest south | 6.0 / 171 / 188k | 6.5 / 278 / 188k |
  | 3 West shore | 3.8 / 104 / 125k | 4.1 / 129 / 125k |
  | 4 East shore | 3.6 / 24 / 186k | 3.6 / 89 / 186k |
  | 5 Marsh SW | 3.6 / 143 / 189k | 3.7 / 203 / 189k |
  | 6 Marsh east | 3.8 / 59 / 188k | 3.8 / 102 / 188k |
  | 7 Open | 8.0 / 213 / 162k | 7.8 / 405 / 163k |
  | 8 South tip | 3.6 / 162 / 163k | 3.7 / 216 / 163k |
  | 9 Forest near camp | 8.4 / 328 / 171k | 8.3 / 329 / 171k |

  - Seen: the forest beyond 1.3 km now has shrubs and deadfall, the marshes have spartina and needlerush, and the south tip has plants.
  - The shell midden, the peat block with a beached log, and the ballast cobbles by the boat shed are visible (`island_shore_features.jpg`).
  - The oyster reef shot shows only water: that reef lies ~47 cm under the water plane, so it isn't visible from the shore.
- **Spawn check:**
  - ES3.1 / Quest 2 preview: 282 (unchanged).
  - Desktop: 652 vs 620. The +32 is HZB occlusion queries (209 → 260, measured with ProfileGPU): 835 HISM cell components each get a query. Quest has occlusion queries off.
  - Quest preview at survey spots: forest mid 221 draws / 161k / 6.3 ms; marsh SW 97 / 161k / 2.4 ms; open 243 / 161k / 5.6 ms.
- **Process memory** (stat unit "Mem", desktop): 3.49–3.53 GB before, 3.78–3.89 GB after (about +0.35 GB).
- **Z-fight hunt** (stills with a stepping camera; I couldn't reproduce a visible flicker):
  - **SM_Isl_Far vs the tiles: ruled out** analytically. Far is never above tile LOD0–2, and above LOD3 on only 0.03 % of land.
  - **Water plane vs flats:** about 1.0 km² of terrain lay within ±20 cm of the water plane (0.01 km² within ±2 cm). From 27 m over the east shore the waterline looked clean in 4 steps (`zfight_check_east_shore_30m.jpg`). 0.3.14 lifts the flats ≥0.2 m.
  - **Overlapping litter and shell-hash patches** at the same z are coplanar, a classic z-fight. 0.3.14 puts them on separate 3 mm layers. Not caught on camera (a bush blocked the stepping sequence).
  - Creek and house floors weren't re-checked this round. Neb's exact flicker location would settle it.
## 0.3.14-dev — 2026-11-30 — natural coastlines, natural tree spacing, z-fight fixes (cloud, not imported)
neb: "fix the z fighting and weird tree spacing and placement also fix the jagged coastlines too and straight areas".
Everything under `SourceArt/Island` was regenerated in the cloud (gen_island → ground_layers → far → shore_points →
scatter → deadfall → creek → litter → canopy_shadow → outer → shore). Proof sheet: plan view before/after and a 200 m
canopy plot, `Island_Coast_Trees_BeforeAfter.jpg` in the project files. Nothing below has been imported or seen in UE yet.

**Coastlines** (`gen_island.classify`, `build_fields`)
- Causes found: square 11x11 / 5x5 morphology (axis-aligned straight shores and right-angled corners); the map's
  salt-marsh hatching read as water, so the south end broke into blocky fragments; a 14-step binary dilation for the
  1650 north shore (diamond-shaped straight edges); the title box and the 6 px map frame cut land in straight lines;
  the Pirate's Cove marsh was a rectangle; the shoreline came from a binary mask (pixel stairs).
- Now: hatching averaged out (Gaussian land fraction), round structuring elements, frame and title box filled from the
  adjacent map, then a smooth signed-distance field whose zero line is the shore, displaced by fBm (~17 m at 150 m
  wavelength, ~6 m at 35 m) so it wanders like the real sound shores. North growth is a smooth offset of that field.
  Land past the map edge tapers off with a wandering end instead of a straight cut. Pirate's Cove marsh is a noisy blob.
  Marsh and swamp-forest edges use round, noise-warped boundaries.
- 145 tiles (was 141: land now reaches the map edges), 1.59M LOD0 tris.

**Tree spacing** (new `Tools/natural_scatter.py`, used by gen_scatter, gen_deadfall, gen_outer, gen_litter, gen_shore)
- Cause: every set was a jittered square grid (+-45 %), which reads as rows and "orchard" spacing at eye height.
- Now: uniform random candidates (no lattice), a clump field (groves, thickets, small gaps at 25-150 m), Poisson-disc
  minimum distances (canopy 3.4 m, shrubs 1.6 m, ground cover 0.9 m, logs 2.5 m), and species stands (each species
  favoured in its own ~90 m patches; shrubs ~40 m). Shrubs are denser in canopy gaps. Deadfall follows the groves.
  The Spartina/needlerush boundary wanders instead of following a contour. gen_scatter and gen_outer share the same
  noise fields, so there is no seam at 1.3 km.
- Counts: canopy 91.7k (was 96.6k), inner detail 61.4k, outer 457k (was 418k; more land in the south end),
  deadfall 13.9k, litter 18.3k inside 350 m, shore 14.5k (19 middens).

**Z-fighting** (fixes for the causes found so far; the PC is still locating what neb saw)
- Salt-marsh flats sat 0.10-0.46 m above the water plane over wide areas. Now a soft floor at 0.2 m (typ. 0.34 m),
  and the shore crosses sea level within +-4 m. Land within +-20 cm of sea level more than 8 m from the shore: 0.087 km²
  before, 0 now.
- Overlapping litter patches and shell-drift patches were all at the same height above the ground, so where two
  overlapped they were coplanar. Now each overlapping neighbour gets its own layer, 3 mm apart (greedy colouring,
  `natural_scatter.stack_layers`), and patch centres are at least 1.2-1.3 m apart. Litter only on slopes under 7 % (was
  12 %), because the patches are placed level.
- CSV z values now carry one decimal (mm), so the layer offsets survive.

## 0.3.14 imported on the PC — 2026-11-30 — natural coastlines and spacing, in place with the tuning kept
- **New `Content/Python/reimport_island_v2.py`:** re-imports the regenerated island in place and keeps the level's tuning. It does not run `import_island.main()`, which would delete and recreate the tile actors and Island_Vegetation with default settings.
  - Tiles are re-imported into the same assets; tiles with no actor get one that copies an existing tile actor's draw distance and shadow setting.
  - Then the distance meshes and both masks, then creek, litter, outer and shore, then the vegetation rebuild and the level save.
  - It runs on editor ticks and is resumable (`Saved/reimport_island_v2_done.txt`), because the editor's D3D12 device was removed after about 54 tile imports per process, three times.
  - Use `-ExecCmds="py <runner>"` rather than `-ExecutePythonScript`: with the latter, 5.7 quit the editor one frame after the script returned, so deferred work never ran.
- **Done so far:** all 145 tiles re-imported, including 4 new ones (SM_Isl_04_05, 10_00, 11_01, 11_02); actors for the 4 new tiles placed; SM_Isl_Far, SM_Canopy, SM_FarLand and SM_WaterPlane re-imported; T_GroundLayers and T_CanopyShadow re-imported. The level is not saved yet.
- **Fixed: `build_terrain_materials.py` rebuilt materials when it was imported** (a bare `build()` at module level).
  - `build_creek_water`, `import_pickups` and `pcvr_materials` import it for its constants, so `import_creek` rebuilt M_Terrain_VertexBlend and MI_Terrain_Island from scratch, deleted M_Water and re-imported the 19 PBR textures. The later PCVR and ground-layer passes were lost with it.
  - It now builds only under `if __name__ == "__main__"`.
  - The 22 damaged files are backed up in `Saved/Backup/clobbered_2026-11-30`. They will be restored from git, with neb's OK, before the re-import continues.

## 0.3.15-dev — 2026-11-30 — footsteps by surface, run toggle (cloud, uncompiled)
neb: "realistic footstep sounds and running to toggle ... left joystick on the Oculus controller".
- **Run toggle:** clicking the left thumbstick now toggles running instead of running only while held. Running stops
  when the player stops moving (0.4 s with the stick idle; 2 s grace if the stick was clicked before moving) or runs out
  of stamina. A short haptic tick confirms on/off. Settings menu: "Run: click left stick to toggle / hold left stick
  click" (`bSprintToggle`, saved with the other comfort options). Left Shift on desktop follows the same setting.
- **Footsteps:** new `UFrontiersFootstepComponent` on the player. A step every stride of ground actually covered
  (72 cm walking, up to 120 cm running), from stick movement or walking around the play space; teleports and snap
  moves don't count. Feet alternate either side of the line of travel. Volume follows speed; pitch jitters slightly;
  the same recording never plays twice in a row; a separate Run list for heavier footfalls.
- **What's underfoot:** a short trace down. Terrain and creek have no physical material per layer, so they ask the new
  `UFrontiersSurfaceSubsystem`, which reads a 2 m surface map baked offline (`SourceArt/Island/Tools/gen_surface_map.py`
  → `Content/Data/SurfaceMap.f1sm`, 72 KB, staged as a non-asset file). Surfaces: forest litter, grass, sand, marsh mud,
  wading water (below sea level and in the creek), muddy creek banks, trampled dirt in the camp, shell drifts and middens,
  ballast cobbles. Anything else uses its physical material (new surface types Dirt..Shell in DefaultEngine.ini) and
  defaults to wood (floors, wharf, logs).
- `Content/Python/setup_footsteps.py` imports recordings from `SourceArt/Audio/Footsteps/<Surface>/`, makes
  `ATT_Footstep` and `PM_<Surface>` physical materials, and fills the character Blueprint. The recordings themselves
  are not in the repo yet (the PC is fetching CC0 ones).

## 0.3.16-dev — 2026-11-30 — chop down any island tree, procedural branch cutting and bucking (cloud, uncompiled)
neb: "add and polish the chopping down trees and procedural cutting for branches".
- **Any island tree can be chopped.** Canopy sets in `AFrontiersInstanceField` get `bChoppable` + `ChopHardness`; the
  first axe hit swaps that instance for an `AFrontiersTree` (`TreeClass`) and passes the hit on. Which instances became
  trees is saved, like pickups. The melee tool now reports which instance it hit (`Hit.Item`).
- **Chopping:** the first hit sets the notch (25-140 cm up). Hits near the notch count fully, 30-60 cm off 40 %,
  further off 15 %, hits in the leaves nothing (a rustle). Health from the trunk radius measured off the mesh and the
  species hardness (pine 0.8 ... live oak 1.4): a 15 cm pine takes ~6 good swings, a big live oak ~20. Chop sound,
  chips, a creak at 70 %, Blueprint events `OnChopHit/OnFelled/OnLanded`.
- **Felling:** the mesh is copied into a procedural mesh and sliced at the notch with end-grain caps; the stump stays.
  The trunk hinges over away from the person chopping (+-18 deg), accelerating like a falling pole, never pushing the
  player, until it meets the ground; then physics settles it (mass from the trunk volume).
- **Procedural branch cutting:** hits on a fallen crown lop branches off, each a real branch pickup (deadfall mesh),
  every third a twig bundle; after 6 lops the whole crown is sliced off into 4-8 branches and 3 twig bundles.
- **Bucking:** damage builds up at a spot on the trunk; enough there and it is sliced through. The cut-off piece is an
  `AFrontiersLogPiece`: physics, can be cut again, and carried when 45 kg or lighter (heavier logs trail the hand more).
- `Content/Python/setup_chopping.py`: Allow CPU Access on the 16 tree meshes (needed to slice in cooked builds),
  `M_EndGrain` (rings from the distance to the trunk axis in object space, heartwood, checking cracks; no texture),
  `BP_FrontiersTree` with sounds/FX if present, marks the canopy sets choppable, saves the level.
- Needs the `ProceduralMeshComponent` plugin (enabled in the .uproject) and module dependency.
- Not saved yet: the fallen trunk and log pieces (a felled tree reloads as its stump; branches and twigs are saved).
- **Fix:** `build_terrain_materials.py` called `build()` at import, so every script importing it for helpers
  (`build_creek_water`, `import_pickups`, `pcvr_materials`) rebuilt the terrain and water materials from scratch. That is
  what wiped the terrain tuning and M_Water during the re-import. Now it only builds when run as a script.

## 0.3.17-dev — 2026-11-30 — more of the island you can pick up; prop scatter around the settlement (cloud, not run)
neb: "add a few areas where there are props scattered about, and make almost everything in the entire level interactable".
- `Content/Python/setup_interactables.py`: ballast cobbles, oyster clumps, peat blocks and small rotten logs become
  pickups (instance-field pickup sets, like the deadfall branches), including every map-cell copy of those sets. Gives
  each mesh convex collision if it has none (a box if decomposition fails). Peat and logs trail the hand (heavy).
- `Content/Python/place_props.py`: spawns `AFrontiersPickup` props (physics, magnetic grip, hover outline) at the cook
  tripod, each tent, inside every house (scaled to its footprint), a woodpile and chopping block by the barn, and casks,
  sacks and bottles at the wharf landing. Traced onto the ground or floor, random yaw and jitter, billets in loose heaps,
  one cask on its side. Mass and hand follow per role. Labelled `Prop_*` in folder Props; re-running replaces them.
- `Content/Python/props_manifest.json`: role -> mesh path. Empty roles are skipped, so it can run as props arrive.
  No prop meshes exist yet: they are to be CC0 period pieces (Poly Haven first; Fab/Sketchfab only with neb's OK).
- Nothing here has run in the editor yet.

## 0.3.18-dev — 2026-11-30 — Foliage Type assets for every plant and stone (cloud, uncompiled)
neb: "convert all the foliage to foliage assets. Same thing with the stones."
- `FFrontiersInstanceSet.FoliageType` (`UFoliageType_InstancedStaticMesh`). When set, `Rebuild` takes the mesh, material
  overrides, cull distances, shadow casting and decals from the asset, so one asset tunes every map-cell copy of a set,
  and the same asset paints with UE's Foliage tool. Collision, pickup and chopping stay on the set. The fields stay
  HISM (one component per set per near/far split, per 800 m cell for the outer sets), because pickups, chopping and the
  save system need to know which instance is which. Module dependency `Foliage` added.
- `Content/Python/make_foliage_types.py`: one `/Game/Foliage/Types/FT_<Name>` per set (cell copies share one), copied
  from the set's current values so linking changes nothing on screen; painting settings (random yaw, slope limit,
  align-to-normal for low things, density scaling on grass/ferns/litter). Re-runs keep tuning unless `reset=True`.

## 0.3.14 imported on the PC, result — 2026-11-30
- **Ran `reimport_island_v2.build()` to the end.** Every step logged OK:
  - All 145 tiles, including 4 new ones with new actors (SM_Isl_04_05, 10_00, 11_01, 11_02).
  - SM_Isl_Far, SM_Canopy, SM_FarLand and SM_WaterPlane.
  - T_GroundLayers and T_CanopyShadow.
  - Creek: SM_Isl_02_12 re-cut; 10 chunks, the water, 63 drink volumes. M_CreekWater was rebuilt by its own script, as designed.
  - Litter: Mixed, Oak, Pine and Sweetgum.
  - Outer: 559 cell sets, 457,252 instances in the CSVs.
  - Shore: 317 cell sets, 14,536 instances.
  - Island_Vegetation now has **657,610 instances in 909 sets**. The level is saved.
- The 22 files the old `build_terrain_materials` import clobbered were restored from git first (neb ran the checkout); git shows them clean.
- **Survey after 0.3.14** (desktop SM5, 72.9 %, eye height, `stat unit`; `Docs/Screenshots/island_before_after.jpg`, `survey_*_after.jpg`):

  | Spot | Before: frame / draws / tris | After 0.3.12-13 detail | After 0.3.14 |
  |---|---|---|---|
  | 1 Forest mid | 8.2 / 250 / 189k | 8.0 / 338 / 189k | 7.9 / 345 / 201k |
  | 2 Forest south | 6.0 / 171 / 188k | 6.5 / 278 / 188k | 6.9 / 281 / 200k |
  | 3 West shore | 3.8 / 104 / 125k | 4.1 / 129 / 125k | 5.7 / 256 / 172k (this spot is now inside the forest edge: the shore moved) |
  | 4 East shore | 3.6 / 24 / 186k | 3.6 / 89 / 186k | 4.1 / 290 / 199k |
  | 5 Marsh SW | 3.6 / 143 / 189k | 3.7 / 203 / 189k | 3.8 / 201 / 201k |
  | 6 Marsh east | 3.8 / 59 / 188k | 3.8 / 102 / 188k | 4.4 / 165 / 200k |
  | 7 Open | 8.0 / 213 / 162k | 7.8 / 405 / 163k | 6.1 / 402 / 175k |
  | 8 South tip | 3.6 / 162 / 163k | 3.7 / 216 / 163k | 5.6 / 253 / 175k |
  | 9 Forest near camp | 8.4 / 328 / 171k | 8.3 / 329 / 171k | 9.7 / 330 / 182k |

- **What I saw:**
  - **Forest:** the grid rows are gone in the forest shots.
  - **Shores:** curved and irregular, with grass and wax myrtle up to the water. No trees standing in water at the shore spots.
  - **Plants:** no floating plants spotted.
  - **Up close:** the water edge follows the 6.4 m terrain triangles, so a few metres of it look straight.
- **Coast from 30 m** (`island_coast_30m.jpg`):
  - The west shore is curved and natural.
  - **Still wrong:**
    - Past ~1.25 km, where the tiles hand over to SM_Isl_Far, the land silhouette is stair-stepped and plain green. This is the 1.3 km seam.
    - North of Bodie, the SM_FarLand sand flat has a long straight edge.
    - South of the south tip there are bare grey marsh islets.
- **Z-fight:** 6-frame stepped sequences, desktop:
  - east shore and SW marsh from 27 m;
  - litter at eye height by camp and at 1.7 km;
  - the creek bank.

  No flicker seen. House floors weren't checked (the camera spot landed outside).
- **Shot tooling:** `f1650.Fly` shots need about 45 s of settle now; the first coast run captured the camp before the fly command ran.


## 0.3.19-dev — 2026-11-30 — instance data out of the map (cloud, uncompiled)
The island map reached 104,756,059 bytes after the 0.3.14 re-import (GitHub's hard limit is 104,857,600), because all
~657k instance transforms were saved in it. Any further level save would have made the branch unpushable.
- `AFrontiersInstanceField.bInstancesFromCache` (default on): the HISM components are transient and built at level
  load (`PostRegisterAllComponents`, editor, PIE and game) from `Content/Data/Instances/<Level>_<Actor>.f1si`
  (zlib; per component: set name, near/far, actor-space location/rotation/scale). `Rebuild` writes the file. Content/Data
  is already staged as non-UFS, like the surface map. Not built during cooking. Pickup/chop matching, saved "taken"
  instances, clearing and the near/far split work as before.
- `WriteCacheFromComponents` (CallInEditor) moves an already-built field to the cache without re-reading CSVs;
  `Content/Python/cache_instances.py` does it for every field and saves the level.
- Cost: one file read plus the HISM tree builds at load, every load (measure on the PC and on Quest).

## 0.3.19 on the PC + spawn fix — 2026-11-30
- **Compile** with 56b0a1e (instance caches): Result: Succeeded.
- **`cache_instances.build()`:**
  - Island_Vegetation: 657,610 instances in 909 components, written to `VerticalSlice_FrontiersInstanceField_0.f1si` (9.5 MB).
  - Stl_PalisadeRing: 50 instances, written to `..._1.f1si` (939 bytes).
  - **VerticalSlice.umap went from 99.9 MB to 1.0 MB.**
  - Reopened in the editor and in -game: "657610 instances in 909 components from cache (0.24 s editor / 0.84 s -game)" and "50 instances in 1 components from cache".
- **Fixed: the player fell through the ground on a New Game (neb, VR Preview).**
  - Reproduced on the desktop with `?NewGame` and no DebugSpawn: Z went to -946 at 7 s, -23,064 at 14 s and -56,201 at 35 s, falling straight down at the PlayerStart (-300, -500, 104).
  - **Cause:** the pawn is spawned at the PlayerStart and starts falling on the first frame. The 146 terrain tiles are still finishing their async mesh build then (the log shows "Waiting on static mesh ... being ready before playing"), so the tile under it has no collision yet.
  - **Why it went unnoticed:** DebugSpawn runs re-trace and teleport a tick later, which hid the problem in every shot.
  - **Not the cause:**
    - The tile's collision: SM_Isl_01_13 is complex-as-simple, QueryAndPhysics, BlockAll, and so are all 145 tiles.
    - The ground height: 4.4 cm at the PlayerStart, unchanged by 0.3.14.
  - **Fix (`FrontiersGameMode.cpp`):** a New Game without DebugSpawn now traces down at the PlayerStart and stands the player on the hit. If nothing answers yet, it holds the pawn (MOVE_None) and re-traces each tick (up to 300 ticks).
  - **Verified (desktop -game, `?NewGame`):** Z = 94.4 at 8, 14, 30 and 45 s (ground 4.4 + capsule). The title-menu path in VR Preview goes through the same New Game code; neb still needs to confirm it in VR.
- **Desktop tests now need `XR_RUNTIME_JSON`** pointed at a missing file for the test process. With the Meta runtime in its current state, every UE launch hung at `OpenXRHMDModule::InitInstance`, and `-nohmd` doesn't skip it.


## 0.3.20-dev — 2026-11-30 — startup hold for ground collision and the shader (PSO) cache (cloud, uncompiled)
neb: "we need better ways of loading the game and shaders in on boot up".
- `AFrontiersGameMode::WaitForWorldReady`: before the start menu / new game / continue, the player waits in the dark
  with movement off until the ground under them answers a trace and `FShaderPipelineCache::NumPrecompilesRemaining()`
  is 0 (batch mode Precompile meanwhile, then Background), or `MaxStartupHoldSeconds` (20) pass. Covers Continue too,
  which could also land the player before the terrain collision existed. Logs the hold time and what it waited on.
- Needs the bundled PSO cache from a recorded VR session to have anything to precompile (PC: package, play with
  `-logPSO`, expand into `Build/Windows/PipelineCaches`, repackage). Module deps `RenderCore`, `RHI`.

## Packaged PCVR build, driver 621.01 — 2026-11-30 (PC)
- **Driver:**
  - nvidia-smi reports 621.01, and the RTX 4050 Laptop GPU is OK with no problem code.
  - Meta Horizon Link's log: "CheckGPUDriverVersion: OafGPUDriverVersionStatus: good".
  - OpenXR answers again: an Unreal launch connects in about 2 s, where before it hung at `OpenXRHMDModule::InitInstance`.
- **New `Tools/package_win64.ps1`:**
  - Steps: git pull --ff-only, then the Frontiers1650 Win64 Development game target, then BuildCookRun (cook -iterate, stage, pak, IoStore, compressed, prereqs, archive to `Builds/`, which is ignored by git).
  - It checks that Content/Data is staged and prints the exe path, size and time.
- **First build:**
  - "BUILD SUCCESSFUL" in 65.0 min (54 min of that is the cook, mostly the first shader compile).
  - Cook: 0 errors and 3 warnings. Two are SM_WaterPlane having no convex geometry and one is a zero-particle convex hull, all harmless.
  - The OpenXR loader logs "xrCreateInstance called with invalid API version 1.1" during the cook commandlet; it falls back to 1.0.
  - Size 1.21 GB.
  - Staged in the build: SurfaceMap.f1sm (73,937 B), VerticalSlice_FrontiersInstanceField_0.f1si (9,911,214 B) and _1.f1si (939 B).
  - Update builds with `-iterate` took 11.6 and 5.8 min.
- **Packaged smoke tests** (desktop, `-nohmd`, `?NewGame`):
  - It renders on the RTX 4050 ("Chosen D3D12 Adapter Id = 0").
  - The map loads in 3.2 s warm and 7.2 s on the first run. Island_Vegetation builds from its cache in 2.1-4.0 s.
  - 0 errors in the game log.
- **Fixed: the startup hold missed the ground in the packaged build.** The first run logged "Startup hold: 20.00 s (ground NOT ready, 281 PSOs ...)", and a cold run left the pawn held at Z -923.
  - **Cause:** in the long first frames after a cold load the pawn fell under the terrain before the hold froze it. The hold then traced from the pawn, which was already under the ground.
  - **Fix:**
    - The pawn now turns its movement off in its own BeginPlay while the hold is active.
    - The hold keeps it off every tick and traces at the PlayerStart.
    - The hold re-places the pawn on the ground if it is below it.
  - **After the fix:** "Startup hold: 0.00 s (ground ready, 0 PSOs still to compile; pawn Z 94, ground Z 4)", and the player stood at the camp for the whole run.
- **PSO recording** (`Config/Windows/WindowsEngine.ini`, Win64 only):
  - `r.ShaderPipelineCache.Enabled=1`, `LogPSO=1`, `SaveBoundPSOLog=1`, `SaveAfterPSOsLogged=25`.
  - A clean quit wrote `Saved/CollectedPSOs/*.rec.upipelinecache` (108 PSOs, desktop). I deleted that test file, because the real recording has to come from VR.
  - `.gitignore` now lets `Build/Windows/PipelineCaches/` through for the .spc.
- **Desktop shortcut** "Frontiers 1650" points to `Builds\Windows\Frontiers1650.exe` (bStartInVR=True).
- The editor target is recompiled with the same code: Result: Succeeded.


## 0.3.21-dev — 2026-11-30 — far coastline: no stair steps, marsh above water, no straight sand edge (cloud, not imported)
From the PC's 30 m coast shots (Docs/Screenshots/island_coast_30m.jpg).
- `SM_Isl_Far` (shown beyond ~1.2 km where the near tiles cull) sat a flat 1.5 m low on a 51 m grid. Its coast was
  the 1.5 m contour: 55 % of the south end's land (all the 0.2 m marsh) was under water in it, and the shore jumped
  inland at every culled tile's square edge (the stair steps; the marsh islets looked bare). Now a 25.6 m grid
  decimated to 40k tris, sunk 0.12 m on flat ground and shores and up to 1.5 m on slopes: land missing vs the near
  tiles at the south end 55.2 % -> 6.9 % (`Previews/far_coast_before_after.png`).
- `SM_FarLand`: the barrier strip rebuilt under the reference image's label was a ruler-straight band (the straight
  sand edge north of Bodie): now a wandering centreline and width. The whole far shore comes from a smoothed signed
  distance with noise on a 160 m grid (was 250 m pixel steps), and it stops at the island's own land instead of the
  map rectangle (only in a 500 m border band inside the map, to avoid doubling the island). 9.8k -> 23.9k tris.
- Still needs: PC re-import of SM_Isl_Far / SM_FarLand in place (actors untouched) and 30 m shots again. The marsh
  floor's ground material looks grey-brown from afar once the Spartina instances cull: the terrain material's marsh
  layer should blend to a cordgrass colour with distance (PC, material).

## Update 1 (PC), part 1 — 2026-11-30 — far coastline imported, marsh reads as grass from afar
- **PSO:** `Builds/Windows/Frontiers1650/Saved/CollectedPSOs` has no VR recording yet (no VR session since the build), so nothing to expand. Skipped.
- **Far coastline (29048a0) re-imported in place:**
  - SM_Isl_Far (20,553 vertices) and SM_FarLand (12,752 vertices).
  - Actors untouched: no shadow, materials MI_Terrain_Island and MI_FarLand.
  - Their collision was QueryAndPhysics, so I turned it off on SM_Isl_Far, SM_FarLand and SM_Canopy. They sit below or beyond the walkable tiles.
  - Seen from 30 m (`Docs/Screenshots/far_coast_before_after.jpg`): the stair-stepped land past ~1.2 km at the south tip is now a smooth shore, and the long straight sand flat north of Bodie is now a thin natural strip.
  - The 1.5 km "before" frame failed (it caught the camp before the fly command ran), so only the after shot is valid.
- **Marsh colour at distance** (`update_far_marsh.py`):
  - The island terrain material (`/Game/Materials/Island/M_Terrain_VertexBlend`, parent of MI_Terrain_Island, also used by SM_Isl_Far) gets two Custom nodes before Base Color and Roughness, "MarshDistanceTint" and "MarshDistanceTintRough".
  - They blend the marsh layer (HeightBlend weight g) toward autumn cordgrass and needlerush, olive to straw, keeping the ground's own light/dark variation, at most 85 %, and fully rough.
  - The blend runs from 45 m (the Spartina/Needlerush cull start) to 112.5 m.
  - The material compiles with no errors. Seen: the SW marsh from 27 m goes from bare grey mud to olive-tan (`marsh_tint_before_after.jpg`).
- **Mistake, corrected:** the first run edited the older `/Game/Materials/Terrain/M_Terrain_VertexBlend`, which the island doesn't use. That copy had a compile error in older logs too ("vector swizzle 'a' is out of bounds": its VertexColor reached HeightBlend as float3). It now gets append(RGB, A) and compiles. Its unused tint nodes are harmless.


## 0.3.22-dev — 2026-11-30 — period menu, anti-tiling, hands chosen (cloud, uncompiled / not run)
neb (7:19 AM ET): hands were modern gloves; "UI ... complete overhaul, so it's the time period and a few sound
effects"; "seamless tileable textures ... so it doesn't look like I'm looking at a grid"; pay attention to details.
- **Menu restyled as a printed leaf of the period** (`UI/FrontiersMenuWidget.*`): laid paper in a walnut frame,
  iron-gall ink lettering in IM FELL English (OFL; revival of the 1670s Fell types), a rubricated red title with
  letter-spacing and a printer's rule (two ink lines and a red lozenge), italic subtitles ("Roanoke Island, in the year
  1650"; "Of Comfort & Controls" ...). Lines of print instead of modern rounded buttons: pointed-at lines get a faint
  ink wash and turn red. Page-turn, click and hover sounds (UI sounds, play while paused). All assets optional with
  fallbacks. `Content/Python/setup_ui.py` imports the fonts (committed), a CC0 paper photo and the UI sounds (PC).
- **Anti-tiling** (`Content/Python/make_antitile.py`, `SourceArt/Textures/Common/T_MacroNoise.png`): MF_AntiTile
  samples each texture twice (second grid rotated 36.87 deg, scaled 0.71, offset; normals rotated back) and blends by a
  tileable macro noise, plus large-scale brightness variation. To be wired into the terrain and house materials by
  hand on the PC (they hold tuning).
- **Hands:** neb chose Switchboard Studios' "Essential VR Hands Collection" (Fab) to replace the glove hands; neb adds
  it to their Fab library, the PC imports, weathers it and adds a linen cuff.

## Update 1 (PC), part 2 — 2026-11-30 — roofs, fire pit, period menu, anti-tiling, Foliage Types
- **Roofs:** the atlas "shingles" strip (Poly Haven roof_planks: long even grey boards with black gaps) read as modern standing-seam metal on the Governor's house, the meeting house and the gatehouse.
  - `make_shakes_strip.py` rebuilds that strip from the rough_wood photo already in Photo/hewn_timber, as riven oak shakes:
    - 6 courses of 25 cm, staggered 10-27 cm shakes;
    - grain down the slope, a shadow under each butt, dark (not black) gaps;
    - height in A for the parallax, plus a generated normal.
  - T_Buildings_D/_N re-imported in place with 17 texture settings kept.
- **Grey cone on a disc at the spawn:** this was BP_Campfire's greybox. The disc is `StoneRing`, an Engine Cylinder; the cone is `FlameMesh`, an Engine Cone shown while lit. Its `FireFX` has no Niagara asset.
  - Campfire.cpp no longer shows the cone.
  - The disc is hidden on the level instance but keeps its collision.
  - 9 shore cobbles and a tepee of 3 small split logs now form the fire pit (folder Camp/FirePit).
  - **Still needed:** a real flame effect (NS_ fire). The fire reads only from its light for now.
- **Fixed: a menu opened during a camera fade stayed black** (the title screen right after the startup hold, or Settings during the spawn fade-in). The fade doesn't advance while the game is paused, so OpenMenu now clears the fade before pausing.
- **Period menu (1edef24):**
  - Compile fix: `LOAD_NoWarning` is `LOAD_NoWarn` in 5.7.
  - 5.7's Python has no `FontData` / `TypefaceEntry`, so setup_ui imports the two IM FELL font faces and the widget builds the composite font from them at runtime.
  - Paper leaf: `SourceArt/UI/Paper/paper.jpg`, made from ambientCG Paper004 (CC0).
  - UI sounds (CC0, OpenGameArt), set quiet on the SoundWave because the OGGs can't be re-levelled on this PC:
    - page (StarNinjas book_flip.4), volume 0.4;
    - click (rubberduck wooden_01), volume 0.35;
    - hover (rubberduck paper_01), volume 0.15.
  - Start, Pause, Settings (Comfort & Controls) and Graphics ("Of the Picture") pages: `Docs/Screenshots/update1_menu_pages.jpg`.
- **Anti-tiling:**
  - `make_antitile.build()`: the Vector4f preview value is fixed for 5.7.
  - MF_AntiTile is wired into the island terrain's two most visible layers, forest floor (forest_leaves_04) and grass (sparse_grass). Each layer's DR + NH sample is replaced by one function call on texture objects of the same textures and UV; the HeightBlend users read NH.B through a mask. The material compiles clean.
  - Not applied to the house walls and roofs: they use a strip atlas, and the rotated second sample would bleed into the neighbouring strips. That needs per-strip UV bounds first.
  - I didn't measure the shader instruction count change.
- **Foliage Types:** `make_foliage_types.build()` made 47 Foliage Types and linked 910 sets across 2 fields; level saved (map 1.05 MB).
- Before/after: `Docs/Screenshots/update1_camp_roofs_ground.jpg`. The ground shots are at eye height and 10 m; a 50 m top-down view needs camera pitch, which `f1650.Fly` doesn't apply to the VR pawn.

## Update 1 packaged — 2026-11-30
- `Tools/package_win64.ps1`: "BUILD SUCCESSFUL", 5.3 min (iterative), cook 973 packages with 0 errors and the 3 known harmless warnings; 1.20 GB.
- **Packaged smoke test** (-nohmd, `?NewGame`): RTX 4050, map loads in 3.4 s, island instances from cache in 2.4 s. "Startup hold: 0.00 s (ground ready, 0 PSOs still to compile; pawn Z 94, ground Z 4)". 0 errors. The fire pit is visible and the greybox cone is gone.
- **Fixed in the same update:** the menu's paper, fonts and sounds weren't cooked, because nothing references them except by path, so the packaged title screen fell back to a plain font. DefaultGame.ini now always cooks /Game/UI and /Game/Audio/UI.
  - Repackaged in 1.3 min. The packaged title screen shows the paper leaf with IM FELL type.
  - Only "/Game/UI/Fonts/Font_Fell" is still reported missing, which is expected: the widget falls back to the runtime composite font.
- The desktop shortcut "Frontiers 1650" still points at `Builds\Windows\Frontiers1650.exe`.

## Update 2 (PC), part 1 — 2026-11-30 — small details from the update-1 shots
- **Campfire:**
  - The update-1 cobble ring read as white eggs, and Roanoke has no native rock, so the stones are removed.
  - **New flame:** ACampfire gets three crossed FlameCard quads (Engine plane, shown while lit) with the new `/Game/FX/M_FlameCard`. It's unlit, additive and two-sided: a procedural tongue with two octaves of value noise scrolling upward, yellow core to orange to red tips.
  - The fire light goes from 2500 to 1300; it was blowing the logs out to white. The existing light flicker (0.12 s) is kept.
  - **Not done:** an earthen hearth. The `M_HearthDecal` deferred decal drew as a striped grey square (its projection UVs weren't what the shader expects), so I removed it, and the grass now runs right up to the logs.
  - **Also not done:** embers and smoke. The flame cards are the cheap Quest-safe part.
  - `/Game/FX` is always cooked.
- **Marsh:**
  - Spartina and Needlerush are now three times as dense. Each point gets 2 clumps 35-80 cm away in the same CSV and set (`densify_marsh.py`, 79 files, +335,138 instances), so no new HISM components.
  - FT_Spartina and FT_Needlerush cull pushed from 45-60 m to 55-80 m.
  - MF_AntiTile on the mud layer (brown_mud_02, albedo only: that layer has no NH sample).
  - Island_Vegetation is now 992,748 instances; its cache went from 9.9 to 16.0 MB.
  - **Measured at the SW marsh survey spot** (desktop SM5, 72.9 %):
    - eye height: frame 4.03 -> 4.20 ms, GPU 3.00 -> 3.34 ms, draws 217 -> 235, prims 260.1k -> 260.3k;
    - from 27 m: frame 3.67 -> 3.75 ms, draws 100 -> 109.
    - Process memory 3.78 -> 3.95 GB.
- **Pale trunks:**
  - BlackGum and WaterOak use the bark atlas "whiteoak" strip; RedBay, WaxMyrtle and Yaupon stems use "smooth"; LiveOak uses "redoak". Real sweetgum and water-oak bark is grey-brown and furrowed, not white.
  - In `composite_bark_atlas.py`:
    - whiteoak 0.12 -> 0.055 linear luminance, warmer;
    - smooth 0.15 -> 0.08, grey-brown;
    - redoak 0.085 -> 0.07.
  - T_TreeBark_D/_N re-imported with settings kept. The brightest trunk pixels in the 10 m open-ground shot went from (136, 142, 137) to (117, 113, 96): grey-brown instead of grey-white.
- **Shrub clones:** RedBay, WaxMyrtle and Yaupon scale spread widened from 0.70-1.25 to 0.60-1.40, keeping each instance's rank (`widen_shrub_scale.py`, 123 CSVs). Yaw was already uniform. Per-instance colour variation isn't added; I didn't check whether the leaf material supports PerInstanceRandom.
- **Settings page:** "Run: click left stick to toggle" became "Run: stick click toggles", now on one line. The page title "Of Comfort & Controls" still wraps onto two lines.
- Shots: `update2_details_before_after.jpg` and `update2_settings_page.jpg`.

## Update 2 (PC), part 2 — 2026-11-30 — period props placed
- **Props:** 12 CC0 Poly Haven models, fetched by `SourceArt/Props/fetch_props.py` (raw files in the gitignored `_raw/`):
  - buckets: wooden_bucket_02 and _01;
  - stool: wooden_stool_02 (a low 27 x 18 x 18 cm stool);
  - crocks: planter_pot_clay and ceramic_pot;
  - wooden_bowl_02, carved_wooden_plate, wooden_spoon, wicker_basket_01;
  - cask: wine_barrel_01;
  - candlestick: wooden_candlestick;
  - plank chest: wooden_crate_01.
  - billet uses the game's SM_Bld_DeadfallLogSmall; chopping_block uses SM_Bld_Stump.
  - Left out as wrong for 1585-1650: jug_01 (floral china), the steel drums, a turned-leg stool and the 100k-triangle treasure chest.
- **`import_props.py`:**
  - The legacy FBX importer with Combine Meshes is needed: Interchange split the hoops, handles and lids into separate meshes, so only one part of each got placed.
  - LOD0 is reduced toward 5k triangles and 2 more LODs added. The candlestick came in at 199,492 triangles; LOD0 is now 9,974.
  - NDOP26 hulls added; props_manifest.json filled.
- **`place_props.build()`:** 84 props: cook 19, houses 40, yard 15, tents 6, wharf 4. Three bugs in it, fixed:
  1. Every ground trace started inside SkyDome, a huge Engine sphere with simple collision, so every prop floated at its trace start, 1.5-4 m up. It now ignores the sky dome and traces complex.
  2. Outdoor traces started 2.5 m up and landed on the cook tripod and barn eaves. They now start 60 cm up; houses and the wharf keep the higher start.
  3. "Lying" billets were pitched 90 degrees, which stood this already-horizontal log mesh on end. The script now keeps the longest axis horizontal.
  - It runs after the terrain collision answers (`import_props.place_deferred`).
  - Heights checked afterwards: tents 4-8 cm; cook props 6-11 cm, with the billet heap up to 82; house floors and furniture 0-80; the yard woodpile heap 0-80.
- **Not yet done:**
  - Roles with no CC0 period model on Poly Haven: jug (salt-glazed / Bartmann), tankard, iron pot/cauldron, linen sack, square case bottle, clay pipe, rope coil. These need Fab/Sketchfab candidates for neb's OK.
  - The billets use the full 2 m deadfall log, which is too big for split firewood.
- Shots: `Docs/Screenshots/update2_props.jpg`. The camp-area framing doesn't show the small props well.

## 0.3.23-dev — 2026-11-30 — the camp fire burns down (cloud, uncompiled / not run)
neb: "if we're being realistic, you wouldn't even have a fire in the daytime. It'd be embers. So over time, the fire should just slowly become embers and a pile of charcoal."
- **ACampfire rewritten** (`World/Campfire.h/.cpp`). State: `bLit` (wood burning), `FuelSeconds` (wood left), `EmberHeat` 0..1 (coal bed), `BurnedSeconds` (ash heap size), `WoodChar` 0..1, all SaveGame.
  - Burning: wood -1 s/s; coals build to full over `CoalBuildSeconds` (15 min); wood chars over `CharSeconds` (10 min).
  - Flame size follows the wood left (`sqrt(fuel / 10 min)`, 0.25..1). Flames take ~20 s to rise on new wood and ~30 s to die once it is gone.
  - Out of wood: the coals glow on and cool over `EmberLifeSeconds` (90 min) to cold ash. Wood dropped on coals at 0.12 or hotter catches by itself; on cold ash it needs `SetLit(true)` (which adds 5 min of kindling if empty). `SetLit(false)` douses everything.
  - Phases Flames / Embers / Cold (`GetPhase`, `OnFirePhaseChanged`, `OnFireUpdated` for Blueprints).
  - Cooking and warmth scale with flames + 0.8 x coals; coals still cook. Warmth never drops below the open-air target. Match cord lights from flames or coals hotter than 0.3.
  - Light: flickering orange with flames, a dim deep red from coals alone (7 % of full), off when cold.
- **The fire owns its look now** (so it can burn down): three `FireLog` components (mesh `LogMesh`, material `LogMaterial`) laid out procedurally: fresh logs leaned into a cone, feet 26 cm out; as the wood goes they get shorter (to 38 %), thinner (72 %) and slump from 55 deg to 7 deg, ending as charcoal stubs in the ash. A `CoalBed` mound (Engine sphere squashed, 50-85 cm across, 1.7-5 cm proud) grows with the wood burned. Flame cards shrink with the flame. Extra Blueprint components can join by tag (`Fire.Flame`, `Fire.Logs`, `Fire.Embers`, `Fire.Smoke`). Updates run at ~8 Hz only while anything is warm; 1 Hz gameplay timer as before.
- **`make_fire_burndown.py`** (editor): `/Game/FX/M_FireLog` (the deadfall log's own bark; "Char" spreads charcoal in patches with alligator cracks and a scorched band ahead of it; "Glow" lights the cracks, each cell breathing; cold charcoal greys in patches) and `/Game/FX/M_CoalBed` (masked, irregular edge; ash that whitens in the middle as more wood burns, charcoal lumps and grit, sooty rim; coals glow from the centre out under patches of ash skin). Sets the camp fire's assets, removes the separate `FirePit_Log_*` actors, and starts the camp as last night's fire: no wood, coals 0.6, 40 min burned.
- `Tools/preview_fire_shaders.py`: a numpy port of both shaders; `SourceArt/FX/fire_shader_preview.png` (coal bed hot / morning / cooling / cold; log char 0-1 hot and cold). It is a flat preview, not an engine render.
- `python3 Tools/static_check.py`: 0 errors, 0 warnings. **Not compiled.**

### 0.3.23 on neb's PC — compiled, run and shot (2026-11-30)
- **Compile:** `Build.bat Frontiers1650Editor Win64 Development`: Succeeded. No C++ fixes were needed in Campfire.h/.cpp.
- **Two Python fixes in `make_fire_burndown.py`, for the 5.7 API:**
  1. `get_used_textures` rejects a MaterialInstance, so the log's bark is read through the instance's texture parameters.
  2. `Actor` has no `rerun_construction_scripts`, so that call is now guarded.
- **First run log:** "log textures: T_Buildings_D, T_Buildings_N"; "M_FireLog + M_CoalBed made"; "1 campfire(s) set to embers; 3 FirePit_Log actors removed; level saved". No "could not set" lines.
- **What looked wrong in the first shots (embers, burning, cold):**
  1. The coal bed read as a pale grey-white plate about 1 m across: a smooth round dome with near-white ash.
  2. The charcoal read as a flat mosaic of tiles.
  3. The flame was a white candle tongue.
  4. In the second pass, the ash still looked silver-blue (sky specular on grey). The log ends burned out to white because the fire light was about 14 cm from them.
- **Fixes, three passes, each rebuilt and re-shot:**
  - `make_fire_burndown.py` (coal bed):
    - ash from 0.30 near-white to a warm mid grey of 0.15 / 0.138 / 0.122;
    - charcoal lumps 3.4 → 2.4 cm and scattered (coverage 0.5-0.3, not 0.6-0.22 of the bed), with lit tops, dark seams and an ash dusting;
    - glow kept inside each lump;
    - a wide sooty scorched rim;
    - a ragged outline (bigger wobble), with the mask cut well inside the mesh so its round silhouette never shows;
    - Specular 0.
  - `make_fire_burndown.py` (logs): bark × 0.7.
  - `make_fire_fx.py`: flame colours toned down (core 1.7 / 0.78 / 0.13, was 3.2 / 1.9 / 0.5). M_FlameCard is now edited in place: deleting it failed while the map that uses it was loaded. New `flame_only()`; `make_fire_burndown.build_all()` runs both.
  - `Campfire.cpp`:
    - flame cards 42 → 56 cm wide;
    - fire light moved from ~60 cm to ~1 m up;
    - coal bed mesh 55-85 cm across (the mask shows ~43-66 cm).
  - Setting Specular 0 on M_FireLog made a shader pair that D3D12 refused to build into a pipeline state. The editor stopped with a fatal error, twice, same hash. The log material keeps the default specular.
- **Shots:**
  - `SourceArt/Island/Previews/fire_burndown_{before,after}_{embers,burning,cold}_{1m,4m}.jpg` and `fire_burndown_before_after.jpg`. There is no "before" burning shot at 1 m: that frame was taken before the camera moved.
  - Desktop `-game`, `f1650.Fly` with camera pitch (the desktop camera now takes the Fly pitch; VR is unchanged).
  - States set with `set Campfire FuelSeconds/EmberHeat` and `ke * AddFuel 900`.
- **Still not right:**
  - The fire is not in the cook tripod's hearth; it is ~4.5 m away at the old slice spot. b856a04 moves it, in Job C.
  - The bed's edge is a hard cut against the grass.
  - The logs are smooth black cylinders.
  - In daylight the embers' glow barely shows, so embers and cold look almost the same from 4 m.
  - No night shot: there is no time-of-day control.



## 0.3.24-dev — 2026-11-30 — the island from survey data; the settlers' woodlot (cloud, not imported)
neb: "I also see that the forest is still really dense, and I want you to look up real vegetation maps and elevation maps to fit the terrain better."
- **Sources** (all US federal, public domain; fetch and cache in `SourceArt/Island/Tools/real_data.py`, data in `SourceArt/Island/Ref/real/`):
  - USGS 3DEP lidar bare-earth DEM, resampled to 7 m;
  - US Fish & Wildlife Service National Wetlands Inventory (NWI);
  - LANDFIRE 2016 Biophysical Settings (the pre-European reference vegetation) and the USFS model description for BpS 13610, Central Atlantic Coastal Plain Maritime Forest.
- **Island shape and heights** (`gen_island.py`, `F1650_TERRAIN=real`, the default; `=map` still builds the old traced island):
  - Land = NWI wetland, or upland above 0.3 m in the lidar. Only the north end and the Wanchese end are upland; the middle and south are estuarine marsh cut by tidal guts, with freshwater swamp forest patches. Surface: mud/marsh 7.59 km², forest floor 5.21, grass 0.83, sand 0.39.
  - Modern works removed: road embankments and ditches (morphological filter on the flats), causeways, the airport, spoil islets, the Pirate's Cove canals (returned to marsh). North shore grown ~100 m (real) for the erosion since 1650.
  - The camp moved 300 m (real) south of the Fort Raleigh earthwork so the settlement has land before the sound. Camp ground is 3.68 m above sea (was 2.97), so sea level is ~-368 cm in UE. Shore from the camp: ~248 m north, ~100 m east.
- **Forest structure** (`gen_scatter.py`): the upland is laid out in the five BpS 13610 classes by their reference shares (A shrub thicket 7 %, B young closed 22 %, C young open 7 %, D old open 13 %, E old closed 51 %). Closed stands have no herb layer and shrubs only at their edges; thickets and open stands carry the yaupon, wax myrtle and grass. Swamp forest from NWI forested/shrub wetland. Canopy cover measured on the result (target -> got): A 0.10 -> 0.07, B 0.70 -> 0.59, C 0.25 -> 0.28, D 0.50 -> 0.50, E 0.90 -> 0.85.
- **The settlers' woodlot.** The data alone left the woods round the camp as dense as before (closed live-oak forest is what BpS 13610 says grew there). A camp with a palisade, framed houses and a fire going all day would have cut the nearest woods first, so within ~110 m of the camp 78 % of trees are felled, fading out by ~175 m with an irregular edge. Pine, cedar, cypress and oak are cut first; crooked live oaks are spared more often. Each felled tree leaves a stump. Deadwood is gathered for the fire (fallen logs and branches -85 %), and grazing keeps the cut-over ground in grass with scattered shrubs. Within 150 m of the camp: trees 1,060 -> 586, shrubs and ferns 1,390 -> 539, stumps 21 -> 418, grass clumps 618 -> 2,068.
- **Creek** (`gen_creek.py`): re-routed down the real drainage gut the lidar shows south of the camp to the west-shore marsh. 497 m, 13 chunks, cuts tiles 01_11, 01_12 and 02_12.
- **Instances:** 1,153,715 in all (was 992,815): the much larger marsh adds Spartina and needlerush; the outer marsh spacing went from 3.6 to 4.6 m to hold the count. Canopy trees 95.3k.
- Previews: `SourceArt/Island/Previews/island_before_after_real_data.jpg`, `camp_crowns_before_after.jpg` (crowns from above, 500 m round the camp: before / real data / with the woodlot), `real_data_overview.jpg`.
- **Not imported or seen in engine yet.** The PC needs `reimport_island_v2.build()`, then `build_settlement` and `place_props` again (the ground under the camp moved).

## 0.3.25-dev — 2026-11-30 — fire in the hearth; props stop flying through the ground (cloud, uncompiled / not run)
neb: "fix the position of the fire because it is not in the fire pit ... And the deadfall props or sticks, every time you start up ... they are spazzing out and flying underneath the ground, and only one of them usually stays."
- **Fire position.** `build_vertical_slice.py` put the Campfire actor at (0, -300); `build_settlement.py` later put the cook tripod, whose mesh carries the hearth (stone ring, ash bed), at W(-250, 420) in the shore-facing frame, and never moved the fire. `build_settlement.py` now moves the Campfire to the tripod's centre, on the ground there, reruns its construction, and logs how far it moved. The tents face the hearth.
- **Props flying through the ground.** Causes found in the code:
  1. `AFrontiersPickup` turned physics on in `OnConstruction`, so placed props were saved simulating and started falling when the level registered, before the terrain tiles' collision existed (the same async build that dropped the player through the ground in 0.3.x).
  2. `place_props.py` jittered 9 (cook fire) and 14 (yard) billets in a 70 cm square and stacked every fifth 12 cm higher, so most started inside each other. On waking, the engine pushes overlapping bodies apart at an unlimited speed, which fired them through the ground. The one that "stays" is the one nothing overlapped.
  3. Other groups (4 casks, sacks, bowls) could overlap too, and props round the fire started inside the tripod's 1.8 m collision box.
- **Fixes:**
  - `AFrontiersPickup`: never simulating on load (`PostLoad` clears the saved flag) or spawn. A 4 Hz guard turns physics on (asleep) once a trace finds static ground under it, then checks at 1 Hz. It keeps the last resting place and puts the piece back if it ends up more than 2.5 m below it with ground above it (log line "fell through the ground"). Continuous collision (CCD) on. Depenetration capped at 40 cm/s (`MaxDepenetrationSpeed`), so touching pieces ease apart instead of kicking.
  - `place_props.py`: billets are stacked woodpiles (rows of 5, 4, 3, 2, all lying the same way, each row in the grooves of the one below with clearance). Every other prop gets a footprint and is re-drawn up to 24 times, or left out, rather than overlap one already placed or the tripod's hearth box. Each prop is set by its bounds 0.5 cm above the ground.
- `python3 Tools/static_check.py`: 0 errors, 0 warnings. **Not compiled or run.** PC: compile, `build_settlement` + `place_props`, then a `-game` run with `f1650.Pickups.Report` after 60 s.

## 0.3.26-dev — 2026-11-30 — modelled matchlock and flintlock, musket kit, from neb's sheet and atlas (cloud, uncompiled / not imported)
neb: "model the things I sent you with their texture atlases and 2 UV channels ... UV channel 0 for textures and UV channel 1 for light maps" and "your matchlock you made looks absolutely terrible".
- `SourceArt/Weapons/Tools/gen_guns.py` (Blender bpy) builds 11 meshes in AFrontiersFirearm's actor frame:
  - **Matchlock musket**, 155 cm: walnut full stock with a deep butt; octagonal-to-round tapered barrel with a muzzle swell and an open bore; iron butt plate, lock plate, pan with fence, trigger and guard; two bands, brass ramrod pipes, wooden ramrod, sling ring. Separate **serpentine** (S-arm, jaws, a burning match and a hanging length of cord) and swivel **pan cover**.
  - **Flintlock musket** (English-lock / doglock era), 148 cm, slimmer stock. Separate **cock** (jaws, screw, leather-wrapped flint, dog catch) and **frizzen** (steel and pan cover in one).
  - **Kit:** ramrod, powder horn with a brass spout (priming flask), bandolier charger ("apostle"), bandolier with twelve chargers, leather shot bag.
  - Triangles: stocks ~2.5k each, serpentine 534, cock ~300, kit 48-560, bandolier 3.2k.
- **UV0** samples neb's atlas: one board for the stock (grain along the gun), dark iron, greyer iron, brass, horn, leather and rope cells. **UV1** is an authored lightmap: one true-scale island per part, shelf-packed, no overlaps. Every mesh has UCX convex hulls.
- Preview (Blender Cycles, flat lighting, not the engine): `SourceArt/Weapons/Previews/guns_preview.jpg` shows both guns, both locks at rest and at fire, and the kit.
- **C++:**
  - `AFrontiersFirearm` gains `StockArt`, `SerpentineArt`, `PanCoverArt`, lock angles (rest / fire / cocked), the pan cover hinge and open rotation, and `MatchTipLocal`. The match glow and the light-the-match zone now ride on the serpentine.
  - Pan and pivot moved to the modelled lock: pan (14.5, 2.7, 3.4), pivot (8, 2.7, 0.6).
  - `AReloadTool` gains `ArtMesh` + `ArtTipLocal`.
- `Content/Python/import_guns.py`: imports the atlas (4K; the Quest profile caps it at 2K) and `M_NebAtlas` (fully rough, no metal). Imports the meshes with lightmap index 1 and no generated lightmap UVs. Sets the art on BP_Firearm_Matchlock / _Flintlock, BP_Ramrod, BP_PrimingFlask and BP_PowderCharge, and on plain placed guns and tools, then saves the level.
- `python3 Tools/static_check.py`: 0 errors, 0 warnings. **Not compiled or imported.**

## 0.3.27-dev — 2026-11-30 — one building atlas look; hearth ring of log ends; firewood-size billets (cloud, not imported)
neb (12:22 PM): "use a consistent texture atlas across all the buildings" — the meeting house's huge dark vertical planks didn't match the two thatched clapboard houses.
- `gen_buildings.py`: MeetingHouse is now clapboard walls + thatch roof (was vertical planks + shingles), like the settlers' houses. FieldBarn and BoatShed walls are clapboard too (vertical boards only inside the boat shed, and on doors, shutters and gates). The Governor's house keeps its shingle roof. Everything stays on the one `T_Buildings_D` atlas / `MI_Buildings_Atlas`.
- CookTripod: the pale fieldstone ring under the pot is now a ring of bark-covered log ends (Roanoke has no native rock).
- `gen_guns.py`: new `SM_Prop_Billet`, a 45 cm quarter-split firewood billet (44 tris, 1 hull) on neb's atlas (bark outside, walnut split faces and end grain), UV0 atlas / UV1 lightmap. `import_guns.py` imports it; `props_manifest.json` points `billet` at it instead of the 2 m deadfall log.
- Regenerated: MeetingHouse 1564 tris (LOD0), FieldBarn 448, BoatShed 238, CookTripod 228; previews in `SourceArt/Buildings/Previews/`. MeetingHouse preview checked by eye: clapboard and thatch.
- Not imported or seen in engine yet.

## 0.3.28-dev — 2026-11-30 — musket stocks read as walnut (cloud, not imported)
In engine the matchlock stock looked grey and slab-sided: the `walnut` cell was a nailed vertical board, so nail rows and board edges ran across the stock as bands.
- `gen_guns.py`: `walnut` now samples the warm horizontal board between the nails in neb's atlas (u 0.022–0.212, v 0.222–0.250), with the grain mapped along each part's length (`GRAIN_U`). Stock sections are rounder (16 sides, superellipse power 2.6 instead of 14 / 3.0).
- Regenerated all weapon FBX and `Previews/guns_preview.jpg` (checked by eye: brown stocks, grain along the length).

## 0.3.29-dev — 2026-11-30 — wheellock pistol; the gun art's own material wins (cloud, uncompiled / not imported)
- **Why the musket looked grey in engine:** `BP_Firearm_Matchlock` / `_Flintlock` (from `build_blueprints.py`) still had the placeholder walnut / iron material instances set on the StockMesh, SerpentineMesh and PanCoverMesh components, and those overrides painted over the atlas material on the imported meshes. The barrel showed the same wood. `AFrontiersFirearm::ApplyArt` and `AReloadTool::ApplyArt` now call `EmptyOverrideMaterials()` on any component that gets modelled art.
- `AFrontiersFirearm` gains per-gun **Layout** properties (`MuzzleLocation`, `PanLocation`, `LockPivotLocation`, `WristGripLocation`, `BodyExtent`, `MassKg`, `bHasForeGrip`). The defaults are the muskets' old constants, so the muskets don't change.
- `gen_guns.py`: **wheellock pistol** from neb's guns sheet (row 3). It has a ball pommel with a ring, a wheel with its hub, spindle and bridle outside the lock plate, the pan on the wheel, a belt hook, and a ramrod with a brass pipe. `SM_Gun_Wheellock_Stock` is 2362 tris with 3 hulls. `SM_Gun_Wheellock_Dog` is 280 tris and holds the pyrite; it is pivoted in front of the pan, and pitch 0 puts it down on the pan. `SM_Gun_Wheellock_PanCover` is 56 tris. All are on neb's atlas (UV0) with a lightmap (UV1), and `Previews/wheellock_preview.jpg` was checked by eye.
- `import_guns.py` imports the three meshes and creates `BP_Firearm_Wheellock`. It uses the flintlock state machine, with spanning standing in for cocking: the dog is off the pan at rest (-60) and on the pan when spanned. It has 1.3 kg, no fore grip, and the pistol's layout. One pistol is placed beside the first long gun in the level. The wheel does not spin yet.
- `python3 Tools/static_check.py`: 86 files checked: 0 errors, 0 warnings. **Not compiled or imported.**

## 0.3.30-dev — 2026-11-30 — 23 props from neb's prop sheet on neb's atlas (cloud, not imported)
neb: "model the things I sent you with their texture atlases and 2 UV channels".
- `SourceArt/Props/Tools/gen_props.py` reuses the gun builder: UV0 is neb's atlas, UV1 an authored lightmap, plus UCX hulls. It adds atlas cells `oldboard`, `burlap`, `ticking` and `redcloth`. The 23 meshes, with LOD0 tris:

  | Mesh | Tris |
  |---|---|
  | Workbench (vise, plane) | 196 |
  | Sawhorse | 112 |
  | WashTub | 636 |
  | Crate and CrateSmall | 96 / 96 |
  | PowderKeg | 462 |
  | horn Lantern | 308 |
  | TanningRack with a laced hide | 248 |
  | ChoppingBlockAxe | 92 |
  | HandTools (bow saw, hammer, auger, pincers) | 244 |
  | Bedroll | 364 |
  | Pike (16 ft) | 72 |
  | Cannon (saker on a field carriage) | 2110 |
  | Cannonballs | 1680 |
  | Bales | 152 |
  | FencePostRail (3 m bay) | 53 |
  | FenceWattle (2.4 m hurdle) | 1062 |
  | FenceSplitRail (worm-fence panel) | 60 |
  | Signpost | 84 |
  | Well (board-cribbed, windlass, bucket, roof) | 576 |
  | Handcart | 1436 |
  | BrushPile | 722 |
  | LogStack | 396 |

  `preview_props.py` writes `SourceArt/Props/Previews/props_preview.jpg`, which I checked by eye.
- `gen_guns.py`: `MB.box` takes an optional yaw.
- `Content/Python/import_neb_props.py` imports them to `/Game/Art/Props/Neb` on `M_NebAtlas` with lightmap index 1, then re-runs `place_props`. `import_guns.import_meshes` now takes a mesh list, an FBX dir and a destination.
- `place_props.py` changes:
  - Big props are static mesh actors (`STATIC`); the small ones are pickups.
  - Fence `RUNS` are laid bay by bay along the anchor's axis.
  - New vignettes: the barn yard (workbench, sawhorse, tub, tanning rack, handcart, log stack, brush pile, crates, bales, a wattle garden fence and a post-and-rail run), the gate (signpost, cannon, balls, powder keg), the camp (a well and a tub by the cook fire) and the tents (bedroll, lantern, pike).
  - `chopping_block` is now the block with an axe in it.
- Notes in `HISTORICAL_REFERENCES.md`. Not imported or seen in engine.

## 0.3.31-dev — 2026-11-30 — atlas props raised toward the scanned props (cloud, not imported)
neb chose to bring the props on their atlas up to the photoscanned props, rather than moving everything onto the atlas ("semi-realism, but still aiming for that realism"; "use the 2K and 4K ... atlases that I gave you").
- `SourceArt/Weapons/Tools/make_atlas_maps.py` derives two maps from each of neb's atlases. The 4K maps come from neb's 4K file and the 2K maps from neb's 2K file:
  - `T_NebAtlas_D_*`: the large-scale painted light divided out at 65%, keeping each region's mean brightness.
  - `T_NebAtlas_N_*`: an OpenGL-convention normal map built from the luminance detail at two scales (grain, pitting, weave, rivets).
  - Previews: `Textures/atlas_maps_preview.jpg` and `atlas_maps_crop.jpg`.
- `M_NebAtlas` (`import_guns.material()`) now uses `T_NebAtlas_D_4K` plus the `T_NebAtlas_N_4K` normal map. It stays fully rough with specular 0.35. Quest's texture cap gives the 2K mip.
- Shape changes (staved tub, keg and well bucket now map neb's upright-plank cell, so the grain runs up the staves):
  - `MB.box` chamfers edges by default: 12% of the smallest side, at most 1.2 cm, and none for parts under 1.5 cm.
  - Prop beams are octagonal (hewn), staved barrels and tubs have 24 sides, logs 14, posts 10.
  - Regenerated all gun and prop FBX. The 23 props total 14,260 tris.
- `preview_guns.py` and `preview_props.py` render with the same de-lit atlas and normal map, fully rough.
- **Fix after the PC import (0c82c5c, `d33_matchlock.jpg`):** in engine the stock, sawhorse and tub showed zebra stripes. The cause was the `walnut` cell's height: it spanned the board's cracks, which then wrapped round each part. `walnut` is now a thin crack-free sliver of the same board (v 0.2427–0.2476), stretched along each part's length into long grain streaks. Staved items use neb's narrow upright boards with thin joints (`staves`, with the nails cropped off). Quick renders of the tub, sawhorse, workbench and stock were checked.
- **Fix after the second import (cc84b29, `d11_matchlock.jpg`):** the zebra stripes were gone, but the stock read blond and blotchy, nearly white at the fore-end. `make_atlas_maps.oiled_walnut()` now sets the walnut sliver (with a mip margin) in `T_NebAtlas_D_*` to one oiled-walnut tone (#5C3A21) and keeps 70% of the fine grain. Quick render checked. Only the D textures change; the meshes are the same.
- **Fix after the third import (620f520, `d0e_matchlock.jpg`):** the barrel and lock plate read frosty blue-white. The de-light gain had lifted dark cells toward their bright neighbours (up to 1.8×). The gain is now capped at 0.6–1.12, and the `iron` cell is set to one dark browned-iron tone (#33302E) keeping 60% of its pitting. Gun preview checked.

## 0.3.32 — inside-out faces on cloud-built props and guns (2026-11-30)
- neb saw inside-out faces on the well and props in VR. The shared mesh builder (gen_guns.make_object) now welds a copy of each mesh, finds every closed part and turns any face pointing into it outward (`outward_flips`), keeping UVs. Open shells are left as authored.
- Regenerated all 23 props, 3 guns, kit and billet FBX. Faces turned: e.g. crate 208/208, well 570, matchlock stock 816. Needs re-import on the PC; not yet seen in the headset.

## 0.3.33 — PCVR fixes after neb's headset test (PC, 2026-11-30)
neb played the packaged build over Quest Link. They couldn't move, the menu sat at knee height, there were flipped faces, no wind and no sound, and the hands were the old ones. I watched the session through ADB headset captures and the PC mirror; frames are in `SourceArt/Island/Previews/playtest_*.jpg`.
- **No controller input:** the log said "No mapping context provided in the OpenXR Input project settings". OpenXR builds its actions from `EnhancedInputDeveloperSettings.DefaultMappingContexts` at session start, so it never saw the character's runtime-built context.
  - `make_input_assets.py` makes `/Game/Frontiers/Input/IA_*` and `IMC_Frontiers_Default`: 20 Touch key mappings, a 0.15 stick dead zone, and thumb-rest touches.
  - `DefaultInput.ini` lists that IMC.
  - The character loads those assets (the runtime build stays as a fallback) and adds the desktop keys as a second runtime context.
- **Menu at knee height:** the start menu opened before the HMD pose arrived. It is now re-placed at 5 Hz until the head is 1 m above the VR origin.
- **Turning:** snap 15 / 22.5 / 30 / 45 / 60 / 90 deg; smooth 30-240 deg/s in 8 steps.
- **Spawn inside the well:** `place_props` keeps 4.5 m round each PlayerStart clear (cloud 398be08); the well and wash tub moved to the far side of the tripod.
- **Flipped faces:** the cloud regenerated the prop and gun FBX with outward faces (d24ff29); re-imported here.
- **Sound:** the map had no `FrontiersAmbience` actor; `setup_ambience` re-run.
- **Wind:** `MPC_Wind.WindStrength` was already 1.0, so the missing sway is not the global strength (see below).
- **Hands:** PolyOne "Free Pack - VR Hands (Rigged)" (Fab, free) on both hand components (`setup_hands_poly1.py`).
  - The pack is one skeletal mesh carrying both hands; each component hides the other hand's root (`UFrontiersHandVisualComponent.HideBone`).
  - Finger bones are found by name format (`BoneNameFormat` "J_Right_Hand{Finger}{N}").
  - The grip offset and curl axes come from the reference pose; it is scaled to an 18.5 cm hand.
- **Not done:** cloud panning, the grass "mush" (only probed), the stutter (PSO caching was already on), and tree/grass wind (the island meshes' vertex colours or WPO still need checking).
- **Not checked in the headset yet.**

## 0.3.35 — laser clicks and walking (2026-11-30, cloud, uncompiled)
- neb's third PCVR test: the laser showed on the board but no button clicked, and the stick didn't walk (the gatehouse frame was reached another way).
- Menu laser: VR pointer uses EWidgetInteractionSource::Custom. AFrontiersMenuActor traces only its own board every frame and passes the hit with SetCustomHitResult, so hand meshes, palm sensors or anything else blocking Visibility can't swallow the trace.
- Walking: the move stick re-enables MOVE_Walking if the pawn is still in MOVE_None after the startup hold (the title flow could leave it off). Logged once.

## 0.3.36 — musket drill board, prop scale audit (2026-11-30, cloud, uncompiled)
- neb: "no clear instructions on how to load and fire the muskets". New AFrontiersDrillBoard (World/DrillBoard): a board at the range that watches the nearest musket (a held one first) at 4 Hz and lights the next step of its drill (powder, ball, ram N strokes, open pan + prime, light match / cock + close frizzen, fire), with a wet-powder warning. Content/Python/setup_drill_board.py places it beside the firing line with a dark-wood backing (M_DrillBoard).
- neb: crates at the dock and benches out of scale. Content/Python/scale_audit.py compares every known prop's largest dimension with its real size and rescales outliers (outside 0.7x-1.4x), keeping it on the ground.
- gen_buildings.py: `wind_outward` turns any face wound against its authored normal. Ran over all buildings: none were inverted (no FBX change).

## 0.3.38 — visible body (2026-11-30, cloud, uncompiled)
- neb: "a clear and visible body ... holsters and inventory slots on my chest". SourceArt/Body/Tools/gen_body.py builds SM_Body_Torso (1,698 tris, neb's atlas): buff coat, belt with brass buckle, bandolier over the left shoulder with six chargers on the left chest (BandolierZone), shot bag on the right hip (ShotBagZone), snapsack on the left back hip (SatchelZone), leather frogs at both hip holsters. No arms, no collision, no shadow.
- AFrontiersVRCharacter::BodyMesh on BodyRoot. UpdateBody: the body follows head yaw only past 40 degrees of slack and eases back while walking; the waist sits 6 cm behind the eyes so the chest is under the chin.
- gen_guns MB.grid: `tiles` / `vtiles` repeat a cell round and along big surfaces (the coat's hide at its real grain size).
- Content/Python/import_body.py imports it to /Game/Art/Body. Preview: SourceArt/Body/Previews/body_preview.jpg.

## 0.3.39 — handling sounds (2026-11-30, cloud, uncompiled)
- neb: items should have sounds "when I drop it or move it around". SourceArt/Audio/gen_impacts.py synthesises 8 impact sounds in-project (modal synthesis: wood knocks, iron clanks, soft sack/leather thuds), no third-party audio.
- UFrontiersImpactAudioSubsystem (World/): hooks the root body of every actor with a UGrabbableComponent, placed or spawned, and plays a knock / clank / thud at the hit point scaled by the hit's change in speed (silent under 60 cm/s, 0.12 s cooldown per body, lighter items pitched higher). Material from tags / class / label / mesh name.
- Content/Python/import_impact_audio.py imports them (ADPCM, ATT_Impact 3D attenuation). /Game/Audio/Impact always cooked.

## 0.3.40 — build mode shows ghosts, more buildables (2026-11-30, cloud, uncompiled)
- neb: "I pressed B ... it popped open a build menu, but nothing showed up", and wants "ghost opacities" like Green Hell / The Forest.
- The build aim now comes from the right controller's aim pose (it used the grip, which points down at the floor).
- Previews draw every mesh with M_BuildGhost (translucent, fresnel rim): green when the spot is clear, red when blocked. A placed blueprint waiting for logs stays ghosted until it is built. Content/Python/setup_build_ghost.py makes the material.
- The palisade preview shows all its logs (it showed only the footprint box). Built logs use the bark prop material.
- Placement only fails on a pawn or a real obstacle (50 cm to 40 m across). Ground tiles, grass and the sky dome no longer block it.
- New buildables from neb's props: woodpile (4 logs), drying rack (3), workbench (4), sawhorse (2). In build mode with an empty right hand, A cycles the structure.

## 0.3.41 — hands fit what they hold, musket loading you can see, test controllers (2026-11-30, cloud, uncompiled)
neb's 8:43 PM list: grip poses like Pavlov / Blade & Sorcery, no floating items, grab only on the object, simple
collisions, merged island tiles, Quest vs PC settings and an APK, a musket you can actually load, and tests run by us.
- **Grabbing** (Interaction/):
  - The palm must touch the object's own blocking shapes (`TouchDistance` 6 cm; the PC's 0.3.38 rule now ignores overlap sensors such as the muzzle and pan, and uses the bounds box for complex-only meshes). Doors, levers and climb holds keep their handle radius.
  - Free grips pull the touched surface into the palm (`bPalmToSurface`): thin things are centred in the fist, broad ones stop at the palm. Nothing floats.
  - Item actors are taken wherever they are touched (reach measured to their surface) instead of near their centre.
  - Fingers fit the object: four finger lanes are traced through it where it will sit in the hand, and each finger closes until it meets it (a 2 cm haft closes the fist, a 12 cm ball half closes it, nothing under a finger closes it fully). Authored poses stay for the musket wrist (index on the trigger), forestock and pinch (items under 7 cm).
  - Snap grips can slide along a handle (`SlideHalfLength`) at the authored hand angle.
- **Musket loading** (Weapons/):
  - The charger's cap is its own mesh (gen_guns `apostle` part=body / cap, SM_Kit_ApostleBody / Cap). Trigger or A/X pulls it up its cords.
  - Tip the open charger spout-down over the muzzle and grains pour out (UPowderStreamComponent: up to 70 instanced grains, CPU-integrated only while falling, no Niagara asset). The barrel takes a charge once 75% has gone in; powder poured elsewhere is spilled.
  - The priming flask pours too; the pan's priming heap (PanPowderMesh) grows as it fills and goes when it flashes or spills. Touching no longer loads.
  - The musket's hint is plain words now ("1. POWDER: muzzle up. Take a charger from your chest, pull the trigger to uncap it, tip it over the muzzle") plus a checklist line, and it floats over the gun facing your eyes while held (AFrontiersVRCharacter::HeldHint). The old state dump stays in DescribeState for logs.
  - Content/Python/setup_musket_fx.py makes M_PowderGrain and imports the split charger.
- **Quest / PC detection:** DefaultDeviceProfiles.ini Android matching rules: Quest 3 / 3S get Oculus_Quest3, other Quests Oculus_Quest2. The exe keeps the PC VR defaults. Tools/quest_update.ps1 packages the APK and installs or updates it over USB or Wi-Fi (needs the Android toolchain, not installed yet).
- **Test controllers** (Core/FrontiersTestCommands.cpp): `f1650.Test.Grab`, `f1650.Test.Drill [flint]`, `f1650.Test.Build` and `f1650.Test.All` drive the real pawn in a desktop -game run. They place the motion controllers and press buttons through Enhanced Input injection on the same Input Actions the Touch controllers use. They log PASS/FAIL per step plus a summary, and save screenshots of the key moments.
- **Editor scripts for the PC:**
  - Content/Python/collision_audit.py gives every prop / kit mesh without simple shapes convex hulls and moves complex-as-simple off everything but the terrain.
  - Content/Python/merge_island_tiles.py merges the terrain tiles in 2 x 2 blocks, keeping LODs and ground collision. It is reversible; keep it only if draw calls and triangles both improve.

## 0.3.42 — Roanoke axe, 1650s (2026-12-01, cloud, not imported)
- neb's concept sheet (SourceArt/Props/Ref/RoanokeAxe_Sheet.png): "model this in the cloud and send previews ... in 2k in a studio setting".
- SourceArt/Props/Tools/gen_axe.py (Blender 5.3 bpy) builds SM_Tool_RoanokeAxe: 55 cm, curved hickory haft with a swelled knob, forged iron head (poll, eye, cheeks tapering to a flared bit, honed edge), haft end and wedge 5 mm above the head.
  - LOD0 1196 / LOD1 560 / LOD2 208 tris (sheet targets 1200 / 600 / 240). One material. UV0 atlas, UV1 lightmap (checked: no overlaps). Two UCX convex hulls (haft, head).
  - Every part checked outward in the script: 0 faces flip under a normals recalc, positive volume, no open edges (FBX/axe_meta.json).
  - 1024 maps baked in Cycles from a high-res bevelled copy with procedural oiled hickory and forged iron: T_RoanokeAxe_BC (sRGB), _N (OpenGL, flip green), _ORM (R AO, G rough, B metal).
- render_axe.py renders 2K studio previews from the exported FBX + maps (Previews/RoanokeAxe_*.jpg); sheet_axe.py makes the contact sheet.
- Content/Python/import_axe.py imports mesh + LODs + maps, makes M_RoanokeAxe and puts the axe on BP_Hatchet (Haft = axe at scale 1, HeadMesh hidden, HeadZone moved onto the bit). Not run yet: needs the PC editor.

## 0.3.43 — Roanoke felling axe and pickaxe (2026-12-01, cloud, not imported)
- neb's two sheets ("Roanoke Felling Axe", "Roanoke Pickaxe", SourceArt/Props/Ref/): "Do these two next".
- gen_axe.py now takes a tool name (hatchet | felling | pickaxe); the hatchet's output is unchanged (same tris, volumes, UVs).
  - SM_Tool_FellingAxe: 85 cm, swelled-knob haft, larger flared head. LOD0 1392 / LOD1 700 / LOD2 280 tris (targets 1400 / 700 / 280). 2 UCX hulls. Haft UV strip in two rows (85 cm at ~22 px/cm).
  - SM_Tool_Pickaxe: 80 cm, straight haft through a square eye boss, drooping pick point (+Y) and chisel arm, swept chamfered sections. LOD0 1196 / LOD1 584 / LOD2 240 tris (targets 1200 / 600 / 240). 3 UCX hulls (haft, each arm with the boss).
  - Both: one material, 1024 BC / N / ORM baked from high-res sources; every part outward (0 flips, positive volume, no open edges); no UV0 or UV1 overlaps.
- render_axe.py / sheet_axe.py take the tool name too: Previews/FellingAxe_*.jpg, Previews/Pickaxe_*.jpg and their contact sheets.
- import_axe.py imports all three and sets up BP_Hatchet, BP_FellingAxe and BP_Pickaxe (AMeleeTool children; the pickaxe drops the "Axe" tag so it does not fell trees). Not run yet; the two new Blueprints are not placed in the level.
