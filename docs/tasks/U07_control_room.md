# U07 — Control room hub and look targets

**Area:** client/Presentation · **Depends on:** U06; fixture store completed · **Size:** L (split into a blockout pass and an art pass if needed)

## Goal

The seated first-person control room: slight mouse parallax, and clicking a look target blends to a Cinemachine shot (Monitor Wall, Terminal, Radio Desk, Evidence Board, Door).

## Current status and remaining work

The greybox and five look targets exist. The user confirmed the camera controls
and terminal launcher clicks work after the rendering fixes. The supplied Door
shot shows a blank wall; fix its framing and add the prompt. Verify returning to
the seat and the large selected feed, and finish the intended art pass
separately from functional acceptance.

## Read first

- `docs/07_unity_client.md` lines 68–73 (§5.1) and 115–135 (§6 visual identity).

## Files to touch

- `Scenes/ControlRoom.unity`.
- `Presentation/ControlRoomController.cs` (MonoBehaviour): holds a list of `LookTarget` (serializable: `name`, `CinemachineCamera camera`, `Collider hotspot`).
- `Presentation/HeadParallax.cs`: rotates the seated camera by at most ±3° yaw / ±2° pitch from the mouse position (numbers in `ClientConfig`).

## Steps

1. Blockout: a desk, a monitor wall of 8 small screens + 1 large, a CRT terminal, a radio desk, a corkboard, a door. Use the palette from docs/07 §6 (concrete `#5C5E5A`, void `#07080A`, amber highlights).
2. One `CinemachineCamera` per look target plus a "seated" default; a `CinemachineBrain` with 0.6 s ease blends.
3. Input System: left click raycasts from the camera; a hit on a hotspot collider activates that target's camera (priority up); Escape/right click returns to seated.
4. The monitor wall's quads use the U06 material; the large screen shows the selected feed.
5. The Door look target does nothing yet beyond showing a "LEAVE" prompt; U14 binds it to the `move` affordance.

## Done when

On the fixture (U03 `FixturePlayback` in the scene), a person can look around, click each of the five targets and return. No gameplay rules in C#.

