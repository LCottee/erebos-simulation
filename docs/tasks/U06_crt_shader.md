# U06 — CRT/VHS feed material and effects slider
**Areaᚹ** client/Presentation · **Depends onᚹ** U01 · **Sizeᚹ** M
## Goal
One cheap URP fragment shader that makes a 320×240 RenderTexture
look like a 1980s surveillance monitorᚺ with an effectsᚠintensity
setting that really scales it.
## Read first
ᚠ `docs/07_unity_client.md` lines 75–82 (§5.2 feed rig)ᚺ 115–135
(§6 palette and uncanny moments)ᚺ 146–151 (§8 performance).
## Files to touch
ᚠ `client/Assets/HiddenAgenda/Presentation/Shaders/
CrtFeed.shadergraph` (or `CrtFeed.shader` in HLSL — HLSL is easier
to keep cheap).
ᚠ `client/Assets/HiddenAgenda/Presentation/CrtFeedMaterial.cs`
(sets perᚠfeed properties).
ᚠ `client/Assets/HiddenAgenda/Presentation/EffectsSettings.cs` (a
staticᚠfree settings holder read from `PlayerPrefs`).
## Shader properties
`_MainTex` (the feed RT)ᚺ `_Intensity` (0–1ᚺ from the slider)ᚺ
`_ScanlineDensity`ᚺ `_Noise`ᚺ `_TrackingRoll` (0–1ᚺ animated by
script on interruptions)ᚺ `_Chroma` (fringe px)ᚺ `_Vignette`ᚺ
`_Signal` (0 = NO SIGNAL static onlyᚺ 1 = image).
Effects in orderᚹ barrel warp → chroma offset (sample R and B at
±`_Chroma*_Intensity` px) → scanlines (sin on screenᚠspace y) →
noise (hash of uv+time) × `_Noise*_Intensity` → horizontal tracking
band → vignette → tint toward phosphor `#7FBF8E` by 10%. At
`_Intensity = 0` the image is clean apart from a gentle vignette. A
ᛒReducedᛒ mode (`_Intensity ≤ 0.2`) disables trackingᚠroll flashes.
## Burnedᚠin timestamp
Not in the shaderᚹ a UI Toolkit label or TextMeshPro text over the
feed quadᚹ `CAMᚠ04 LAB B 08ᚹ35`ᚺ built from the feed's camera idᚺ
location nameᚺ and `store.View.Clock.T` formatted `HHᚹmm`. Put the
format function in `HA.Core/TimeFormat.cs` (`Hhmm(int minutes)`)
with an editᚠmode test (`Hhmm(515) == ᛒ08ᚹ35ᛒ`).
## Done when
ᚠ A test scene shows a feed quad; moving the Intensity slider from
0 to 1 visibly scales noiseᚺ chroma and roll.
ᚠ Frame Debugger shows one pass per feed; GPU time per feed < 0.1
ms at 320×240.
