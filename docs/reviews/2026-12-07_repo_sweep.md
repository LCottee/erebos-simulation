# Repo sweep, 7 December 2026

A read-only review of `main` at commit `1a49cd1` ("added time-lapse ui, conversation cleanups").

## How it was done, and how far to trust it

- Six reviewers each read one area against the docs and the invariants in `Agents.md`: the simulation rules; agents, epistemics and runtime; LLM, API and persistence; scenario, director, debrief and content; the Unity client; and tests, CI and docs.
- **Run for real:** the whole backend test suite passes (one test skipped), `mypy --strict` passes on 155 files, and `pyflakes` is clean. So none of the findings below is a failing test. They are things the tests do not catch.
- **Not run:** Unity, a live model, the packaged build. Every finding comes from reading code, and the reviewers quoted the lines they relied on.
- **Spot-checked by me:** the Unity stream token (UNI-1), dropped claim times (AGT-1), the secret keyword pattern matching "will" and "still" (AGT-5 and SCN-7), the debrief "boarded" list (SCN-6), the unused `advance_wall_cap_s` (API-11), the unused `log_command` (API-6), and the 34 actions marked `dramatic` (SCN-2). All confirmed. The rest were not independently re-verified, so treat each one as "likely, check before fixing", especially those marked medium or low confidence.
- IDs: SIM (simulation rules), AGT (agents and runtime), API (LLM, API, persistence), SCN (scenario, director, debrief, content), UNI (Unity), QA (tests, CI, docs).

## The things most worth fixing first

| # | Problem | Findings |
|---|---|---|
| 1 | **The live event stream in the client is cancelled when the main menu closes.** Play only looks live because the client polls after each action. Server-driven time, alerts, streaming dialogue and the deadline ending are lost while the player is idle. Related: Continue hangs, reconnect gives up after one failure, no sequence-gap detection. | UNI-1 to UNI-4 |
| 2 | **The "player latency beats background work" invariant is not enforced.** The per-advance wall-clock cap exists in tuning and nothing reads it. Background steps are awaited one after another and block the player's next line. Hashing multi-GB model files blocks the whole server. | AGT-4, API-3, API-11 |
| 3 | **Saves and replay are not trustworthy.** One cassette is shared by every run in a process, so run databases can hold another run's prompts, and a resumed run drops its first calls. Events, snapshot and metadata are written in separate transactions. The command log is never written, and notes are not saved. | API-1, API-4, API-6, QA-7, QA-8 |
| 4 | **Lie detection is broken.** Claim time slots are discarded, so truthful statements contradict everything the listener knows about a person and are flagged as lies. | AGT-1 |
| 5 | **Option scoring cannot tell options apart.** Because the NPC counts as its own objective entity, killing someone can count as "completing" an escape objective. | AGT-2 |
| 6 | **Secret keyword guards cut ordinary speech.** `ill(ness)?\b` matches "will" and "still". | AGT-5, SCN-7 |
| 7 | **Truth reaches places it should not.** Camera feed cues use current truth and ignore concealment, so a hidden case shows as "a metal case" and old footage shows who holds the sample now. NPC option lists read truth. The synthetic's glitch names the synthetic in the player's journal. NPC prose and strategist text can carry secrets to the player. | API-5, SIM-9, SCN-5, AGT-9, AGT-10, AGT-7 |
| 8 | **Scenarios are less varied than intended.** Every culprit gets "Leave Erebus with ERB-7" whatever the motive. Only Reyes can ever disable the camera. The signal's origin is drawn without regard to the incident. | SCN-1, SCN-3, SCN-4 |
| 9 | **The Storyteller can do more than the design allows.** It can hold 34 kinds of action instead of 7, including saving a dying character. | SCN-2 |
| 10 | **Simulation rule bugs that change outcomes.** A detainer can be locked in the cell with the prisoner, sedating a prisoner frees them when they wake, `monitor_feeds` only takes effect at the end, watched feeds never switch off, forged door lines do not look like real ones so framing fails. | SIM-1 to SIM-5 |
| 11 | **The debrief headline is wrong.** "Who boarded" lists manifest members who did not depart. | SCN-6 |
| 12 | **Local model process handling can orphan GPU processes.** Any provider error restarts llama-server, with no lock, so concurrent calls can each spawn one. | API-2 |
| 13 | **Invariant tests are weaker than the docs say.** No test checks the wire for hidden truth or the prompt firewall with a canary fact. | QA-1 to QA-3 |
| 14 | **`HA_DEV` is in the committed default build defines**, so a normal build ships the god view. | UNI-7 |

