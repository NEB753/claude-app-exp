# SourceArt: generated trees and ground textures

Everything in this folder is **generated from code** in this repo (Python and Blender 5.3 `bpy`). No photos,
scans or third-party textures/meshes are used. The carolinanature.com tree pages (photos © Will Cook)
were used only as visual reference for species choice, leaf shape, bark character and branching. Nothing
from that site is copied into the game.

## Regenerate
```
pip install bpy==5.3.0 numpy pillow scipy      # Python 3.13; or run inside Blender 5.x: blender -b -P <script> -- <args>
python3 Trees/Tools/gen_textures.py             # bark + leaf atlases (~10 s)
python3 Trees/Tools/gen_trees.py [Species ...]  # meshes, LODs, impostors, previews (~3.5 min for all 16 on 4 CPU cores)
python3 Ground/gen_ground.py                    # ground textures (~15 s)
```
Then in the UE editor run `Content/Python/import_trees.py`. It needs `/Game/Materials/Foliage/MI_Bark_Base` and
`MI_Leaf_Base` from the foliage master material.

## Species (1650s New England, chosen from the carolinanature.com index)
| Species | Role | LOD0 / LOD1 / LOD2 / LOD3 tris (see `Trees/FBX/tree_stats.json`) |
|---|---|---|
| Eastern White Pine, Eastern Hemlock | conifer canopy | ~2.7k–3.9k / 1.1k–1.6k / ~300–430 / 4 |
| Northern Red Oak, White Oak, American Chestnut, Sugar Maple, Red Maple, American Beech, Yellow Birch, Shagbark Hickory | broadleaf canopy | ~1.6k–2.2k / 600–850 / 250–330 / 4 |
| Striped Maple, Witch-hazel, Serviceberry, Mountain Laurel, Staghorn Sumac | understory | ~400–1.2k / 150–450 / 80–290 / 4 |
| Fern | ground cover | 36 / 24 / 8 / 4 |

## Performance design (Quest 2 first)
- **Two material slots per LOD** (bark + leaf; LOD3 = impostor). All 16 species share **three material instances**
  and **four textures** (bark D/N, leaf D, impostor D), so the whole forest uses the same shaders and texture set.
- **Leaves are alpha-tested cards** (mask in alpha, hard 0/1 edges, colour dilated into transparent texels so mips don't halo).
  Card normals are bent toward a crown ellipsoid so a few flat cards light like a volume.
- **LOD3 is two crossed billboard quads (4 tris)**, with front and side impostors rendered from LOD0 in Cycles.
- **Wind in vertex colour**: R = sway weight (0 at the ground, 1 at the outer crown), G = leaf flutter (0 on wood, 0→1 along
  each card), B = per-limb phase. The vertex shader does all the work; no extra textures.
- **UV0** = atlas UVs. **UV1** = non-overlapping lightmap UVs (one padded cell per quad). Forest instances should use
  volumetric lightmaps instead of per-instance lightmaps. UV1 is there for hero placements.
- **Collision**: one 6-sided convex hull (`UCX_`) around the lower trunk; none on crowns or understory.
- Textures: author at 2048 (atlases) / 1024 (ground). Cook with ASTC (6x6 colour, 4x4 normal/mask) per the device profiles.

## Files
- `Trees/Textures/T_TreeBark_D.png`, `T_TreeBark_N.png`: 8 vertical bark strips (pine, hemlock, red oak, white oak, chestnut,
  shaggy maple/hickory, smooth beech/understory, birch), each tileable. Normals are OpenGL (+Y): Flip Green in UE.
- `Trees/Textures/T_TreeLeaf_D.png`: 4x4 leaf-spray cells (RGBA). `atlas_layout.json` maps strips and cells.
- `Trees/Textures/T_TreeImpostor_D.png`: 8x4 impostor cells (two views per species).
- `Trees/FBX/SM_Tree_<Species>_LOD0..3.fbx`: LOD0 includes `UCX_` collision.
- `Trees/Previews/*.jpg`: Cycles beauty renders for review (not used in game).
- `Ground/T_Ground_{LeafLitter,DirtPath,GrassMoss}_{D,N}.png`: 1024 tileable; D alpha = roughness; N is OpenGL.

## Not verified yet
None of this has been imported into Unreal or seen on a Quest. Triangle counts are exact (from the generator).
Frame cost, overdraw and how the wind looks are untested.
