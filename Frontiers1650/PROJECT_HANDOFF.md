# Project handoff — Frontiers: 1650

*Last updated 2026-11-28 by the scaffolding agent.*

## Where things stand
- A complete first-pass UE 5.5 C++ project for the M1 vertical slice exists in `Frontiers1650/` on branch `claude/project-thread-uw6mtg` of `NEB753/claude-app-exp`.
- **It has never been compiled.** The authoring environment was a Linux cloud sandbox without Unreal Engine, MSVC, Android SDK/NDK or a headset. Only `Tools/static_check.py` (structure lint) has been run: 0 errors.
- No `.uasset`/`.umap` files exist yet. The level is produced by `Content/Python/build_vertical_slice.py` inside the editor; input works without assets (built at runtime).
- The ChatGPT conversation linked by the creator could not be read (the share page returned only its title, "AI Game Ethics Advice"); the creator's written brief was used as the full specification.

## Immediate next steps (do these in order)
1. On a Windows PC with UE 5.5 + VS 2022: generate project files, build `Frontiers1650Editor`. Fix errors (start with the list in `KNOWN_ISSUES.md`). Commit each fix with the error it fixed in `CHANGELOG.md`.
2. Open the editor, run the level builder script, *Build Lighting Only*, save. Commit the map.
3. VR Preview over Link: walk through every M1 row in `TASKS.md`; update statuses with "Tested (VR Preview)".
4. Install Android requirements (`BUILD_AND_DEPLOY.md`), package ASTC Development, install on Quest 2, measure with OVR Metrics, fill `PERFORMANCE_BUDGET.md`.
5. Art/audio minimum pass (hands, musket, sounds, smoke, trees with LODs). Register every asset in `ASSET_ATTRIBUTION.md`.

## Decisions taken (and why)
- **Matchlock as the default musket**, flintlock as a variant on the same class: matchlocks were still standard militia arms in the 1650s; colonists increasingly preferred flint ignition, so both belong.
- **Earthfast timber-frame house, not a log cabin**: log building is a New Sweden tradition; English settlers of the 1650s built framed houses.
- **Palisade section** as the one buildable/damageable structure: period-accurate, simple to stage visually, chains into walls.
- **Kinematic held objects** with follow-speed "weight" instead of physics constraints: predictable, cheap on Quest.
- **Runtime-built default input** so the project runs before any assets are authored.
- **Ballistics as a subsystem array**, not projectile actors: zero allocation, ticks only while balls fly.

## Open creative questions for the creator
- Which real colonial power(s) and Indigenous nations the fictional region borders (drives architecture, language, trade).
- Player identity/backstory at the start (settler, trader, militia, scout) — affects the starting kit.
- How punishing misfires and survival rates should be (all tunable).
