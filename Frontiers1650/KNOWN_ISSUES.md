# Known issues — Frontiers: 1650

## Blocking
1. **Never compiled.** Written without Unreal Engine available. Expect a first round of compile errors. Likeliest spots:
   - `EHMDTrackingOrigin::LocalFloor` in `FrontiersVRCharacter.cpp` (enum value naming changed across UE 5.x).
   - UHT handling of BlueprintNativeEvents on `IFrontiersInteractable` (implementers override only some `_Implementation`s; if UHT does not generate defaults, add empty `_Implementation` bodies to the implementers).
   - `UTickableWorldSubsystem` overrides (`IsTickable`, `GetStatId`) in `BallisticsSubsystem`.
   - `TArray::RemoveAt(…, EAllowShrinking::No)` signature in 5.5.
   - Default-argument constructors assumed for `USphereComponent` subclass `UInventorySlotZone`.
2. **No APK / no headset test.** Blocked on a machine with Android SDK/NDK/JDK and a Quest. See `BUILD_AND_DEPLOY.md`.

## Unverified assumptions (check on first editor run)
- Oculus Touch key names used by the runtime input mapping (`OculusTouch_Left_Thumbstick_2D`, `…_Grip_Axis`, `…_Trigger_Axis`, `…_X_Click`, …). If any are wrong, that action silently does nothing; author IMC/IA assets instead.
- OpenXR grip-pose axes: grips assume +X forward along the controller. If the musket points the wrong way in the hand, rotate `WristGrip`.
- Foveation CVars (`xr.VRS.FoveationLevel`, `xr.VRS.DynamicFoveation`) and device-profile names (`Oculus_Quest2`, `Oculus_Quest3`) must be checked against UE 5.5's OpenXR plugin and `BaseDeviceProfiles.ini`.
- `bPackageForMetaQuest`, Min/Target SDK 32: check against Meta's current store/sideload requirements.
- Placeholder cabin roof uses roll ±50°; sign may be inverted (roof forms a V). Flip the signs if so.
- Shape components (construction ghost wireframe) may not render in Shipping builds. Replace with a ghost-material mesh.
- `UTextRenderComponent` (wrist readout, scoreboards) needs a font material that works on mobile; verify on device.
- Python property names in the level script are Pythonized guesses (`clearing_radius`, `item_id`, …). The script logs and continues on a bad name.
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

## Hinged doors (2026-11-29, uncompiled)
- The leaf is rotated kinematically without a sweep, so it can pass into the player capsule or props instead of being stopped by them; if this matters in play, add a capsule overlap check that stops the swing (cheap: one overlap per substep only while moving).
- OpenSign and handle positions must be checked per door in VR; defaults assume the house door meshes open toward +X with the hinge at the mesh origin.
