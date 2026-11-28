# Architecture — Frontiers: 1650

Status: designed and written, **not yet compiled** (see `KNOWN_ISSUES.md`). One runtime C++ module, `Frontiers1650`.

## Principles
- **Components and interfaces over class trees.** Any actor becomes grabbable by adding `UGrabbableComponent`s; any actor becomes a store by adding `UInventoryComponent` + `UInventorySlotZone`; anything persistent implements `IFrontiersSaveable`.
- **Kinematic while held, physics only when loose.** Held objects never simulate. Weight is a follow-speed lag, not a physics constraint.
- **Event/timer driven.** Only the player, the hands, held melee tools, the build preview and in-flight balls tick. Everything else uses 1–10 Hz timers that stop when idle.
- **Data in one place.** Item types in the item registry (C++ built-ins + `UFrontiersItemDefinition` data assets); weapon balance in `FFirearmTuning`; survival rates on `USurvivalComponent`.
- **Multiplayer-ready, not multiplayer.** State lives in components with single entry points (`DeliverItem`, `HandleMuzzleTool`, `Eat`…) that can later become server RPCs. No replication code yet.

## Systems

### Player — `AFrontiersVRCharacter` (Core)
`ACharacter` capsule that follows the HMD on the floor plane (`FollowHMD`), so roomscale and stick locomotion share one collision body.
```
Capsule
 └ VROrigin (floor)
    ├ Camera (HMD) ── MouthZone (eat/drink by distance, 10 Hz)
    ├ LeftController ── LeftHand (UFrontiersHandComponent) ── LeftHandMesh, LeftPalmSensor
    │                └ WristReadout (text: survival + held-item state)
    ├ RightController ── RightHand ── RightHandMesh, RightPalmSensor
    └ BodyRoot (head yaw, waist height)
        ├ HolsterHipLeft / HolsterHipRight / HolsterBack(LongGun)
        └ SatchelZone(any) / BandolierZone(powder_charge) / ShotBagZone(musket_ball)
Components: Inventory, Survival, Construction
```
Locomotion: smooth stick (head- or hand-relative), sprint (stamina-gated), snap or smooth turn, optional teleport arc, hand-over-hand climbing (`MOVE_Flying` while any hand is anchored). `bLeftHanded` swaps stick roles and the dominant (build/teleport) hand.
Input: Enhanced Input. If no `InputMapping` asset is assigned, `BuildDefaultInput()` creates actions and a Touch-controller mapping at runtime (plus WASD/QE/Shift/F5/F9 desktop fallback).

| Control | Action |
|---|---|
| Grip | grab / release / throw / climb / pull from satchel, bandolier, shot bag, bush, chest |
| Trigger | use held item (fire); in build mode with empty dominant hand: place / deliver |
| A / X | held item's primary action (pan cover; flintlock cock/frizzen) |
| B | toggle build mode |
| Y | quick save · Menu: quick load |
| Left stick | move (click: sprint) · Right stick: turn (push forward: teleport aim if enabled) |

