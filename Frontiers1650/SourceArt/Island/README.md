# Roanoke Island terrain (half scale)

Generated from neb's reference images by `Tools/gen_island.py`, `gen_far.py` and `gen_scatter.py`
(Python 3.13 + Blender 5.3 `bpy`, numpy, scipy, pillow). Run them in that order (~3 min in total).

## References (not shipped, not cooked)
- `Ref/roanoke_map_ref.png`: Roanoke Island street map, "2023 Copyright © Ontheworldmap.com" (OpenStreetMap-based).
  Used only to trace the coastline, marsh and creek shapes. Nothing from it is in the game.
- `Ref/outer_banks_sat_ref.png`: a satellite overview of the Outer Banks, used only to place the distant mainland and
  barrier-island silhouettes.

## Scale and placement
- 1 map pixel = 7.0 m real = **3.5 m in game** (half scale, neb's choice on 2026-11-29). Island is ~6.5 km long in game.
- Heights stay real (the island is 0–8 m above the sound). Trees and props stay real size.
- The **camp** (map pixel 250,172, at the north end by the Fort Raleigh site) is the world origin, and the terrain is
  shifted so the camp ground is at Z = 0. Sea level is `sea_level_ue_cm` in `Masks/island_meta.json` (≈ −297 cm).

## What's modelled
- **1650 shoreline**: modern bridges, causeways, labels and the Pirate's Cove canal estate are removed. The north end
  is pushed ~100 m (real) seaward to allow for erosion since the 1580s. That figure is approximate, so treat it as a
  plausible reconstruction, not a survey.
- **Ground types**:
  - upland maritime forest 1–4 m above sea, with relict dune ridges up to ~8 m on the north end;
  - swamp forest in the wet interior (~0.6–1.2 m);
  - salt marsh fringe at 0.2–0.5 m with tidal creeks;
  - sandy shores on the sound side;
  - Croatan and Roanoke Sounds shelving to 3–4 m.
- **Mesh-painted layers** in vertex colour: R sand, G marsh, B forest floor, A grass/dirt.

## Meshes (FBX)
| Mesh | What | Tris | Draw calls |
|---|---|---|---|
| `SM_Isl_XX_YY` ×141 | 512 m tiles, LOD0–3 at 6.4/12.8/25.6/51.2 m, skirts, deep water dropped | ≤13.4k LOD0 each | only tiles within 1.25 km draw |
| `SM_Isl_Far` | whole map area at 51.2 m, 1.5 m below the tiles | 24k | 1 |
| `SM_Canopy` | canopy shell over forested ground (tree line at edges), dithered out within ~450 m | 18k | 1 |
| `SM_FarLand` | mainland, Albemarle shores, Outer Banks out to ~16 km | 10k | 1 |
| `SM_WaterPlane` | 40 km water plane at sea level | 128 | 1 |

## Vegetation
`Masks/Scatter/<Species>.csv` holds the instance points (UE cm), loaded by `AFrontiersInstanceField`.
- **Canopy trees** cover the whole island, ~97k instances, culled at ~420–460 m.
- **Shrubs, ferns and grasses** are placed within 1.3 km of the camp for now (Quest memory). Extending them island-wide
  needs streamed foliage cells. See `KNOWN_ISSUES.md`.
- **Camp clearing**: no canopy within 40 m, thinning out to 85 m. No ground cover within 22 m.
- **Shadows**: lighting is fully dynamic (neb, 2026-11-29). The 8 canopy species cast real CSM shadows near the
  player; shrubs, ferns and grasses never cast. Beyond the CSM range the terrain material multiplies in
  `Masks/canopy_shadow.png` (2 m/px soft canopy occlusion from the scatter points, made by `Tools/gen_canopy_shadow.py`,
  run after `gen_scatter.py`). Its world mapping is under `canopy_shadow` in `Masks/island_meta.json`.

## Not verified yet
None of this has been imported into Unreal or run on a Quest. Triangle counts come from the generator. Draw calls,
frame time and memory are unmeasured.
