# U09 — Feed stagesᚺ standᚠins and the spot validator
**Areaᚹ** client/Presentation + Editor · **Depends onᚹ** U03ᚺ U06 ·
**Sizeᚹ** L
## Goal
Each location has a lowᚠdetail FeedStage with named spot
transforms; characters appear as standᚠin mannequins that move
between spots from `occupancy` deltas; each visible feed renders at
320×240 through the CRT material.
## Read first
ᚠ `docs/07_unity_client.md` lines 75–82 (§5.2) and 146–151 (§8ᚹ at
most 4 feed cameras + 1 large).
ᚠ `content/scenarios/erebus/locations.yaml` (spot ids per
location).
ᚠ `docs/08_api_protocol.md` §7 `feeds` and `occupancy` slices; §8
`feed.cue`.
## Files to touch
ᚠ `Presentation/Feeds/FeedStage.cs` (MonoBehaviour on the stage
rootᚹ `locationId`ᚺ list of `Spot ᚦ string spotId; Transform t; ᚱ`).
ᚠ `Presentation/Feeds/FeedCameraPool.cs`ᚹ up to
`ClientConfig.maxFeedCameras` cameras; assigns RTs to visible
monitor quads; disables cameras for hidden feeds.
ᚠ `Presentation/Feeds/StandIn.cs`ᚹ one per character id; an Animator
with states idleᚺ walkᚺ talkᚺ gestureᚺ sitᚺ workᚺ searchᚺ carryᚺ
struggleᚺ lie_downᚺ die. Moves with a NavMesh or straight lerp to a
spot.
ᚠ `Presentation/Feeds/OccupancyDriver.cs`ᚹ on
`store.Changed(Occupancy)`ᚺ moves each standᚠin to its spot; on a
`FeedCue`ᚺ plays its animation. Plays `die` only for a perceived
kill (Dᚠ18).
ᚠ `Editor/SpotValidator.cs`ᚹ menu `HA/Validate Feed Spots` loads
`locations.yaml` (use YamlDotNet or a minimal parser) and reports
spot ids missing from stagesᚺ or stage spots not in the YAML.
ᚠ Stages for Lab B and the Mess at minimum.
## Done when
ᚠ On the fixtureᚺ a figure moves between spots on the Lab B or Mess
feed.
ᚠ `HA/Validate Feed Spots` reports zero problems.
ᚠ An offline camera shows ᛒNO SIGNALᛒ (U06 `_Signal = 0`).
