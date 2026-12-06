# U09 — Feed stages, stand-ins and the spot validator

**Area:** client/Presentation + Editor · **Depends on:** U03, U06 · **Size:** L

## Goal

Each location has a low-detail FeedStage with named spot transforms; characters appear as stand-in mannequins that move between spots from `occupancy` deltas; each visible feed renders at 320×240 through the CRT material.

## Read first

- `docs/07_unity_client.md` lines 75–82 (§5.2) and 146–151 (§8: at most 4 feed cameras + 1 large).
- `content/scenarios/erebus/locations.yaml` (spot ids per location).
- `docs/08_api_protocol.md` §7 `feeds` and `occupancy` slices; §8 `feed.cue`.

## Files to touch

- `Presentation/Feeds/FeedStage.cs` (MonoBehaviour on the stage root: `locationId`, list of `Spot { string spotId; Transform t; }`).
- `Presentation/Feeds/FeedCameraPool.cs`: up to `ClientConfig.maxFeedCameras` cameras; assigns RTs to visible monitor quads; disables cameras for hidden feeds.
- `Presentation/Feeds/StandIn.cs`: one per character id; an Animator with states idle, walk, talk, gesture, sit, work, search, carry, struggle, lie_down, die. Moves with a NavMesh or straight lerp to a spot.
- `Presentation/Feeds/OccupancyDriver.cs`: on `store.Changed(Occupancy)`, moves each stand-in to its spot; on a `FeedCue`, plays its animation. Plays `die` only for a perceived kill (D-18).
- `Editor/SpotValidator.cs`: menu `HA/Validate Feed Spots` loads `locations.yaml` (use YamlDotNet or a minimal parser) and reports spot ids missing from stages, or stage spots not in the YAML.
- Stages for Lab B and the Mess at minimum.

## Done when

- On the fixture, a figure moves between spots on the Lab B or Mess feed.
- `HA/Validate Feed Spots` reports zero problems.
- An offline camera shows "NO SIGNAL" (U06 `_Signal = 0`).

