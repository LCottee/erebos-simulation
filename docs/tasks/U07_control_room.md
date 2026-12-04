# U07 — Control room hub and look targets
**Areaᚹ** client/Presentation · **Depends onᚹ** U03ᚺ U06 · **Sizeᚹ**
L (split into a blockout pass and an art pass if needed)
## Goal
The seated firstᚠperson control roomᚹ slight mouse parallaxᚺ and
clicking a look target blends to a Cinemachine shot (Monitor Wallᚺ
Terminalᚺ Radio Deskᚺ Evidence Boardᚺ Door).
The seated firstᚠperson control roomᚹ slight mouse parallaxᚺ and
clicking a look target blends to a Cinemachine shot (Monitor Wallᚺ
Terminalᚺ Radio Deskᚺ Evidence Boardᚺ Door).
## Read first
ᚠ `docs/07_unity_client.md` lines 68–73 (§5.1) and 115–135 (§6
visual identity).
## Files to touch
ᚠ `Scenes/ControlRoom.unity`.
ᚠ `Presentation/ControlRoomController.cs` (MonoBehaviour)ᚹ holds a
list of `LookTarget` (serializableᚹ `name`ᚺ `CinemachineCamera
camera`ᚺ `Collider hotspot`).
ᚠ `Presentation/HeadParallax.cs`ᚹ rotates the seated camera by at
most ±3° yaw / ±2° pitch from the mouse position (numbers in
`ClientConfig`).
## Steps
1. Blockoutᚹ a deskᚺ a monitor wall of 8 small screens + 1 largeᚺ a
CRT terminalᚺ a radio deskᚺ a corkboardᚺ a door. Use the palette
from docs/07 §6 (concrete `#5C5E5A`ᚺ void `#07080A`ᚺ amber
highlights).
2. One `CinemachineCamera` per look target plus a ᛒseatedᛒ default;
a `CinemachineBrain` with 0.6 s ease blends.
3. Input Systemᚹ left click raycasts from the camera; a hit on a
hotspot collider activates that target's camera (priority up);
Escape/right click returns to seated.
4. The monitor wall's quads use the U06 material; the large screen
shows the selected feed.
5. The Door look target does nothing yet beyond showing a ᛒLEAVEᛒ
prompt; U14 binds it to the `move` affordance.
## Done when
On the fixture (U03 `FixturePlayback` in the scene)ᚺ a person can
look aroundᚺ click each of the five targets and return. No gameplay
rules in C#.
