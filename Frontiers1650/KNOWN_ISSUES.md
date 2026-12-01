# Known issues — Frontiers: 1650

## Blocking
1. **Compiled, never run.** The `Frontiers1650Editor` Win64 Development target compiles with UE 5.7.4 and MSVC 14.44 (2026-11-29, `Result: Succeeded`, 2 fixes, see CHANGELOG 0.1.2-dev). Not yet done:
   - The `Frontiers1650` **game** target (Win64 and Android) has not been built. Editor-only code paths could still hide errors there.
   - The level script has run and the map loads in `-game` (headless, no rendering, no HMD) without errors from our classes. Nobody has played it yet: nothing is rendered, VR Preview hasn't been tried, and controller input is unverified (input key names: see below).
   - **OpenXR on this PC:** the active OpenXR runtime is SteamVR, and every UE 5.7 launch logs `xrCreateInstance called with invalid API version 1.1. Max supported version is 1.0` / `LogHMD: Warning: Instance does not support expected usage of xrStringToPath. Instance is not viable.` VR Preview will probably not start until the active runtime supports OpenXR 1.1. For Quest over Link: Meta Horizon app > Settings > General > set Meta as the active OpenXR runtime (or update SteamVR). Unverified.
   - Build note for this PC: with 15 GB RAM, the build ran out of memory while another UE editor was baking lighting. `-NoUBA -MaxParallelActions=1` worked around it.
2. **No APK / no headset test.** Blocked on a machine with Android SDK/NDK/JDK and a Quest. See `BUILD_AND_DEPLOY.md`.

## Found and fixed 2026-11-29 (desktop -game runs)
- The engine Plane used as ground has **no collision**: anything not held up fell through the world (hidden until now because the title menu pauses the game). The level script adds an invisible collision slab.
- The new sky dome (engine sphere, 1.5 km radius) kept its sphere collision: the player spawned inside it and was pushed out to its surface 1.5 km away. Dome now uses the `NoCollision` profile.
- Desktop (no HMD) camera sat at floor level; it now stands at `DesktopEyeHeight` (165 cm).
- UE 5.7 imports FBX through Interchange: the legacy `auto_generate_collision=False` flag dropped the UCX trunk hulls; it must be True.
- Importing assets from `UnrealEditor-Cmd -run=pythonscript` crashes (Interchange syncs the Content Browser, which needs Slate). Imports must run in a full editor (`-ExecutePythonScript`); the editor then crashed on quit (0xC0000005) after saving, assets were intact.

## Open (performance / look)
- Desktop SM5 camp view, 1280x720, RTX 4050 laptop, lighting unbuilt: **327 draw calls**, `stat rhi` "Triangles drawn" ~11.3k (this counter does not appear to include all instanced triangles; do not trust it as a scene total), frame 7.2 ms. The desktop deferred path has more passes than Quest's mobile forward, so this does **not** tell us the Quest numbers, but 327 is a warning against the 150 budget: measure on device first, then merge/cull (fern cull distance, understory density, shadow casting of crowns).
- The two choppable pines (`HarvestableResource`) and the campfire are still engine-shape placeholders.
- Camera fades (spawn, respawn, teleport) use the camera manager fade, which may not show on Quest without Mobile HDR. Verify; if not, switch to a head-locked fade sphere or stereo layer.

## Realism gaps seen in the 2026-11-29 island screenshots (desktop, camp-only Preview lighting)
- Tree leaf cards read as dark, blocky cards close up. Likely causes: the leaf lighting (two-sided masked cards; far trees are movable and lit only by the volumetric lightmap), plus low card count. Needs a leaf-lighting pass (wrap/backlight term, normals bent to the crown) and denser near-LOD cards.
- The sky reads as flat white-grey, because the fog is too dense and bright for the 6.5 km island. Needs a proper sky gradient and sun disc, lower fog density, and a sky-light recapture.
- The settler's house is still untextured (BP_SettlerHouse boxes have no materials: the walls should get MI_Prop_Daub and the timbers MI_Prop_Bark or Planks). The campfire is also still mostly engine shapes.
- A large, very dark baked shadow lies on the ground north of camp: shadow too dark with little bounce. Raise sky-light intensity and indirect bounces, or check the lightmap UVs on the near tiles.
- The "marsh_to_water" viewpoint (DebugSpawn -238 m, +28 m) landed among trees, and no open water is in shot. Pick a viewpoint on the marsh edge and confirm that MI_Water_Sound is visible at sea level (-297 cm).
- Draw calls: 240-493 on desktop, against the Quest budget of 150. Needs merging and HLOD for tiles, fewer vegetation sets near camp, and on-device measurement.
- Lighting is baked only within +-300 m of camp. Elsewhere the island uses unbuilt or volumetric lighting.