## Simulation rules (`sim/`, `core/`, `objectives/`)

Sound: only `apply_event` mutates the world, randomness is only from named streams, iteration is sorted, ids come from `runtime/ids.py`.

| ID | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| SIM-1 | High | `executors/detention.py`; `locations.yaml` isolation door | Detainer without `security` is locked into the cell, or an escort renews forever and the detainer can never act | Stop the detainer at the door, move only the detainee; time-limit the escort |
| SIM-2 | High | `executors/combat.py`; `sim/tick.py` | Sedating or knocking out a restrained or detained person overwrites the status; on waking they are `free` | Restore the prior status and `held_by` |
| SIM-3 | High | `validate.py`; `monitor_feeds.yaml` | Chosen cameras only enter `player_channels` when monitoring completes | Apply `set_channels` at start |
| SIM-4 | High | `perception.py`; `effects.py` | Watched channels are never cleared; player keeps feed perception forever | Require the terminal room, or clear on move/completion |
| SIM-5 | High | `terminal.py`, `effects.py`, `checks.py` | Forged door lines use `was_at` with a different `text_key` from real `door_open` lines, so inference never fires and evidence matching fails | Write the same shape as real lines; resolve keycard owner in matching |
| SIM-6 | Med | `effects.py` | `erase_footage` never writes its log line | Append a log record when `logged` |
| SIM-7 | Med | `checks.py` | `player_warned` ignores a `suspect` player | Accept `suspect` and `guilty` |
| SIM-8 | Med | `committing.py`; `perception.py` | A victim made unconscious by an attack does not perceive the attacker | Include awake-before targets |
| SIM-9 | Med | `demands.py`, `checks.py` | Option lists use true world state in several checks (item holders, locked doors, actor status) | Make these checks answer from `KnownWorld` |
| SIM-10 | Med | `meeting.py` | A veto or tie can revive an earlier weaker verdict | Clear `passed` on earlier ones |
| SIM-11 | Med | `meeting.py`; `veto.yaml` | The last nomination cannot be vetoed | Allow veto in the resolved phase |
| SIM-12 | Med | `perception.py`, `meeting.py` | Intercom attendees do not perceive the meeting | Add them as audio perceivers |
| SIM-13 | Low | `meeting.py`; `sim/models.py` | NPC meeting acts lack `intent_id`; `Event.causes` is optional | Pass the intention; make `causes` required |
| SIM-14 to SIM-20 | Low | various | Camera log can lie and only the first camera is used; hard-coded numbers; search uses the wrong random stream; `search_person` skips item rules; a guilty verdict without evidence blocks a valid earlier verdict; restrained-player reaction limits live only in the menu; a deck meeting with no location crashes | See the reviewer notes in the transcript |

Docs promise, not found: boarding meeting close time, several NPC nomination kinds (`no_confidence`, `strike_seat`), the vote objective term, escort as an activity for both people, impaired false-reading details, recording retention.

## Agents, epistemics, runtime

Sound: import firewall, id creation, iteration order, speculative-answer reuse, per-NPC prompt scoping.