### Interaction (Interaction/)
- `UGrabbableComponent` — a grip point: behaviour (`DriveActor` / `Constrained` / `Climb`), mode (`Snap` / `Free`), role (`Primary` / `Secondary`), hand pose, radius, priority, `FollowSpeed` (weight), haptics, recoil kick.
- `UFrontiersHandComponent` — palm overlap query → best grip (priority, distance, role rules) → else a grab source → else a `Climbable`-tagged surface.
  - Rigid one-hand objects are **attached** (cheap, late-update). Weighted or two-handed objects are **driven** from the hand tick: target = grip offset × hand; secondary hand rotates the object about the primary hand; `FollowSpeed` interpolation gives inertia; two hands steady it (×1.7).
  - Release: secondary takes over if still holding; else holsters (owner's `UHolsterComponent`s), else grab sources under the hand (`AcceptReleased`), else restore physics and throw with averaged hand velocity.
- `IFrontiersInteractable` — `OnGrabbed/OnReleased/OnTriggerPressed/Released/OnPrimaryButton/GetInteractionHint` (BlueprintNativeEvents).
- `IFrontiersGrabSource` — "pull something out of me / put something into me" (satchel, chest, bush, fire, construction site).
- `IFrontiersConstrainedGrab` + `AConstrainedInteractable` — hinge / slide / lever with no physics; haptic detents.
- `UHolsterComponent` — aligns stored item by its primary grip, suspends its physics, restores collision when drawn.

### Inventory (Inventory/)
`UFrontiersItemRegistry` (GameInstance subsystem): id → `FFrontiersItemInfo` (weight, stack, nutrition, hydration, cooking, fuel, pickup class, mesh). Built-ins: log, berries, groundnut, fish raw/cooked, venison raw/cooked, powder charge, musket ball, match cord. `UInventoryComponent` stores stacks by id (weight and stack limits). `AFrontiersItemActor` is the physical form; `UInventorySlotZone` is the physical opening.

### Weapons (Weapons/)
`AFrontiersFirearm` — muzzle-loader state machine (`FFirearmState`, saved) with two locks:
```
Matchlock:  powder → ball → ram ×N → open pan (A) → prime (flask) → [match lit at fire] → trigger
            → serpentine falls → pan flash → (flash-in-pan roll) → ignition delay (+hang-fire roll) → discharge
Flintlock:  … → prime → close frizzen (A) → cock (A) → trigger → spark roll → pan flash → … → discharge
```
Validation: powder/ball need the muzzle up; the ramrod counts strokes (or cleans fouling when empty); an unrammed ball rolls out muzzle-down; priming spills from an open pan turned over; match cord burns down. Fouling, wetness and condition raise misfire odds. Discharge → `UFrontiersBallisticsSubsystem` (flat array, gravity + quadratic drag, line trace per 1/120 s step, energy-scaled point damage, impulse to physics bodies; ticks only while balls are in flight) + recoil kick on the wrist grip + haptics + pooled Niagara smoke + randomised shot sounds.
`AReloadTool` subclasses report contact via a `Tip` sphere. `AMeleeTool` damages by head speed and is the "Axe".

### Survival (Survival/)
`USurvivalComponent`: health, hunger, thirst, stamina, warmth on a 1 Hz timer. Sprint drains stamina; hunger/thirst slow regen and eventually hurt; fires raise warmth. Eat by bringing food to the mouth; drink by dipping a hand in water and bringing it to the mouth.

### Construction & destruction (Construction/)
`ABuildableStructure`: Blueprint outline → resources delivered (dropped on it by hand, or trigger pulls them from the satchel) → Built. Health with predefined damage stages; each stage change spawns pooled debris; at zero it bursts, drops salvage and reverts to an empty outline. Repair by delivering more of its main material. `APalisadeSection` (6 logs, one instanced draw, snap points both ends). `UConstructionComponent`: preview ghost, grid/yaw snap, snap-point alignment, clearance test. `UDebrisPoolSubsystem`: ≤24 pooled physics chunks, recycled oldest-first.

### World (World/)
`AProceduralForest` — editor-time jittered-grid scatter into 4 HISMs (trunks with collision; conifer/broadleaf crowns and undergrowth without), clearing radius + edge thinning + exclusion circles + a corridor; cull distances. `AHarvestableResource` (chop with axe → logs; regrows) and `ABerryBush` (pick by hand). `ACampfire` (fuel, embers, cooking, warmth, match lighting, one unshadowed flickering light). `AShootingTarget`, `AWaterSource`, `APlaceholderCabin` (earthfast house greybox), `AStorageChest`.

### Save (Save/)
`UFrontiersSaveSubsystem` writes `UPROPERTY(SaveGame)` fields of the player, its components, every `IFrontiersSaveable` level actor (by name) and every `F1650.Dynamic` actor (by class + transform), plus holster membership and the list of placed actors that were used up. Load: release hands → destroy dynamic → destroy used-up → restore placed → respawn dynamic → restore player → re-holster. Slots: `Quick` (Y / Menu) and `Auto` (game mode, every 180 s; loaded on start).

## Extending
- New item: add a `UFrontiersItemDefinition` asset (auto-registered) — no code.
- New weapon: Blueprint child of `AFrontiersFirearm` with meshes, sounds, FX and `Tuning`; or a new `EFirearmLock`.
- New structure: subclass `ABuildableStructure`, override `RefreshVisuals`, add `Snap`-tagged scene components; add the class to `UConstructionComponent::BuildableClasses`.
- New persistent actor: implement `IFrontiersSaveable`, flag fields `SaveGame`.
