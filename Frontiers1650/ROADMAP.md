# Roadmap — Frontiers: 1650

## M1 — Playable vertical slice (current)
Goal: a 250 × 250 m clearing playable start-to-finish on a Quest 2 at a stable 72 FPS.
1. ✅ Architecture and C++ foundations written (interaction, inventory, musket, survival, construction, save, world).
2. ⏳ First compile and fix pass (needs creator's PC).
3. ⏳ Build level with the script, bake lighting, VR Preview test pass.
4. ⏳ Android package, install, measure on Quest 2; optimise to budget.
5. ⏳ Minimum art/audio pass: hands with poses, musket mesh, shot/flash sounds, smoke, campfire FX, tree meshes with LODs.
Exit criteria: every M1 row in `TASKS.md` is **Tested on Quest 2**; measured frame time in `PERFORMANCE_BUDGET.md`.

## M2 — Survival depth and feel
Fishing (line, weir), hunting and tracking (deer, turkey; tracks and spoor), butchering and cooking, injury and recovery,
fire-starting (flint, steel, tinder), sleeping and shelter, exposure/weather (rain wets powder, cold nights), equipment
maintenance and repair, crafting basics, a lean-to/shelter and storage structures, comfort vignette and in-VR settings menu.

## M3 — The frontier region
World Partition region (several km²) built by hand with streamed terrain; coastal settlement and harbour, inland village,
homestead, trading post, timber fort; Indigenous and colonial communities (with research and consultation); trade and barter
(wampum, furs, cloth, tools); proximity-activated wildlife and NPCs; dynamic encounters; resource regeneration; persistence across the region.

## M4 — Conflict and AI
NPC behaviour (patrols, hunters, traders), militia drill, period melee, structure assault/defence using the staged-destruction system.

## Later / optional
Multiplayer co-op (components were designed with authority points in mind), mod support, additional locks (dog lock, wheellock).