## After the 2026-11-29 realism pass
- Terrain material: 832 pixel-shader instructions and 5 samplers (SM5 stats). That is too heavy for Quest 2, which needs a mobile variant: fewer layers per pixel, no height blend, canopy mask baked into vertex colour.
- Draw calls are still far above the 150 Quest budget. Desktop: 336–492. ES3.1 preview before the latest culling: 537–1,505. Next steps: merge tiles near camp, HLOD the far tiles, check HISM instancing on mobile (`r.Mobile.SupportGPUScene` is off), and measure on device.
- Camera fades on Quest LDR are still unverified.
- `wood_shakes` uses Poly Haven roof_planks: no CC0 riven-shingle photo set exists on Poly Haven or ambientCG.
- Building reference sheet includes log cabins, French stone, Dutch brick and the French flag. Log cabins are anachronistic for 1650 English settlers (see HISTORICAL_REFERENCES.md). The others don't fit Roanoke unless other colonies are added. Awaiting neb's call.

## Unverified assumptions (check on first editor run)
- Oculus Touch key names used by the runtime input mapping (`OculusTouch_Left_Thumbstick_2D`, `…_Grip_Axis`, `…_Trigger_Axis`, `…_X_Click`, …). If any are wrong, that action silently does nothing; author IMC/IA assets instead.
- OpenXR grip-pose axes: grips assume +X forward along the controller. If the musket points the wrong way in the hand, rotate `WristGrip`.
- Foveation CVars (`xr.VRS.FoveationLevel`, `xr.VRS.DynamicFoveation`) and device-profile names (`Oculus_Quest2`, `Oculus_Quest3`) must be checked against UE 5.5's OpenXR plugin and `BaseDeviceProfiles.ini`.
- `bPackageForMetaQuest`, Min/Target SDK 32: check against Meta's current store/sideload requirements.
- Placeholder cabin roof uses roll ±50°; sign may be inverted (roof forms a V). Flip the signs if so.
- Shape components (construction ghost wireframe) may not render in Shipping builds. Replace with a ghost-material mesh.
- `UTextRenderComponent` (wrist readout, scoreboards) needs a font material that works on mobile; verify on device.
- Construction preview yaw is controller yaw + 90°; may need adjusting so the wall faces the player.

## Gameplay gaps (by design for the first pass)
- Match cord must be lit at the campfire; there is no flint-and-steel / tinderbox to start fires yet (fire starts lit, embers relight).
- Wadding, match fitting/blowing, and double-charging are not simulated.
- Wetness exists on the musket but nothing sets it yet (needs weather/water contact).
- Fishing and hunting are not implemented (raw fish placed; venison item exists).
- No death screen; death respawns at the PlayerStart with partial stats.
- No hand meshes/animation; hands are spheres.
- No in-VR menu; comfort settings are properties (saved) with no UI.

## Performance risks
- Placeholder trees are engine cylinders/cones/spheres with one LOD; the real asset pass must add LODs, HLOD and simple collision.
- One movable point light (campfire) — fine; adding more needs a budget review.
- Debug ballistics drawing must stay off in packaged builds (it is a cheat CVar, default 0).

## Hinged doors (2026-11-29; compiled on the PC, not yet swung by hand)
- The leaf is rotated kinematically without a sweep, so it can pass into the player capsule or props instead of being stopped by them; if this matters in play, add a capsule overlap check that stops the swing (cheap: one overlap per substep only while moving).
- OpenSign and handle positions must be checked per door in VR; defaults assume the house door meshes open toward +X with the hinge at the mesh origin.

