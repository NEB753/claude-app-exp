# Tasks — Frontiers: 1650

Status key: **Written** = code exists, never compiled · **Compiled** · **Tested** (say how: PIE / VR Preview / Quest) · **Incomplete** · **Blocked** (say on what).
As of 2026-11-28 **nothing has been compiled or run**: the scaffolding environment had no Unreal Engine.

## Milestone 1 — vertical slice
| # | Feature | Status | Where | Notes / blocker |
|---|---|---|---|---|
| 1 | UE 5.5 project, OpenXR, Enhanced Input, Quest config | Written | `.uproject`, `Config/` | Settings unverified in editor |
| 2 | VR player (HMD-follow capsule, hands, body holsters) | Written | `Core/FrontiersVRCharacter` | |
| 3 | Smooth locomotion, sprint, snap/smooth turn, teleport, left-handed mode | Written | same | No comfort vignette yet |
| 4 | Climbing (Climbable tag or Climb grips) | Written | `Interaction/FrontiersHandComponent` | No climbable content placed yet |
| 5 | One/two-handed grabbing, snap/free grips, weight, throw | Written | `Interaction/` | Hand poses are an enum; no hand meshes/AnimBP yet |
| 6 | Haptics | Written | `UFrontiersHandComponent::PlayHaptic` | |
| 7 | Holsters (hips, back) | Written | `UHolsterComponent` | |
| 8 | Physical inventory (satchel, bandolier, shot bag, chest) | Written | `Inventory/` | No visual satchel mesh |
| 9 | Doors, drawers, levers | Written | `AConstrainedInteractable` | Door placed by level script |
| 9b | Momentum hinged doors (grab-follow spring, throw on release, friction, stop bounce, latch catch, haptics, events, save) | Written | `Interaction/FrontiersHingedDoor` | Needs compile + BP_Door_<House> children on SM_Bld_*_Door at the DoorHinge sockets; tune OpenSign/feel in VR |
| 9c | Furnished house interiors (hearths, beds, tables, chests, casks; Governor's loft + climbable ladder) | Written (art) | `SourceArt/Buildings/Tools/gen_buildings.py` | Not imported; ladder needs a `Climbable` component tag; no interior light yet (hearth light needs a budget check) |
| 10 | Matchlock musket with physical reload | Written | `Weapons/FrontiersFirearm` | Placeholder geometry, no FX/sound assets |
| 11 | Flintlock variant | Written | same (`Lock = Flintlock`) | Not placed in level |
| 12 | Ballistics, damage, impulse | Written | `Weapons/BallisticsSubsystem` | `f1650.DebugBallistics 1` to draw |
| 13 | Misfire, hang-fire, fouling, wetness, wear | Written | `FFirearmTuning` | Wetness not driven by weather yet |
| 14 | Hatchet / melee by swing speed | Written | `Weapons/MeleeTool` | |
| 15 | Shooting range with scoring targets | Written | `World/ShootingTarget` + level script | |
| 16 | Wood (chop trees → logs) and food (berries, groundnuts, fish) | Written | `World/HarvestableResource`, items | Fishing itself not implemented (raw fish placed) |
| 17 | Hunger, thirst, stamina (+ health, warmth) | Written | `Survival/SurvivalComponent` | |
| 18 | Eat at mouth, drink from stream, cook over fire | Written | Character, Campfire | |
| 19 | Campfire (fuel, embers, warmth, match lighting) | Written | `World/Campfire` | No fire-starting tool yet (starts lit) |
| 20 | Buildable + damageable structure (palisade) with preview & snapping | Written | `Construction/` | Ghost uses wireframe box |
| 21 | Pooled debris | Written | `DebrisPoolSubsystem` | |
| 22 | Save / load (quick + autosave) | Written | `Save/` | |
| 23 | Forest scatter (HISM, culling) | Written | `World/ProceduralForest` | Engine-shape placeholders; need real trees + LODs |
| 24 | Settler's house greybox | Written | `World/PlaceholderCabin` | Roof orientation unverified |
| 25 | Level builder script (250 m clearing) | Written | `Content/Python/build_vertical_slice.py` | Never run |
| 26 | Baked lighting setup | Written (script) | level script | Must build lighting in editor |
| 27 | First successful compile | **Blocked** | — | Needs a PC with UE 5.5 + VS 2022 |
| 28 | Android APK | **Blocked** | — | Needs Android SDK/NDK/JDK + compiled project |
| 29 | Quest 2 test at 72 FPS | **Blocked** | — | Needs APK + headset; measure with OVR Metrics |
| 30 | Hand meshes, poses, AnimBP | Incomplete | — | Use free/CC0 hands or author; record in ASSET_ATTRIBUTION.md |
| 31 | Audio (shot variants, ambience) | Incomplete | — | Asset slots exist on the firearm |
| 32 | Niagara smoke / pan flash / fire | Incomplete | — | Asset slots exist; keep overdraw low |
| 33 | Input mapping assets (IMC/IA) | Incomplete | — | Runtime defaults exist; author assets for rebinding |
| 34 | Comfort options menu (in-VR) | Incomplete | — | Options exist as saved properties |

## Next up (in order)
1. Compile on the creator's PC; fix errors; record in CHANGELOG.
2. Run the level script; build lighting; VR Preview test of every row above; update statuses.
3. Package APK; install on Quest 2; measure; update PERFORMANCE_BUDGET.md.
4. Replace hand spheres with hands + poses; add musket mesh, sounds, smoke.
