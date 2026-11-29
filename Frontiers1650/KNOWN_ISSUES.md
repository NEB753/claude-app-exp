# Known issues — Frontiers: 1650

## Blocking
1. **Compiled, never run.** The `Frontiers1650Editor` Win64 Development target compiles with UE 5.7.4 and MSVC 14.44 (2026-11-29, `Result: Succeeded`, 2 fixes, see CHANGELOG 0.1.2-dev). Not yet done:
   - The `Frontiers1650` **game** target (Win64 and Android) has not been built. Editor-only code paths could still hide errors there.
   - The level script has run and the map loads in `-game` (headless, no rendering, no HMD) without errors from our classes. Nobody has played it yet: nothing is rendered, VR Preview hasn't been tried, and controller input is unverified (input key names: see below).
   - **OpenXR on this PC:** the active OpenXR runtime is SteamVR, and every UE 5.7 launch logs `xrCreateInstance called with invalid API version 1.1. Max supported version is 1.0` / `LogHMD: Warning: Instance does not support expected usage of xrStringToPath. Instance is not viable.` VR Preview will probably not start until the active runtime supports OpenXR 1.1. For Quest over Link: Meta Horizon app > Settings > General > set Meta as the active OpenXR runtime (or update SteamVR). Unverified.
   - Build note for this PC: with 15 GB RAM, the build ran out of memory while another UE editor was baking lighting. `-NoUBA -MaxParallelActions=1` worked around it.
2. **No APK / no headset test.** Blocked on a machine with Android SDK/NDK/JDK and a Quest. See `BUILD_AND_DEPLOY.md`.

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
