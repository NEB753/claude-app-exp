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

## 0.1.4-dev — 2026-11-29 — swinging doors (uncompiled)
- `AFrontiersHingedDoor`: a door, gate leaf or lid that swings with momentum. Grab the pull ring or latch and the leaf follows the hand through a critically damped spring; let go mid-swing and it keeps the hand's angular speed, slows with hinge friction, bounces off the stops and catches on the latch when closed slowly (a slam bounces). Two hands hand over cleanly; a blocked leaf slips out of the hand past 45 cm. Ticks only while held or moving (120 Hz sub-steps). Events for latch/unlatch/bump/creak sounds. `Angle` and `bLocked` saved.
- `Tools/static_check.py`: 66 files, 0 errors, 0 warnings (not a compile).

## 0.1.5-dev — 2026-11-29 — house interiors
- Furnished interiors for SmallHouse, WattleDaubCottage, Farmhouse, GovernorsHouse and MeetingHouse inside each house mesh (still one draw call): open fireboxes with hearthstones, tables and forms, bedsteads, chests, casks, shelves, firewood; Governor's house loft with a hatch and a separate climbable `SM_Bld_Ladder`; meeting house forms, table and pulpit. LOD0 1.5k–2.6k tris. Regenerated in Blender 5.3 and previewed in Cycles only; not imported into Unreal yet.
