# U12 — Lab B location scene (polished)

**Area:** client/Presentation + art · **Depends on:** U14 for live hotspots; fixture store completed · **Size:** L

## Goal

The showcase in-person scene: 2–4 fixed Cinemachine shots, hotspots for items/containers/people/exits highlighted on hover, and an art pass that reads as a real place.

## Current status and remaining work

The three shots are framed, the basic hotspots share the live session invoker,
and the procedural equipment/labels/screens are captured under
`client/Screenshots/labb_*.png`. This remains a stylised blockout rather than
final art. Finish the lighting/baked-light pass, validate every hotspot target
against live/fixture affordances and obtain a "reads as a place" review.

## Read first

- `docs/07_unity_client.md` lines 84–88 (§5.3), 115–135 (§6), 146–151 (§8 budget: ≤ 1.5 GB VRAM, baked lighting).
- `content/scenarios/erebus/locations.yaml` → `loc:lab_b` (spots and containers; hotspot ids must match).
- `docs/10_roadmap.md` line 128 (M4 done-when: "Lab B reads as a place, not a greybox").

## Files to touch

- `Scenes/LabB.unity` (loaded additively into Station).
- `Presentation/Location/LocationSceneController.cs`: on load, finds all `Hotspot` components; switches shots with keys/arrows or clicks on exit markers.
- `Presentation/Location/Hotspot.cs`: `string targetId` (e.g. a container or spot id from the YAML); hover → scan-line outline (amber); click → U14 `AffordanceInvoker.InvokeFor(targetId)`. If no affordance targets it, the hotspot is not highlighted and not clickable.

## Art brief

Brutalist concrete, fluorescent tubes (one flickering — tied to a real event if possible, otherwise a slow steady flicker), amber task lamps, frost on the freezer, warning stencils, palette from docs/07 §6. Bake lighting. Record every bought/free asset and font in `client/THIRD_PARTY.md`.

## Done when

- Three shots blend smoothly; hotspots match ids in `locations.yaml` (the U09 validator can be extended to check hotspots too).
- A screenshot of each shot is committed under `client/Screenshots/labb_*.png` for review.

