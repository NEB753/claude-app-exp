# Colonial buildings (1650s English, Roanoke)

Modelled procedurally in Blender (bpy 5.3) from neb's two reference sheets in `Ref/` by `Tools/gen_buildings.py`, on one
shared trim-sheet atlas made by `Tools/gen_building_atlas.py`. Python 3.13 + `bpy`, numpy, scipy, pillow.

```
python Tools/gen_building_atlas.py                                  # stand-in atlas from neb's texture sheet (2048)
python Tools/gen_building_atlas.py --photos Photo                   # photo atlas from the CC0 sets in Photo/ (4096)
python Tools/gen_buildings.py [Name ...] [--no-preview] [--no-fbx]  # meshes, previews, FBX (~3 min for all)
```
UE: `Content/Python/import_buildings.py`.

## Performance contract
- **One material** (`MI_Buildings_Atlas`) for every building, prop and door: one draw call per building (+ its shadow).
- Trim sheet: 10 horizontal strips (clapboard, vertical planks, hewn timber, bark, fieldstone, daub, thatch, shingles,
  canvas, wattle), each 1.5 m tall and tiling endlessly along U, plus a row of 16 cells (end grain, iron, rust, flag,
  leaded window, rope, earth, hearth, straw). Layout: `Tools/building_atlas_layout.py`. UVs are world-scale, so the atlas
  can be rebuilt at any resolution from any source without touching the meshes.
- UV0 = atlas (full-precision UVs: they run past 1.0 along U), UV1 = non-overlapping lightmap layout.
- LOD0 / LOD1 (small trims dropped) / LOD2 (shell: no openings, no interior). UCX convex hulls; doors stay walk-through.
- Doors are separate meshes (`SM_Bld_<Name>_Door`), pivot on the hinge, for `AConstrainedInteractable`;
  `SOCKET_DoorHinge` on the house marks where the hinge goes.

| Mesh | Sheet # | LOD0 / LOD1 / LOD2 tris | Size (m) | Door leaf tris |
|---|---|---|---|---|
| `SM_Bld_SmallHouse` | 11 | 1504 / 1030 / 140 | 7.2×5.8×6.4 | door 84 |
| `SM_Bld_WattleDaubCottage` | 13 | 1728 / 1198 / 132 | 6.8×5.5×6.1 | door 84 |
| `SM_Bld_Farmhouse` | 19 | 1926 / 1344 / 144 | 9.7×12.3×6.8 | door 84 |
| `SM_Bld_GovernorsHouse` | 5 | 2632 / 1930 / 100 | 10.1×6.9×8.8 | door 84 |
| `SM_Bld_MeetingHouse` | 8 | 1532 / 1322 / 80 | 11.5×8.1×7.5 | door 84 |
| `SM_Bld_FieldBarn` | 20 | 448 / 424 / 68 | 9.7×7.2×7.3 |  |
| `SM_Bld_PalisadeLog` | 15 | 30 / 22 / 12 | 0.3×0.3×3.2 |  |
| `SM_Bld_PalisadeWall` | 15 | 350 / 260 / 180 | 4.0×0.4×3.3 |  |
| `SM_Bld_PalisadeGate` | 2 | 1000 / 872 / 514 | 8.9×3.5×7.2 |  |
| `SM_Bld_WatchTower` | 7 | 622 / 580 / 188 | 4.1×4.7×8.8 |  |
| `SM_Bld_Tent` | 14 | 154 / 72 / 54 | 3.8×4.5×2.5 |  |
| `SM_Bld_CookTripod` | 14 | 300 / 276 / 42 | 1.5×1.5×1.8 |  |
| `SM_Bld_Wharf` | 16 | 502 / 412 / 200 | 4.4×12.3×6.9 |  |
| `SM_Bld_BoatShed` | 17 | 238 / 238 / 130 | 7.7×5.5×5.1 |  |
| `SM_Bld_DeadfallLog` | – | 72 / 60 / 20 | 6.3×0.7×0.6 |  |
| `SM_Bld_DeadfallLogSmall` | – | 28 / 20 / 8 | 2.8×0.4×0.3 |  |
| `SM_Bld_DeadfallBranch` | – | 172 / 48 / 6 | 2.9×2.1×0.1 |  |
| `SM_Bld_DeadfallTwigs` | – | 56 / 24 / 24 | 0.5×0.7×0.1 |  |
| `SM_Bld_Ladder` | – | 120 / 88 / 80 | 0.5×1.0×2.6 |  |
| `SM_Bld_Stump` | – | 62 / 56 / 8 | 1.4×1.4×0.8 |  |

Deadfall (logs, branches, twigs, stumps) is placed on the island by `Island/Tools/gen_deadfall.py` and added to the
`Island_Vegetation` instance field by `import_buildings.py`.

## Interiors
The five houses are furnished inside the same mesh (LOD0 and LOD1; LOD2 is the far shell), so a furnished house is
still one draw call. Layouts follow small English household inventories of c. 1630-60:
- End-chimney houses (SmallHouse, WattleDaubCottage, Farmhouse): an open firebox in the chimney wall (sooty fireback,
  cobbled hearth, oak lintel, logs, trammel bar), firewood stack, stool, trestle table with two forms, post bedstead with
  tick, bolster and coverlet, six-board chest with iron straps, cask, wall shelf with treen bowls. Farmhouse adds a
  second bed and cask.
- GovernorsHouse: central stack with back-to-back fireboxes (hall and parlour), lobby entry, boarded loft at 2.4 m on
  joists with a hatch; `SM_Bld_Ladder` is separate so it can carry the `Climbable` tag (placed at `SOCKET_Ladder`).
- MeetingHouse: forms in rows either side of a central aisle, communion table, raised pulpit.
Furniture has box collision (one hull per piece). The door swing and hearth are kept clear; `gen_buildings.py`
prints `!!` if a piece is in the swing, through a wall or overlapping another.
Previews: `Previews/<Name>_Interior.png` (roof, gables and loft removed for the render only).

## Historical choices
English 1650s building only: earthfast timber frames with clapboard or wattle-and-daub, thatch or riven shingles,
fieldstone chimneys, small leaded casements. From neb's sheet, the **log cabin** is left out (horizontal log building in
the 1650s belongs to New Sweden settlers, not the English; see `HISTORICAL_REFERENCES.md`), and so are the French stone,
Dutch brick, mission and French/Dutch flag materials, which don't fit Roanoke. The St George's cross is in the atlas.
Still to model from the sheet: timber fort (composite of palisade + towers), blockhouse, barracks, garrison house,
church, trading post, windmill.

## Not verified yet
Previews are Cycles renders in Blender. Nothing here has been imported into Unreal yet.
