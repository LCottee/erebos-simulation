# 09 — Backend Architecture
How the Python process is builtᚺ testedᚺ packaged and run.
Behaviour lives in docs/01–06; the wire lives in docs/08. This
document is the map a coding agent implements against.
Crossᚠreferencesᚹ the LLM gateway and prompt cache are §3 (cache key
in §3.4); the eval harness is §6; the invariant tests are §7.
## 1. Stack and layout
| Piece | Choice |
|ᚠᚠᚠ|ᚠᚠᚠ|
| Language | Python 3.12 |
| Package manager | `uv` |
| API | FastAPI + uvicornᚺ HTTP and WebSocket |
| Models | Pydantic v2 |
| DB | SQLite via SQLAlchemy 2ᚺ Alembic migrations |
| Lint / format | ruff |
| Types | mypy `ᚠᚠstrict` on the whole package (docs/11 §2) |
| Tests | pytest |
| Imports | importᚠlinter |
| RNG | `numpy.random.Generator` per named stream (docs/02 §7). The
`random` module is banned in backend code by a ruff rule |
| Config | `pydanticᚠsettings`ᚺ CLI flags |
`backend/pyproject.toml` is the project root. The package is
`backend/hidden_agenda/` (no `src/` layout). Tests are `backend/
tests/`ᚺ a sibling of the package. Content YAML lives at the
repoᚠroot `content/` and is loaded by pathᚺ not as a Python
package.
`backend/pyproject.toml` is the project root. The package is
`backend/hidden_agenda/` (no `src/` layout). Tests are `backend/
tests/`ᚺ a sibling of the package. Content YAML lives at the
repoᚠroot `content/` and is loaded by pathᚺ not as a Python
package.
```
backend/hidden_agenda/
core/ ids.py (id aliasesᚺ IdSet)ᚺ models.py (types
shared across packages or the firewallᚹ
Propositionᚺ PropositionRefᚺ DemandRefᚺ
TurnDecisionᚺ ActionParamsᚺ ActionOptionᚺ
Proposalᚺ Demandᚺ Chargeᚺ Traitsᚺ Skillsᚺ
ActorStatusᚺ SuspicionLevelᚺ Intentionᚺ
ConditionNode and its nodesᚺ ConditionSource (the
protocol condition evaluation reads)ᚺ
Relationshipᚺ Commitmentᚺ PlayerProfileᚺ
PlayerRecordᚺ Memoryᚺ ObjectiveStateᚺ
ConversationRecordᚺ KnownWorldᚺ PerceivedEventᚺ
CommandStateᚺ PublicBoardᚺ SelfStateᚺ
HeldActionᚺ PendingReactionᚺ DeckStateᚺ
DirectorStateᚺ ActiveTermᚺ UtilityTerm).
Imports nothing from the package
api/ appᚺ routes/ᚺ dto/ᚺ project.pyᚺ errors.yamlᚺ
errors.py
sim/ modelsᚺ apply (apply_event)ᚺ tickᚺ clockᚺ
perceptionᚺ rollsᚺ
rules/ (legalᚺ validateᚺ checksᚺ effectsᚺ
executors/)
epistemics/ models (KnowledgeViewᚺ MindsInputᚺ MindChange)ᚺ
claimsᚺ knowledgeᚺ beliefsᚺ inferenceᚺ
filtersᚺ conditions (the one ConditionNode
evaluator and its predicate registry)
social/ modelsᚺ relationshipsᚺ commitmentsᚺ
conversationsᚺ gossip
agents/ modelsᚺ runtimeᚺ options (utility)ᚺ prompts
(section renderers)ᚺ decisionsᚺ
memoryᚺ reactiveᚺ routineᚺ player_model
objectives/ modelsᚺ resolution (truth reads go through
sim.truth_source.TruthSourceᚹ World + Minds behind ConditionSource)
scenario/ generatorᚺ truth_builderᚺ validatorᚺ anomalies/
director/ modelsᚺ metricsᚺ policy
debrief/ modelsᚺ threadsᚺ render
llm/ modelsᚺ gatewayᚺ prompts (template loading)ᚺ
providers/ᚺ cassetteᚺ budgetᚺ moderation
persistence/ tablesᚺ storeᚺ snapshots
content_schemas/ models for every content file (docs/05 §8)ᚺ
loader
runtime/ context (RunContext)ᚺ turn (the tick loopᚹ awaits
cognitionᚺ calls sim.tick steps)ᚺ
views (build_knowledge_viewᚺ KnownWorldᚺ
DirectorInputs)ᚺ ids (run counters)ᚺ
content_check (content names against the
registries)ᚺ state (RuntimeState)
tools/ export_schemasᚺ playᚺ headlessᚺ replayᚺ eval
main.py
```
Every package has a `models.py` for its Pydantic types (docs/11 §3).
The persistence package calls its SQLAlchemy classes `tables.py` so
ᛒmodelsᛒ always means Pydantic.
`runtime/` is the composition rootᚺ and it owns the tick loop.
`runtime.turn.advance(ctxᚺ minutes) ᚠ> AdvanceResult` is asyncᚹ
before each 5ᚠminute tick it awaits that tick's due cognition
(capped by `commit_cap_s`)ᚺ then calls the synchronous step
functions in `sim/tick.py` (docs/02 §6). `sim` never imports
`runtime`ᚺ `agents` or `llm`. Async is allowed in `api/`ᚺ `llm/`ᚺ
`persistence/` (the async engine wrapper) and `runtime/` (`turn.py`ᚺ
and the runᚠstart and runᚠend orchestration). Everything in `sim`ᚺ
`epistemics`ᚺ `social`ᚺ `objectives`ᚺ `director`ᚺ `scenario` and
`debrief` is synchronous and pure. Where a sync package needs model
output (generation step 11ᚺ debrief prose)ᚺ it exposes two
functionsᚹ one that returns the LLM requestsᚺ and one that applies
the recorded responses. `runtime` awaits the gateway in between.
`advance` returns its events in `AdvanceResult`ᚺ and `api` projects
them to the socket.
Dependencies to pin in M0ᚹ fastapiᚺ uvicornᚺ pydanticᚺ
pydanticᚠsettingsᚺ sqlalchemyᚺ alembicᚺ pyyamlᚺ numpyᚺ httpxᚺ
importᚠlinterᚺ ruffᚺ mypyᚺ pytest. Do not add Redisᚺ Langfuseᚺ
LangGraphᚺ or an image library (Pᚠ12ᚺ Pᚠ14).
## 2. Process model and import contracts
One backend process per launchᚺ started by Unity or by a developer.
It owns one llamaᚠserver child (docs/03ᚺ §3.1). `RunContext` holds
the seedᚺ RNG streamsᚺ content bundleᚺ storeᚺ gateway and settings.
Nothing mutable lives in module globalsᚺ except the importᚠtime
registries (§5).
### Who may import what
| Module | May import | Must not import |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `core` | stdlibᚺ pydanticᚺ numpy | everything else in the package
|
| `epistemics`ᚺ `content_schemas` | `core`ᚺ each other as needed |
`sim`ᚺ `social`ᚺ `objectives`ᚺ `agents`ᚺ `llm`ᚺ `api`ᚺ `runtime` |
| `sim` (all modules) | `core`ᚺ `epistemics` (`Minds` and its
changes)ᚺ `content_schemas` | `social`ᚺ `objectives`ᚺ `agents`ᚺ
`llm`ᚺ `api`ᚺ `debrief`ᚺ `director`ᚺ `runtime` |
| `objectives` | `core`ᚺ `epistemics`ᚺ `sim.models`ᚺ
`content_schemas` | `sim.rules`ᚺ `sim.tick`ᚺ `social`ᚺ `agents`ᚺ
`llm`ᚺ `api`ᚺ `runtime` |
| `social` | `core`ᚺ `epistemics`ᚺ `objectives`ᚺ `sim.models`ᚺ
`content_schemas` | `sim.rules`ᚺ `sim.tick`ᚺ `agents`ᚺ `llm`ᚺ
`api`ᚺ `runtime` |
| `runtime` | everything except `api` (it schedules debrief
preᚠrenderingᚺ so it may import `debrief`) | `api` |
| `agents` | `core`ᚺ `epistemics`ᚺ `llm`ᚺ `content_schemas` |
`sim`ᚺ `social`ᚺ `objectives`ᚺ `debrief`ᚺ `scenario`ᚺ `director`
(all of them reach `sim` transitively) |
| `director` | `core`ᚺ `content_schemas`ᚺ its own `models` | `sim`ᚺ
`social`ᚺ `objectives`. Runtime evaluates act targets and passes the
result in `DirectorInputs`. It returns `Directive`s; it does not
apply them |
| `llm` | `core`ᚺ `content_schemas` | `sim`ᚺ `epistemics`ᚺ
`social`ᚺ `objectives`ᚺ `agents`ᚺ `runtime`ᚺ `api`. Budget state is
an `llm` model that `RunContext` holds |
| `scenario` | `sim` (to build the initial truth)ᚺ `epistemics`ᚺ
`objectives`ᚺ `content_schemas` | `agents`ᚺ `llm`ᚺ `api` |
| `debrief` | `core`ᚺ `sim.models`ᚺ `epistemics`ᚺ `content_schemas`
| `agents`ᚺ `llm`ᚺ `api` |
| `api.routes` (player) | `api.dto`ᚺ `runtime` | `scenario`ᚺ
`debrief` (directly); the debrief route is its own moduleᚺ mounted
for ended runs |
| `api.dev` | anythingᚺ and is not mounted unless `ᚠᚠdev` | — |
Tick steps 6 (mindsᚺ relationships) and 7 (objective evaluation) are
functions in `epistemics`ᚺ `social` and `objectives`ᚺ called by
`runtime.turn` between the `sim.tick` stepsᚺ so `sim` never imports
them. The minds steps take `MindsInput` and return `MindChange`s
(docs/02 §1.4). Every condition (objectivesᚺ commitmentsᚺ reactive
rulesᚺ deck triggersᚺ act targets) goes through
`epistemics.conditions.evaluate(nodeᚺ ctx)`. Its `EvalContext` holds
the ownerᚺ the bindings and a `ConditionSource`ᚹ `KnownWorld` for
what an actor believesᚺ or `sim.truth_source.TruthSource` for truth.
There is one evaluator and one predicate registry.
importᚠlinter contracts (checked in CI)ᚹ
ᚠ `agents`ᚺ `director` → forbidden `hidden_agenda.sim` (all of it).
Types they share with the simulation come from `hidden_agenda.core`.
ᚠ `core` → forbidden every other `hidden_agenda` package.
ᚠ `sim.rules`ᚺ `sim.perception`ᚺ `epistemics`ᚺ `objectives` →
forbidden `hidden_agenda.llm` and `hidden_agenda.api`.
ᚠ `api.routes.player` → forbidden `hidden_agenda.scenario` and
`hidden_agenda.debrief`ᚺ with `allow_indirect_imports = true` (the
route reaches them only through `runtime`ᚺ which is the point). The
debrief route is a separate moduleᚺ `api.routes.debrief`ᚺ included
only for ended runs.
ᚠ `llm` → forbidden `sim`ᚺ `epistemics`ᚺ `social`ᚺ `objectives`ᚺ
`agents`ᚺ `runtime`ᚺ `api`.
`runtime.turn` is the one place that sees both sidesᚹ
```
view = runtime.views.build_knowledge_view(stateᚺ actor_idᚺ
limits)
proposal = agents.runtime.propose(viewᚺ decision) # data inᚺ
data outᚺ no ids yet
proposal = runtime.ids.assign(proposalᚺ counters) # ids only
when committed (docs/02 §6)
rule_ctx = RuleContext(world=state.worldᚺ minds=state.mindsᚺ
content=contentᚺ tuning=tuningᚺ rolls=rolls)
result = sim.rules.validate(rule_ctxᚺ proposal)
if result.okᚹ
events = sim.rules.execute(rule_ctxᚺ proposal) # pureᚹ
returns events
elseᚹ
events = ᚲsim.rules.failure_event(rule_ctxᚺ proposalᚺ result)ᚷ
# a perceived failureᚺ still an event
for event in eventsᚹ sim.apply.apply_event(stateᚺ event) # the
only mutation
```
Prompt builders take a `KnowledgeView` and return messages. Their
annotations should not mention `World`. A test fails if `agents/`
contains the string `hidden_agenda.sim` or a parameter typed as
`World`.
The Storyteller is called twice per tick (docs/06 §A5)ᚹ
`director.policy.pre_resolution(inputsᚺ tuningᚺ rng)` at step 4 and
`director.policy.post_tick(metricsᚺ inputsᚺ tuningᚺ rng)` at step
8ᚺ with the `director` stream. `inputs` is a `DirectorInputs`
Pydantic model (docs/06 §A5b) that `runtime.views` builds from the
`TruthView`ᚹ the culprit idᚺ this tick's proposalsᚺ the player's
location and channelsᚺ which actors the player has a perceived
warning fromᚺ and the player's evidence for each conclusion.
`Directive` is one ofᚹ
ᚠ `fire_card(id)` and `deal_opportunity(id)`
ᚠ `prioritise(actor)` (S11)
ᚠ `hold_action(proposal_id)` (preᚠresolution only; the hold limit
is `storyteller.max_hold_ticks`)
ᚠ `utility_terms(actorᚺ termsᚺ until_t)`ᚺ used for S2 and S9. S4
and S5 are roll modifiers in `rolls`ᚺ not directives
ᚠ `deal_situational_objective(actorᚺ template_id)` (S10)
`runtime.turn` applies themᚺ and `sim.rules` still validates every
resulting action. Reaction windows are not a directiveᚹ the tick
opens one when an attack on the player passes validation (docs/02
§6). The S6 warning check is a validator ruleᚺ so nothing the
Storyteller does or fails to do can let an unwarned attack on the
player through. There is no director function that accepts a `World`
(docs/06).
## 3. LLM gateway
### 3.1 llamaᚠserver
`llm/llama_server.py` starts the bundled binary as a subprocessᚹ
ᚠ Listen on `127.0.0.1` and an ephemeral port. The game API port is
different.
ᚠ One model residentᚺ and only from the packaged allowlist (Dᚠ26)ᚺ
unless `ᚠᚠdev ᚠᚠmodel` is set for an eval candidate. A remote
provider (Dᚠ27) does not start llamaᚠserver. Release builds ignore
`ᚠᚠmodel`.
ᚠ One model residentᚺ and only from the packaged allowlist (Dᚠ26)ᚺ
unless `ᚠᚠdev ᚠᚠmodel` is set for an eval candidate. A remote
provider (Dᚠ27) does not start llamaᚠserver. Release builds ignore
`ᚠᚠmodel`.
ᚠ Flags we depend onᚺ pinned to a llama.cpp release recorded in
`backend/THIRD_PARTY.md`ᚹ a context size from the tierᚺ
`ᚠᚠparallel` from the tierᚺ grammarᚠconstrained JSON schema on `/
v1/chat/completions`ᚺ and prefix caching enabled.
ᚠ stdout/stderr appended to `logs/llama.log`.
ᚠ If the process diesᚺ restart with backoff (1 sᚺ 2 sᚺ 4 sᚺ stop at
3 failures) and emit `system.resync`. Inᚠflight P0 calls get the
conversation stall fallback (docs/03 §8.4).
The gateway talks to whichever provider the run selected. Both speak
the OpenAIᚠcompatible chat endpoint and `response_formatᚹ ᚦ typeᚹ
json_schemaᚺ json_schemaᚹ ... ᚱ`. Sampling comes from `llm/
profiles.yaml` (docs/03 §9). `llm/providers/llama_cpp.py` owns the
subprocess. `llm/providers/openai_compatible.py` owns the player's
endpoint. The key is read from the credential store at call time and
is not an argument the rest of the backend can log.
### 3.2 Priority queue
An inᚠprocess asyncio queue. Four prioritiesᚹ
| Class | Work | Rule |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| P0 | Player conversation (`talker`) | Slot 0 is reserved for P0.
Preempts P2/P3 |
| P1 | Cognition the current `advance()` is blocked on | Subject to
`commit_cap` (default 4 s) |
| P2 | Speculative cognition for the scheduled job list | Discarded
if inputs change |
| P3 | Reflectionᚺ lazy proseᚺ debrief preᚠrender | Runs when the
queue is empty |
`ᚠᚠparallel 2`ᚹ slot 0 is P0ᚠonlyᚺ slot 1 takes P1 then P2 then P3.
Never queue a P0 behind a P3 on the same slot.
**The job list is a function of game stateᚺ not of wallᚠclock think
time.** When a tick is about to need cognitionᚺ the scheduler names
the jobs (which NPCsᚺ which profileᚺ which KnowledgeView hash).
Speculative mode may *start* that list while the player is reading.
It may not invent extra strategic calls because the player was slow.
When the player commitsᚹ
ᚠ A finished job whose KnowledgeView hash is unchanged is
committed.
ᚠ A changed hash reᚠqueues at P1.
ᚠ A P1 job still unfinished at `commit_cap` is abandoned and the
deterministic fallback runs (keep the current activityᚺ otherwise
reactive or routine). The call is logged `fallbackᚹ timeout`.
### 3.3 Schemasᚺ repairᚺ moderation
Every profile has a Pydantic output model (docs/03). The gateway
compiles it to JSON Schema once. A response that fails the schemaᚺ
or that fails semantic checks (unknown option letterᚺ unknown entity
id)ᚺ gets **one** repair retry with the error appended. A second
failure uses the fallback. Repair is a new `llm_calls` row linked to
the first.
Every profile has a Pydantic output model (docs/03). The gateway
compiles it to JSON Schema once. A response that fails the schemaᚺ
or that fails semantic checks (unknown option letterᚺ unknown entity
id)ᚺ gets **one** repair retry with the error appended. A second
failure uses the fallback. Repair is a new `llm_calls` row linked to
the first.
Player text passes `llm/moderation.py` before any P0 call.
`locked.moderation.mode` (Dᚠ19)ᚹ
ᚠ `in_character` (default)ᚹ insults and abuse are deliveredᚺ and
the conversation pipeline applies the relationship penalty from
content rules.
ᚠ The narrow hardᚠblock (sexual content involving minorsᚺ
realᚠworld extremist recruitment) never calls the modelᚺ returns
`422 content_refused`ᚺ and advances no clock. The classifier is a
local rule set plus an optional tiny modelᚺ behind
`locked.moderation.classifier`. Ship the hook in M2 even if the rule
set starts small. Do not log the player text of a hardᚠblocked
message in the debrief.
### 3.4 Prompt cache
llama.cpp reuses the KV cache when a new request on a slot shares a
prefix with the request already in that slot. The gateway's job is
to keep that prefix stable.
ᚠ Build messages exactly in the order docs/03 §4.2 specifiesᚹ
systemᚺ personaᚺ then the dynamic sections.
ᚠ The system prompt and the persona block are byteᚠidentical for a
given `(profileᚺ actorᚺ content_hash)` for the whole run. Cache
them as strings on the actor record at run start. Do not interpolate
the clock into the system or persona blocks.
ᚠ Route a given NPC's strategist calls to the same slot when
possible. P0 owns slot 0ᚺ so NPC calls share slot 1; order them so
the same NPC's successive calls are adjacent when the queue allows.
ᚠ The cache key logged on each call is `sha256(model_id +
schema_name + prefix)`ᚺ where `prefix` is system+persona. Evals
report the hit rate. A hit is ᛒllamaᚠserver reported a reused
prefixᛒ if the binary exposes that stat; otherwise ᛒidentical prefix
to the previous call on that slotᛒ.
Do not put timestampsᚺ unique ids or the trigger text in the cached
prefix.
### 3.5 Cassette and hashes
Every call appends an `llm_calls` rowᚹ request hashᚺ profileᚺ
priorityᚺ actorᚺ game `t`ᚺ messagesᚺ schema nameᚺ responseᚺ token
countsᚺ latencyᚺ `fallback` or nullᚺ `committed` bool.
```
request_hash = sha256(canonical_json(ᚦ
model_idᚺ profileᚺ temperatureᚺ top_pᚺ max_tokensᚺ
messagesᚺ schema_nameᚺ schema_sha
ᚱ))
```
Canonical JSON is sorted keysᚺ UTFᚠ8ᚺ no whitespace. The hash
includes the full messagesᚺ so game state is already inside it.
Replay mode (`ᚠᚠreplay cassette.jsonl`ᚺ or the run's own
`llm_calls` where `committed = 1`)ᚹ the gateway does not call
llamaᚠserver. It returns the recorded response for the key
`(request_hashᚺ occurrence)`ᚺ where `occurrence` counts earlier
committed calls with the same hash in this run. Two identical
prompts (the same NPC asked the same thing twiceᚺ sampled
differently) therefore replay their own answers in order. A missing
hash raises `CassetteMiss` and fails the run. It never silently
calls the live model.
Two different determinism claimsᚹ
ᚠ **Replay determinism (required).** Seed + content hash + the
sequence of player `client_cmd_id`s + committed `llm_calls`
(including fallbacks) reproduce the same event log. Wallᚠclock does
not appear in that function.
ᚠ **Live repeatability (not a goal).** Two live runs with the same
seed will differ. Sampling is at temperature > 0ᚺ remote providers
and llama.cpp batching are not bitᚠrepeatable even with a sampling
seedᚺ a slower GPU may take a timeout fallbackᚺ and the player
chooses differently. Do not add code that tries to make live runs
repeat. To share or debug a runᚺ ship its recordingᚺ not its seed.
Speculative calls that are discarded stay in `llm_calls` with
`committed = 0` so the eval can see wasted tokens. Replay ignores
them.
### 3.6 Budget
`content/tuning.yaml` setsᚺ per hardware tierᚺ the caps from docs/
03 §8.1 (strategic callsᚺ exchangesᚺ reflectionᚺ outputᚠtoken
ceiling) **per 15ᚠminute bucket of game clock**. Buckets start at
06ᚹ00ᚺ 06ᚹ15ᚺ …; a job draws from the bucket its tick falls inᚺ and
unused budget does not carry over. `llm/budget.py` keeps the current
bucket's start and spend in `RunContext`ᚺ and it is part of the
snapshot so replay agrees. A job is charged when its result is
committedᚺ by the token count recorded with the responseᚺ never
when a speculative call starts. The scheduler stops scheduling lower
priorities when a bucket is spent and those NPCs take their
fallback. Caps are in game timeᚺ so a player who stares at the
screen does not grant the station extra decisions.
`latency.commit_cap_s` defaults to 4. `latency.advance_wall_cap_s`
is the wallᚠclock cap per 60 gameᚠminutes of one advanceᚺ scaled
linearly with the advance length (docs/03 §8.5). `p0_first_token_s`
is the conversation latency target (2.5 s on `min`). Both are
measuredᚺ not assumed. The tok/s figures in docs/03 are planning
guesses until §6 replaces them with a measurement on the target GPU.
## 4. Persistence
One SQLite file per runᚹ `ᚦdata_dirᚱ/ᚦulidᚱ.sqlite`ᚺ named from the
run id without its `runᚹ` prefixᚺ because Windows forbids `ᚹ` in
file names. WAL mode. The file is the save (Dᚠ17).
| Table | Role |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `meta` | Key/valueᚺ upserted. At creationᚹ `seed`ᚺ
`content_hash`ᚺ `player_id`ᚺ the public incidentᚺ the
`ScenarioTruth` and the flavour text. On every saveᚹ the public run
fields `status`ᚺ `player_name`ᚺ `t`ᚺ `updated_at`ᚺ `provider_kind`ᚺ
`model_label`ᚺ which let the server list the active run after a
restart without loading it |
| `events` | Appendᚠonly `Event` JSONᚺ plus `t`ᚺ `type`ᚺ `actor`ᚺ
`causes`ᚺ `intent_id` |
| `snapshots` | Every tick (5 gameᚠminutes)ᚺ on shutdownᚺ and on
`run.ended`ᚹ world projectionᚺ epistemic projectionᚺ and
`RuntimeState` |
| `llm_calls` | §3.5 |
| `command_log` | `client_cmd_id` → the raw request (affordance id
as sentᚺ params)ᚺ resolved `def_id` + paramsᚺ `t`ᚺ the id of the
last event before itᚺ `action_id`ᚺ statusᚺ costᚺ result seq. Replay
uses the resolved form at that `t` and positionᚺ so it does not
depend on affordance ids |
| `notes` | Latest `PlayerNotes` JSON |
`RuntimeState` (`runtime/state.py`) is everything outside `World`
and `Minds` that a resumed run needs to continue exactly as an
uninterrupted one wouldᚹ each RNG stream's `bit_generator.state`ᚺ
the budget bucket and spendᚺ the id countersᚺ the pending cognition
job list with each job's due tick and gap timersᚺ the salience
totalsᚺ the followᚠthrough chain countsᚺ and the reflection
schedule. It is not game truth and is never shown to a player.
The world and the belief stores are a fold of `events` over the
scenario's initial snapshot. Snapshot rows are a cache. A test
rebuilds state from events and compares it to the latest snapshot.
Alembic owns `schema_version`. A run written by a newer schema
refuses to resume with a playerᚠsafe error (ᛒThis log is from
another buildᛒ) rather than migrating a player's file in place
during the prototype. Dev builds may migrate.
Autosaveᚹ the event log commits at the end of every tickᚺ and a
snapshot is written on that same cadenceᚺ on `run.ended`ᚺ and on
shutdown (Dᚠ17). Resume loads the latest snapshot and replays any
events after it. There is no ᛒload an earlier tickᛒ API. Do not
expose snapshot ids on player routes.
`content_hash` is sha256 of the canonical bytes of every file under
`content/` that the run loadedᚺ sorted by path. Resume refuses a
mismatch.
## 5. Content pipeline
YAML under `content/` is validated by the Pydantic models in
`content_schemas/` at startup and in CI. A broken file prevents
boot. No scenario fact is a Python or C# string literal (invariant
9); tests in §7 enforce that.
Schemas to land in M0ᚹ every model in the docs/05 §8 tableᚺ plus
`ConditionNode` (docs/04 §15) and `Tuning` (§10).
`ActionDef` follows docs/04 §5.0. Checksᚺ effectsᚺ custom
executorsᚺ objective predicatesᚺ inference filters and anomaly
modules are **registries**ᚹ
ᚠ a moduleᚠlevel dict filled at import time by a decorator and
never written afterwards. This is the one allowed exception to
ᛒnothing mutable in module globalsᛒ (§2ᚺ docs/11 §5);
ᚠ the decorators are (`@register_check(ᛒholdsᛒ)`ᚺ
`@register_effect(ᛒmove_itemᛒ)`ᚺ
`@register_executor(ᛒassume_commandᛒ)`ᚺ
`@register_predicate(ᛒholdsᛒ)`ᚺ `@register_filter(ᛒkeycard_ownerᛒ)`ᚺ
`@register_anomaly(ᛒsignalᛒ)`);
ᚠ each registry lives in the module that defines its functions;
ᚠ `runtime/content_check.py` checks every name used in content
against the registries after import (it is the one package allowed
to import both `content_schemas` and `sim`)ᚺ and an unknown name
fails boot.
These registries are the only place functions are looked up by name
(docs/11 §5).
Signaturesᚺ so every entry in a registry looks the sameᚹ
```python
def check_holds(ctxᚹ RuleContextᚺ proposalᚹ Proposalᚺ specᚹ
CheckSpec) ᚠ> bool
def check_door_state(ctxᚹ RuleContextᚺ proposalᚹ Proposalᚺ specᚹ
CheckSpecᚺ knownᚹ KnownWorld | None) ᚠ> bool
# hidden=Trueᚹ `known` is the actor's KnownWorld during
enumerationᚺ None in validate (truth)
def effect_move_item(ctxᚹ RuleContextᚺ proposalᚹ Proposalᚺ specᚹ
EffectSpec) ᚠ> listᚲStateChangeᚷ
def execute_assume_command(ctxᚹ RuleContextᚺ proposalᚹ Proposal) ᚠ>
listᚲEventᚷ
def predicate_holds(nodeᚹ PredicateNodeᚺ ctxᚹ EvalContext) ᚠ> bool
# epistemics/conditions.py; reads ctx.source
```
`RuleContext` is defined in docs/02 §1.4. `CheckSpec` and
`EffectSpec` are the parsed YAML entries of an `ActionDef` (`check`
or `effect` name plus its argumentsᚺ with `$name` already resolved
against the proposal's params). A check registered with
`hidden=True` takes the extra `known` parameter shown above (docs/04
§5.0). With a `KnownWorld` it uses the actor's last perceived value
and passes if there is none. With `None` it reads truth.
`RuleContext` is defined in docs/02 §1.4. `CheckSpec` and
`EffectSpec` are the parsed YAML entries of an `ActionDef` (`check`
or `effect` name plus its argumentsᚺ with `$name` already resolved
against the proposal's params). A check registered with
`hidden=True` takes the extra `known` parameter shown above (docs/04
§5.0). With a `KnownWorld` it uses the actor's last perceived value
and passes if there is none. With `None` it reads truth.
`RadioScript` entries have an idᚺ a condition in the objective DSLᚺ
and lines. `radio_contact` and deck card `radio_incoming` only emit
those lines (Pᚠ16).
Id rulesᚹ one pattern and the prefix list in docs/02 §1.1. Action
**definitions** keep the bare slugs from docs/04 (`plant_item`). A
performed action instance is `actionᚹᚦnᚱ` from the run counter and
is not a content id. Content load checks uniqueness and referential
integrity (an incident step's `do` names an action that exists; a
location's `adjacent` entries exist; every `chanceᚹ` key exists in
tuning).
Event and other runtime ids are deterministicᚹ `evtᚹᚦnᚹ06dᚱ` from a
run counterᚺ and `actionᚹ`ᚺ `intentᚹ`ᚺ `claimᚹ` and the other
runtime prefixes from perᚠrun counters in `runtime/ids.py`.
Counters are part of the snapshot. Only committed work takes an id
(docs/02 §6)ᚺ so discarded speculation never shifts them. No ULIDs
are generated inside the simulationᚺ because those would break
replay. ULIDs are fine for `runᚹ` and `affᚹ` ids at the API edge.
`python ᚠm hidden_agenda.tools.export_schemas` writes JSON Schema
for the **API DTOs** to `schemas/v1/`. Content schemas are not the
client contract and are not codegen'd to C#.
## 6. Eval harness
`python ᚠm hidden_agenda.tools.eval` runs headless runs and writes
`eval/report.json`. It is how models are chosen (docs/03 §9) and how
M6 decides the prototype is fun enough to keep building.
Two backendsᚹ
ᚠ `mock` — `MockProvider` returns fixture decisions. Used in CI.
Checks structureᚺ leaksᚺ replayᚺ solvability.
ᚠ `live` — the real GGUF. Used on a GPU workstation. Not in the
default CI job.
### 6.1 Metrics
| Id | Target | Automated? |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `leak_rate` | 0 entity ids in any prompt outside that actor's
`KnowledgeView` | Yes |
| `schema_repair_rate` | < 2% of live calls need the repair retry |
Yes |
| `fallback_rate` | < 0.5% of calls hit the deterministic fallback
for schema failure; timeout fallback reported separately | Yes |
| `p0_first_token_s` | p50 ≤ 2.5ᚺ p95 ≤ 4 on tier `min` | Yesᚺ live
only |
| `commit_cap_breach_rate` | < 5% of player actions | Yesᚺ live only
|
| `prefix_cache_hit` | Track; raise if a prompt change drops it
sharply | Yes |
| `prefix_cache_hit` | Track; raise if a prompt change drops it
sharply | Yes |
| `affordance_floor` | Every decision point has ≥ 3 affordances
whose cost or risk is nonᚠtrivial | Yes |
| `contact_gap` | No stretch of > 30 gameᚠminutes
(`storyteller.contact_gap_min`) with zero playerᚠperceived
NPCᚠoriginated events | Yes |
| `unprompted_agenda` | ≥ 1 NPCᚠinitiated requestᚺ offer or threat
toward the player per run | Yes |
| `surprise_proxy` | ≥ 1 playerᚠperceived event by gameᚠminute 600
that the player did not cause and that changes their affordances or
a belief they hold | Proxy only |
| `solver_fair` | Validator's two evidence paths exist | Yes |
| `replay_match` | Event log hash identical on cassette replay | Yes
|
| `objective_legible` | Every ended run has each objective
`succeeded` or `failed` with the condition id that fired | Yes |
| `pace` | Gameᚠminutes per real minuteᚺ per session (Dᚠ34); target
16–24 | Yesᚺ from the text client and live runs |
| `colocated_fallback_rate` | < 10% of decisions by NPCs in the
player's room fall back to routine | Yesᚺ live only |
| `secret_slip_rate` | < 2% of talker lines are cut by the streaming
secret guard (docs/03 §6.3) | Yesᚺ live only |
| `line_decision_mismatch` | < 5% of talker turns need the ᛒwhat the
player heard winsᛒ override (docs/03 §6.3) | Yesᚺ live only |
| `persona_break_rate` | < 2% of talker lines that mention being an
AI or modelᚺ or use a forbiddenᚠword list in `content/prompts/
talker.yaml` | Yesᚺ live only |
| `confabulation_rate` | Trackᚹ share of NPC `was_at` claims about
itself marked `confabulated` | Yesᚺ live only |
`surprise_proxy` is not a claim that the run was surprising. M6 also
uses a short human rubricᚹ one playtester note per seedᚺ ᛒI could
retell thisᛒ / ᛒI could notᛒᚺ stored next to the report. The product
bar from docs/01 §10 is the human note plus the proxy.
### 6.2 Suites
ᚠ `eval smoke` — 1 fixed seedᚺ mock providerᚺ CI.
ᚠ `eval soak` — 20 seedsᚺ mock providerᚺ validator plus structural
metrics.
ᚠ `eval live` — 5 seedsᚺ real modelᚺ latency and leak rate.
Required before locking a GGUF in the manifest.
ᚠ Model comparison writes one report per candidate and a diff of
`leak_rate`ᚺ `schema_repair_rate`ᚺ `p0_first_token_s`ᚺ and the
human rubric. The licence must allow commercial redistribution or
the candidate is rejected before it is timed.
Replace the tok/s planning numbers in `content/tuning.yaml` with the
measured ones from the first `eval live` on the 24 GB dev GPU andᚺ
when availableᚺ an 8 GB card. Until an 8 GB run existsᚺ record the
gap in the report rather than inventing a pass.
## 7. Testing
Invariant tests live in `backend/tests/invariants/`. Each maps to
one law in `AGENTS.md` §3. They stay in the tree from the milestone
that first can make them pass (docs/10).
| Law | Test | Becomes green |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| 1 LLM never writes world state | `test_llm_cannot_mutate.py` — a
proposal object is applied only via `sim.rules.execute`. Calling a
prompt builder leaves the event log unchanged. `agents/` has no
`World` parameter | M1 structureᚺ M2 with a real gateway |
| 2 Epistemic firewall | `test_epistemic_firewall.py` — render a
prompt with a canary fact the actor does not know; the canary string
and its id are absent. importᚠlinter contract | M2 (M0 lands the
linter) |
| 3a Client never receives truth (view) |
`test_player_view_has_no_truth.py` — play a scripted run through
`runtime.turn`; every `PlayerView` built fails if it contains
another actor's secretᚺ a `rationale`ᚺ or `sincere`. JSON schemas
of player DTOs lack forbidden field names | M1 |
| 3b Client never receives truth (wire) |
`test_wire_has_no_truth.py` — the same run over HTTP and WSᚹ no body
or envelope carries the canary. `GET /debrief` is 409 before
`run.ended` and contains the canary after. Dev routes 404 without
`ᚠᚠdev` | M5 |
| 4 Replayable | `test_replay.py` — two replaysᚺ same seedᚺ content
hash and cassetteᚺ produce the same eventᚠlog hashᚺ including when
the second runs in a subprocess with a different `PYTHONHASHSEED`.
Drawing from RNG stream `perception` does not change the next draw
of stream `scenario`. Discarding a speculative job does not change
later ids | M1 |
| 5 No LLMᚠauthored facts | `test_no_llm_facts.py` — a proposal
whose effect is ᛒcreate a factᛒ with a proposition the action schema
does not emit is rejected. Flavour text that names an entity outside
the allowed set is rejected and regenerated | M1 / M3 |
| 6 Causality | `test_event_causality.py` — every event with an
`actor` has nonᚠempty `causes` (docs/02 §1.4)ᚺ and its `intent_id`
equals the actor's intention current when the proposal was made
(`None` only if it had none) | M1 |
| 7 Latency priority | `test_gateway_priority.py` — a slow P2 does
not start while a P0 is queued; a P1 that exceeds `commit_cap`
records `fallbackᚹ timeout` and the tick still resolves with the
routine fallback | M2 |
| 8 Player uses the same pipeline | `test_player_pipeline.py` — a
player `move` and an NPC `move` both go through `validate` then
`execute`. There is no `execute_player` symbol | M1 |
| 9 Content is data | `test_content_not_hardcoded.py` — under
`hidden_agenda/`ᚺ excluding testsᚺ the strings `ERBᚠ7`ᚺ `Erebus`ᚺ
`Okafor`ᚺ `Quinlan`ᚺ `Vahl`ᚺ `Brandt`ᚺ `Reyes`ᚺ `Hale` do not
appear. Content YAML does | M0 skeletonᚺ M3 strict |
Also requiredᚺ beside the invariantsᚹ
ᚠ Every `sim.rules` action has a unit test for successᚺ a failed
preconditionᚺ and perception (who learns it).
ᚠ Belief updateᚹ the formula in docs/02 §2.4 has a table test (trust
high/lowᚺ contradictionᚺ evidence shown).
ᚠ Commitment broken but unobservedᚹ creditor's trust does not move
until they perceive the breach.
ᚠ Perceptionᚹ an actor in another room with the camera off gains no
knowledge of a `take`.
ᚠ Contentᚹ each file under `content/` validatesᚺ and a deliberately
broken fixture fails.
ᚠ Cassette miss fails loudly.
ᚠ Snapshot rebuild matches the folded event log.
ᚠ Option leakᚹ an actor standing in the room with a hidden item it
has not found gets no option naming that item (docs/04 §5.0).
ᚠ Paused tickᚹ quitting during a reaction window and resuming
returns the same `PendingReaction`ᚺ and the attack is not
reᚠrolled.
ᚠ Commitmentsᚹ a `maintain` silence promise stays `open` until its
deadlineᚺ and breaks on the first tick the debtor tells.
ᚠ Token capsᚹ every profile's `max_tokens` covers its output
schema's worst case.
ᚠ Followᚠthroughᚹ an NPC that walked to the room named in its
intention takes the next step without an LLM call when one option
clearly winsᚺ and does not chase an expired intention.
ᚠ Disclosure gateᚹ a talker prompt for a topic touching a secret in
`cover` or `evade` mode does not contain the secret's textᚺ and does
in `reveal` mode.
ᚠ Search onceᚹ a second `search` of the same container by the same
actor for the same item uses the stored result and draws no RNG.
ᚠ Meetingsᚹ no nomination passes below `meeting.quorum`; absent
voters count as no; an attendee behind a locked door votes by
intercom; a voter with no belief scores 0 on the `clear` term.
ᚠ Pleaᚹ the disposition word follows the formulaᚺ and the recorded
`relent` decides the outcome on replay.
ᚠ Detained actorsᚹ a detained NPC can `say` and `pick_lock`ᚺ and
cannot `move` until it escapes.
ᚠ Budget bucketᚹ a 5ᚠminute advance at the start of a bucket can
use that bucket's full strategic capᚺ and a discarded speculative
call charges nothing.
ᚠ Helpless playerᚹ no aggression def is legal against an
`incapacitated` or `critical` player; a restrained player's window
offers only `call_for_help` and `plead`.
ᚠ Critical gateᚹ a blunt `incapacitate` by an attacker who fails the
lethal gates never yields `critical`.
ᚠ Beliefsᚹ a believed alibi lowers the contradicted `was_at` belief
and the `is_culprit_of` built on it; a caught lie costs trust
exactly once.
ᚠ Boardingᚹ at the deadline tick a freeᚺ seatedᚺ nonᚠguilty actor
at the airstrip departsᚺ and one elsewhere does not.
ᚠ Resumeᚹ a run quit midᚠadvance and resumed produces the same
event log as an uninterrupted replay (RuntimeState roundᚠtrip).
ᚠ Cassetteᚹ two identical requests in one run replay their own
recorded responses in order.
`pytest` in CI runs the mock suite only. Live model tests are marked
`live` and excluded by default.
## 8. Packaging and model delivery
Devᚹ `uv sync` and `HA_TOKEN=… uv run python ᚠm hidden_agenda.main
ᚠᚠport ᚠᚠdataᚠdir ᚠᚠmodelsᚠdir ᚠᚠcontentᚠdir`.
Shipᚹ PyInstaller oneᚠfolder buildᚺ `hiddenᚠagendaᚠbackend(.exe)`ᚺ
unpacked into `StreamingAssets/backend/` by the Unity build (docs/07
§7). The llamaᚠserver binary for that OS/arch is beside itᚺ named
in `backend/THIRD_PARTY.md` with its upstream version and licence.
Build matricesᚹ Windows x64 (CUDA or Vulkanᚺ pick at M5 from what 12
GB cards actually run)ᚺ Linux x64ᚺ macOS arm64 (Metal).
The GGUFs are **in the installer**ᚺ next to the backendᚺ under
`models/` (Dᚠ26). `models/manifest.json` lists each packaged file's
`model_id`ᚺ labelᚺ filenameᚺ sizeᚺ sha256 and `min_vram_gb`ᚺ and no
URL. It is the only list of models; `llm/profiles.yaml` holds
sampling and context settings per profile and tierᚺ not model names.
Boot hashes them. A mismatch does not fall backᚺ downloadᚺ or
accept a path outside the list.
The player picks one packaged fileᚺ or a remote OpenAIᚠcompatible
endpoint (Dᚠ27)ᚺ before a run. Changing the allowlist is a release.
A remote run sends the same prompts off the machine; the settings
copy says so. The choice and the key are saved in `ᚦdata_dirᚱ/
provider.json` (ownerᚠonlyᚺ mode 0600) by `api/credentials.py`. The
key never enters the run databaseᚺ `llm_calls`ᚺ logs or a response
body. A new remote endpoint must pass one `probe` profile call
(`ProbeReply`) before it replaces the active provider.
Buildᚹ `backend/.venv/bin/python tools/packaging/build_backend.py
ᚠᚠllamaᚠbinary <path>` on the target OS. It runs `tools/packaging/
backend.spec` and lays out `dist/hiddenᚠagendaᚠbackend/` with
`content/`ᚺ `schemas/`ᚺ `models/` (the manifest and every listed
GGUF found in `ᚠᚠmodelsᚠdir`) and `llamaᚠserver` beside the
executable. A frozen app finds those folders next to its executable
(`api.settings.app_root`) and uses the bundled `llamaᚠserver`
unless `HA_LLAMA_BINARY` says otherwise.
## 9. Dev tools
| Command | Behaviour |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `python ᚠm hidden_agenda.tools.play ᚠᚠseed N` | Text client.
Prints the player viewᚺ lists affordances by indexᚺ sends
`client_cmd_id`s. `say>` reads a line. This is the M2 game |
| `python ᚠm hidden_agenda.tools.headless ᚠᚠseed N ᚠᚠscript
steps.yaml` | No human. Scripted player. Used by eval and CI |
| `python ᚠm hidden_agenda.tools.replay ᚠᚠrun DB ᚠᚠcassette PATH` |
Verifies the eventᚠlog hash |
| `python ᚠm hidden_agenda.tools.export_schemas` | Writes `schemas/
v1/` |
| `ᚠᚠdev` | Mounts `/v1/dev/trace` and the truth routes. Unity
`HA_DEV` calls these. Release builds do not pass `ᚠᚠdev`. The trace
page is static HTML that reads the dev JSON routes; it may send the
token as `?token=`ᚺ which only `/v1/dev/` paths accept |
| `ᚠᚠdev` | Mounts `/v1/dev/trace` and the truth routes. Unity
`HA_DEV` calls these. Release builds do not pass `ᚠᚠdev`. The trace
page is static HTML that reads the dev JSON routes; it may send the
token as `?token=`ᚺ which only `/v1/dev/` paths accept |
The text client prints **only** the player view. A `ᚠᚠgod` flag
prints truth and is refused unless the process also has `ᚠᚠdev`.
## 10. Configuration
CLI (Unity and dev share this)ᚹ `ᚠᚠhost` (default `127.0.0.1`;
anything else is refused unless `ᚠᚠdev ᚠᚠallowᚠnonᚠloopback`)ᚺ
`ᚠᚠport`ᚺ `ᚠᚠparentᚠpid` (exit when that process is gone)ᚺ
`ᚠᚠdataᚠdir`ᚺ `ᚠᚠmodelsᚠdir`ᚺ `ᚠᚠcontentᚠdir`ᚺ `ᚠᚠdev`ᚺ
`ᚠᚠallowᚠnonᚠloopback` (ignored without `ᚠᚠdev`; listening address
onlyᚺ not the model provider). The bearer token comes from the
`HA_TOKEN` environment variableᚺ never from argv; the process
refuses to start without it. `ᚠᚠmodel` is accepted only with
`ᚠᚠdev`ᚺ for an eval candidate that is not in the allowlist.
Release builds ignore it. Context length and parallel slots for
local runs come from the detected hardware tier in `llm/
profiles.yaml`.
`content/tuning.yaml` holds **every** balance number in the design.
It is loaded into the `Tuning` model in `content_schemas/models.py`ᚺ
which has one subᚠmodel per topᚠlevel key (`RollTuning`ᚺ
`RulesTuning`ᚺ `BeliefTuning`ᚺ …). `extra=ᛒforbidᛒ` means a typo
fails boot. Code reads `ctx.tuning` once and passes the subᚠmodel
down (docs/11 §7). When a doc names a key such as `rolls.search_base
(0.6)`ᚺ the number in brackets is the default below.
Full default fileᚹ
```yaml
rulesᚹ
tick_minᚹ 5
move_minᚹ 5
outdoor_move_minᚹ 10
start_tᚹ 360
deadline_tᚹ 1080
conversation_exchange_minᚹ 5 # Dᚠ34
critical_to_dead_minᚹ 30
item_limit_defaultᚹ 3
meeting_cooldown_minᚹ 90
backing_expires_minᚹ 60
recording_retention_minᚹ 360 # Dᚠ35ᚺ counted from the
end of the reel
reel_block_minᚹ 120
reel_warning_lead_minᚹ 30
max_seatsᚹ 6
brownout_minᚹ 15
pick_open_ticksᚹ 1
pick_retry_minᚹ 30 # a failed pick on a door
blocks the same actor's next try
alarm_cooldown_minᚹ 30
outdoor_safe_minᚹ 30
frostbite_impaired_minᚹ 30
restrain_minᚹ 120
stabilised_minᚹ 60
boarding_walk_minᚹ 30
help_radius_hopsᚹ 1
help_min_affinityᚹ ᚠ0.2
help_min_willᚹ 0.4 # empathy + affinity
toward the player
min_free_npcsᚹ 2
lockdown_max_minᚹ 60
incapacitate_minᚹ ᚦ sedativeᚹ 60ᚺ bluntᚹ 30ᚺ sidearmᚹ 30 ᚱ
sedative_impaired_minᚹ 30
boarding_pa_lead_minᚹ 15
redetain_guard_minᚹ 60
review_min_per_spanᚹ 10 # review_recording costs
this per review_span_min of tape
review_span_minᚹ 30
eavesdrop_minᚹ 15 # one eavesdrop activity
on an adjacent room
guard_minᚹ 60 # how long one guard
activity lasts (Iᚠ23)
obligation_per_favourᚹ 0.3
obligation_per_commitmentᚹ 0.15
fear_decay_per_hourᚹ 0.05
rollsᚹ
min_pᚹ 0.05
max_pᚹ 0.95
search_baseᚹ 0.6
search_per_perceptivenessᚹ 0.3
search_per_concealmentᚹ 0.2
npc_search_penaltyᚹ 0.15
notice_baseᚹ 0.5
notice_per_perceptivenessᚹ 0.4
notice_per_stealthᚹ 0.15
overlooked_bonusᚹ 0.1
npc_notice_bonusᚹ 0.1
npc_trace_bonusᚹ 0.15
contest_per_pointᚹ 0.1
means_bonusᚹ ᚦ sedativeᚹ 2ᚺ bluntᚹ 1ᚺ sidearmᚹ 3 ᚱ
critical_chanceᚹ 0.3
pick_baseᚹ 0.5
pick_per_technicalᚹ 0.15
pick_card_bonusᚹ 2 # the pick_lock_bonus card
(Reyes)
npc_lie_tellᚹ 0.35
repeat_tell_factorᚹ 0.6
false_tell_baseᚹ 0.05
false_tell_per_stressᚹ 0.2
audit_detect_baseᚹ 0.5
audit_detect_per_technicalᚹ 0.15
storm_deadline_shiftᚹ 0.5
remote_detect_factorᚹ 0.7
impaired_false_readingᚹ 0.5
flee_baseᚹ 0.75
flee_guarded_penaltyᚹ 0.25
resist_bonusᚹ 2
isolation_pick_penaltyᚹ 0.3
traceᚹ ᚦ takeᚹ 0.2ᚺ plant_itemᚹ 0.4ᚺ hide_itemᚹ 0.3ᚺ destroy_itemᚹ
0.5ᚺ pick_lockᚹ 0.5ᚺ
steal_fromᚹ 0.3ᚺ sabotage_powerᚹ 0.6ᚺ sabotage_radioᚹ
0.6ᚺ jury_rig_cameraᚹ 0.3ᚺ
forge_logᚹ 0.4 ᚱ
lethalᚹ
max_affinityᚹ ᚠ0.6
min_fearᚹ 0.7
min_volatilityᚹ 0.6
min_stressᚹ 0.8
ruthless_min_ambitionᚹ 0.8
ruthless_max_empathyᚹ 0.3
max_deaths_per_runᚹ 2
attack_cooldown_minᚹ 60
beliefᚹ
assertion_weightᚹ 0.6
evidence_bonusᚹ 0.2
contradiction_factorᚹ 0.2
contradicted_floorᚹ 0.1 # knowledge that
contradicts a belief drops it to at most this
caught_lie_confidenceᚹ 0.8
corroboration_factorᚹ 1.3
max_from_hearsayᚹ 0.95
llm_inference_capᚹ 0.7
repeat_factorᚹ 0.25
persuasion_factorᚹ 0.1 # per persuasion point of
the speaker
gossipᚹ ᚦ min_confidenceᚹ 0.5ᚺ min_affinityᚹ 0.0 ᚱ
socialᚹ
max_conversation_deltaᚹ 0.15
commitment_default_minᚹ 120
sentiment_factorᚹ 0.05
fear_repeat_factorᚹ 0.5
# An NPC answering blackmail or a calledᚠin favour accepts when
its score reaches accept_threshold.
blackmail_baseᚹ 0.4 # + blackmail_fear × fear
of the blackmailer − blackmail_vindictive × vindictiveness
blackmail_fearᚹ 0.5
blackmail_vindictiveᚹ 0.4
favour_baseᚹ 0.3 # + favour_loyalty ×
loyalty + favour_trust × trust in the creditor
favour_loyaltyᚹ 0.3
favour_trustᚹ 0.3
accept_thresholdᚹ 0.5
disclosureᚹ ᚦ min_trustᚹ 0.4ᚺ lie_below_honestyᚹ 0.5ᚺ reveal_trustᚹ
0.8ᚺ reveal_fearᚹ 0.7 ᚱ
player_modelᚹ ᚦ ema_alphaᚹ 0.3ᚺ max_notesᚹ 5 ᚱ
stressᚹ
per_threatᚹ 0.15
per_accusationᚹ 0.1
per_failed_actionᚹ 0.05
per_suspect_stepᚹ 0.15
deadline_floor_per_hourᚹ 0.15
anxious_aboveᚹ 0.6
decay_per_tickᚹ 0.01
rash_stressᚹ 0.7
rash_volatilityᚹ 0.5
rash_risk_factorᚹ 0.5
repeat_factorᚹ 0.5 # each repeat of the same
stressor in an hour counts this much
salienceᚹ
baseᚹ ᚦ secret_discoveredᚹ 1.0ᚺ accused_selfᚹ 1.0ᚺ threatenedᚹ
1.0ᚺ witnessed_attackᚹ 1.0ᚺ body_foundᚹ 1.0ᚺ
own_action_failedᚹ 0.9ᚺ demand_receivedᚹ 0.9ᚺ
ally_contradictionᚹ 0.8ᚺ player_arrivedᚹ 0.7ᚺ
item_of_interestᚹ 0.6ᚺ evasionᚹ 0.4ᚺ routineᚹ 0.1 ᚱ
relevantᚹ 1.0
irrelevantᚹ 0.3
about_selfᚹ 1.5
cognitionᚹ
strategic_thresholdᚹ 1.2
min_gap_minᚹ 30
urgent_gap_minᚹ 10
urgent_causesᚹ ᚲaccused_selfᚺ secret_discoveredᚺ demand_receivedᚺ
threatenedᚺ witnessed_attackᚺ body_foundᚷ
followup_gap_minᚹ 5
followup_marginᚹ 0.25
followup_max_chainᚹ 3
intention_ttl_minᚹ 120
max_gap_minᚹ 90
reflect_every_minᚹ 60
max_situational_objectivesᚹ 2
optionsᚹ ᚦ max_shownᚹ 8ᚺ max_bindings_per_defᚹ 12 ᚱ
utilityᚹ
completesᚹ 1.5
fullᚹ 1.0
partialᚹ 0.5
noneᚹ 0.1
priorityᚹ ᚦ coreᚹ 1.0ᚺ secondaryᚹ 0.5ᚺ situationalᚹ 0.7 ᚱ
camera_riskᚹ 0.5
complianceᚹ 0.6
vindictive_resistᚹ 0.2
repeat_penaltyᚹ 0.3
intent_bonusᚹ 0.3
trait_weightᚹ 0.3
ally_complianceᚹ 0.2
ally_affinityᚹ 0.5 # an allyᚹ an open
allianceᚺ or affinity at least this (docs/02 §3)
oddsᚹ ᚦ low_belowᚹ 0.35ᚺ medium_belowᚹ 0.7 ᚱ
memoryᚹ ᚦ w_importanceᚹ 0.5ᚺ w_recencyᚹ 0.3ᚺ w_overlapᚹ 0.2ᚺ
half_life_minᚹ 120ᚺ max_retrievedᚹ 8ᚺ importance_scaleᚹ 2.0ᚺ
max_keptᚹ 40ᚺ reflect_min_memoriesᚹ 3 ᚱ
promptᚹ
belief_wordsᚹ ᚦ certainᚹ 0.85ᚺ thinkᚹ 0.6ᚺ suspectᚹ 0.35 ᚱ
stress_wordsᚹ ᚦ tenseᚹ 0.3ᚺ anxiousᚹ 0.6ᚺ desperateᚹ 0.8 ᚱ #
below the firstᚹ ᛒcalmᛒ (docs/03 §4.2)
stress_wordsᚹ ᚦ tenseᚹ 0.3ᚺ anxiousᚹ 0.6ᚺ desperateᚹ 0.8 ᚱ #
below the firstᚹ ᛒcalmᛒ (docs/03 §4.2)
rel_wordsᚹ # one word per dimension
(docs/03 §4.2)
trustᚹ ᚦ trustsᚹ 0.6ᚺ distrusts_belowᚹ 0.3 ᚱ #
betweenᚹ ᛒunsure ofᛒ
affinityᚹ ᚦ likesᚹ 0.3ᚺ dislikes_belowᚹ ᚠ0.3 ᚱ #
betweenᚹ ᛒneutralᛒ
fearᚹ ᚦ afraid_ofᚹ 0.6ᚺ wary_ofᚹ 0.3 ᚱ #
belowᚹ no word
max_beliefsᚹ 12
talker_beliefsᚹ 8
talkerᚹ
transcript_turnsᚹ 6
input_max_charsᚹ 400
catchphrase_cooldown_linesᚹ 8
patience_baseᚹ 0.6
patience_per_affinityᚹ 0.3
patience_per_exchangeᚹ 0.05
patience_repeatᚹ 0.15
patience_accuseᚹ 0.15
leave_belowᚹ 0.3
avoid_minᚹ 30
decline_cooldown_minᚹ 30 # after the player declines
an NPC's call
stream_holdback_charsᚹ 24 # docs/03 §6.3 secret
guard; longer than any keyword match
meetingᚹ
assembly_minᚹ 15
max_floor_minᚹ 30
nominate_thresholdᚹ 0.6
nominate_guilty_thresholdᚹ 0.8
guilty_verdict_beliefᚹ 0.8
veto_trust_costᚹ 0.15
quorumᚹ 4
max_nominationsᚹ 3
address_minᚹ 5
min_adjourn_minᚹ 15
pleadᚹ
baseᚹ 0.3
per_empathyᚹ 0.4
per_affinityᚹ 0.3
per_stressᚹ 0.2
action_modᚹ ᚦ killᚹ 0.1ᚺ incapacitateᚹ 0.0ᚺ restrainᚹ ᚠ0.2ᚺ
detainᚹ ᚠ0.3 ᚱ
repeat_factorᚹ 0.5
voteᚹ ᚦ w_beliefᚹ 0.5ᚺ w_affinityᚹ 0.3ᚺ w_commitmentᚹ 0.4ᚺ
w_objectiveᚹ 0.2ᚺ thresholdᚹ 0.35 ᚱ
storytellerᚹ
max_hold_ticksᚹ 2
camera_route_bonusᚹ 1
npc_culprit_capᚹ 0.75
cap_lifts_tᚹ 840
no_attack_before_tᚹ 600
contact_gap_minᚹ 30
gravity_term_minᚹ 30
act_term_minᚹ 30
npc_drift_minᚹ 60
aircraft_call_lead_minᚹ 30
gravity_baseᚹ 0.15
gravity_highᚹ 0.4
gravity_max_npcsᚹ 2
open_thread_minᚹ 60
stagnation_minᚹ 30
high_tensionᚹ 0.8
high_tension_minᚹ 60
act_warning_minᚹ 45
act_bonusᚹ 0.3
act2_tᚹ 600
act3_tᚹ 900
live_goal_lead_minᚹ 180 # deal by deadline_t −
this
boarding_meeting_lead_minᚹ 60 # call by deadline_t −
this
s11_debt_scaleᚹ 60
s11_debt_capᚹ 120
s11_watched_bonusᚹ 0.5
s11_player_bonusᚹ 0.5
s11_urgentᚹ 2.0
s11_followupᚹ 1.0
tensionᚹ ᚦ threatsᚹ 0.3ᚺ hostileᚹ 0.2ᚺ stressᚹ 0.3ᚺ deadlineᚹ 0.2
ᚱ
tension_normᚹ 3
warning_valid_minᚹ 120
s1_skip_pᚹ 0.25
s1_holds_per_hourᚹ 3
budgetᚹ # per 15ᚠminute bucket of
game clock (§3.6ᚺ docs/03 §8.1)
minᚹ ᚦ strategicᚹ 2ᚺ exchangesᚹ 2ᚺ reflectionᚹ 1ᚺ out_tokensᚹ 1550
ᚱ
recᚹ ᚦ strategicᚹ 3ᚺ exchangesᚹ 2ᚺ reflectionᚹ 1ᚺ out_tokensᚹ 2000
ᚱ
devᚹ ᚦ strategicᚹ 4ᚺ exchangesᚹ 3ᚺ reflectionᚹ 2ᚺ out_tokensᚹ 3000
ᚱ
latencyᚹ
commit_cap_sᚹ 4
colocated_commit_cap_sᚹ 8 # NPCs in the player's
room (docs/03 §8.2)
p0_first_token_sᚹ 2.5
p0_timeout_sᚹ 20 # a player line falls back
to a stall line after this
advance_wall_cap_sᚹ 25 # per 60 gameᚠminutes of
one advance (docs/03 §8.5)
remote_concurrencyᚹ 4
llama_restart_backoff_sᚹ ᚲ1ᚺ 2ᚺ 4ᚷ
llama_ready_timeout_sᚹ 120 # GGUF load on min spec
can take a while
flavour_timeout_sᚹ 30 # one flavourᚠpass call at
run start
generatorᚹ ᚦ max_rerollsᚹ 20ᚺ relationship_noiseᚹ 0.1ᚺ
objective_redrawsᚹ 10ᚺ flavour_retriesᚹ 3ᚺ
affair_affinityᚹ 0.6ᚺ erased_overlap_minᚹ ᚲ10ᚺ 30ᚷᚺ
erased_window_minᚹ 40 ᚱ
validatorᚹ ᚦ path_strengthᚹ 1.0ᚺ min_conflictsᚹ 3ᚺ max_single_nodeᚹ
0.7ᚺ min_review_window_minᚹ 60 ᚱ
anomalyᚹ
synthetic_pᚹ 0.75
synthetic_aware_pᚹ 0.5
sense_sample_cooldown_minᚹ 60
impaired_at_levelᚹ 2
exposure_handling_minᚹ 5
exposure_room_minᚹ 120
exposure_max_levelᚹ 3
exposure_volatilityᚹ 0.1
exposure_empathyᚹ ᚠ0.1
sample_pullᚹ 0.15
debriefᚹ
believed_atᚹ 0.5 # a listener's confidence
that counts a player lie as believed
manipulation_window_minᚹ 60 # an NPC lie the player
acts on within this counts as manipulation
prose_wordsᚹ ᚲ80ᚺ 240ᚷ # accepted length of a
thread's report prose (asked for 120ᚠ200)
max_thread_eventsᚹ 16
min_thread_eventsᚹ 3
max_overlapᚹ 0.3
min_threadsᚹ 3
max_threadsᚹ 6
scoreᚹ ᚦ betrayalᚹ 2.0ᚺ false_beliefᚹ 1.5ᚺ agent_actionᚹ 1.0ᚺ
player_unawareᚹ 1.5ᚺ
objective_changedᚹ 1.0ᚺ length_penaltyᚹ 0.5ᚺ length_freeᚹ
12 ᚱ
lockedᚹ # the locked decisions;
named `locked`ᚺ not `flags`ᚺ so `flags.*` always means World.flags.
# Nested so each group is
a subᚠmodelᚹ locked.player.name_mode etc.
playerᚹ ᚦ name_modeᚹ player_namedᚺ objective_choiceᚹ dealt ᚱ
# Dᚠ16
persistenceᚹ ᚦ save_modeᚹ continue_onlyᚺ snapshot_every_minᚹ 5 ᚱ
# Dᚠ17
violenceᚹ ᚦ ceilingᚹ gated_rare ᚱ
# Dᚠ18
moderationᚹ ᚦ modeᚹ in_characterᚺ classifierᚹ rules ᚱ
# Dᚠ19; classifierᚹ rules | rules_and_model
castᚹ ᚦ max_npcsᚹ 6ᚺ hard_max_npcsᚹ 10 ᚱ
# Dᚠ20
metaᚹ ᚦ cross_run_memoryᚹ false ᚱ
# Dᚠ21
socialᚹ ᚦ player_romanceᚹ attachment_only ᚱ
# Dᚠ24
# Packaged model ids live in models/manifest.json (Dᚠ26). The
selected provider is per run (Dᚠ27).
```
A locked default is not permission to skip the setting. Read it
through `Tuning`. The `locked` values are fixed by Dᚠ16–Dᚠ35. The
other numbers are balanceᚺ tuned in M6 with the metric that moved
recorded in the commit.
Process settings are separateᚺ in `Settings` (pydanticᚠsettings)ᚹ
portᚺ tokenᚺ dataᚺ models and content dirsᚺ `dev`ᚺ
`allow_non_loopback`ᚺ log level. The Unity client keeps its own
numbers (timeoutsᚺ playback pacingᚺ frame caps) in a `ClientConfig`
ScriptableObject (docs/11 §12).
The flags (Dᚠ16–Dᚠ35) are locked. Changing one means a new entry in
`docs/00_decisions.md` in the same change.