| ID | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| AGT-1 | High | `agents/decisions.py`; `epistemics/claims.py`, `beliefs.py` | `PropositionRef.when` is dropped, so claims have no time and "overlap everything": truthful statements are flagged as lies, beliefs lowered, and the culprit-at-scene rule fires wrongly | Convert `when` to time windows; skip untimed `was_at` claims in contradiction checks |
| AGT-2 | High | `runtime/knowledge.py`; `agents/options.py` | The NPC is in both the objective's entities and every option's, so overlap is always true; `kill` can "complete" `obj:escape` | Match against non-self bindings |
| AGT-3 | High | `agents/talker.py`; `scenario/generator.py` | The theft is never a secret, so the culprit's intention text goes into the talker prompt verbatim | Model the theft as a secret, or hide the intention whenever the NPC holds any non-revealed secret |
| AGT-4 | High | `api/session.py`; `runtime/turn.py`, `exchange.py`, `cognition.py` | Sequential awaited background steps block the player; `advance_wall_cap_s`, `colocated_commit_cap_s`, `p0_first_token_s` are never read; no stall line | Enforce a per-advance cap; run background prose at P3 without blocking |
| AGT-5 | Med | `content/secrets/pool.yaml` | Keyword patterns match inside everyday words | Add `\b` and use phrases; add a corpus test |
| AGT-6 | Med | `epistemics/beliefs.py`; `prompts.py` | "X asserted claim:N" meta-beliefs crowd out real beliefs in prompts | Exclude them and rank by salience |
| AGT-7 | Med | `runtime/knowledge.py`; `social/commitments.py` | Commitments and objectives carry true status into the NPC's view | Project per viewer |
| AGT-8 | Med | `runtime/exchange.py` | The partner answers its own question; the partner's demands are never read | Track who asked and answered each question |
| AGT-9 | Med | `runtime/exchange.py` | Free-text NPC goals (with secrets) go to the scriptwriter, and the prose reaches the player | Guard or coarsen goals |
| AGT-10 | Med | `agents/decisions.py` | Strategist `text_param` reaches the player unchecked | Apply the keyword guard |
| AGT-11 | Med | `api/session.py`; `conversation.py` | The NPC reply is sent before its `say` validates; the fulfilling action is queued before the commitment exists | Queue after commit |
| AGT-12 | Med | `agents/talker.py` | Disclosure gate lacks leverage, threat and time-slot reveal paths and topic carry-over | Implement per docs/03 §6.1 |
| AGT-13 | Med | `agents/talker.py` | A reply saying "No" with `accept_request` is still accepted | Add refusal markers and the repair retry |
| AGT-14 | Med | `runtime/cognition.py` | `choice: "none"` throws away the intention; `new_beliefs` and situational objectives are never read | Keep the intention; wire up or remove the fields |
| AGT-15 to AGT-24 | Low | various | Exchange calls not charged; reflection blocks the tick; plea fallback always fails; timeline never filled; unconscious NPCs "see" the room; routine ignores locked doors; hard-coded numbers; ids in objective text; leverage proof too loose; id remapper rewrites player text; reflector notes never read | See the transcript |

Docs promise, not found: several talker prompt sections, `reveal_secret` handling, NPC-initiated conversations, arrival speculation and stall lines, belief recompute on source drop, `belief.llm_inference_cap`, per-conversation relationship caps.

## LLM, API, persistence

Sound: token on every route with constant-time compare, dev-route gating, no CORS, API-key hygiene, moderation before storage, debrief gating.

| ID | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| API-1 | High | `api/session.py`, `providers.py` | One shared `Gateway` and `Cassette`; run DBs mix runs; resumed runs drop their first calls | Per-run cassette seeded from stored calls |
| API-2 | High | `llm/providers/llama_cpp.py` | Any provider error restarts llama-server, with no lock; concurrent calls spawn several; `stop()` can hang | Restart only on exit or transport error; lock; kill fallback |
| API-3 | High | `llm/manifest.py`, routes, `app.py` | Multi-GB hashes run on the event loop at startup and on routes | Hash once in a thread; cache |
| API-4 | High | `runtime/checkpoint.py`, `persistence/store.py` | Events, snapshot and meta in separate transactions; resume leaves stale events; WAL not enabled | One transaction; replay or delete tail on resume |
| API-5 | High | `api/project.py` | Feed cues use current truth and ignore concealment; reviewed old footage shows current holders | Store look and spot on the event |
| API-6 | Med | `persistence/store.py`, `session.py` | `log_command` never called; notes not saved | Log commands; add a notes table |
| API-7 | Med | `api/session.py` | Fire-and-forget tasks swallow exceptions, leaving runs in `generating` or `resolving` | Catch, emit `run.failed`, log |
| API-8 | Med | `routes/system.py` | `PUT /provider` can race and leak a llama-server | App-level lock |
| API-9 | Med | `llama_cpp.py` | llama-server has no `--api-key`, default endpoints, and inherits `HA_*` secrets | Per-launch key; scrub environment |
| API-10 | Med | `llm/streaming.py` | Chunk split after `"say"` makes the streamer decode the wrong span | Return None until the colon arrives |
| API-11 | Med | `app.py`, `cognition.py`, `thread_prose.py` | No HTTP timeouts and no advance wall cap | Timeouts everywhere |
| API-12 | Med | `app.py`, `routes/system.py` | Shutdown saves mid-tick without cancelling tasks | Cancel then save at a tick boundary |
| API-13 | Med | `session.py` | Client `run_id` builds a file path with no validation | Strict pattern and parent check |
| API-14 | Med | `session.py` | `resume()` ignores the one-active-run rule and resurrects abandoned runs | Check and persist status and seq |
| API-15 to API-23 | Low | various | Saved key sent to a new host; no size limits; engine leaks; `Settings.token` repr; meeting votes not filtered by presence (low confidence); stale occupancy labelled live; budget undercounts repair tokens; packaging import path and non-Windows libraries; provider `none` not representable | See the transcript |

