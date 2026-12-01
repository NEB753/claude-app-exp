# CLAUDE.md — Frontiers: 1650

Instructions for any AI agent (or human) continuing this project. Read this first, then `PROJECT_HANDOFF.md`.

## What this is
An independent Unreal Engine VR project (retargeted from 5.5 to **5.7.4** on 2026-11-28 to match the creator's PC) (not a mod): survival, exploration and musket sandbox set in fictional
1650s northeastern North America. Standalone Meta Quest 2 is the floor target; Quest 3 and PCVR get enhanced profiles.
Creative director: neb (the project owner). Escalate creative decisions, irreversible changes and real blockers to them; decide routine implementation yourself.

## Ground rules (from the project brief)
- Never claim a compile, build, package, test or frame rate you did not actually run and observe. Record evidence in `CHANGELOG.md` / `KNOWN_ISSUES.md`.
- Performance is a design constraint: read `PERFORMANCE_BUDGET.md` before adding anything that ticks, simulates, renders translucency or adds lights.
- No Lumen, Nanite, Virtual Shadow Maps, Mobile HDR or desktop-only features in the Quest path.
- No mandatory paid assets or services. Every third-party asset goes in `ASSET_ATTRIBUTION.md` with its licence.
- Historical content: check `HISTORICAL_REFERENCES.md`; avoid anachronisms (no 18th-c. military kit, no log cabins for English settlers in 1650, no percussion caps). Mark uncertainty instead of inventing certainty. Represent Indigenous nations with specificity and respect; do not invent sacred or ceremonial content.
- Keep `TASKS.md` (status of every feature: tested / untested / incomplete / blocked) current in the same commit as the code.

## Layout
```
Frontiers1650/
  Frontiers1650.uproject        UE 5.5, OpenXR, Enhanced Input, Niagara, Python (editor only)
  Config/                        Mobile forward, Vulkan, multiview, ASTC, Quest package settings, device profiles
  Source/Frontiers1650/
    Core/          FrontiersTypes (enums, tags), FrontiersVRCharacter (player), FrontiersGameMode
    Interaction/   GrabbableComponent (grip points), FrontiersHandComponent (grab/throw/climb/haptics),
                   HolsterComponent, ConstrainedInteractable (door/drawer/lever), FrontiersInteractable (interfaces)
    Inventory/     FrontiersItemTypes, FrontiersItemRegistry (subsystem), FrontiersItemActor, InventoryComponent, InventorySlotZone
    Weapons/       FirearmTypes, FrontiersFirearm (matchlock/flintlock), ReloadTool (+charge/ball/ramrod/flask), BallisticsSubsystem, MeleeTool
    Survival/      SurvivalComponent
    Construction/  BuildableStructure, PalisadeSection, ConstructionComponent, DebrisPoolSubsystem
    World/         ProceduralForest, HarvestableResource (+BerryBush), Campfire, ShootingTarget, WaterSource, PlaceholderCabin, StorageChest
    Save/          FrontiersSaveable (interface), FrontiersSaveGame, FrontiersSaveSubsystem
  Content/Python/build_vertical_slice.py   builds /Game/Maps/VerticalSlice in the editor
  Tools/static_check.py                     structural lint for machines without UE (NOT a compile)
```

## Conventions
- C++ for systems; Blueprint children for tuning, meshes, sounds, FX. Never hardcode a specific object: use components, interfaces, data assets.
- Prefix: `Frontiers` for core types; actor classes `A…`, components `U…`, interfaces `IFrontiers…`.
- No `Tick` unless the thing is held or active; prefer timers (1–10 Hz) and events. Toggle tick on/off with state.
- Collision channel `Projectile` = `ECC_GameTraceChannel1` (`ECC_Projectile` macro).
- Anything the save system must keep: implement `IFrontiersSaveable`, flag fields `UPROPERTY(SaveGame)`. Runtime-spawned actors get the `F1650.Dynamic` tag (the item registry and construction do this for you).
- Units: UE centimetres; ballistics tuning is SI and converted inside `BallisticsSubsystem`.
- Multiplayer later: keep state in components with clear authority points; do not add replication yet.

## How to verify work
1. `python3 Tools/static_check.py` (any machine) — structure only.
2. Compile: `Engine/Build/BatchFiles/Build.bat Frontiers1650Editor Win64 Development -Project="<path>/Frontiers1650.uproject"` (see `BUILD_AND_DEPLOY.md`).
3. Open the editor, run `Content/Python/build_vertical_slice.py`, build lighting, play in VR Preview.
4. Package Android (ASTC) and install on a Quest 2; measure with OVR Metrics Tool. Write numbers into `PERFORMANCE_BUDGET.md`.
