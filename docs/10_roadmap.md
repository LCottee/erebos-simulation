# 10 — Roadmap
Order of work for the prototype. Each milestone has a definition of
done a coding agent can check without asking. Locked values live in
`docs/00_decisions.md` and `content/tuning.yaml` (docs/09 §10). Do
not widen a milestone because a later one looks close.
Critical path: **M0 → M1 → M2 → M3 → M5 → M6**. **M4 starts after
M0** and runs beside M1–M3. M5 needs a playable text game (M2) and a
client that can render a fixture (M4). M3 can land before or after
M4, but M5's "full run" needs M3.
## 1. Milestone map
| Id | Name | Proves |
|---|---|---|
| M0 | Contracts | The repo builds, content and DTOs validate, CI
is red on a lie |
| M1 | Headless simulation, no LLM | A scripted day replays
identically, and is perceptual and causal |
| M2 | LLM cognition + text client | A person can play a short run
in a terminal and an NPC can surprise them |
| M3 | Generator, anomalies, debrief | Every seed has a fair hidden
truth and a report that tells it |
| M4 | Unity aesthetic slice | Control room, feeds and Lab B look
like the game, on fake data |
| M5 | Integration | The client drives the real backend from boot to
debrief |
| M6 | Tuning and evals | The feel targets in docs/01 §10 are
measured, and the model is one we can ship |
## 2. M0 — Contracts
**Deliver**
- `uv` project with the exact ruff and mypy config from docs/11 §2,
pytest, and import-linter with the contracts in docs/09 §2.
- `core/` (ids and shared value models), and the registries'
decorator plumbing (docs/09 §5), with one registered entry for each
name the sample content uses (`can_act`, `move_actor` …), so
`runtime/content_check.py` passes on the samples and fails on an
unknown name.
- `tests/builders.py` with `WorldBuilder` (docs/11 §11), so M1
tests are short.
- Package skeleton matching docs/09 §1. Empty modules are fine;
import cycles are not.
- `content_schemas` for every type listed in docs/09 §5, plus one
valid sample file of each under `content/` and one invalid fixture
under `backend/tests/fixtures/invalid/`.
- API DTO models for health, command, affordance, player view,
envelope, debrief manifest (docs/08). `export_schemas` writes
`schemas/v1/`.
- `content/tuning.yaml` with the full default file in docs/09 §10,
loaded into `Tuning` with `extra="forbid"`.
- `.github/workflows/ci.yml`: `uv sync`, ruff, mypy, import-linter,
pytest, schema export `--check`. No Unity job yet.
- `AGENTS.md` paths match the tree that actually exists.
**Done when**
- CI is green on a clean checkout, including ruff with `PLC0415`,
`PLC2701`, `max-nested-blocks = 3` and the banned-API list.
- The invalid content fixture fails validation.
- import-linter passes, and a temporary illegal import fails it
(try it, then revert).
- `schemas/v1/` is committed and the check fails if a DTO changes
without a regen.
- Invariant test file `test_content_not_hardcoded.py` exists and
passes against the skeleton.
**Not in M0:** a running tick, llama-server, a Unity project,
character prose beyond the schema samples.
## 3. M1 — Headless simulation, no LLM
Build the vertical slice before the catalogue. The first playable
script uses only these actions: `move`, `take`, `plant_item`,
`door_lock`, `read_logs`, `search`, `monitor_feeds`, and `converse`
+ `say` as a scripted exchange (structured assertions, no model).
Add the rest of the action catalogue (docs/04 §5) only after the
golden test below is green.
The initial state comes from a hand-authored fixture, `backend/
tests/fixtures/scenario_min.yaml`. It is a hand-written initial
snapshot (the same `World` + `Minds` shape the generator persists at
docs/05 §3 step 12), loaded through the same models, so M1 and M2
never wait for M3.
**Order inside the milestone**
1. `World`, `Minds`, `Event` with typed `StateChange`s,
`apply_event`, clock, and the snapshot round-trip (docs/02 §1).
1. `World`, `Minds`, `Event` with typed `StateChange`s,
`apply_event`, clock, and the snapshot round-trip (docs/02 §1).
2. `ActionDef` loading, the check and effect registries,
`legal_actions`, `validate` / `execute` for the slice actions, with
`perception_scope` (docs/04 §5.0).
3. Perception → knowledge → the belief formula → one inference rule
(`door_log_presence`).
4. Relationships and commitments, including "broken but not yet
known".
5. `ConditionNode` evaluator (docs/04 §15) for `escape_with_sample`
and `keep_secret_until_deadline`.
6. A scripted actor (`controller: script`) that plants an item and
tells a claim. That sequence is two primitives, not a frame
template.
7. Player commands through the same `validate` / `execute` path. No
HTTP required; call `runtime.turn` from a test. The slice's "wait"
is `monitor_feeds`.
8. After the golden test: the board (docs/04 §2), the resolution
order inside a tick (§11), `guard` / `incapacitate` / `critical` /
`stabilise`, the suspicion track, and the meeting state machine
with formula votes (§7.2). Test: a scripted meeting where a `guilty`
nomination passes, a later lower-count nomination does not replace
it, and the veto cancels it once. Also: no nomination passes with
fewer than `meeting.quorum` present; absent crew count as no votes;
a voter with no belief about the nominee does not vote `clear` yes;
a detained actor can `say` and `pick_lock` but not `move`; a second
`search` of the same container for the same item draws no RNG.
**Golden test.** One hand-authored initial state (not the full
generator). Scripted steps produce a fixed event log: Reyes plants
Hale's glove in the cold store, tells Quinlan, Quinlan's belief
`is_culprit_of` (Hale, the fixture's incident) crosses 0.5, Hale
does not know. The log hash is committed. Replay reproduces it. A
canary fact Hale could not have perceived is absent from Hale's
knowledge.
**Done when** the docs/09 §7 rows marked M1 are green, the golden
hash matches, and killing the process mid-run resumes from the
latest per-tick snapshot with the same subsequent hash given the
same remaining script.
**Not in M1:** any live model, the scenario generator, Unity.
## 4. M2 — LLM cognition and the text client
**Deliver**
- llama-server lifecycle for the local provider, the
OpenAI-compatible provider, gateway priorities, schema repair,
cassette, moderation hook (docs/09 §3).
- `MockProvider` used in CI; the selected live provider used by the
text client.
- Cognition that must exist: reactive and routine (rules),
strategic choice among legal primitives, player `ConversationTurn`,
NPC↔NPC exchange protocol with **lazy** prose (docs/03 §7).
- Executors for the M1 slice plus `forge_log`, `assume_command`,
`back_successor`, `detain`, `escape`, `kill`, the reaction window
(`react` with `flee`, `resist`, `call_for_help`, `plead`) and
`wait`, each tested for the state write in docs/04.
- Character ability cards with use counts, leverage and favour
cards with the demand menu, and `confess` unlocking a reveal power.
- Storyteller powers S1, S2, S4, S5, S6, S7, S10 and S11 (docs/06
§A2). Required tests: (a) a `kill` against the player with no prior
perceivable warning is refused by validation; (b) with a warning,
the run enters `reacting` and `flee` to an adjacent room avoids it;
(c) an NPC's `is_culprit_of` belief stays at or below 0.75 before
the player finds evidence; (d) a held action (S1) executes within 2
ticks. These tests use the hand-authored fixture, not the M3
generator. S10 uses a fixture whose player objective is set up to
fail.
- Follow-through and urgent jobs (docs/03 §3.1): a scripted test
where an NPC is accused and acts within `urgent_gap_min`.
- Player conversations as docs/03 §6, with cassette-backed tests
for:
- the disclosure gate: the secret's text is absent from the talker
prompt unless the mode is `reveal`;
- patience: the same question asked four times ends the
conversation with an exit line, and the NPC refuses to talk for
`talker.avoid_min`;
- an accepted request that can be done now executes next tick;
- a line that accepts while `decisions` refuses is resolved in
favour of the line;
- `clarify` drops an interpreted act before it is applied;
- a plea's recorded `relent` decides the attack on replay.
- Text client (docs/09 §9) that can: start a fixed-seed run, show
affordances, move, watch a feed, converse, and reach `run.ended`. A
setting selects a packaged model or a remote endpoint. It prints the
pace (game-minutes per real minute, D-34) at the end of a session
and writes it to the session log.
**Done when**
- A cassette-backed test completes a short run with no network and
no GPU.
- The leak canary test fails the build if a prompt contains another
NPC's secret.
- Gateway test: P0 is not stuck behind P2; timeout fallback still
resolves the tick.
- A human (the owner) can finish a scripted-scenario run in the
terminal and point at one NPC action they did not expect. The
measured pace is recorded; if it is far outside 16–24 game-min per
real minute, adjust `rules.conversation_exchange_min` or the action
costs before M5. If they cannot, do not start M5. Fix the simulation
or the content first. This is the "prove it is fun in text" gate
from `AGENTS.md` §6.
**Not in M2:** the anomaly modules, debrief prose, Unity.
## 5. M3 — Generator, anomalies, debrief
**Deliver**
- The pipeline in docs/05 §3, including the flavour pass with
regenerate-on-violation.
- Validator coherence, solvability and interest checks, re-roll up
to 20 times.
- All three anomaly modules behind the `AnomalyModule` protocol.
- Incident templates I-SALE, I-PAIR, I-MERCY, I-SELF, I-DIRECTIVE,
I-COMPULSION as data.
- Debrief thread extraction and section rendering. Prose may be
template-filled first; the scriptwriter call is added once the
structure is stable, with the `[evt:id]` coverage check.
- Text client prints the debrief at `run.ended`.
- The generator deals the opportunity deck (S3) with `requires`
checked against truth, the boarding meeting an hour before the
landing (S8), and act targets (S9).
**Done when**
- 50 consecutive seeds either validate or re-roll into a valid run.
Zero seeds ship a culprit with fewer than two player-reachable
evidence paths.
- A test asserts the player view across a whole run never contains
the culprit's secret, and the debrief does.
- Each anomaly module has one unit test that builds truth and one
that checks a player-visible tell (scan, exposure tick, or radio
transcript) only when the module is selected.
**Not in M3:** user-authored scenarios, cross-run memory.
## 6. M4 — Unity aesthetic slice
Can start as soon as `schemas/v1/player_view.json` exists. Uses a
checked-in fixture, not the live backend.
**Deliver**
- Unity 6 LTS, URP, assemblies from docs/07 §2. Input System, UI
Toolkit, Cinemachine, Addressables.
- Codegen from `schemas/v1/` into `HA.Core/Generated` (docs/08
§14), so the fixture is read through the real DTOs from the start.
- Scenes: Boot (stub), MainMenu (stub), Station with ControlRoom
and Lab B. Feed stages for Lab B and the Mess at minimum.
- `PlayerViewStore` driven by the fixture, then by a local JSON
playback of a recorded WS log so time-lapse and dialogue streaming
can be seen without Python.
- CRT/VHS material, one portrait with six expressions, one
stand-in, HTAS/OS apps as static layouts: CAMNET, PERSONNEL, COMMS.
- Effects-intensity slider that actually scales the shader.
- Fonts and any AI-assisted art recorded in `client/
THIRD_PARTY.md`.
**Done when** a person can, on the fixture: look at the monitor
wall, see a figure move between spots, open a dossier, and complete
a conversation whose portrait changes expression. Lab B reads as a
place, not a greybox, under the palette in docs/07 §6. No gameplay
rules in C#.
**Done when** a person can, on the fixture: look at the monitor
wall, see a figure move between spots, open a dossier, and complete
a conversation whose portrait changes expression. Lab B reads as a
place, not a greybox, under the palette in docs/07 §6. No gameplay
rules in C#.
**Not in M4:** the sidecar, every location, final character art for
all six.
## 7. M5 — Integration
**Deliver**
- `BackendProcess` as docs/07 §7 and the protocol in docs/08,
including token, health, the packaged-model checksum, the install
fault when it fails, and shutdown.
- Affordances bound to hotspots by `target_id`.
- Time-lapse, interrupts, conversation streaming (`dialogue.line`
wins over tokens), debrief CRT, share-card composite.
- Dev god-view behind `HA_DEV` only.
- `HA_BACKEND_URL` for a developer-run backend (development builds
only, docs/07 §7).
**Done when** on the dev machine, from a cold boot with the packaged
model: new run → briefing → move to Lab B → talk to one NPC →
trigger a time-lapse → reach debrief, and the debrief names a fact
the player screens never showed. Replacing the GGUF with a different
file produces the install fault and does not start a run. Reconnect
mid-run (`since=seq`) does not duplicate events or skip a minute. A
release build (no `HA_DEV`, no `--dev`) cannot fetch `/v1/dev/
runs/.../truth` (404) and ignores `--model`.
**Not in M5:** the 8 GB certification (that is M6), voice,
controller support.
## 8. M6 — Tuning and evals
**Deliver**
- `eval live` on the dev GPU for the candidate model, report
committed under `eval/`.
- A pass or a written gap for tier `min` (8 GB). Do not mark the
tier passed by extrapolating from 24 GB.
- Tuning changes in `content/tuning.yaml` only, with the metric
that moved written in the commit message.
- Leak rate 0 on the live suite. If it is not 0, that is a ship
blocker, not a tuning item.
- The human "I could retell this" note on at least 3 of 5 live
seeds.
- Storyteller weights (S2 gravity, S4 cap, S5 trace rates) tuned so
that, across the live seeds, NPCs never convict the true culprit
without the player at the meeting and the player is approached
unprompted at least once per act.
**Done when** docs/01 §10's six feel targets are either met on those
seeds or explicitly waived in `docs/00_decisions.md` with a reason.
Every GGUF named in `models/manifest.json` is in the install, its
sha256 matches, and its licence allows commercial redistribution. At
least one of them fits the 8 GB floor.
**Done when** docs/01 §10's six feel targets are either met on those
seeds or explicitly waived in `docs/00_decisions.md` with a reason.
Every GGUF named in `models/manifest.json` is in the install, its
sha256 matches, and its licence allows commercial redistribution. At
least one of them fits the 8 GB floor.
## 9. Prototype acceptance (all milestones)
The prototype is finished when a new player can:
- Sit a 30–45 minute session, one in-game day, and reach a debrief.
- Do it a second time with a different seed and meet a different
culprit or a different anomaly.
- Experience at least one event the debrief shows was arranged by
an NPC for reasons the player did not see.
- Lose, or fail an objective, because of an NPC decision, and still
get a coherent report.
- Play with the network unplugged, model included.
That is the brief's bar. Hitting it with six NPCs and two polished
rooms is success. Hitting it with twelve NPCs and a full station is
a different project.
## 10. Explicitly out of scope
Until a decision in `docs/00_decisions.md` says otherwise:
- Multiplayer and human co-op (D-22). The actor model stays, no
netcode.
- Voice input and TTS beyond the `IVoiceProvider` seam.
- Cross-run memory (D-21).
- User-generated scenarios.
- Embeddings for memory. Entity overlap is the retriever.
- Postgres, Redis, Langfuse, any cloud LLM **that the game pays
for**. A player-supplied key is in scope (D-27).
- WASD locomotion, top-down cameras, a continuous navmesh.
- Godot or Unreal clients.
## 11. Locked flags
Q-01 through Q-11 are closed; see D-16–D-35. Read the values from
`content/tuning.yaml`. Changing one requires a new decision-log
entry in the same change.
| Setting (under `locked.` in `tuning.yaml`) | Locked value |
|---|---|
| `player.name_mode` / `player.objective_choice` | Player types a
name. Secret and objective are dealt |
| `persistence.save_mode` | `continue_only`. No save picker, no
reload of an earlier tick |
| `persistence.snapshot_every_min` | `5` (every tick) |
| `violence.ceiling` | `gated_rare`. Includes `kill`, including
against the player. Presentation follows D-18 |
| `moderation.mode` | `in_character`, plus the D-19 hard-block,
which stays even if this mode changes |
| `cast.max_npcs` | 6, refuse above 10 |
| `meta.cross_run_memory` | false |
| `social.player_romance` | `attachment_only`. NPC↔NPC romance is
unaffected |
Packaged models are the allowlist in `models/manifest.json` (D-26).
The player picks one of them, or a remote endpoint, and that choice
is fixed for the run (D-27). There is no download and no path to an
unpackaged weight.
## 12. First task for a coding agent
Start at **M0** and stop at its definition of done. Read
`AGENTS.md`, `docs/00_decisions.md`, this file's §2, and docs/09
§1–2 before writing files. The first PR is the uv project, the
package skeleton, content schemas with one valid sample each, the
DTO models, schema export, and CI. Do not implement `advance()` in
that PR.