Docs promise, not found: WAL, `schema_version`, the notes table, `tools.replay`, `project_event` and `errors.yaml`, `--host`, `--content-dir`, health during hashing, OS credential store (the key is in a plain `provider.json`).

## Scenario, director, debrief, content

Sound: Storyteller never writes facts or beliefs and does not import `sim`; generation is repeatable; the culprit-belief cap lift is correct.

| ID | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| SCN-1 | High | `scenario/generator.py` | Culprit always gets `obj:escape_with_sample` whatever the motive | Per-incident culprit objectives |
| SCN-2 | High | `runtime/storyteller.py`; `content/actions/*.yaml` | S1 hold covers all 34 `dramatic` actions, not the 7 in docs/06 | Separate `spotlight_hold` list |
| SCN-3 | High | incident YAML; `camera_toggle.yaml` | Accomplice slot requires `systems` access nobody has, so only Reyes can disable the camera | Use `access_or_admin`, add routes |
| SCN-4 | High | `scenario/anomalies/__init__.py` | Signal origin drawn independently of the incident; `hoax` has no hoaxer | Constrain by incident; draw a hoaxer |
| SCN-5 | High | `anomalies/__init__.py`; `api/project.py` | Feed glitch event has `actor=synthetic`; the journal names the synthetic | `actor=None` |
| SCN-6 | High | `debrief/report.py` | "Boarded" is manifest members who did not depart | Use status `departed`; add stayed and detained |
| SCN-7 | Med-High | `content/secrets/pool.yaml` | Keywords match inside everyday words | Anchor and add corpus test |
| SCN-8 | Med | `generator.py` | Cover stories only for the culprit, always "in bed", contradicted by the door log | Per-holder covers |
| SCN-9 | Med | `conflicts.yaml`; `validator.py` | Seat self-conflict is not a real conflict | Capacity-aware check |
| SCN-10 | Med | `director/metrics.py` | `ActorStress` is never built, tension cannot reach `high_tension` | Implement or remove |
| SCN-11 | Med | `director_inputs.py`, `policy.py` | S10 and drift rules almost never fire | Add templates and the drift test |
| SCN-12 | Med | `effects.py`, `generator.py` | `ErasedWindow.logged` is never read; no night event for the erasure | Log and narrate |
| SCN-13 | Med | `content_schemas/loader.py` | Most cross-file ids are not validated at load | Add incident, deck and storyteller checks |
| SCN-14 | Med | `content_schemas/models.py` | No model validators (timing exclusivity, bounds) | Add validators |
| SCN-15 | Med | `roles/culprit.yaml`, `generator.py` | Role text and `knows_hiding_place` are never read; several roles undefined | Wire up or remove |
| SCN-16 to SCN-25 | Med-Low | various | Red herrings hard-coded; debrief prints raw `{partner}`; missed-evidence and manipulation heuristics; the coherence check can never fail; `min_threads` unused; seat-holder draw; contradictory secrets for Vahl; hard-coded numbers; about 20 unread tuning keys; validator tries only one path | See the transcript |

Docs promise, not found: forced relationship kinds, secondary objectives, the synthetic's HTAS directive objective, `data_tape` objectives, several validator interest checks, the Storyteller's detained-player gravity.

## Unity client

Sound: token and port handling, main-thread dispatch, assembly layout, generated DTOs, no truth path outside `HA.Dev`, no random glitches.

