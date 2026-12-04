# U12 — Lab B location scene (polished)
**Areaᚹ** client/Presentation + art · **Depends onᚹ** U03 (U14 for
hotspots) · **Sizeᚹ** L
## Goal
The showcase inᚠperson sceneᚹ 2–4 fixed Cinemachine shotsᚺ hotspots
for items/containers/people/exits highlighted on hoverᚺ and an art
pass that reads as a real place.
The showcase inᚠperson sceneᚹ 2–4 fixed Cinemachine shotsᚺ hotspots
for items/containers/people/exits highlighted on hoverᚺ and an art
pass that reads as a real place.
## Read first
ᚠ `docs/07_unity_client.md` lines 84–88 (§5.3)ᚺ 115–135 (§6)ᚺ 146–
151 (§8 budgetᚹ ≤ 1.5 GB VRAMᚺ baked lighting).
ᚠ `content/scenarios/erebus/locations.yaml` → `locᚹlab_b` (spots and
containers; hotspot ids must match).
ᚠ `docs/10_roadmap.md` line 128 (M4 doneᚠwhenᚹ ᛒLab B reads as a
placeᚺ not a greyboxᛒ).
## Files to touch
ᚠ `Scenes/LabB.unity` (loaded additively into Station).
ᚠ `Presentation/Location/LocationSceneController.cs`ᚹ on loadᚺ
finds all `Hotspot` components; switches shots with keys/arrows or
clicks on exit markers.
ᚠ `Presentation/Location/Hotspot.cs`ᚹ `string targetId` (e.g. a
container or spot id from the YAML); hover → scanᚠline outline
(amber); click → U14 `AffordanceInvoker.InvokeFor(targetId)`. If no
affordance targets itᚺ the hotspot is not highlighted and not
clickable.
## Art brief
Brutalist concreteᚺ fluorescent tubes (one flickering — tied to a
real event if possibleᚺ otherwise a slow steady flicker)ᚺ amber
task lampsᚺ frost on the freezerᚺ warning stencilsᚺ palette from
docs/07 §6. Bake lighting. Record every bought/free asset and font
in `client/THIRD_PARTY.md`.
## Done when
ᚠ Three shots blend smoothly; hotspots match ids in
`locations.yaml` (the U09 validator can be extended to check
hotspots too).
ᚠ A screenshot of each shot is committed under `client/Screenshots/
labb_*.png` for review.
