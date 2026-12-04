# 10 — Roadmap
Order of work for the prototype. Each milestone has a definition of
done a coding agent can check without asking. Locked values live in
`docs/00_decisions.md` and `content/tuning.yaml` (docs/09 §10). Do
not widen a milestone because a later one looks close.
Critical pathᚹ **M0 → M1 → M2 → M3 → M5 → M6**. **M4 starts after
M0** and runs beside M1–M3. M5 needs a playable text game (M2) and a
client that can render a fixture (M4). M3 can land before or after
M4ᚺ but M5's ᛒfull runᛒ needs M3.
## 1. Milestone map
| Id | Name | Proves |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| M0 | Contracts | The repo buildsᚺ content and DTOs validateᚺ CI
is red on a lie |
| M1 | Headless simulationᚺ no LLM | A scripted day replays
identicallyᚺ and is perceptual and causal |
| M2 | LLM cognition + text client | A person can play a short run
in a terminal and an NPC can surprise them |
| M3 | Generatorᚺ anomaliesᚺ debrief | Every seed has a fair hidden
truth and a report that tells it |
| M4 | Unity aesthetic slice | Control roomᚺ feeds and Lab B look
like the gameᚺ on fake data |
| M5 | Integration | The client drives the real backend from boot to
debrief |
| M6 | Tuning and evals | The feel targets in docs/01 §10 are
measuredᚺ and the model is one we can ship |
## 2. M0 — Contracts
**Deliver**
ᚠ `uv` project with the exact ruff and mypy config from docs/11 §2ᚺ
pytestᚺ and importᚠlinter with the contracts in docs/09 §2.
ᚠ `core/` (ids and shared value models)ᚺ and the registries'
decorator plumbing (docs/09 §5)ᚺ with one registered entry for each
name the sample content uses (`can_act`ᚺ `move_actor` …)ᚺ so
`runtime/content_check.py` passes on the samples and fails on an
unknown name.
ᚠ `tests/builders.py` with `WorldBuilder` (docs/11 §11)ᚺ so M1
tests are short.
ᚠ Package skeleton matching docs/09 §1. Empty modules are fine;
import cycles are not.
ᚠ `content_schemas` for every type listed in docs/09 §5ᚺ plus one
valid sample file of each under `content/` and one invalid fixture
under `backend/tests/fixtures/invalid/`.
ᚠ API DTO models for healthᚺ commandᚺ affordanceᚺ player viewᚺ
envelopeᚺ debrief manifest (docs/08). `export_schemas` writes
`schemas/v1/`.
ᚠ `content/tuning.yaml` with the full default file in docs/09 §10ᚺ
loaded into `Tuning` with `extra=ᛒforbidᛒ`.
ᚠ `.github/workflows/ci.yml`ᚹ `uv sync`ᚺ ruffᚺ mypyᚺ importᚠlinterᚺ
pytestᚺ schema export `ᚠᚠcheck`. No Unity job yet.
ᚠ `AGENTS.md` paths match the tree that actually exists.
**Done when**
ᚠ CI is green on a clean checkoutᚺ including ruff with `PLC0415`ᚺ
`PLC2701`ᚺ `maxᚠnestedᚠblocks = 3` and the bannedᚠAPI list.
ᚠ The invalid content fixture fails validation.
ᚠ importᚠlinter passesᚺ and a temporary illegal import fails it
(try itᚺ then revert).
ᚠ `schemas/v1/` is committed and the check fails if a DTO changes
without a regen.
ᚠ Invariant test file `test_content_not_hardcoded.py` exists and
passes against the skeleton.
**Not in M0ᚹ** a running tickᚺ llamaᚠserverᚺ a Unity projectᚺ
character prose beyond the schema samples.
## 3. M1 — Headless simulationᚺ no LLM
Build the vertical slice before the catalogue. The first playable
script uses only these actionsᚹ `move`ᚺ `take`ᚺ `plant_item`ᚺ
`door_lock`ᚺ `read_logs`ᚺ `search`ᚺ `monitor_feeds`ᚺ and `converse`
+ `say` as a scripted exchange (structured assertionsᚺ no model).
Add the rest of the action catalogue (docs/04 §5) only after the
golden test below is green.
The initial state comes from a handᚠauthored fixtureᚺ `backend/
tests/fixtures/scenario_min.yaml`. It is a handᚠwritten initial
snapshot (the same `World` + `Minds` shape the generator persists at
docs/05 §3 step 12)ᚺ loaded through the same modelsᚺ so M1 and M2
never wait for M3.
**Order inside the milestone**
1. `World`ᚺ `Minds`ᚺ `Event` with typed `StateChange`sᚺ
`apply_event`ᚺ clockᚺ and the snapshot roundᚠtrip (docs/02 §1).
1. `World`ᚺ `Minds`ᚺ `Event` with typed `StateChange`sᚺ
`apply_event`ᚺ clockᚺ and the snapshot roundᚠtrip (docs/02 §1).
2. `ActionDef` loadingᚺ the check and effect registriesᚺ
`legal_actions`ᚺ `validate` / `execute` for the slice actionsᚺ with
`perception_scope` (docs/04 §5.0).
3. Perception → knowledge → the belief formula → one inference rule
(`door_log_presence`).
4. Relationships and commitmentsᚺ including ᛒbroken but not yet
knownᛒ.
5. `ConditionNode` evaluator (docs/04 §15) for `escape_with_sample`
and `keep_secret_until_deadline`.
6. A scripted actor (`controllerᚹ script`) that plants an item and
tells a claim. That sequence is two primitivesᚺ not a frame
template.
7. Player commands through the same `validate` / `execute` path. No
HTTP required; call `runtime.turn` from a test. The slice's ᛒwaitᛒ
is `monitor_feeds`.
8. After the golden testᚹ the board (docs/04 §2)ᚺ the resolution
order inside a tick (§11)ᚺ `guard` / `incapacitate` / `critical` /
`stabilise`ᚺ the suspicion trackᚺ and the meeting state machine
with formula votes (§7.2). Testᚹ a scripted meeting where a `guilty`
nomination passesᚺ a later lowerᚠcount nomination does not replace
itᚺ and the veto cancels it once. Alsoᚹ no nomination passes with
fewer than `meeting.quorum` present; absent crew count as no votes;
a voter with no belief about the nominee does not vote `clear` yes;
a detained actor can `say` and `pick_lock` but not `move`; a second
`search` of the same container for the same item draws no RNG.
**Golden test.** One handᚠauthored initial state (not the full
generator). Scripted steps produce a fixed event logᚹ Reyes plants
Hale's glove in the cold storeᚺ tells Quinlanᚺ Quinlan's belief
`is_culprit_of` (Haleᚺ the fixture's incident) crosses 0.5ᚺ Hale
does not know. The log hash is committed. Replay reproduces it. A
canary fact Hale could not have perceived is absent from Hale's
knowledge.
**Done when** the docs/09 §7 rows marked M1 are greenᚺ the golden
hash matchesᚺ and killing the process midᚠrun resumes from the
latest perᚠtick snapshot with the same subsequent hash given the
same remaining script.
**Not in M1ᚹ** any live modelᚺ the scenario generatorᚺ Unity.
## 4. M2 — LLM cognition and the text client
**Deliver**
ᚠ llamaᚠserver lifecycle for the local providerᚺ the
OpenAIᚠcompatible providerᚺ gateway prioritiesᚺ schema repairᚺ
cassetteᚺ moderation hook (docs/09 §3).
ᚠ `MockProvider` used in CI; the selected live provider used by the
text client.
ᚠ Cognition that must existᚹ reactive and routine (rules)ᚺ
strategic choice among legal primitivesᚺ player `ConversationTurn`ᚺ
NPC↔NPC exchange protocol with **lazy** prose (docs/03 §7).
ᚠ Executors for the M1 slice plus `forge_log`ᚺ `assume_command`ᚺ
`back_successor`ᚺ `detain`ᚺ `escape`ᚺ `kill`ᚺ the reaction window
(`react` with `flee`ᚺ `resist`ᚺ `call_for_help`ᚺ `plead`) and
`wait`ᚺ each tested for the state write in docs/04.
ᚠ Character ability cards with use countsᚺ leverage and favour
cards with the demand menuᚺ and `confess` unlocking a reveal power.
ᚠ Storyteller powers S1ᚺ S2ᚺ S4ᚺ S5ᚺ S6ᚺ S7ᚺ S10 and S11 (docs/06
§A2). Required testsᚹ (a) a `kill` against the player with no prior
perceivable warning is refused by validation; (b) with a warningᚺ
the run enters `reacting` and `flee` to an adjacent room avoids it;
(c) an NPC's `is_culprit_of` belief stays at or below 0.75 before
the player finds evidence; (d) a held action (S1) executes within 2
ticks. These tests use the handᚠauthored fixtureᚺ not the M3
generator. S10 uses a fixture whose player objective is set up to
fail.
ᚠ Followᚠthrough and urgent jobs (docs/03 §3.1)ᚹ a scripted test
where an NPC is accused and acts within `urgent_gap_min`.
ᚠ Player conversations as docs/03 §6ᚺ with cassetteᚠbacked tests
forᚹ
ᚠ the disclosure gateᚹ the secret's text is absent from the talker
prompt unless the mode is `reveal`;
ᚠ patienceᚹ the same question asked four times ends the
conversation with an exit lineᚺ and the NPC refuses to talk for
`talker.avoid_min`;
ᚠ an accepted request that can be done now executes next tick;
ᚠ a line that accepts while `decisions` refuses is resolved in
favour of the line;
ᚠ `clarify` drops an interpreted act before it is applied;
ᚠ a plea's recorded `relent` decides the attack on replay.
ᚠ Text client (docs/09 §9) that canᚹ start a fixedᚠseed runᚺ show
affordancesᚺ moveᚺ watch a feedᚺ converseᚺ and reach `run.ended`. A
setting selects a packaged model or a remote endpoint. It prints the
pace (gameᚠminutes per real minuteᚺ Dᚠ34) at the end of a session
and writes it to the session log.
**Done when**
ᚠ A cassetteᚠbacked test completes a short run with no network and
no GPU.
ᚠ The leak canary test fails the build if a prompt contains another
NPC's secret.
ᚠ Gateway testᚹ P0 is not stuck behind P2; timeout fallback still
resolves the tick.
ᚠ A human (the owner) can finish a scriptedᚠscenario run in the
terminal and point at one NPC action they did not expect. The
measured pace is recorded; if it is far outside 16–24 gameᚠmin per
real minuteᚺ adjust `rules.conversation_exchange_min` or the action
costs before M5. If they cannotᚺ do not start M5. Fix the simulation
or the content first. This is the ᛒprove it is fun in textᛒ gate
from `AGENTS.md` §6.
**Not in M2ᚹ** the anomaly modulesᚺ debrief proseᚺ Unity.
## 5. M3 — Generatorᚺ anomaliesᚺ debrief
**Deliver**
ᚠ The pipeline in docs/05 §3ᚺ including the flavour pass with
regenerateᚠonᚠviolation.
ᚠ Validator coherenceᚺ solvability and interest checksᚺ reᚠroll up
to 20 times.
ᚠ All three anomaly modules behind the `AnomalyModule` protocol.
ᚠ Incident templates IᚠSALEᚺ IᚠPAIRᚺ IᚠMERCYᚺ IᚠSELFᚺ IᚠDIRECTIVEᚺ
IᚠCOMPULSION as data.
ᚠ Debrief thread extraction and section rendering. Prose may be
templateᚠfilled first; the scriptwriter call is added once the
structure is stableᚺ with the `ᚲevtᚹidᚷ` coverage check.
ᚠ Text client prints the debrief at `run.ended`.
ᚠ The generator deals the opportunity deck (S3) with `requires`
checked against truthᚺ the boarding meeting an hour before the
landing (S8)ᚺ and act targets (S9).
**Done when**
ᚠ 50 consecutive seeds either validate or reᚠroll into a valid run.
Zero seeds ship a culprit with fewer than two playerᚠreachable
evidence paths.
ᚠ A test asserts the player view across a whole run never contains
the culprit's secretᚺ and the debrief does.
ᚠ Each anomaly module has one unit test that builds truth and one
that checks a playerᚠvisible tell (scanᚺ exposure tickᚺ or radio
transcript) only when the module is selected.
**Not in M3ᚹ** userᚠauthored scenariosᚺ crossᚠrun memory.
## 6. M4 — Unity aesthetic slice
Can start as soon as `schemas/v1/player_view.json` exists. Uses a
checkedᚠin fixtureᚺ not the live backend.
**Deliver**
ᚠ Unity 6 LTSᚺ URPᚺ assemblies from docs/07 §2. Input Systemᚺ UI
Toolkitᚺ Cinemachineᚺ Addressables.
ᚠ Codegen from `schemas/v1/` into `HA.Core/Generated` (docs/08
§14)ᚺ so the fixture is read through the real DTOs from the start.
ᚠ Scenesᚹ Boot (stub)ᚺ MainMenu (stub)ᚺ Station with ControlRoom
and Lab B. Feed stages for Lab B and the Mess at minimum.
ᚠ `PlayerViewStore` driven by the fixtureᚺ then by a local JSON
playback of a recorded WS log so timeᚠlapse and dialogue streaming
can be seen without Python.
ᚠ CRT/VHS materialᚺ one portrait with six expressionsᚺ one
standᚠinᚺ HTAS/OS apps as static layoutsᚹ CAMNETᚺ PERSONNELᚺ COMMS.
ᚠ Effectsᚠintensity slider that actually scales the shader.
ᚠ Fonts and any AIᚠassisted art recorded in `client/
THIRD_PARTY.md`.
**Done when** a person canᚺ on the fixtureᚹ look at the monitor
wallᚺ see a figure move between spotsᚺ open a dossierᚺ and complete
a conversation whose portrait changes expression. Lab B reads as a
placeᚺ not a greyboxᚺ under the palette in docs/07 §6. No gameplay
rules in C#.
**Done when** a person canᚺ on the fixtureᚹ look at the monitor
wallᚺ see a figure move between spotsᚺ open a dossierᚺ and complete
a conversation whose portrait changes expression. Lab B reads as a
placeᚺ not a greyboxᚺ under the palette in docs/07 §6. No gameplay
rules in C#.
**Not in M4ᚹ** the sidecarᚺ every locationᚺ final character art for
all six.
## 7. M5 — Integration
**Deliver**
ᚠ `BackendProcess` as docs/07 §7 and the protocol in docs/08ᚺ
including tokenᚺ healthᚺ the packagedᚠmodel checksumᚺ the install
fault when it failsᚺ and shutdown.
ᚠ Affordances bound to hotspots by `target_id`.
ᚠ Timeᚠlapseᚺ interruptsᚺ conversation streaming (`dialogue.line`
wins over tokens)ᚺ debrief CRTᚺ shareᚠcard composite.
ᚠ Dev godᚠview behind `HA_DEV` only.
ᚠ `HA_BACKEND_URL` for a developerᚠrun backend (development builds
onlyᚺ docs/07 §7).
**Done when** on the dev machineᚺ from a cold boot with the packaged
modelᚹ new run → briefing → move to Lab B → talk to one NPC →
trigger a timeᚠlapse → reach debriefᚺ and the debrief names a fact
the player screens never showed. Replacing the GGUF with a different
file produces the install fault and does not start a run. Reconnect
midᚠrun (`since=seq`) does not duplicate events or skip a minute. A
release build (no `HA_DEV`ᚺ no `ᚠᚠdev`) cannot fetch `/v1/dev/
runs/.../truth` (404) and ignores `ᚠᚠmodel`.
**Not in M5ᚹ** the 12 GB certification (that is M6)ᚺ voiceᚺ
controller support.
## 8. M6 — Tuning and evals
**Deliver**
ᚠ `eval live` on the dev GPU for the candidate modelᚺ report
committed under `eval/`.
ᚠ A pass or a written gap for tier `min` (12 GB). Do not mark the
tier passed by extrapolating from 24 GB.
ᚠ Tuning changes in `content/tuning.yaml` onlyᚺ with the metric
that moved written in the commit message.
ᚠ Leak rate 0 on the live suite. If it is not 0ᚺ that is a ship
blockerᚺ not a tuning item.
ᚠ The human ᛒI could retell thisᛒ note on at least 3 of 5 live
seeds.
ᚠ Storyteller weights (S2 gravityᚺ S4 capᚺ S5 trace rates) tuned so
thatᚺ across the live seedsᚺ NPCs never convict the true culprit
without the player at the meeting and the player is approached
unprompted at least once per act.
**Done when** docs/01 §10's six feel targets are either met on those
seeds or explicitly waived in `docs/00_decisions.md` with a reason.
Every GGUF named in `models/manifest.json` is in the installᚺ its
sha256 matchesᚺ and its licence allows commercial redistribution. At
least one of them fits the 12 GB floor.
**Done when** docs/01 §10's six feel targets are either met on those
seeds or explicitly waived in `docs/00_decisions.md` with a reason.
Every GGUF named in `models/manifest.json` is in the installᚺ its
sha256 matchesᚺ and its licence allows commercial redistribution. At
least one of them fits the 12 GB floor.
## 9. Prototype acceptance (all milestones)
The prototype is finished when a new player canᚹ
ᚠ Sit a 30–45 minute sessionᚺ one inᚠgame dayᚺ and reach a debrief.
ᚠ Do it a second time with a different seed and meet a different
culprit or a different anomaly.
ᚠ Experience at least one event the debrief shows was arranged by
an NPC for reasons the player did not see.
ᚠ Loseᚺ or fail an objectiveᚺ because of an NPC decisionᚺ and still
get a coherent report.
ᚠ Play with the network unpluggedᚺ model included.
That is the brief's bar. Hitting it with six NPCs and two polished
rooms is success. Hitting it with twelve NPCs and a full station is
a different project.
## 10. Explicitly out of scope
Until a decision in `docs/00_decisions.md` says otherwiseᚹ
ᚠ Multiplayer and human coᚠop (Dᚠ22). The actor model staysᚺ no
netcode.
ᚠ Voice input and TTS beyond the `IVoiceProvider` seam.
ᚠ Crossᚠrun memory (Dᚠ21).
ᚠ Userᚠgenerated scenarios.
ᚠ Embeddings for memory. Entity overlap is the retriever.
ᚠ Postgresᚺ Redisᚺ Langfuseᚺ any cloud LLM **that the game pays
for**. A playerᚠsupplied key is in scope (Dᚠ27).
ᚠ WASD locomotionᚺ topᚠdown camerasᚺ a continuous navmesh.
ᚠ Godot or Unreal clients.
## 11. Locked flags
Qᚠ01 through Qᚠ11 are closed; see Dᚠ16–Dᚠ35. Read the values from
`content/tuning.yaml`. Changing one requires a new decisionᚠlog
entry in the same change.
| Setting (under `locked.` in `tuning.yaml`) | Locked value |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `player.name_mode` / `player.objective_choice` | Player types a
name. Secret and objective are dealt |
| `persistence.save_mode` | `continue_only`. No save pickerᚺ no
reload of an earlier tick |
| `persistence.snapshot_every_min` | `5` (every tick) |
| `violence.ceiling` | `gated_rare`. Includes `kill`ᚺ including
against the player. Presentation follows Dᚠ18 |
| `moderation.mode` | `in_character`ᚺ plus the Dᚠ19 hardᚠblockᚺ
which stays even if this mode changes |
| `cast.max_npcs` | 6ᚺ refuse above 10 |
| `meta.cross_run_memory` | false |
| `social.player_romance` | `attachment_only`. NPC↔NPC romance is
unaffected |
Packaged models are the allowlist in `models/manifest.json` (Dᚠ26).
The player picks one of themᚺ or a remote endpointᚺ and that choice
is fixed for the run (Dᚠ27). There is no download and no path to an
unpackaged weight.
## 12. First task for a coding agent
Start at **M0** and stop at its definition of done. Read
`AGENTS.md`ᚺ `docs/00_decisions.md`ᚺ this file's §2ᚺ and docs/09
§1–2 before writing files. The first PR is the uv projectᚺ the
package skeletonᚺ content schemas with one valid sample eachᚺ the
DTO modelsᚺ schema exportᚺ and CI. Do not implement `advance()` in
that PR.
