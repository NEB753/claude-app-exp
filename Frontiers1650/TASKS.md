# Tasks — Frontiers: 1650

Status key: **Written** = code exists, never compiled · **Compiled** · **Tested** (say how: PIE / VR Preview / Quest) · **Incomplete** · **Blocked** (say on what).
As of 2026-11-29 the C++ module **compiles** (UE 5.7.4, `Frontiers1650Editor` Win64 Development, MSVC 14.44, on the creator's PC). **Nothing has been run or tested yet**: no editor session, PIE, VR Preview or device test.

## Milestone 1 — vertical slice
| # | Feature | Status | Where | Notes / blocker |
|---|---|---|---|---|
| 1 | UE 5.7 project (retargeted from 5.5), OpenXR, Enhanced Input, Quest config | Written | `.uproject`, `Config/` | Settings unverified in editor |
| 2 | VR player (HMD-follow capsule, hands, body holsters) | Compiled | `Core/FrontiersVRCharacter` | |
| 3 | Smooth locomotion, sprint, snap/smooth turn, teleport, left-handed mode | Compiled | same | No comfort vignette yet |
| 4 | Climbing (Climbable tag or Climb grips) | Compiled | `Interaction/FrontiersHandComponent` | No climbable content placed yet |
| 5 | One/two-handed grabbing, snap/free grips, weight, throw | Compiled | `Interaction/` | Hand poses are an enum; no hand meshes/AnimBP yet |
| 6 | Haptics | Compiled | `UFrontiersHandComponent::PlayHaptic` | |
| 7 | Holsters (hips, back) | Compiled | `UHolsterComponent` | |
| 8 | Physical inventory (satchel, bandolier, shot bag, chest) | Compiled | `Inventory/` | No visual satchel mesh |
| 9 | Doors, drawers, levers | Compiled | `AConstrainedInteractable` | Door placed by level script |
| 9b | Momentum hinged doors (grab-follow spring, throw on release, friction, stop bounce, latch catch, haptics, events, save) | **Compiled, placed** | `Interaction/FrontiersHingedDoor`, `BP_Door_<House>`, `BP_Door_GateLeafL/R` | Leaves seen hinged at the set Angle in -game; swinging by hand not tested yet (VR/PIE) |
| 9c | Furnished house interiors (hearths, beds, tables, chests, casks; Governor's loft + climbable ladder) | **Imported, seen (desktop)** | `gen_buildings.py`, `import_buildings.py`, `BP_Ladder` | Small house interior screenshot; ladder placed at the `Ladder` socket, climbing not tested; earth floor and interior shade still missing (KNOWN_ISSUES) |
| 9d | In-VR menu: Graphics page (quality, resolution, MSAA, shadows, view distance, detail, textures, FPS) and World & Sound page (hunger/thirst, mist, volume, nature sounds, waypoints, return to camp); saved to slot "Settings" | Written | `UI/FrontiersSettings`, `UI/FrontiersMenuWidget` | Opens on the left menu button (pause page). Uncompiled |
| 9e | Hand models with procedural finger curl (controller-driven when empty, per-grip poses when holding) | Written | `Interaction/FrontiersHandVisualComponent` | Needs hand skeletal meshes set in the player BP (VR Template MannyXR hands); curl axis/sign to verify per rig |
| 9f | Island ambience (wind, surf toward nearest shore, birds, insects, random calls, muffled indoors) | Written | `Audio/FrontiersAmbience`, `Content/Python/setup_ambience.py` | Needs CC0 sounds in /Game/Audio/Ambience |
| 9g | Texture caps: Quest 2048, PC 4096 | Written (config) | `Config/DefaultDeviceProfiles.ini` | Verify in editor Texture stats / on device |
| 10 | Matchlock musket with physical reload | Compiled | `Weapons/FrontiersFirearm` | Placeholder geometry, no FX/sound assets |
| 11 | Flintlock variant | Compiled | same (`Lock = Flintlock`) | Not placed in level |
| 12 | Ballistics, damage, impulse | Compiled | `Weapons/BallisticsSubsystem` | `f1650.DebugBallistics 1` to draw |
| 13 | Misfire, hang-fire, fouling, wetness, wear | Compiled | `FFirearmTuning` | Wetness not driven by weather yet |
| 14 | Hatchet / melee by swing speed | Compiled | `Weapons/MeleeTool` | |
| 15 | Shooting range with scoring targets | Compiled | `World/ShootingTarget` + level script | |
| 16 | Wood (chop trees → logs) and food (berries, groundnuts, fish) | Compiled | `World/HarvestableResource`, items | Fishing itself not implemented (raw fish placed) |
| 17 | Hunger, thirst, stamina (+ health, warmth) | Compiled | `Survival/SurvivalComponent` | |
| 18 | Eat at mouth, drink from stream, cook over fire | Compiled | Character, Campfire | |
| 19 | Campfire (fuel, embers, warmth, match lighting) | Compiled | `World/Campfire` | No fire-starting tool yet (starts lit) |
| 20 | Buildable + damageable structure (palisade) with preview & snapping | Compiled | `Construction/` | Ghost uses wireframe box |
| 21 | Pooled debris | Compiled | `DebrisPoolSubsystem` | |
| 22 | Save / load (quick + autosave) | **Tested (headless)** | `Save/` | 2026-11-29: `-game -nullrhi -nohmd` run autosaved at 180 s (`Save 'Auto': ok (36 placed, 0 dynamic, 0 consumed)`), and the next run loaded it (`Loaded 'Auto' (36 placed, 0 dynamic)`). No player input or dynamic actors were involved; quicksave not exercised |
| 23 | Forest scatter (HISM, culling) | **Seen (desktop)** | `World/ProceduralForest` | 2026-11-29: 10 canopy species (1796 trees) + 6 understory (7,160 instances, fern-heavy) from `Species`; seen in a desktop `-game` window around the clearing. Volumetric-lightmap lit; lighting not built. Not measured on Quest |
| 24 | Settler's house greybox | Compiled | `World/PlaceholderCabin` | Roof orientation unverified |
| 25 | Level builder script (250 m clearing) | **Tested (headless)** | `Content/Python/build_vertical_slice.py` | 2026-11-29 via `UnrealEditor-Cmd -run=pythonscript`: 0 errors, every property set, `/Game/Maps/VerticalSlice` saved (58 actors). Layout not yet looked at in the viewport |
| 26 | Baked lighting setup | Written (script) | level script | Sun lowered to a late-afternoon angle and warmed; static sky light; warmer fog; unlit gradient sky dome (no SkyAtmosphere: needs Mobile HDR). Lighting **not built** yet (Build > Build Lighting Only) |
| 27 | First successful compile | **Compiled** (Win64 editor) | `Source/` | 2026-11-29, UE 5.7.4 `Frontiers1650Editor` Win64 Development: `Result: Succeeded` after 2 fixes (see CHANGELOG 0.1.2-dev). `Frontiers1650` Win64 game target also compiles (2026-11-29). Android not built |
| 28 | Android APK | **Blocked** | — | Needs Android SDK/NDK/JDK + compiled project |
| 29 | Quest 2 test at 72 FPS | **Blocked** | — | Needs APK + headset; measure with OVR Metrics |
| 30 | Hand meshes, poses, AnimBP | Incomplete | — | Use free/CC0 hands or author; record in ASSET_ATTRIBUTION.md |
| 31 | Audio (shot variants, ambience) | Incomplete | — | Asset slots exist on the firearm |
| 32 | Niagara smoke / pan flash / fire | Incomplete | — | Asset slots exist; keep overdraw low |
| 33 | Input mapping assets (IMC/IA) | Incomplete | — | Runtime defaults exist; author assets for rebinding |
| 34 | Comfort options menu (in-VR) | Compiled (game target) | `UI/`, character | The Settings page of the VR menu (row 35) cycles turn mode, snap angle/turn speed, move direction, teleport and handedness. Never run |
| 35 | VR menu: title screen + pause menu | **Seen (desktop)** | `UI/FrontiersMenuWidget`, `UI/FrontiersMenuActor`, character | Title board rendered in a desktop `-game` window (2026-11-29 screenshot: title, New Game, Settings, Quit; Continue hidden with no save). Clicking, pause menu, settings and VR laser not yet exercised. Left Menu button opens it; quick-load moved into it |
| 36 | Spawn / continue / respawn flow | **Partly seen (desktop)** | `Core/FrontiersGameMode`, character | `?NewGame` run: player spawns at camp, intro card shows and closes (screenshots). Continue, respawn-on-death and the VR fade are untested; camera fades may not show on Quest with Mobile HDR off |
| 37 | Wind foliage master material | Created; renders (desktop) | `Content/Python/build_foliage_materials.py` → `/Game/Materials/Foliage` | Used by every tree via MI_Tree_Bark/Leaf/Impostor; trees render in the desktop window. Wind motion not yet looked at; Quest shader cost unmeasured |
| 38 | Tree set (16 species, LOD0-3 + billboard) | **Imported, verified** | `SourceArt/Trees`, `Content/Python/import_trees.py`, `verify_trees.py` → `/Game/Art/Trees` | 2026-11-29: every mesh 4 LODs (canopy LOD0 1.8-3.9k tris, understory 0.4-1.2k, fern 36; LOD3 = 4-tri billboard), slots bark/leaf/impostor on 3 shared MIs, vertex colours present, lightmap UV1, 1 UCX trunk hull, LOD screen sizes set. Generated on the cloud side (see SourceArt/README) |
| 39 | Ground material (grass / leaf litter / dirt) + sky dome | Seen (desktop) | `Content/Python/build_ground_material.py`, level script | World-position masks in one Custom node: grass in the clearing, litter under trees, dirt at camp and cabin; 3 colour + 3 normal samples. Ground plane now has an invisible collision slab (it had none) |
| 40 | Half-scale Roanoke Island level | **Imported, seen (desktop)** | `SourceArt/Island`, `import_island.py`, `setup_island_camp.py`, `run_build_lighting.py` | 141 tiles + distance meshes + 154,973 plants placed; camp set up with BPs; Preview lighting baked for +-300 m of camp only. Realism gaps listed in KNOWN_ISSUES. Not measured on Quest |
| 41 | CC0 PBR textures + terrain/water/prop materials | Created; terrain seen (desktop) | `SourceArt/PBR`, `build_terrain_materials.py`, `build_island_materials.py`, `build_blueprints.py` | 12 Poly Haven CC0 sets. Ground looks right near camp; cabin and other props still need material assignment |
| 42 | Gameplay Blueprints (all classes) | Created, placed | `/Game/Blueprints`, `build_blueprints.py`, `setup_island_camp.py` | 25 BPs; the map uses only BPs. Choppable trees fell via a timer (not yet seen in play) |
| 43 | Dynamic lighting, HDRI sky, photo leaves/bark, leaf variety, matte materials | **Seen (desktop)** | `realism_pass.py`, `dynamic_lighting.py`, `tree_shadows.py`, `look_pass.py`, `final_fixes.py`, `fix_ground_and_tones.py`, `aa_shadows_rough.py`, `prop_world_uv.py` | Screenshots `Saved/Screenshots/link_ready3`. Not yet seen in VR over Link or on Quest |
| 44 | PC/Link quality profile vs Quest budget | Written | `Config/DefaultDeviceProfiles.ini` | Windows profile: longer and sharper shadows, longer view distances. Not yet verified in VR |
| 45 | Building photo PBR sources | Downloaded | `SourceArt/Buildings/Photo/` | 12 CC0 sets for the cloud's building trim atlas |
| 46 | Fortified settlement at the camp (palisade, gatehouse, houses, farm, wharf) | **Placed, seen (desktop)** | `build_settlement.py`, `/Game/Blueprints/Buildings` | Screenshots `Saved/Screenshots/settlement`; not yet in VR or on Quest |
| 47 | Vegetation clear zones under buildings | **Compiled, used** | `AFrontiersInstanceField` (`F1650.ClearsVegetation`) | 63 zones, 57 instances removed |

## Next up (in order)
1. ~~Compile on the creator's PC; fix errors; record in CHANGELOG.~~ Done 2026-11-29 (editor target). Still to build: `Frontiers1650` game target for Win64 and Android.
2. ~~Run the level script~~ (done headless 2026-11-29); build lighting; VR Preview test of every row above; update statuses.
3. Package APK; install on Quest 2; measure; update PERFORMANCE_BUDGET.md.
4. Replace hand spheres with hands + poses; add musket mesh, sounds, smoke.
| 48 | Photo building atlas + texture caps (PC 4096 / Quest 2048) | **Imported, verified (ListTextures)** | `atlas_interiors.py`, `DefaultDeviceProfiles.ini` | Before/after in `Saved/Screenshots/atlas` |
| 49 | Darker house interiors (InteriorShade) | **Seen (desktop)** | `M_Buildings_Trim`, `build_settlement.py` (CPD) | Dim 0.38; tune `InteriorDim` |
| 50 | Palisade as one instanced field | **Placed** | `build_settlement.py`, `AFrontiersInstanceField` | Quest draw saving not measured |
| 51 | VR hands (template meshes, skin, curl axes) | **Set in BP, not seen in VR** | `setup_hands.py` | Check curl and wrist offset in VR |
| 52 | Island ambience recordings | **Imported, partly checked** | `SourceArt/Audio`, `import_ambience.py` | Waves play only near the shore (seen); indoor muffle and marsh bed open |
| 53 | Menu waypoints (Go to) | **Placed** | `build_settlement.py` | Menu buttons not clicked yet |
| 54 | PCVR ground (4K layers, detail normal, tiling break-up; PC only) | **Seen (desktop), measured** | `pcvr_materials.py`, `SourceArt/PBR` | +0.3 ms at the spawn; no POM yet; bark/leaf still at old resolution |
| 55 | Graphics menu test commands | **Run** | `f1650.Menu.Open`, `f1650.Settings.TestGraphics` | 33 clicks, no crash; both pages fit |
| 56 | Draw-call breakdown + first cuts | **Measured** | ProfileGPU logs `Saved/Logs/profile_*` | Terrain off the shadow pass; tree batching tried and reverted; Quest still ~3k draws (KNOWN_ISSUES) |
| 57 | 4K bark (PC), ground bump-offset parallax (PC) | **Imported, seen (desktop)** | `composite_bark_atlas.py`, `pcvr_pass2.py` | No multi-step POM; leaves not 4K |
| 58 | Marsh ambience bed | **Imported** | `fetch_ambience.py`, `import_ambience.py` | CC0 chorus frogs, 24 s loop |
| 59 | Quest tree draws: mobile GPUScene + Quest view/shadow distances | **Measured (ES3.1 preview)** | `DefaultEngine.ini`, `FrontiersSettings.cpp`, `DefaultDeviceProfiles.ini` | 2,973 to 486 draws, 3.6M to 253k triangles at the spawn; not on device |
| 60 | Quest occlusion queries off (neb option b) | **Measured (ES3.1 preview)** | `DefaultDeviceProfiles.ini` | 280 draws at the spawn; prepass likely preview-only |
| 61 | PC stone parallax (building atlas height) | **Seen (desktop)** | `building_parallax.py`, `M_Buildings_Trim` | Cost within noise; chimney screenshot |
| 62 | 4K coastal leaf atlas (PC; Quest cooks to 2K) + photo fern frond + leaves re-attached to twigs | **Imported, seen (desktop)** | `composite_leaf_atlas.py` → `T_CoastLeaf_D/_N` 4096², `reimport_leaf_atlas.py`, `leaf4k_check.py` | Quest 2 profile loads both at 2048 (ListTextures). Understory shrubs render as bare stems (pre-existing, see KNOWN_ISSUES) |
| 63 | Creek (380 m seep-fed blackwater creek, cut into the terrain, bank planting, 2 log crossings, drink volumes, Go-to waypoint) | **Imported, seen (desktop)** | `gen_creek.py`, `import_creek.py` | 10 chunks + water + 63 drink volumes placed; no seams seen; water reads grey-silver, not tea-dark; log crossing not walked yet |
| 64 | Leafier shrubs (red bay, wax myrtle, yaupon) + upright fern | **Imported, seen (desktop)** | `reimport_shrubs.py` | Shrubs leafy near and at ~30 m; fern upright; alpha-coverage mips on T_CoastLeaf_D |
| 65 | Forest-floor leaf-litter patches (dry oak, pine straw, sweetgum, mixed) | **Imported, seen (desktop)** | `import_litter.py` | 4 sets; Island_Vegetation now 194,295 instances; soft pale oval patches, slightly regular; no floating seen |
| 66 | Creek water flows downstream (flow-map panning along the ribbon, speed from bed slope) | **Built, seen (desktop)** | `build_creek_water.py` → `M_CreekWater`, `MI_Creek_Water` | Compiles on SM5 and ES3.1 with no errors; reads as dark tea-brown water after d89bf9d; no visible pulse (water brightness steady within 0.4/255 over 12 frames); ripples change frame to frame, but downstream direction not confirmed from stills |
| 67 | Grabbable deadfall: branches/twigs become pickups near the hand, faded white hover outline, magnetic grab | **Compiled, partly tested (desktop)** | `World/FrontiersPickup.*`, `World/FrontiersPickupSubsystem.*`, `import_pickups.py` | Branch + twig instances become AFrontiersPickup actors when woken, simulating and asleep (0 cm/s, no hopping); M_HoverOutline tuned (exp 6, rim 0.4, no fill): faint edge glow at ~3 m; magnetic grab needs neb in VR |
| 68 | Creek/litter look fixes: dark-tea water defaults, mud on steep banks, darker irregular litter with per-instance stretch | **Generated (cloud), not imported** | `build_creek_water.py`, `gen_creek.steep_bank`, `gen_litter.py`, `FrontiersInstanceField::LoadCsv` (sx, sy) | Compile, re-run `import_creek.build()` and `import_litter.build()`, then compare screenshots |
| 68 | HISM leaf size for low-poly sets (Quest draws) | **Measured: no effect, reverted** | `set_leaf_sizes.py` | GPUScene draws per LOD section, not per cluster |
| 69 | Quest draw-call budget | **Accepted at ~170 est. (neb 2026-11-29)** | `KNOWN_ISSUES.md` | 150 budget; trims listed for later, none applied; measure on a headset |
| 70 | Island-wide understory, ground cover, deadfall and litter beyond 1.3 km | **Imported, seen (desktop)** | `import_outer.py` | 629,466 instances, 835 components; map 100 MB; desktop +51 occlusion queries |
| 71 | Roanoke shore detail (oyster reefs, shell drifts, middens, peat, beached wood, ballast cobbles) | **Imported, seen (desktop)** | `import_shore.py` | Midden, peat + log and ballast seen; the reef is underwater and not visible from shore |
| 72 | Natural coastlines: no straight/square/stair-stepped shores; smooth signed-distance shoreline with noise; south-end marsh no longer fragmented by the map hatching | **Imported, seen (desktop)** | `gen_island.py`, `reimport_island_v2.py` | Island tiles show curved, natural shores (survey + 30 m coast shots, `island_before_after.jpg`, `island_coast_30m.jpg`). Still straight or stepped beyond the tiles: the SM_Isl_Far silhouette past 1.25 km looks stair-stepped, and the SM_FarLand flat north of Bodie has a straight edge |
| 73 | Natural tree and plant spacing: random + Poisson-disc + groves/gaps + species stands (no grid rows) for every scatter set | **Imported, seen (desktop)** | `natural_scatter.py`, `reimport_island_v2.py` | No grid rows at the forest survey spots (before/after sheet); 657,610 instances in 909 sets |
| 74 | Z-fighting: marsh flats lifted off the water plane; overlapping litter/shell patches on separate 3 mm layers | **Imported; no flicker seen in stepped stills (desktop)** | `gen_island.py`, `natural_scatter.stack_layers` | 6-frame stepping sequences at the east shore and SW marsh from 27 m, litter at eye height near camp and at 1.7 km, and the creek: no flicker seen. House floors not checked (the camera spot was outside). Neb's own VR pass is the real check |
| 75 | Run toggle on left thumbstick click (Touch), auto-stop when idle, menu option toggle/hold | **Written (cloud), uncompiled** | `Core/FrontiersVRCharacter.*`, `UI/FrontiersMenuWidget.*` | Compile; neb tests in VR |
| 76 | Footstep sounds by surface (surface map for terrain, physical materials elsewhere) | **Written (cloud), uncompiled; recordings fetched (PC)** | `Audio/FrontiersFootstepComponent.*`, `Audio/FrontiersSurfaceSubsystem.*`, `SourceArt/Audio/fetch_footsteps_chop.py` | 4-9 CC0/CC BY steps per surface in `SourceArt/Audio/Footsteps/` (not listened to on the PC); compile, then `setup_footsteps.build()` |
| 77 | Chop down any island tree: notch, fell with a hinge fall, procedural slicing (stump + trunk), lop branches into pickups, buck the trunk into carryable logs | **Written (cloud), uncompiled** | `World/FrontiersTree.*`, `World/FrontiersInstanceField.*`, `Weapons/MeleeTool.cpp`, `setup_chopping.py` | Compile; run setup_chopping.build(); fell a pine and an oak in VR; CC0 chop/creak/fall sounds + chip/leaf Niagara FX still to make |
| 78 | Almost everything interactable: cobbles, oyster clumps, peat blocks, small logs become pickups | **Written (cloud), not run** | `setup_interactables.py`, `FrontiersInstanceField` pickup sets | PC: run `setup_interactables.build()` after the shore/outer import; pick up each in VR |
| 79 | Prop-scatter areas: cook fire, tents, house interiors, barn woodpile, wharf landing (all pickups) | **Written (cloud), not run; no prop meshes yet** | `place_props.py`, `props_manifest.json` | PC: import CC0 period props into /Game/Art/Props (attributed), fill the manifest, run `place_props.build()`, screenshot each area |
| 80 | Foliage Type assets for every plant and stone set; fields read their looks from them | **Written (cloud), uncompiled, not run** | `World/FrontiersInstanceField.*`, `Frontiers1650.Build.cs` (Foliage), `make_foliage_types.py` | Compile; run `make_foliage_types.build()`; change one FT cull distance, Rebuild, confirm it applies to all cells |
| 81 | Instance data out of the map (map at GitHub's 100 MB limit): HISMs built at load from Content/Data/Instances/*.f1si | **Done, tested (PC)** | `FrontiersInstanceField.*`, `cache_instances.py` | Map 99.9 MB -> 1.0 MB; 657,610 + 50 instances load from cache in editor, -game and the packaged build |
| 82 | Startup hold: dark until ground collision + bundled PSO cache compiled (max 20 s) | **Compiled, tested in the packaged build (desktop)** | `Core/FrontiersGameMode.*`, `Core/FrontiersVRCharacter.cpp` | Pawn frozen from its BeginPlay and re-placed at the PlayerStart if it slipped under; packaged log: hold 0.00 s, pawn Z 94 over ground Z 4. Not yet run in VR |

| 83 | Packaged Win64 (PCVR) Development build + desktop shortcut | **Built, desktop smoke-tested** | `Tools/package_win64.ps1`, `Config/Windows/WindowsEngine.ini` | Builds/Windows/Frontiers1650.exe, 1.21 GB; `-iterate` updates in 6-12 min; neb tests in VR |
| 84 | PSO cache from a VR play session (record -> expand -> Build/Windows/PipelineCaches/*.spc -> rebuild) | **Recording on; waiting for neb's VR session** | `Config/Windows/WindowsEngine.ini`, `.gitignore` | Recordings land in Builds/Windows/Frontiers1650/Saved/CollectedPSOs (desktop test: 108 PSOs saved on quit) |
