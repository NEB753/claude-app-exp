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
