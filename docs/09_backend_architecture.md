# 09 — Backend Architecture
How the Python process is built, tested, packaged and run.
Behaviour lives in docs/01–06; the wire lives in docs/08. This
document is the map a coding agent implements against.
Cross-references: the LLM gateway and prompt cache are §3 (cache key
in §3.4); the eval harness is §6; the invariant tests are §7.
## 14. Optional Langfuse tracing
Tracing is an opt-in developer feature behind `HA_TRACING=langfuse`.
It uses `hidden_agenda.telemetry/` with a no-op default, a bounded
background export queue, and a Langfuse implementation loaded only
after the environment gate passes. Packaged builds ignore tracing.
Run identity is passed explicitly from `RunSession` through
`RunContext` and `Gateway.call`; it does not come from the cassette or
from game RNG.
Gateway generations record the exact rendered messages, schema name,
sampling, routing, queue and first-token timing, cassette replay state,
request hash and repair outcome. Runtime ticks, NPC turns, rule actions,
events, perception, conversation and debrief work are observation spans.
No provider key or player bearer token is accepted by the tracer.
The Langfuse SDK and all SDK imports live only in
`telemetry/langfuse_tracer.py` and are not installed for normal builds
unless the `tracing` extra is selected.
## 1. Stack and layout
| Piece | Choice |
|---|---|
| Language | Python 3.12 |
| Package manager | `uv` |
| API | FastAPI + uvicorn, HTTP and WebSocket |
| Models | Pydantic v2 |
| DB | SQLite via SQLAlchemy 2, Alembic migrations |
| Lint / format | ruff |
| Types | mypy `--strict` on the whole package (docs/11 §2) |
| Tests | pytest |
| Imports | import-linter |
| RNG | `numpy.random.Generator` per named stream (docs/02 §7). The
`random` module is banned in backend code by a ruff rule |
| Config | `pydantic-settings`, CLI flags |
`backend/pyproject.toml` is the project root. The package is
`backend/hidden_agenda/` (no `src/` layout). Tests are `backend/
tests/`, a sibling of the package. Content YAML lives at the
repo-root `content/` and is loaded by path, not as a Python
package.
`backend/pyproject.toml` is the project root. The package is
`backend/hidden_agenda/` (no `src/` layout). Tests are `backend/
tests/`, a sibling of the package. Content YAML lives at the
repo-root `content/` and is loaded by path, not as a Python
package.
```
backend/hidden_agenda/
core/ ids.py (id aliases, IdSet), models.py (types
shared across packages or the firewall:
Proposition, PropositionRef, DemandRef,
TurnDecision, ActionParams, ActionOption,
Proposal, Demand, Charge, Traits, Skills,
ActorStatus, SuspicionLevel, Intention,
ConditionNode and its nodes, ConditionSource (the
protocol condition evaluation reads),
Relationship, Commitment, PlayerProfile,
PlayerRecord, Memory, ObjectiveState,
ConversationRecord, KnownWorld, PerceivedEvent,
CommandState, PublicBoard, SelfState,
HeldAction, PendingReaction, DeckState,
DirectorState, ActiveTerm, UtilityTerm).
Imports nothing from the package
api/ app, routes/, dto/, project.py, errors.yaml,
errors.py
sim/ models, apply (apply_event), tick, clock,
perception, rolls,
rules/ (legal, validate, checks, effects,
executors/)
epistemics/ models (KnowledgeView, MindsInput, MindChange),
claims, knowledge, beliefs, inference,
filters, conditions (the one ConditionNode
evaluator and its predicate registry)
social/ models, relationships, commitments,
conversations, gossip
agents/ models, runtime, options (utility), prompts
(section renderers), decisions,
memory, reactive, routine, player_model
objectives/ models, resolution (truth reads go through
sim.truth_source.TruthSource: World + Minds behind ConditionSource)
scenario/ generator, truth_builder, validator, anomalies/
director/ models, metrics, policy
debrief/ models, threads, render
llm/ models, gateway, prompts (template loading),
providers/, cassette, budget, moderation
persistence/ tables, store, snapshots
content_schemas/ models for every content file (docs/05 §8),
loader
runtime/ context (RunContext), turn (the tick loop: awaits
cognition, calls sim.tick steps),
views (build_knowledge_view, KnownWorld,
DirectorInputs), ids (run counters),
content_check (content names against the
registries), state (RuntimeState)
tools/ export_schemas, play, headless, replay, eval
main.py
```
Every package has a `models.py` for its Pydantic types (docs/11 §3).
The persistence package calls its SQLAlchemy classes `tables.py` so
"models" always means Pydantic.
`runtime/` is the composition root, and it owns the tick loop.
`runtime.turn.advance(ctx, minutes) -> AdvanceResult` is async:
before each 5-minute tick it awaits that tick's due cognition
(capped by `commit_cap_s`), then calls the synchronous step
functions in `sim/tick.py` (docs/02 §6). `sim` never imports
`runtime`, `agents` or `llm`. Async is allowed in `api/`, `llm/`,
`persistence/` (the async engine wrapper) and `runtime/` (`turn.py`,
and the run-start and run-end orchestration). Everything in `sim`,
`epistemics`, `social`, `objectives`, `director`, `scenario` and
`debrief` is synchronous and pure. Where a sync package needs model
output (generation step 11, debrief prose), it exposes two
functions: one that returns the LLM requests, and one that applies
the recorded responses. `runtime` awaits the gateway in between.
`advance` returns its events in `AdvanceResult`, and `api` projects
them to the socket.
Dependencies to pin in M0: fastapi, uvicorn, pydantic,
pydantic-settings, sqlalchemy, alembic, pyyaml, numpy, httpx,
import-linter, ruff, mypy, pytest. Do not add Redis, Langfuse,
LangGraph, or an image library (P-12, P-14).
## 2. Process model and import contracts
One backend process per launch, started by Unity or by a developer.
It owns one llama-server child (docs/03, §3.1). `RunContext` holds
the seed, RNG streams, content bundle, store, gateway and settings.
Nothing mutable lives in module globals, except the import-time
registries (§5).
### Who may import what
| Module | May import | Must not import |
|---|---|---|
| `core` | stdlib, pydantic, numpy | everything else in the package
|
| `epistemics`, `content_schemas` | `core`, each other as needed |
`sim`, `social`, `objectives`, `agents`, `llm`, `api`, `runtime` |
| `sim` (all modules) | `core`, `epistemics` (`Minds` and its
changes), `content_schemas` | `social`, `objectives`, `agents`,
`llm`, `api`, `debrief`, `director`, `runtime` |
| `objectives` | `core`, `epistemics`, `sim.models`,
`content_schemas` | `sim.rules`, `sim.tick`, `social`, `agents`,
`llm`, `api`, `runtime` |
| `social` | `core`, `epistemics`, `objectives`, `sim.models`,
`content_schemas` | `sim.rules`, `sim.tick`, `agents`, `llm`,
`api`, `runtime` |
| `runtime` | everything except `api` (it schedules debrief
pre-rendering, so it may import `debrief`) | `api` |
| `agents` | `core`, `epistemics`, `llm`, `content_schemas` |
`sim`, `social`, `objectives`, `debrief`, `scenario`, `director`
(all of them reach `sim` transitively) |
| `director` | `core`, `content_schemas`, its own `models` | `sim`,
`social`, `objectives`. Runtime evaluates act targets and passes the
result in `DirectorInputs`. It returns `Directive`s; it does not
apply them |
| `llm` | `core`, `content_schemas` | `sim`, `epistemics`,
`social`, `objectives`, `agents`, `runtime`, `api`. Budget state is
an `llm` model that `RunContext` holds |
| `scenario` | `sim` (to build the initial truth), `epistemics`,
`objectives`, `content_schemas` | `agents`, `llm`, `api` |
| `debrief` | `core`, `sim.models`, `epistemics`, `content_schemas`
| `agents`, `llm`, `api` |
| `api.routes` (player) | `api.dto`, `runtime` | `scenario`,
`debrief` (directly); the debrief route is its own module, mounted
for ended runs |
| `api.dev` | anything, and is not mounted unless `--dev` | — |
Tick steps 6 (minds, relationships) and 7 (objective evaluation) are
functions in `epistemics`, `social` and `objectives`, called by
`runtime.turn` between the `sim.tick` steps, so `sim` never imports
them. The minds steps take `MindsInput` and return `MindChange`s
(docs/02 §1.4). Every condition (objectives, commitments, reactive
rules, deck triggers, act targets) goes through
`epistemics.conditions.evaluate(node, ctx)`. Its `EvalContext` holds
the owner, the bindings and a `ConditionSource`: `KnownWorld` for
what an actor believes, or `sim.truth_source.TruthSource` for truth.
There is one evaluator and one predicate registry.
import-linter contracts (checked in CI):
- `agents`, `director` → forbidden `hidden_agenda.sim` (all of it).
Types they share with the simulation come from `hidden_agenda.core`.
- `core` → forbidden every other `hidden_agenda` package.
- `sim.rules`, `sim.perception`, `epistemics`, `objectives` →
forbidden `hidden_agenda.llm` and `hidden_agenda.api`.
- `api.routes.player` → forbidden `hidden_agenda.scenario` and
`hidden_agenda.debrief`, with `allow_indirect_imports = true` (the
route reaches them only through `runtime`, which is the point). The
debrief route is a separate module, `api.routes.debrief`, included
only for ended runs.
- `llm` → forbidden `sim`, `epistemics`, `social`, `objectives`,
`agents`, `runtime`, `api`.
`runtime.turn` is the one place that sees both sides:
```
view = runtime.views.build_knowledge_view(state, actor_id,
limits)
proposal = agents.runtime.propose(view, decision) # data in,
data out, no ids yet
proposal = runtime.ids.assign(proposal, counters) # ids only
when committed (docs/02 §6)
rule_ctx = RuleContext(world=state.world, minds=state.minds,
content=content, tuning=tuning, rolls=rolls)
result = sim.rules.validate(rule_ctx, proposal)
if result.ok:
events = sim.rules.execute(rule_ctx, proposal) # pure:
returns events
else:
events = [sim.rules.failure_event(rule_ctx, proposal, result)]
# a perceived failure, still an event
for event in events: sim.apply.apply_event(state, event) # the
only mutation
```
Prompt builders take a `KnowledgeView` and return messages. Their
annotations should not mention `World`. A test fails if `agents/`
contains the string `hidden_agenda.sim` or a parameter typed as
`World`.
The Storyteller is called twice per tick (docs/06 §A5):
`director.policy.pre_resolution(inputs, tuning, rng)` at step 4 and
`director.policy.post_tick(metrics, inputs, tuning, rng)` at step
8, with the `director` stream. `inputs` is a `DirectorInputs`
Pydantic model (docs/06 §A5b) that `runtime.views` builds from the
`TruthView`: the culprit id, this tick's proposals, the player's
location and channels, which actors the player has a perceived
warning from, and the player's evidence for each conclusion.
`Directive` is one of:
- `fire_card(id)` and `deal_opportunity(id)`
- `prioritise(actor)` (S11)
- `hold_action(proposal_id)` (pre-resolution only; the hold limit
is `storyteller.max_hold_ticks`)
- `utility_terms(actor, terms, until_t)`, used for S2 and S9. S4
and S5 are roll modifiers in `rolls`, not directives
- `deal_situational_objective(actor, template_id)` (S10)
`runtime.turn` applies them, and `sim.rules` still validates every
resulting action. Reaction windows are not a directive: the tick
opens one when an attack on the player passes validation (docs/02
§6). The S6 warning check is a validator rule, so nothing the
Storyteller does or fails to do can let an unwarned attack on the
player through. There is no director function that accepts a `World`
(docs/06).
## 3. LLM gateway
### 3.1 llama-server
`llm/llama_server.py` starts the bundled binary as a subprocess:
- Listen on `127.0.0.1` and an ephemeral port. The game API port is
different.
- One model resident, and only from the packaged allowlist (D-26),
unless `--dev --model` is set for an eval candidate. A remote
provider (D-27) does not start llama-server. Release builds ignore
`--model`.
- One model resident, and only from the packaged allowlist (D-26),
unless `--dev --model` is set for an eval candidate. A remote
provider (D-27) does not start llama-server. Release builds ignore
`--model`.
- Flags we depend on, pinned to a llama.cpp release recorded in
`backend/THIRD_PARTY.md`: a context size from the tier,
`--parallel` from the tier, grammar-constrained JSON schema on `/
v1/chat/completions`, and prefix caching enabled.
- stdout/stderr appended to `logs/llama.log`.
- If the process dies, restart with backoff (1 s, 2 s, 4 s, stop at
3 failures) and emit `system.resync`. In-flight P0 calls get the
conversation stall fallback (docs/03 §8.4).
The gateway talks to whichever provider the run selected. Both speak
the OpenAI-compatible chat endpoint and `response_format: { type:
json_schema, json_schema: ... }`. Sampling comes from `llm/
profiles.yaml` (docs/03 §9). `llm/providers/llama_cpp.py` owns the
subprocess. `llm/providers/openai_compatible.py` owns the player's
endpoint. The key is read from the credential store at call time and
is not an argument the rest of the backend can log.
### 3.2 Priority queue
An in-process asyncio queue. Four priorities:
| Class | Work | Rule |
|---|---|---|
| P0 | Player conversation (`talker`) | Slot 0 is reserved for P0.
Preempts P2/P3 |
| P1 | Cognition the current `advance()` is blocked on | Subject to
`commit_cap` (default 4 s) |
| P2 | Speculative cognition for the scheduled job list | Discarded
if inputs change |
| P3 | Reflection, lazy prose, debrief pre-render | Runs when the
queue is empty |
`--parallel 2`: slot 0 is P0-only, slot 1 takes P1 then P2 then P3.
Never queue a P0 behind a P3 on the same slot.
**The job list is a function of game state, not of wall-clock think
time.** When a tick is about to need cognition, the scheduler names
the jobs (which NPCs, which profile, which KnowledgeView hash).
Speculative mode may *start* that list while the player is reading.
It may not invent extra strategic calls because the player was slow.
When the player commits:
- A finished job whose KnowledgeView hash is unchanged is
committed.
- A changed hash re-queues at P1.
- A P1 job still unfinished at `commit_cap` is abandoned and the
deterministic fallback runs (keep the current activity, otherwise
reactive or routine). The call is logged `fallback: timeout`.
### 3.3 Schemas, repair, moderation
Every profile has a Pydantic output model (docs/03). The gateway
compiles it to JSON Schema once. A response that fails the schema,
or that fails semantic checks (unknown option letter, unknown entity
id), gets **one** repair retry with the error appended. A second
failure uses the fallback. Repair is a new `llm_calls` row linked to
the first.
Every profile has a Pydantic output model (docs/03). The gateway
compiles it to JSON Schema once. A response that fails the schema,
or that fails semantic checks (unknown option letter, unknown entity
id), gets **one** repair retry with the error appended. A second
failure uses the fallback. Repair is a new `llm_calls` row linked to
the first.
Player text passes `llm/moderation.py` before any P0 call.
`locked.moderation.mode` (D-19):
- `in_character` (default): insults and abuse are delivered, and
the conversation pipeline applies the relationship penalty from
content rules.
- The narrow hard-block (sexual content involving minors,
real-world extremist recruitment) never calls the model, returns
`422 content_refused`, and advances no clock. The classifier is a
local rule set plus an optional tiny model, behind
`locked.moderation.classifier`. Ship the hook in M2 even if the rule
set starts small. Do not log the player text of a hard-blocked
message in the debrief.
### 3.4 Prompt cache
llama.cpp reuses the KV cache when a new request on a slot shares a
prefix with the request already in that slot. The gateway's job is
to keep that prefix stable.
- Build messages exactly in the order docs/03 §4.2 specifies:
system, persona, then the dynamic sections.
- The system prompt and the persona block are byte-identical for a
given `(profile, actor, content_hash)` for the whole run. Cache
them as strings on the actor record at run start. Do not interpolate
the clock into the system or persona blocks.
- Route a given NPC's strategist calls to the same slot when
possible. P0 owns slot 0, so NPC calls share slot 1; order them so
the same NPC's successive calls are adjacent when the queue allows.
- The cache key logged on each call is `sha256(model_id +
schema_name + prefix)`, where `prefix` is system+persona. Evals
report the hit rate. A hit is "llama-server reported a reused
prefix" if the binary exposes that stat; otherwise "identical prefix
to the previous call on that slot".
Do not put timestamps, unique ids or the trigger text in the cached
prefix.
### 3.5 Cassette and hashes
Every call appends an `llm_calls` row: request hash, profile,
priority, actor, game `t`, messages, schema name, response, token
counts, latency, `fallback` or null, `committed` bool.
```
request_hash = sha256(canonical_json({
model_id, profile, temperature, top_p, max_tokens,
messages, schema_name, schema_sha
}))
```
Canonical JSON is sorted keys, UTF-8, no whitespace. The hash
includes the full messages, so game state is already inside it.
Replay mode (`--replay cassette.jsonl`, or the run's own
`llm_calls` where `committed = 1`): the gateway does not call
llama-server. It returns the recorded response for the key
`(request_hash, occurrence)`, where `occurrence` counts earlier
committed calls with the same hash in this run. Two identical
prompts (the same NPC asked the same thing twice, sampled
differently) therefore replay their own answers in order. A missing
hash raises `CassetteMiss` and fails the run. It never silently
calls the live model.
Two different determinism claims:
- **Replay determinism (required).** Seed + content hash + the
sequence of player `client_cmd_id`s + committed `llm_calls`
(including fallbacks) reproduce the same event log. Wall-clock does
not appear in that function.
- **Live repeatability (not a goal).** Two live runs with the same
seed will differ. Sampling is at temperature > 0, remote providers
and llama.cpp batching are not bit-repeatable even with a sampling
seed, a slower GPU may take a timeout fallback, and the player
chooses differently. Do not add code that tries to make live runs
repeat. To share or debug a run, ship its recording, not its seed.
Speculative calls that are discarded stay in `llm_calls` with
`committed = 0` so the eval can see wasted tokens. Replay ignores
them.
### 3.6 Budget
`content/tuning.yaml` sets, per hardware tier, the caps from docs/
03 §8.1 (strategic calls, exchanges, reflection, output-token
ceiling) **per 15-minute bucket of game clock**. Buckets start at
06:00, 06:15, …; a job draws from the bucket its tick falls in, and
unused budget does not carry over. `llm/budget.py` keeps the current
bucket's start and spend in `RunContext`, and it is part of the
snapshot so replay agrees. A job is charged when its result is
committed, by the token count recorded with the response, never
when a speculative call starts. The scheduler stops scheduling lower
priorities when a bucket is spent and those NPCs take their
fallback. Caps are in game time, so a player who stares at the
screen does not grant the station extra decisions.
`latency.commit_cap_s` defaults to 4. `latency.advance_wall_cap_s`
is the wall-clock cap per 60 game-minutes of one advance, scaled
linearly with the advance length (docs/03 §8.5). `p0_first_token_s`
is the conversation latency target (2.5 s on `min`). Both are
measured, not assumed. The tok/s figures in docs/03 are planning
guesses until §6 replaces them with a measurement on the target GPU.
## 4. Persistence
One SQLite file per run: `{data_dir}/{ulid}.sqlite`, named from the
run id without its `run:` prefix, because Windows forbids `:` in
file names. WAL mode. The file is the save (D-17).
| Table | Role |
|---|---|
| `meta` | Key/value, upserted. At creation: `seed`,
`content_hash`, `player_id`, the public incident, the
`ScenarioTruth` and the flavour text. On every save: the public run
fields `status`, `player_name`, `t`, `updated_at`, `provider_kind`,
`model_label`, which let the server list the active run after a
restart without loading it |
| `events` | Append-only `Event` JSON, plus `t`, `type`, `actor`,
`causes`, `intent_id` |
| `snapshots` | Every tick (5 game-minutes), on shutdown, and on
`run.ended`: world projection, epistemic projection, and
`RuntimeState` |
| `llm_calls` | §3.5 |
| `command_log` | `client_cmd_id` → the raw request (affordance id
as sent, params), resolved `def_id` + params, `t`, the id of the
last event before it, `action_id`, status, cost, result seq. Replay
uses the resolved form at that `t` and position, so it does not
depend on affordance ids |
| `notes` | Latest `PlayerNotes` JSON |
`RuntimeState` (`runtime/state.py`) is everything outside `World`
and `Minds` that a resumed run needs to continue exactly as an
uninterrupted one would: each RNG stream's `bit_generator.state`,
the budget bucket and spend, the id counters, the pending cognition
job list with each job's due tick and gap timers, the salience
totals, the follow-through chain counts, and the reflection
schedule. It is not game truth and is never shown to a player.
The world and the belief stores are a fold of `events` over the
scenario's initial snapshot. Snapshot rows are a cache. A test
rebuilds state from events and compares it to the latest snapshot.
Alembic owns `schema_version`. A run written by a newer schema
refuses to resume with a player-safe error ("This log is from
another build") rather than migrating a player's file in place
during the prototype. Dev builds may migrate.
Autosave: the event log commits at the end of every tick, and a
snapshot is written on that same cadence, on `run.ended`, and on
shutdown (D-17). Resume loads the latest snapshot and replays any
events after it. There is no "load an earlier tick" API. Do not
expose snapshot ids on player routes.
`content_hash` is sha256 of the canonical bytes of every file under
`content/` that the run loaded, sorted by path. Resume refuses a
mismatch.
## 5. Content pipeline
YAML under `content/` is validated by the Pydantic models in
`content_schemas/` at startup and in CI. A broken file prevents
boot. No scenario fact is a Python or C# string literal (invariant
9); tests in §7 enforce that.
Schemas to land in M0: every model in the docs/05 §8 table, plus
`ConditionNode` (docs/04 §15) and `Tuning` (§10).
`ActionDef` follows docs/04 §5.0. Checks, effects, custom
executors, objective predicates, inference filters and anomaly
modules are **registries**:
- a module-level dict filled at import time by a decorator and
never written afterwards. This is the one allowed exception to
"nothing mutable in module globals" (§2, docs/11 §5);
- the decorators are (`@register_check("holds")`,
`@register_effect("move_item")`,
`@register_executor("assume_command")`,
`@register_predicate("holds")`, `@register_filter("keycard_owner")`,
`@register_anomaly("signal")`);
- each registry lives in the module that defines its functions;
- `runtime/content_check.py` checks every name used in content
against the registries after import (it is the one package allowed
to import both `content_schemas` and `sim`), and an unknown name
fails boot.
These registries are the only place functions are looked up by name
(docs/11 §5).
Signatures, so every entry in a registry looks the same:
```python
def check_holds(ctx: RuleContext, proposal: Proposal, spec:
CheckSpec) -> bool
def check_door_state(ctx: RuleContext, proposal: Proposal, spec:
CheckSpec, known: KnownWorld | None) -> bool
# hidden=True: `known` is the actor's KnownWorld during
enumeration, None in validate (truth)
def effect_move_item(ctx: RuleContext, proposal: Proposal, spec:
EffectSpec) -> list[StateChange]
def execute_assume_command(ctx: RuleContext, proposal: Proposal) ->
list[Event]
def predicate_holds(node: PredicateNode, ctx: EvalContext) -> bool
# epistemics/conditions.py; reads ctx.source
```
`RuleContext` is defined in docs/02 §1.4. `CheckSpec` and
`EffectSpec` are the parsed YAML entries of an `ActionDef` (`check`
or `effect` name plus its arguments, with `$name` already resolved
against the proposal's params). A check registered with
`hidden=True` takes the extra `known` parameter shown above (docs/04
§5.0). With a `KnownWorld` it uses the actor's last perceived value
and passes if there is none. With `None` it reads truth.
`RuleContext` is defined in docs/02 §1.4. `CheckSpec` and
`EffectSpec` are the parsed YAML entries of an `ActionDef` (`check`
or `effect` name plus its arguments, with `$name` already resolved
against the proposal's params). A check registered with
`hidden=True` takes the extra `known` parameter shown above (docs/04
§5.0). With a `KnownWorld` it uses the actor's last perceived value
and passes if there is none. With `None` it reads truth.
`RadioScript` entries have an id, a condition in the objective DSL,
and lines. `radio_contact` and deck card `radio_incoming` only emit
those lines (P-16).
Id rules: one pattern and the prefix list in docs/02 §1.1. Action
**definitions** keep the bare slugs from docs/04 (`plant_item`). A
performed action instance is `action:{n}` from the run counter and
is not a content id. Content load checks uniqueness and referential
integrity (an incident step's `do` names an action that exists; a
location's `adjacent` entries exist; every `chance:` key exists in
tuning).
Event and other runtime ids are deterministic: `evt:{n:06d}` from a
run counter, and `action:`, `intent:`, `claim:` and the other
runtime prefixes from per-run counters in `runtime/ids.py`.
Counters are part of the snapshot. Only committed work takes an id
(docs/02 §6), so discarded speculation never shifts them. No ULIDs
are generated inside the simulation, because those would break
replay. ULIDs are fine for `run:` and `aff:` ids at the API edge.
`python -m hidden_agenda.tools.export_schemas` writes JSON Schema
for the **API DTOs** to `schemas/v1/`. Content schemas are not the
client contract and are not codegen'd to C#.
## 6. Eval harness
`python -m hidden_agenda.tools.eval` runs headless runs and writes
`eval/report.json`. It is how models are chosen (docs/03 §9) and how
M6 decides the prototype is fun enough to keep building.
Two backends:
- `mock` — `MockProvider` returns fixture decisions. Used in CI.
Checks structure, leaks, replay, solvability.
- `live` — the real GGUF. Used on a GPU workstation. Not in the
default CI job.
### 6.1 Metrics
| Id | Target | Automated? |
|---|---|---|
| `leak_rate` | 0 entity ids in any prompt outside that actor's
`KnowledgeView` | Yes |
| `schema_repair_rate` | < 2% of live calls need the repair retry |
Yes |
| `fallback_rate` | < 0.5% of calls hit the deterministic fallback
for schema failure; timeout fallback reported separately | Yes |
| `p0_first_token_s` | p50 ≤ 2.5, p95 ≤ 4 on tier `min` | Yes, live
only |
| `commit_cap_breach_rate` | < 5% of player actions | Yes, live only
|
| `prefix_cache_hit` | Track; raise if a prompt change drops it
sharply | Yes |
| `prefix_cache_hit` | Track; raise if a prompt change drops it
sharply | Yes |
| `affordance_floor` | Every decision point has ≥ 3 affordances
whose cost or risk is non-trivial | Yes |
| `contact_gap` | No stretch of > 30 game-minutes
(`storyteller.contact_gap_min`) with zero player-perceived
NPC-originated events | Yes |
| `unprompted_agenda` | ≥ 1 NPC-initiated request, offer or threat
toward the player per run | Yes |
| `surprise_proxy` | ≥ 1 player-perceived event by game-minute 600
that the player did not cause and that changes their affordances or
a belief they hold | Proxy only |
| `solver_fair` | Validator's two evidence paths exist | Yes |
| `replay_match` | Event log hash identical on cassette replay | Yes
|
| `objective_legible` | Every ended run has each objective
`succeeded` or `failed` with the condition id that fired | Yes |
| `pace` | Game-minutes per real minute, per session (D-34); target
16–24 | Yes, from the text client and live runs |
| `colocated_fallback_rate` | < 10% of decisions by NPCs in the
player's room fall back to routine | Yes, live only |
| `secret_slip_rate` | < 2% of talker lines are cut by the streaming
secret guard (docs/03 §6.3) | Yes, live only |
| `line_decision_mismatch` | < 5% of talker turns need the "what the
player heard wins" override (docs/03 §6.3) | Yes, live only |
| `persona_break_rate` | < 2% of talker lines that mention being an
AI or model, or use a forbidden-word list in `content/prompts/
talker.yaml` | Yes, live only |
| `confabulation_rate` | Track: share of NPC `was_at` claims about
itself marked `confabulated` | Yes, live only |
`surprise_proxy` is not a claim that the run was surprising. M6 also
uses a short human rubric: one playtester note per seed, "I could
retell this" / "I could not", stored next to the report. The product
bar from docs/01 §10 is the human note plus the proxy.
### 6.2 Suites
- `eval smoke` — 1 fixed seed, mock provider, CI.
- `eval soak` — 20 seeds, mock provider, validator plus structural
metrics.
- `eval live` — 5 seeds, real model, latency and leak rate.
Required before locking a GGUF in the manifest.
- Model comparison writes one report per candidate and a diff of
`leak_rate`, `schema_repair_rate`, `p0_first_token_s`, and the
human rubric. The licence must allow commercial redistribution or
the candidate is rejected before it is timed.
Replace the tok/s planning numbers in `content/tuning.yaml` with the
measured ones from the first `eval live` on the 24 GB dev GPU and,
when available, an 8 GB card. Until an 8 GB run exists, record the
gap in the report rather than inventing a pass.
## 7. Testing
Invariant tests live in `backend/tests/invariants/`. Each maps to
one law in `AGENTS.md` §3. They stay in the tree from the milestone
that first can make them pass (docs/10).
| Law | Test | Becomes green |
|---|---|---|
| 1 LLM never writes world state | `test_llm_cannot_mutate.py` — a
proposal object is applied only via `sim.rules.execute`. Calling a
prompt builder leaves the event log unchanged. `agents/` has no
`World` parameter | M1 structure, M2 with a real gateway |
| 2 Epistemic firewall | `test_epistemic_firewall.py` — render a
prompt with a canary fact the actor does not know; the canary string
and its id are absent. import-linter contract | M2 (M0 lands the
linter) |
| 3a Client never receives truth (view) |
`test_player_view_has_no_truth.py` — play a scripted run through
`runtime.turn`; every `PlayerView` built fails if it contains
another actor's secret, a `rationale`, or `sincere`. JSON schemas
of player DTOs lack forbidden field names | M1 |
| 3b Client never receives truth (wire) |
`test_wire_has_no_truth.py` — the same run over HTTP and WS: no body
or envelope carries the canary. `GET /debrief` is 409 before
`run.ended` and contains the canary after. Dev routes 404 without
`--dev` | M5 |
| 4 Replayable | `test_replay.py` — two replays, same seed, content
hash and cassette, produce the same event-log hash, including when
the second runs in a subprocess with a different `PYTHONHASHSEED`.
Drawing from RNG stream `perception` does not change the next draw
of stream `scenario`. Discarding a speculative job does not change
later ids | M1 |
| 5 No LLM-authored facts | `test_no_llm_facts.py` — a proposal
whose effect is "create a fact" with a proposition the action schema
does not emit is rejected. Flavour text that names an entity outside
the allowed set is rejected and regenerated | M1 / M3 |
| 6 Causality | `test_event_causality.py` — every event with an
`actor` has non-empty `causes` (docs/02 §1.4), and its `intent_id`
equals the actor's intention current when the proposal was made
(`None` only if it had none) | M1 |
| 7 Latency priority | `test_gateway_priority.py` — a slow P2 does
not start while a P0 is queued; a P1 that exceeds `commit_cap`
records `fallback: timeout` and the tick still resolves with the
routine fallback | M2 |
| 8 Player uses the same pipeline | `test_player_pipeline.py` — a
player `move` and an NPC `move` both go through `validate` then
`execute`. There is no `execute_player` symbol | M1 |
| 9 Content is data | `test_content_not_hardcoded.py` — under
`hidden_agenda/`, excluding tests, the strings `ERB-7`, `Erebus`,
`Okafor`, `Quinlan`, `Vahl`, `Brandt`, `Reyes`, `Hale` do not
appear. Content YAML does | M0 skeleton, M3 strict |
Also required, beside the invariants:
- Every `sim.rules` action has a unit test for success, a failed
precondition, and perception (who learns it).
- Belief update: the formula in docs/02 §2.4 has a table test (trust
high/low, contradiction, evidence shown).
- Commitment broken but unobserved: creditor's trust does not move
until they perceive the breach.
- Perception: an actor in another room with the camera off gains no
knowledge of a `take`.
- Content: each file under `content/` validates, and a deliberately
broken fixture fails.
- Cassette miss fails loudly.
- Snapshot rebuild matches the folded event log.
- Option leak: an actor standing in the room with a hidden item it
has not found gets no option naming that item (docs/04 §5.0).
- Paused tick: quitting during a reaction window and resuming
returns the same `PendingReaction`, and the attack is not
re-rolled.
- Commitments: a `maintain` silence promise stays `open` until its
deadline, and breaks on the first tick the debtor tells.
- Token caps: every profile's `max_tokens` covers its output
schema's worst case.
- Follow-through: an NPC that walked to the room named in its
intention takes the next step without an LLM call when one option
clearly wins, and does not chase an expired intention.
- Disclosure gate: a talker prompt for a topic touching a secret in
`cover` or `evade` mode does not contain the secret's text, and does
in `reveal` mode.
- Search once: a second `search` of the same container by the same
actor for the same item uses the stored result and draws no RNG.
- Meetings: no nomination passes below `meeting.quorum`; absent
voters count as no; an attendee behind a locked door votes by
intercom; a voter with no belief scores 0 on the `clear` term.
- Plea: the disposition word follows the formula, and the recorded
`relent` decides the outcome on replay.
- Detained actors: a detained NPC can `say` and `pick_lock`, and
cannot `move` until it escapes.
- Budget bucket: a 5-minute advance at the start of a bucket can
use that bucket's full strategic cap, and a discarded speculative
call charges nothing.
- Helpless player: no aggression def is legal against an
`incapacitated` or `critical` player; a restrained player's window
offers only `call_for_help` and `plead`.
- Critical gate: a blunt `incapacitate` by an attacker who fails the
lethal gates never yields `critical`.
- Beliefs: a believed alibi lowers the contradicted `was_at` belief
and the `is_culprit_of` built on it; a caught lie costs trust
exactly once.
- Boarding: at the deadline tick a free, seated, non-guilty actor
at the airstrip departs, and one elsewhere does not.
- Resume: a run quit mid-advance and resumed produces the same
event log as an uninterrupted replay (RuntimeState round-trip).
- Cassette: two identical requests in one run replay their own
recorded responses in order.
`pytest` in CI runs the mock suite only. Live model tests are marked
`live` and excluded by default.
## 8. Packaging and model delivery
Dev: `uv sync` and `HA_TOKEN=… uv run python -m hidden_agenda.main
--port --data-dir --models-dir --content-dir`.
Ship: PyInstaller one-folder build, `hidden-agenda-backend(.exe)`,
unpacked into `StreamingAssets/backend/` by the Unity build (docs/07
§7). The llama-server binary for that OS/arch is beside it, named
in `backend/THIRD_PARTY.md` with its upstream version and licence.
Build matrices: Windows x64 (CUDA or Vulkan, pick at M5 from what 12
GB cards actually run), Linux x64, macOS arm64 (Metal).
The GGUFs are **in the installer**, next to the backend, under
`models/` (D-26). `models/manifest.json` lists each packaged file's
`model_id`, label, filename, size, sha256 and `min_vram_gb`, and no
URL. It is the only list of models; `llm/profiles.yaml` holds
sampling and context settings per profile and tier, not model names.
Boot hashes them. A mismatch does not fall back, download, or
accept a path outside the list.
The player picks one packaged file, or a remote OpenAI-compatible
endpoint (D-27), before a run. Changing the allowlist is a release.
A remote run sends the same prompts off the machine; the settings
copy says so. Public choice fields are saved in `{data_dir}/
provider.json` (owner-only, mode 0600) by `api/credentials.py`, while
the key is kept by the operating-system credential store. The key
never enters the run database, `llm_calls`, logs or a response
body. A new remote endpoint must pass one `probe` profile call
(`ProbeReply`) before it replaces the active provider.
Build: `backend/.venv/bin/python tools/packaging/build_backend.py
--llama-binary <path>` on the target OS. It runs `tools/packaging/
backend.spec` and lays out `dist/hidden-agenda-backend/` with
`content/`, `schemas/`, `models/` (the manifest and every listed
GGUF found in `--models-dir`) and `llama-server` beside the
executable. A frozen app finds those folders next to its executable
(`api.settings.app_root`) and uses the bundled `llama-server`
unless `HA_LLAMA_BINARY` says otherwise.
## 9. Dev tools
| Command | Behaviour |
|---|---|
| `python -m hidden_agenda.tools.play --seed N` | Text client.
Prints the player view, lists affordances by index, sends
`client_cmd_id`s. `say>` reads a line. This is the M2 game |
| `python -m hidden_agenda.tools.headless --seed N --script
steps.yaml` | No human. Scripted player. Used by eval and CI |
| `python -m hidden_agenda.tools.replay --run DB --cassette PATH` |
Verifies the event-log hash |
| `python -m hidden_agenda.tools.export_schemas` | Writes `schemas/
v1/` |
| `--dev` | Mounts `/v1/dev/trace` and the truth routes. Unity
`HA_DEV` calls these. Release builds do not pass `--dev`. The trace
page is static HTML that reads the dev JSON routes; it may send the
token as `?token=`, which only `/v1/dev/` paths accept |
| `--dev` | Mounts `/v1/dev/trace` and the truth routes. Unity
`HA_DEV` calls these. Release builds do not pass `--dev`. The trace
page is static HTML that reads the dev JSON routes; it may send the
token as `?token=`, which only `/v1/dev/` paths accept |
The text client prints **only** the player view. A `--god` flag
prints truth and is refused unless the process also has `--dev`.
## 10. Configuration
CLI (Unity and dev share this): `--host` (default `127.0.0.1`;
anything else is refused unless `--dev --allow-non-loopback`),
`--port`, `--parent-pid` (exit when that process is gone),
`--data-dir`, `--models-dir`, `--content-dir`, `--dev`,
`--allow-non-loopback` (ignored without `--dev`; listening address
only, not the model provider). The bearer token comes from the
`HA_TOKEN` environment variable, never from argv; the process
refuses to start without it. `--model` is accepted only with
`--dev`, for an eval candidate that is not in the allowlist.
Release builds ignore it. Context length and parallel slots for
local runs come from the detected hardware tier in `llm/
profiles.yaml`.
`content/tuning.yaml` holds **every** balance number in the design.
It is loaded into the `Tuning` model in `content_schemas/models.py`,
which has one sub-model per top-level key (`RollTuning`,
`RulesTuning`, `BeliefTuning`, …). `extra="forbid"` means a typo
fails boot. Code reads `ctx.tuning` once and passes the sub-model
down (docs/11 §7). When a doc names a key such as `rolls.search_base
(0.6)`, the number in brackets is the default below.
Full default file:
```yaml
rules:
tick_min: 5
move_min: 5
outdoor_move_min: 10
start_t: 360
deadline_t: 1080
conversation_exchange_min: 5 # D-34
critical_to_dead_min: 30
item_limit_default: 3
meeting_cooldown_min: 90
backing_expires_min: 60
recording_retention_min: 360 # D-35, counted from the
end of the reel
reel_block_min: 120
reel_warning_lead_min: 30
max_seats: 6
brownout_min: 15
pick_open_ticks: 1
pick_retry_min: 30 # a failed pick on a door
blocks the same actor's next try
alarm_cooldown_min: 30
outdoor_safe_min: 30
frostbite_impaired_min: 30
restrain_min: 120
stabilised_min: 60
boarding_walk_min: 30
help_radius_hops: 1
help_min_affinity: -0.2
help_min_will: 0.4 # empathy + affinity
toward the player
min_free_npcs: 2
lockdown_max_min: 60
incapacitate_min: { sedative: 60, blunt: 30, sidearm: 30 }
sedative_impaired_min: 30
boarding_pa_lead_min: 15
redetain_guard_min: 60
review_min_per_span: 10 # review_recording costs
this per review_span_min of tape
review_span_min: 30
eavesdrop_min: 15 # one eavesdrop activity
on an adjacent room
guard_min: 60 # how long one guard
activity lasts (I-23)
obligation_per_favour: 0.3
obligation_per_commitment: 0.15
fear_decay_per_hour: 0.05
rolls:
min_p: 0.05
max_p: 0.95
search_base: 0.6
search_per_perceptiveness: 0.3
search_per_concealment: 0.2
npc_search_penalty: 0.15
notice_base: 0.5
notice_per_perceptiveness: 0.4
notice_per_stealth: 0.15
overlooked_bonus: 0.1
npc_notice_bonus: 0.1
npc_trace_bonus: 0.15
contest_per_point: 0.1
means_bonus: { sedative: 2, blunt: 1, sidearm: 3 }
critical_chance: 0.3
pick_base: 0.5
pick_per_technical: 0.15
pick_card_bonus: 2 # the pick_lock_bonus card
(Reyes)
npc_lie_tell: 0.35
repeat_tell_factor: 0.6
false_tell_base: 0.05
false_tell_per_stress: 0.2
audit_detect_base: 0.5
audit_detect_per_technical: 0.15
storm_deadline_shift: 0.5
remote_detect_factor: 0.7
impaired_false_reading: 0.5
flee_base: 0.75
flee_guarded_penalty: 0.25
resist_bonus: 2
isolation_pick_penalty: 0.3
trace: { take: 0.2, plant_item: 0.4, hide_item: 0.3, destroy_item:
0.5, pick_lock: 0.5,
steal_from: 0.3, sabotage_power: 0.6, sabotage_radio:
0.6, jury_rig_camera: 0.3,
forge_log: 0.4 }
lethal:
max_affinity: -0.6
min_fear: 0.7
min_volatility: 0.6
min_stress: 0.8
ruthless_min_ambition: 0.8
ruthless_max_empathy: 0.3
max_deaths_per_run: 2
attack_cooldown_min: 60
belief:
assertion_weight: 0.6
evidence_bonus: 0.2
contradiction_factor: 0.2
contradicted_floor: 0.1 # knowledge that
contradicts a belief drops it to at most this
caught_lie_confidence: 0.8
corroboration_factor: 1.3
max_from_hearsay: 0.95
llm_inference_cap: 0.7
repeat_factor: 0.25
persuasion_factor: 0.1 # per persuasion point of
the speaker
gossip: { min_confidence: 0.5, min_affinity: 0.0 }
social:
max_conversation_delta: 0.15
commitment_default_min: 120
sentiment_factor: 0.05
fear_repeat_factor: 0.5
# An NPC answering blackmail or a called-in favour accepts when
its score reaches accept_threshold.
blackmail_base: 0.4 # + blackmail_fear × fear
of the blackmailer − blackmail_vindictive × vindictiveness
blackmail_fear: 0.5
blackmail_vindictive: 0.4
favour_base: 0.3 # + favour_loyalty ×
loyalty + favour_trust × trust in the creditor
favour_loyalty: 0.3
favour_trust: 0.3
accept_threshold: 0.5
disclosure: { min_trust: 0.4, lie_below_honesty: 0.5, reveal_trust:
0.8, reveal_fear: 0.7 }
player_model: { ema_alpha: 0.3, max_notes: 5 }
stress:
per_threat: 0.15
per_accusation: 0.1
per_failed_action: 0.05
per_suspect_step: 0.15
deadline_floor_per_hour: 0.15
anxious_above: 0.6
decay_per_tick: 0.01
rash_stress: 0.7
rash_volatility: 0.5
rash_risk_factor: 0.5
repeat_factor: 0.5 # each repeat of the same
stressor in an hour counts this much
salience:
base: { secret_discovered: 1.0, accused_self: 1.0, threatened:
1.0, witnessed_attack: 1.0, body_found: 1.0,
own_action_failed: 0.9, demand_received: 0.9,
ally_contradiction: 0.8, player_arrived: 0.7,
item_of_interest: 0.6, evasion: 0.4, routine: 0.1 }
relevant: 1.0
irrelevant: 0.3
about_self: 1.5
cognition:
strategic_threshold: 1.2
min_gap_min: 30
urgent_gap_min: 10
urgent_causes: [accused_self, secret_discovered, demand_received,
threatened, witnessed_attack, body_found]
followup_gap_min: 5
followup_margin: 0.25
followup_max_chain: 3
intention_ttl_min: 120
max_gap_min: 90
reflect_every_min: 60
max_situational_objectives: 2
options: { max_shown: 8, max_bindings_per_def: 12 }
utility:
completes: 1.5
full: 1.0
partial: 0.5
none: 0.1
priority: { core: 1.0, secondary: 0.5, situational: 0.7 }
camera_risk: 0.5
compliance: 0.6
vindictive_resist: 0.2
repeat_penalty: 0.3
intent_bonus: 0.3
trait_weight: 0.3
ally_compliance: 0.2
ally_affinity: 0.5 # an ally: an open
alliance, or affinity at least this (docs/02 §3)
odds: { low_below: 0.35, medium_below: 0.7 }
memory: { w_importance: 0.5, w_recency: 0.3, w_overlap: 0.2,
half_life_min: 120, max_retrieved: 8, importance_scale: 2.0,
max_kept: 40, reflect_min_memories: 3 }
prompt:
belief_words: { certain: 0.85, think: 0.6, suspect: 0.35 }
stress_words: { tense: 0.3, anxious: 0.6, desperate: 0.8 } #
below the first: "calm" (docs/03 §4.2)
stress_words: { tense: 0.3, anxious: 0.6, desperate: 0.8 } #
below the first: "calm" (docs/03 §4.2)
rel_words: # one word per dimension
(docs/03 §4.2)
trust: { trusts: 0.6, distrusts_below: 0.3 } #
between: "unsure of"
affinity: { likes: 0.3, dislikes_below: -0.3 } #
between: "neutral"
fear: { afraid_of: 0.6, wary_of: 0.3 } #
below: no word
max_beliefs: 12
talker_beliefs: 8
talker:
transcript_turns: 6
input_max_chars: 400
catchphrase_cooldown_lines: 8
patience_base: 0.6
patience_per_affinity: 0.3
patience_per_exchange: 0.05
patience_repeat: 0.15
patience_accuse: 0.15
leave_below: 0.3
avoid_min: 30
decline_cooldown_min: 30 # after the player declines
an NPC's call
stream_holdback_chars: 24 # docs/03 §6.3 secret
guard; longer than any keyword match
meeting:
assembly_min: 15
max_floor_min: 30
nominate_threshold: 0.6
nominate_guilty_threshold: 0.8
guilty_verdict_belief: 0.8
veto_trust_cost: 0.15
quorum: 4
max_nominations: 3
address_min: 5
min_adjourn_min: 15
plead:
base: 0.3
per_empathy: 0.4
per_affinity: 0.3
per_stress: 0.2
action_mod: { kill: 0.1, incapacitate: 0.0, restrain: -0.2,
detain: -0.3 }
repeat_factor: 0.5
vote: { w_belief: 0.5, w_affinity: 0.3, w_commitment: 0.4,
w_objective: 0.2, threshold: 0.35 }
storyteller:
max_hold_ticks: 2
camera_route_bonus: 1
npc_culprit_cap: 0.75
cap_lifts_t: 840
no_attack_before_t: 600
contact_gap_min: 30
gravity_term_min: 30
act_term_min: 30
npc_drift_min: 60
aircraft_call_lead_min: 30
gravity_base: 0.15
gravity_high: 0.4
gravity_max_npcs: 2
open_thread_min: 60
stagnation_min: 30
high_tension: 0.8
high_tension_min: 60
act_warning_min: 45
act_bonus: 0.3
act2_t: 600
act3_t: 900
live_goal_lead_min: 180 # deal by deadline_t −
this
boarding_meeting_lead_min: 60 # call by deadline_t −
this
s11_debt_scale: 60
s11_debt_cap: 120
s11_watched_bonus: 0.5
s11_player_bonus: 0.5
s11_urgent: 2.0
s11_followup: 1.0
tension: { threats: 0.3, hostile: 0.2, stress: 0.3, deadline: 0.2
}
tension_norm: 3
warning_valid_min: 120
s1_skip_p: 0.25
s1_holds_per_hour: 3
budget: # per 15-minute bucket of
game clock (§3.6, docs/03 §8.1)
min: { strategic: 2, exchanges: 2, reflection: 1, out_tokens: 1550
}
rec: { strategic: 3, exchanges: 2, reflection: 1, out_tokens: 2000
}
dev: { strategic: 4, exchanges: 3, reflection: 2, out_tokens: 3000
}
latency:
commit_cap_s: 4
colocated_commit_cap_s: 8 # NPCs in the player's
room (docs/03 §8.2)
p0_first_token_s: 2.5
p0_timeout_s: 20 # a player line falls back
to a stall line after this
advance_wall_cap_s: 25 # per 60 game-minutes of
one advance (docs/03 §8.5)
remote_concurrency: 4
llama_restart_backoff_s: [1, 2, 4]
llama_ready_timeout_s: 120 # GGUF load on min spec
can take a while
flavour_timeout_s: 30 # one flavour-pass call at
run start
generator: { max_rerolls: 20, relationship_noise: 0.1,
objective_redraws: 10, flavour_retries: 3,
affair_affinity: 0.6, erased_overlap_min: [10, 30],
erased_window_min: 40 }
validator: { path_strength: 1.0, min_conflicts: 3, max_single_node:
0.7, min_review_window_min: 60 }
anomaly:
synthetic_p: 0.75
synthetic_aware_p: 0.5
sense_sample_cooldown_min: 60
impaired_at_level: 2
exposure_handling_min: 5
exposure_room_min: 120
exposure_max_level: 3
exposure_volatility: 0.1
exposure_empathy: -0.1
sample_pull: 0.15
debrief:
believed_at: 0.5 # a listener's confidence
that counts a player lie as believed
manipulation_window_min: 60 # an NPC lie the player
acts on within this counts as manipulation
prose_words: [80, 240] # accepted length of a
thread's report prose (asked for 120-200)
max_thread_events: 16
min_thread_events: 3
max_overlap: 0.3
min_threads: 3
max_threads: 6
score: { betrayal: 2.0, false_belief: 1.5, agent_action: 1.0,
player_unaware: 1.5,
objective_changed: 1.0, length_penalty: 0.5, length_free:
12 }
locked: # the locked decisions;
named `locked`, not `flags`, so `flags.*` always means World.flags.
# Nested so each group is
a sub-model: locked.player.name_mode etc.
player: { name_mode: player_named, objective_choice: dealt }
# D-16
persistence: { save_mode: continue_only, snapshot_every_min: 5 }
# D-17
violence: { ceiling: gated_rare }
# D-18
moderation: { mode: in_character, classifier: rules }
# D-19; classifier: rules | rules_and_model
cast: { max_npcs: 6, hard_max_npcs: 10 }
# D-20
meta: { cross_run_memory: false }
# D-21
social: { player_romance: attachment_only }
# D-24
# Packaged model ids live in models/manifest.json (D-26). The
selected provider is per run (D-27).
```
A locked default is not permission to skip the setting. Read it
through `Tuning`. The `locked` values are fixed by D-16–D-35. The
other numbers are balance, tuned in M6 with the metric that moved
recorded in the commit.
Process settings are separate, in `Settings` (pydantic-settings):
port, token, data, models and content dirs, `dev`,
`allow_non_loopback`, log level. The Unity client keeps its own
numbers (timeouts, playback pacing, frame caps) in a `ClientConfig`
ScriptableObject (docs/11 §12).
The flags (D-16–D-35) are locked. Changing one means a new entry in
`docs/00_decisions.md` in the same change.