## Settlement (2026-11-29)
- Draw calls: the 50 palisade runs and the other buildings are separate actors. The camp view measured 593 draws on desktop SM5, where the Quest budget is 150. For Quest, merge the ring into one instanced component (or HLOD it) and the house doors with their houses.
- Interiors:
  - Interiors are lit like outdoors (the movable sky light doesn't occlude), so the rooms look too bright. Options: a dark interior volume / skylight-occlusion trick, or a baked AO vertex colour.
- `build_settlement.py` lays out against terrain traces. One run on 2026-11-29 put the whole fort ~1.5 m low because the near-tile collision wasn't ready yet and the coarse SM_Isl_Far mesh answered the trace. The far mesh is now ignored, and the script refuses to run unless the camp ground reads ~0.
- Gatehouse: the left wing's back rails face outward and the right wing's face inward, because `palisade_run` puts the rails on `a × Z` and the wings run in opposite directions. The generator should flip the left run.
- Gate leaves were cut out of the gatehouse in UE (`build_settlement.split_gate`). A re-import of SM_Bld_PalisadeGate brings the baked leaves back until `gen_buildings.py` exports them separately; re-run `build_settlement.build()` after a re-import.
- Tents (linen) and thatch read too bright and blotchy on the stand-in atlas. They should improve with the photo atlas (`gen_building_atlas.py --photos`), which needs scipy on a machine with it.
- The wharf end depth wasn't measured (the trace hit the deck). In the screenshot the wharf reaches the water.

## Menu / hands / ambience (2026-11-29, uncompiled)
- Finger curl axis and sign are rig-dependent; defaults assume UE5 mannequin hands (curl about local Z). Check in VR and flip CurlSign / CurlAxis in the player Blueprint if fingers bend the wrong way.
- "Frame rate counter" uses `stat fps`, which is compiled out of Shipping builds.
- Quest display refresh rate (72/90/120 Hz) is not in the menu yet; it needs the OpenXR refresh-rate extension.
- Indoors detection is 5 line traces at 4 Hz; a roofed porch with walls on three sides counts as indoors.

## 2026-11-29 evening (PC)
- Frame time after the cloud's settings subsystem: it applies 100 % screen percentage at start (was 72.9 %), and the desktop frame went from 7.0 to 12.1 ms at the spawn. Check the default Resolution option.
- Hands are untested in VR:
  - wrist offset and rotation come from geometry, not from a headset; expect a few degrees of tuning;
  - the palm-frame displacement test in `setup_hands.py` only weakly agreed with the reference-pose axis (+X, score 0.3); the reference pose is what's used.
- Ambience:
  - no marsh bed (A_Marsh missing);
  - `Gull 1.ogg` is rejected by the UE importer;
  - the indoor muffle isn't verified by ear;
  - Bink Audio's decoder isn't enabled, so sounds are set to ADPCM.
- Daub on the photo atlas still reads cool/blue-grey under the sky light.
- Menu Graphics page: the ninth button (Back) is partly cut off by the bottom of the panel in the desktop screenshot.
- The Quality row barely changes anything visible on its own. The other rows override its cvars; consider making it set the other rows.
- PCVR materials, still open:
  - **Parallax occlusion isn't added.** The ground blends 4 layers per pixel, so POM would multiply the 6–8 samplers by the step count. A one-step bump offset needs the layer UV plumbing reworked. The stone in the building atlas shares one material with everything else, so it needs its own material ID first.
  - **Bark and leaf atlases are still at their old resolution.** They are composited from photos (`composite_bark_atlas.py`, `composite_leaf_atlas.py`) and need a 4K re-composite and re-import.
- `/Game/Materials/Terrain/M_Terrain_VertexBlend` (the old flat-ground material, not the island's `/Game/Materials/Island/...` one) fails to compile on SM5: "vector swizzle 'a' is out of bounds" on `float3(VC.r, VC.g, VC.a)`. It showed up when its textures were re-imported. Check whether anything still uses it; delete it or fix the Custom node.

## Quest draw calls (measured 2026-11-29, ES3.1 preview on PC)
- ~2,970 draws and 3.6M triangles at the spawn against a 150-draw budget. Trees are about two thirds of that: base 790, prepass ~790, shadows 446.
  - HISM without mobile GPUScene draws trees 1–2 per call.
  - Bigger clusters trade draws for far more triangles (LOD is per cluster), so they're not the fix.
- Next steps to try, in order:
  1. `r.Mobile.SupportGPUScene=True`: per-instance LOD and culling, instanced draws. Needs a mobile shader recompile and an on-device check.
  2. Shorter tree draw distance and shadow casting on the Quest profile only: trees currently draw to ~300 m.
  3. Far-tree impostors / HLOD.
  4. Find why the mobile preview runs a full depth prepass. It's not DBuffer; maybe stencil LOD dither from `r.Mobile.AllowDitheredLODTransition`.
- These numbers come from the PC's mobile preview, not a Quest.
- After mobile GPUScene and the Quest distances (preview, 2026-11-29): 486 draws at the spawn (mesh 268 + 209 occlusion queries).
  - What's left: the mobile full depth prepass (111, cause unknown), ground cover and deadfall sets, dithered-LOD double draws, and occlusion queries.
  - With dithered LOD and occlusion queries off it measured 216. Next candidates: far-tree impostors (cloud), fewer HISM sets near camp, and a decision on dithered LOD and occlusion queries for Quest.
- **Understory shrubs render as bare stems** (fix generated in the cloud 2026-11-29, see CHANGELOG 0.3.8; not yet imported) (wax myrtle, yaupon, red bay and similar; seen 2026-11-29 on PC, before and after the 4K leaf atlas). The canopy species show leaves.
  - Not caused by the atlas: the per-cell alpha coverage is unchanged.
  - Suspects: the shrub meshes' leaf-card UVs point outside their atlas cells, the leaf section is missing from the imported LOD0, or the leaf section's material slot is wrong.
  - Next step: check `SM_WaxMyrtle` / `SM_Yaupon` sections and UVs against `atlas_layout.json` `coast_cells`.
- The ferns read as small, flat fronds lying on the ground rather than upright ferns.

## Creek (2026-11-29, generated, not imported)
- **Water flow:** written in 0.3.9 (`M_CreekWater`, flow-map panning along the ribbon) but not run. The cycle can show as a faint pulse; if it does, raise the layer periods in `build_creek_water.LAYERS`.
- **Far LODs:** beyond ~1 km a terrain tile LOD1+ may cover parts of the channel. The tile LOD0 range is ~1.25 km, so this is not expected to be visible.
- **Drink volumes:** `AWaterSource` boxes are 6 m long and follow the course in straight pieces, so tight bends leave small gaps at the bank.
- Creek water (MI_Creek_Water) reads grey-silver with bright ripple blobs instead of dark tea-coloured blackwater (desktop, 2026-11-29). **0.3.10:** M_CreekWater defaults are Specular 0.25, Roughness 0.14 and RippleStrength 0.45. Not seen yet. If it's still uniformly black, check that SM_Creek_Water kept its vertex colours.
- The creek ground chunks' forest-floor texture looks stretched and smeared on the steep banks. **0.3.10:** steep carved faces are now bank mud (`gen_creek.steep_bank`), which has no direction to smear. Needs a re-import with `import_creek.build()`. Not seen yet.
- The leaf-litter patches look somewhat regular (soft ovals) at a distance. **0.3.10:** they're darker, each is a union of 3–5 lobes with feathered edges and stray leaves, and every instance has its own stretch (CSV `sx, sy`) and a wider size range. Needs the C++ compiled and `import_litter.build()` run again. Not seen yet.
- The editor crashed on quit after a long Python session ("Object is not packaged: ModeManagerInteractiveToolsContext"). The save had already finished, so no data was lost.

## Grabbable deadfall (0.3.9, uncompiled)
- **Runtime instance removal:** the near HISMs are Static mobility. Removing instances at runtime is the usual foliage-harvest pattern, but it has not been tried in this project. If UE refuses, make pickup sets' components Movable in `Rebuild`.
- **Overlay material on Quest:** `UMeshComponent` overlay materials are meant to work on mobile. This hasn't been checked in the ES3.1 preview or on a device.
- **Collision:** a pickup whose mesh has no simple collision can't be found by the hand. It logs a warning and stays kinematic. `import_pickups.py` adds the hulls.
- **Saves after a field rebuild:** saved taken instances are matched by set name and position within 2 cm. If the scatter CSVs change after a save, unmatched entries are logged and skipped.
- **Both hands, one object:** when the second hand still hovers the object the first hand grabbed, the outline stays until that hand moves away.
- **Large logs** (`DeadfallLog`, `DeadfallLogSmall`) are not pickups. They'd need a drag or two-hand lift.
- **Hover outline on thin meshes:** M_HoverOutline's 0.35 cm shell covers most of a thin branch, so the whole branch reads near-white instead of a faint rim. Consider a lower opacity, a fresnel-only rim with a stronger falloff, or scaling the shell push by the mesh's thickness. **0.3.11 (cloud):** tighter rim (fresnel exponent 4, max opacity 0.45, fill 0.02, shell 0.25 cm, colour 0.7). Re-run `import_pickups.outline_only()` and compare.
- **Creek flow direction** not confirmed from desktop stills: the ripples change but show no measurable translation. Check in the editor viewport or in VR.
- The creek and litter water-quality notes from 0.3.7 are fixed by d89bf9d (tea-brown water, mud cut banks).
- **Quest draw-call proposals** (spawn ~169 expected on the device vs the 150 budget). Each needs neb's OK, because each changes something:
  1. **Far-tree impostor cards** (cloud): merge the impostor LOD of all 9 canopy species into one atlas mesh set, saving ~20–30 base draws. Far trees would look like cards a little sooner.
  2. **One material for all ground cover:** fern, spartina, meadow grass and needlerush on a single MI with per-instance tint (custom data) instead of 4 MIs, saving ~10–12 draws. It should look identical; it needs a material and import change.
  3. **Quest-only shadow casting off** for tents, cook tripod, door leaves and the campfire stones, saving ~6 shadow draws. Small shadows near the fire would disappear on Quest.
  4. **Merge the deadfall and litter sets** per type (e.g. one "debris" mesh with sub-variants), saving ~10 draws. Slightly less variety.
  5. Already declined by neb: dithered-LOD off.
- **What sets the Quest draw count now** (mobile GPUScene on): roughly meshes × visible LOD levels × material sections, plus double draws during dithered LOD fades.
  - HISM leaf/cluster size makes no difference (measured 2026-11-30).
  - The remaining levers:
    - fewer LODs or sections on the ground-cover and shrub meshes (each ground-cover species draws ~4 times at the spawn);
    - merging meshes that share a material into one mesh (far-tree impostor atlas, a combined debris mesh);
    - shorter cull distances;
    - the shadow-casting proposals.
- **Quest draw calls: ~170 estimated on the device vs the 150 budget, accepted by neb 2026-11-29 until measured on a headset.**
  - The ES3.1 preview at the spawn shows 282; ~113 of that is the distance-field depth prepass, which only the PC preview runs.
  - Possible trims for later, all Quest-only with PC unchanged:
    1. Per-platform (Android) LOD screen sizes on canopy trees, so the impostor LOD takes over sooner.
    2. Android MinLOD 1 on ground cover and shrubs: one less LOD bucket per species.
    3. No shadows on small props on Quest (tents, cook tripod, door leaves, campfire stones) via an actor tag and a BeginPlay hook.
    4. A far-tree impostor atlas (one mesh for all species).
    5. Merging the deadfall and litter types.
    6. Dithered LOD off or occlusion queries off, measured earlier; occlusion queries are already off on Quest.
  - None applied.

## Island regeneration 0.3.14 (2026-11-30, cloud, not imported)
- Tiles, distance meshes, masks and every scatter set changed together. Importing only some of them would put trees in
  water or on old shorelines: re-import all of them in one pass.
- Positions of trees, plants and deadfall all moved, so any hand placement on the old sets is lost (none known).
- The south end is now mostly continuous marsh with a large swamp-forest interior. The map's thin tidal channels in
  the marsh are averaged away; real marsh creeks there would need their own pass.
- Z-fighting neb reported: two causes fixed blind (marsh flats near the water plane, coplanar overlapping ground
  patches). The PC is still checking which surfaces neb actually saw.
- 2026-11-30: before this fix, importing `build_terrain_materials.py` from another script rebuilt the terrain and water
  materials (and deleted M_Water). Any earlier run of `import_creek`, `import_pickups` or `pcvr_materials` in a fresh editor
  may have done the same; the committed material assets are the reference. Now guarded with `__main__`.
- The editor's D3D12 device is removed after about 54 terrain-tile FBX imports in one process (seen three times on
  this PC). `reimport_island_v2.py` is resumable for that reason.
