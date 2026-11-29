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

## Creek (`Tools/gen_creek.py`, 2026-11-29)
A seep-fed blackwater creek, 380 m long, from the flat ground ~340 m east-southeast of the camp to the south-west marsh,
where it becomes a tidal creek. 1.1 m wide at the seep to ~3.4 m at the mouth, 0.12-0.57 m deep, banks up to ~1.3 m with
cut banks on the outside of bends and point bars inside. The water falls 3.0 m, steepest where it drops into the marsh.
- The terrain grid (6.4 m) is too coarse for it, so the corridor of terrain cells it touches (plus one uncarved ring)
  is cut out of `SM_Isl_02_12` LOD0 and replaced by `FBX/Creek/SM_Creek_<nn>` (10 chunks of ~40 m, LOD0-3 at
  0.4/0.8/1.6/3.2 m; uncarved ring cells at a quarter of that). LOD1-3 of the tile keep the cells but are lowered under
  the channel. The seam is exact: the ring cells are uncarved, so heights along the shared cell edges are the same
  straight lines in both meshes; the creek mesh's seam normals and layer weights are the terrain's own.
- Creek chunks: 72928 tris at LOD0 in total (~7.4k per chunk), 19072 at LOD1. Water ribbon `SM_Creek_Water`: 6072 tris.
- Vertex colours on the creek mesh are 0.4 m layer weights (sandy bed, dark mud at the waterline, exposed soil on the
  bank faces); `MI_Terrain_Creek` makes the material read them instead of the 2 m `T_GroundLayers` mask.
- Plants and deadfall in the channel or on the banks were removed from `Masks/Scatter/*.csv`; bank planting (ferns,
  wax myrtle, red bay, needlerush at the mouth, a few black gum / sweetgum / bald cypress) and two fallen pines lying
  across the creek are in `Masks/Scatter/Creek/`. Drink volumes, the course and a menu waypoint are in `Masks/creek.json`.
- UE side: `Content/Python/import_creek.py` (build()).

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