| ID | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| UNI-1 | Critical | `MainMenuController.cs`, `GameSession.cs` | Stream is linked to the menu's cancellation token and dies when the menu unloads | Session-owned token |
| UNI-2 | High | `GameSession.cs`, `MainMenuController.cs` | `ConnectStream` returns a task that only ends with the stream, so Continue hangs | Fire and forget, return after connect |
| UNI-3 | High | `EventStream.cs` | One failed catch-up ends reconnecting | Catch inside the loop; drop the extra resync |
| UNI-4 | High | `PlayerViewStore.cs`, `AffordanceInvoker.cs` | No gap detection; `Reset` can roll the mirror back | Duplicate, Next, Gap; guard `Reset` |
| UNI-5 | High | `LiveControlRoom.cs`, `ConversationView.cs` and others | Store subscriptions leak; a stale handler can throw and stop later handlers | Cache the store; unsubscribe |
| UNI-6 | High | `GenericListApps.cs` and others | Many affordances (`react`, `vote`, `nominate`, `search`, `review_recording`) have no UI; wrong verb `unlock_door` | Generic affordance surface; fix the id |
| UNI-7 | High | `ProjectSettings.asset` | `HA_DEV` committed in default defines | Remove; add a build preprocessor check |
| UNI-8 to UNI-17 | Med | various | Quit does not wait; Windows launch loses logs; boot skips states and `StartAsync` is dead code; one 2 s timeout for every call; NOTES loses typing; effects slider and Reduced mode not wired to live feeds; `invalidate` and `run.failed` ignored; polling unlocks at 60 s; god view never gets a run id; scene routing can pull the player out of the debrief | See the transcript |
| UNI-18 to UNI-25 | Low | various | Conversation drift; per-frame allocations; share card shows blank letters; fixtures not UTF-8; tests miss the risky paths and one needs `HA_DEV`; UI clicks hit hotspots behind; wrong Lab B hotspot binding; `CommandBuilder` picks parameters | See the transcript |

Docs and cards promise, not found: evidence board, meeting UI, reaction prompt, settings screen, Station scene with additive locations, Addressables use, event-driven glitches, recording review UI, the 480p render, audio, `IVoiceProvider`.

## Tests, CI, docs

Sound: schema drift check, import-linter, gateway tests, golden hash, `PYTHONHASHSEED` check, resume equality, content validation.

| ID | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| QA-1 | High | `test_api_runs.py`, `tools/evals.py` | No test plays a run over HTTP and WebSocket checking for hidden truth | Canary wire test |
| QA-2 | High | `test_invariants.py` | Invariants 5 and 6 only run on a six-step script; no `intent_id` equality check | Run over a full mock run |
| QA-3 | High | `test_import_contracts.py` | No canary firewall test for prompts | Add for strategist and talker |
| QA-4 | High | `pyproject.toml`, `ci.yaml` | No lockfile; CI resolves fresh; preview ruff rules; a numpy or pydantic bump can change the golden hash | Commit `uv.lock`; `--locked` |
| QA-5 | Med | `debrief/`, `runtime/`, `scenario/` | Real imports differ from the docs/09 §2 table | Fix code or doc; add contracts |
| QA-6 | Med | `api/session.py` | `action.completed` always says `success` | Use the committed event |
| QA-7, QA-8 | Med | `session.py` | Notes and command de-duplication are in memory only | Persist |
| QA-9 | Med | `test_invariants.py` | Invariant 1 test only sees bare `apply_event` calls | Match attribute calls and direct writes |
| QA-10 | Med | tests | Nine actions never named in a test; 14 only once | Table test per action |
| QA-11 | Med | tests | Required tests missing: snapshot equals log, reaction-window resume, `max_tokens` vs schema, `reveal` mode, D-40 | Add |
| QA-12 | Med | `tuning.yaml` | D-20 NPC cap, wall caps, eval thresholds unread | Enforce or drop |
| QA-13 | Med | `tools/evals.py` | Output discarded without `--out`; `--suite` only labels; two tests cannot fail | Fix |
| QA-14 | Med | `ci.yaml` | No C# codegen or fixtures drift check; no Unity tests | Add |
| QA-15 | Med | `api/dto/player.py` | Four message types are declared and documented but never sent | Send or remove |
| QA-16 | Med | docs | Hardware floor is 8 GB in D-11, `Agents.md`, README, manifest, and 12 GB in P-10, docs/09 §8, and the workspace `AGENTS.md` | Decide one |
| QA-17 | Med | docs/09 | Paths, tool names and flags that do not exist | Update |
| QA-18 to QA-26 | Low | various | Persistence promises; stale card line numbers; ruff line length 100 vs 120; `Agents.md` vs `AGENTS.md`; unsafe busy-wait in a test; invariant 9 test weaker than documented; duplicated doc rows; README gaps | See the transcript |

## Cross-cutting notes

- **Unread tuning keys** show up in three reviews (about 20 keys, including the latency caps and `stress.*`). A CI test that fails on unread keys would catch this class.
- **Hard-coded numbers and ids** appear in several areas despite the invariant test, because it only checks quoted prefixed ids.
- **Duplicated rows in `docs/00`, `docs/08`, `docs/09`, `docs/10`, `docs/11`.** One clean-up pass would help.
- **Python version:** the suite passes on Python 3.14.7 here, though the project targets 3.12.

