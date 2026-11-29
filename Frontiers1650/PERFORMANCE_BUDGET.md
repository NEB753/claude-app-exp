# Performance budget — Frontiers: 1650

**All numbers below are provisional targets. None has been measured on hardware yet.** Replace with real captures
(OVR Metrics Tool, `stat unit`, `stat scenerendering`, RenderDoc/Meta's GPU profiler) and date them.

## Frame targets
| Device | Refresh | Frame time | Notes |
|---|---|---|---|
| Quest 2 (floor) | 72 Hz | 13.9 ms | Must hold with fixed foveation on. No dynamic resolution assumed. |
| Quest 3 | 90 Hz | 11.1 ms | Higher pixel density, 2 CSM cascades. |
| PCVR | 90 Hz | 11.1 ms | Forward renderer, MSAA; Lumen/Nanite stay off to keep content shared. |

## Quest 2 per-frame budget (provisional)
| Item | Budget | How we stay in it |
|---|---|---|
| GPU frame | ≤ 11.5 ms | Mobile forward, no Mobile HDR, MSAA 4×, baked lighting, 1 CSM cascade @1024 |
| Game thread | ≤ 7 ms | Timers instead of tick; ballistics/debris only while active |
| Render thread | ≤ 7 ms | Instancing (HISM forest, ISM palisade), aggressive cull distances |
| Draw calls | ≤ 150 | Atlased materials; one HISM per mesh type; merge static props per area |
| Triangles (visible, both eyes) | ≤ 600 k | LOD0 ≤ 3–8 k tris per tree; 3–4 LODs; HLOD past 120 m |
| Movable lights | 1 (campfire), no shadows | Everything else Static and baked |
| Translucent particles on screen | ≤ 64 sprites, small | Pooled Niagara; smoke uses few large-but-low-overdraw sprites; none in the player's face |
| Awake physics bodies | ≤ 40 | Items sleep fast; debris pool 24; held items are kinematic |
| Active AI (future) | ≤ 6 full, ≤ 20 simplified | Distance-based activation |
| Texture memory | ≤ 600 MB | ASTC (6×6 albedo, 4×4 normals/masks), mip streaming |

## Design rules that follow from the budget
- No Lumen, Nanite, Virtual Shadow Maps, distance fields, SSR, SSAO, bloom, auto-exposure, motion blur on Quest.
- Lighting: Static directional + sky light baked; the campfire is the only movable light.
- Foliage: instanced, culled (trees 110–140 m, undergrowth 25–35 m), crowns cast no dynamic shadow, simple collision (trunks only).
- Ticking: before adding a `Tick`, justify it here. Current tickers: player, two hands, held hatchet, build preview (build mode only), ballistics (balls in flight only).
- Collision: simple primitives only; no per-poly collision on props.
- Water: opaque or cheap masked material; no refraction.

## Measurements
| Date | Device | Build | Scene | GPU ms | CPU ms | Draw calls | Notes |
|---|---|---|---|---|---|---|---|
| 2026-11-29 | PC: RTX 4050 laptop, desktop window 1280x720 (no HMD) | Editor `-game`, Development, SM5 | Camp view after New Game, lighting unbuilt | — | frame 7.2 ms (Game 3.1, Draw 7.2) | 327 | **Not a Quest number.** Deferred desktop path. `stat rhi` triangles ~11.3k looks like it excludes instancing. Quest numbers still needed |
| 2026-11-29 | PC iGPU (AMD Radeon 740M), ES3.1 mobile preview, `-DeviceProfile=Oculus_Quest2`, 1920x1080 window | Editor `-game`, Development | Spawn, Roanoke camp + settlement | 4.9 | — | 2,973 | **Preview, not a Quest.** Before the Quest fixes: 3.60M triangles; prepass 1,086 / base 1,086 / shadow 583 / occlusion 209 |
| 2026-11-29 | same | same | same | 5.2 | — | 521 | `r.Mobile.SupportGPUScene=True`: 256k triangles |
| 2026-11-29 | same | same | same | 4.4 | — | 486 | + Quest view distance 0.5, tree shadows ~40 m: 253k triangles; prepass 111 / base 114 / shadow 43 / occlusion 209 |
| 2026-11-29 | same | same | same | 4.2 | — | **280** | **Current Quest state:** + occlusion queries off on the Quest profiles only (neb chose option b; dithered LOD fade kept). 252k triangles; prepass 112 / base 116 / shadow 43 / occlusion 0 |
| 2026-11-29 | same, PC path (SM5), Windows profile | same | same | 5.7 | frame 6.6 | 579 | PC/Link after 4K ground/bark, ground and stone parallax: 254k triangles, texture memory 277 MB |

### Notes on the mobile-preview numbers (2026-11-29)
- **The mobile depth prepass (~111 draws) is most likely a preview artifact.** It comes from distance fields:
  - The PC's ES3.1 preview platform reports distance-field support. That turns on the mobile distance-field shadow-mask path, and with it a full depth prepass. The engine path is `IsMobileDistanceFieldEnabled` → `MobileUsesShadowMaskTexture` → `MobileUsesFullDepthPrepass`.
  - Setting `r.DistanceFields=False` removed the prepass in the preview: 377 draws, with occlusion queries still on.
  - Android/Quest doesn't support distance fields, so the device should render without this pass. **That is inferred from engine code, not measured on a device.** If it holds, the current Quest state is about 170 draws.
  - These settings did **not** remove the prepass: `r.Mobile.EarlyZPass=0`, dithered LOD off, occlusion queries off, point-light whole-scene shadows off, `r.Mobile.Forward.EnableLocalLights=0`, `r.Mobile.AmbientOcclusion=False`, `r.Mobile.DBuffer=False`.
- **Options measured for neb**, with GPU on the PC iGPU:

  | Option | Draws | GPU | Adopted |
  |---|---|---|---|
  | (a) Dithered LOD off | 423 | 3.4 ms | No |
  | (b) Occlusion queries off | 280 | 4.2–4.3 ms | **Yes, on the Quest profiles** |
  | (c) Both off | 216 | 3.1 ms | No |

- Mobile GPUScene and the occlusion setting are still to be confirmed on a Quest (Vulkan).
