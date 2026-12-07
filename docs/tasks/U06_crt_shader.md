# U06 — CRT/VHS feed material and effects slider

**Area:** client/Presentation · **Depends on:** Unity project (completed) · **Size:** M

## Goal

One cheap URP fragment shader that makes a 320×240 RenderTexture look like a 1980s surveillance monitor, with an effects-intensity setting that really scales it.

## Current status and remaining work

The shader and a rendered test-pattern preview exist. The user confirmed the
preview and intensity slider work. Watched feeds and static screens now carry
a burned-in label and timestamp, and the test asserts one shader pass. Verify
tracking behaviour in the Editor and measure GPU time on target hardware.

## Read first

- `docs/07_unity_client.md` lines 75–82 (§5.2 feed rig), 115–135 (§6 palette and uncanny moments), 146–151 (§8 performance).

## Files to touch

- `client/Assets/HiddenAgenda/Presentation/Shaders/CrtFeed.shadergraph` (or `CrtFeed.shader` in HLSL — HLSL is easier to keep cheap).
- `client/Assets/HiddenAgenda/Presentation/CrtFeedMaterial.cs` (sets per-feed properties).
- `client/Assets/HiddenAgenda/Presentation/EffectsSettings.cs` (a static-free settings holder read from `PlayerPrefs`).

## Shader properties

`_MainTex` (the feed RT), `_Intensity` (0–1, from the slider), `_ScanlineDensity`, `_Noise`, `_TrackingRoll` (0–1, animated by script on interruptions), `_Chroma` (fringe px), `_Vignette`, `_Signal` (0 = NO SIGNAL static only, 1 = image).

Effects in order: barrel warp → chroma offset (sample R and B at ±`_Chroma*_Intensity` px) → scanlines (sin on screen-space y) → noise (hash of uv+time) × `_Noise*_Intensity` → horizontal tracking band → vignette → tint toward phosphor `#7FBF8E` by 10%. At `_Intensity = 0` the image is clean apart from a gentle vignette. A "Reduced" mode (`_Intensity ≤ 0.2`) disables tracking-roll flashes.

## Burned-in timestamp

Not in the shader: a UI Toolkit label or TextMeshPro text over the feed quad: `CAM-04 LAB B 08:35`, built from the feed's camera id, location name, and `store.View.Clock.T` formatted `HH:mm`. Put the format function in `HA.Core/TimeFormat.cs` (`Hhmm(int minutes)`) with an edit-mode test (`Hhmm(515) == "08:35"`).

## Done when

- A test scene shows a feed quad; moving the Intensity slider from 0 to 1 visibly scales noise, chroma and roll.
- Frame Debugger shows one pass per feed; GPU time per feed < 0.1 ms at 320×240.

