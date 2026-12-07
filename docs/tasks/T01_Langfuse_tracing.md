# T01 — Agent tracing with Langfuse

**Status:** implementation complete; live Langfuse verification remains a manual
check that requires a Langfuse instance and credentials.

**Area:** llm, runtime, api, tools · **Depends on:** nothing (see the note on attributing calls to runs below) · **Size:** L · **Needs:** the MockProvider for all automated work; a Langfuse instance (self-hosted or cloud) for the manual check only. No GPU.

## Goal

Make every decision in a run inspectable after the fact. Send a detailed trace of each run to Langfuse, so a developer can open one player action and see, in order, every NPC's thinking, every exact input sent to every model call, every action the rules validated and executed, every hook that fired, and why each fallback happened.

This is a developer and evaluation tool. It is off by default, it never ships enabled to players, and it must not change what the simulation does.

## Why this is non-trivial here

- Most of the "agent" behaviour is not in the model call. An NPC turn is: build a `KnowledgeView`, build the option list, call the strategist, map the choice to a proposal, validate it, execute it, commit events, run perception and inference. A trace that only shows model calls would miss most of why something happened.
- Prompts are built from private knowledge, so a trace of them contains secrets. That is fine for a developer on their own machine, and unacceptable anywhere else. The privacy rules below are part of the requirements.
- Replay must stay exact (`Agents.md` invariant 4). Tracing is observation only.

## Trace structure

One Langfuse **session** per run (`session_id` = the run id). Within it, one **trace** per unit of player-visible work:

| Trace | Starts at | Name |
|---|---|---|
| Player action | `runtime/turn.py::advance` called for a player command | `advance:<action def id>` |
| Player conversation line | the NPC reply path (`runtime/conversation.py::npc_reply` and its caller in `api/session.py`) | `talk:<actor id>` |
| Run generation | `scenario` generation for `POST /runs` | `generate` |
| Debrief | thread prose and debrief rendering | `debrief` |

Speculative (P2) calls start before the game knows it needs them. Give each its own short trace (or a root span) named `speculative:<actor id>`, and when the result is used in a later tick, add a **link** from that tick's span to it, with an attribute saying it was used. Never make a speculative call the child of a tick that did not ask for it.

Inside a trace, spans nest like this. The mapping to Langfuse observation types is the intent; check the installed SDK version supports each type, and if one does not, use a plain span with the attribute `ha.kind` set to the type name.

| What | Span name | Langfuse type | Key attributes |
|---|---|---|---|
| One game tick | `tick:<t>` | span | tick id, game time, which actors think, proposals in |
| An NPC's turn | `npc:<actor id>` | agent | intention in force, salience, whether cognition was due, which path was taken (strategist, speculative, follow-through, routine, reactive) |
| Building what the NPC knows | `view.build` | retriever | counts and ids of facts, beliefs, claims and memories in the `KnowledgeView`; nothing from `World` |
| Building the option list | `options.build` | retriever | every option shown with its id, score and why it was included or pinned; options legal but not shown |
| A model call | `llm:<profile>` | generation | see "What a model call records" |
| A repair retry | child `llm:<profile>:repair` | generation | the validation error that triggered it |
| Mapping the answer to an action | `decision.map` | span | chosen option, intention update, params, `text_param`, claims attached |
| A rule-based fallback | `fallback:<kind>` | span | reason (`timeout`, `schema`, `provider_error`, `budget`, `advance_cap`, or "none chosen") and what was chosen instead |
| A primitive action | `action:<def id>` | tool | actor, params, `ValidationResult` (ok, reasons), source (chosen, queued, fulfilment, player), the events it produced |
| Events committed | `events.commit` | event | event ids, `causes`, `intent_id` |
| Perception and beliefs | `perceive`, `minds_step`, `social_step` | span | who perceived what, claims recorded, beliefs changed, inference rules fired (rule id, premises) |
| Reactive rules, deck cards, Storyteller powers | `hook:<name>` | span | the rule or power id, the condition result, what it did, and **if the Storyteller held, delayed or dealt something, which power** |
| Moderation, disclosure gate, secret-keyword guard, `check` callbacks | `guard:<name>` | guardrail | decision (pass, block, conceal, reveal, cut), the reason, which secret ids were considered, never the blocked text |
| Objectives and end check | `objectives_step`, `end_check` | evaluator | objective ids whose status changed, decisive result, end reason |
| An NPC↔NPC exchange | `exchange:<a>-<b>` | chain | the structured exchange, the model calls inside it |

## What a model call records

Every `Gateway.call` becomes one `generation`, with these fields. This is the core of the card.

**Input (exactly what the provider received, after rendering):**
- The full `messages` list, with each section of the prompt (`[PERSONA]`, world, beliefs, options and so on) kept separate and labelled so it can be read, not one long string. Use the section headers `agents/prompts.py` already writes.
- The output JSON Schema name and the schema itself (or its hash plus the name, if the schema is large).
- The sampling settings (temperature, top-p, seed, max tokens) and the model id.

**Routing and cost:**
- Profile, priority (P0–P3), budget bucket, hardware tier, actor, game time `t`, whether the call was speculative.
- Provider kind (local or remote), llama-server slot (`id_slot`) and whether `cache_prompt` was on.
- Time waiting in the queue, time to first token, total latency, tokens in and out, and (for the remote provider) cost if the provider reports it.
- Replay information: the request hash and occurrence number, and whether the answer came from the cassette or a live model.

**Output and outcome:**
- The raw text, the parsed value, and the result of the semantic `check`.
- Whether a repair retry happened and why. Each attempt is its own generation under the call, so both prompts and both answers are visible.
- The fallback reason if the call ended in a fallback, and the budget state before and after.

**Everything the prompt depended on that is not in the text:** the id of the `KnowledgeView` snapshot (so a reader can see which facts the actor knew) and the option ids shown.

## Privacy, security and safety rules (must hold)

1. **Off by default.** Tracing runs only when `HA_TRACING=langfuse` is set. The Langfuse keys and host come from environment variables (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`), never from argv, never from the run database, never from `llm_calls`, never logged. If tracing is requested and the keys are missing, log one clear warning and run without tracing.
2. **Never trace secrets of the player's machine.** No API key, no `Authorization` header, no `HA_TOKEN`, no `HA_REMOTE_KEY`, no contents of `provider.json`. Redact by construction (the tracer never receives them) and add a test.
3. **Hard-blocked player text is never traced.** When moderation hard-blocks a line, record only that it was blocked and the category, as the logs already do.
4. **Traces are as sensitive as the debrief.** NPC prompts contain secrets and the culprit's plan. The default host is the developer's own local Langfuse. Do not send traces to a hosted service unless the developer chose that. The packaged player build must not enable tracing (ignore `HA_TRACING` there, as the client ignores `HA_BACKEND_URL` in release builds) and must not bundle the Langfuse dependency.
5. **Nothing goes to the client.** No trace id, no span, no trace URL in any `/v1/` response or WebSocket message. A developer-only route (404 without `--dev`) may return the trace URL for a run.
6. **No effect on the game.** Tracing must not:
  - draw from any random stream or take an id from `runtime/ids.py` (Langfuse and OpenTelemetry make their own ids; do not store them in an `Event`, `CallRecord` or the world);
  - change the request hash, the cassette, the event log or the golden hash;
  - block, await the network, or raise. Export happens on a background thread with a bounded queue that drops spans when full; a failing or unreachable Langfuse must never slow or break a tick, a player line or a save.
7. **Flush on shutdown** with a short timeout (at most 2 s), both on the normal exit and on `POST /v1/system/shutdown`.

## Design constraints from the code standards

- Put tracing behind one small interface in a new package `hidden_agenda/telemetry/` (a `Tracer` with a no-op `NullTracer` default, like `NullVoiceProvider`). Pass the tracer in through `RunContext` and the gateway. Do not use a module-level global tracer: "no mutable global state".
- **Instrument at the edges, not inside pure functions.** `sim/rules` validators and executors are pure; do not add tracing calls inside them. Wrap them from `runtime/turn.py` (`run_proposal`, `run_instant`) and report the result. `agents/` and `director/` must still not import `hidden_agenda.sim`; if they need to report something, they return it and `runtime/` traces it. Add an import-linter contract so `telemetry/` imports only `core` and the standard library, and so `sim/`, `epistemics/` and `agents/` do not import `telemetry`.
- **The Langfuse package is an optional dependency**, in a `tracing` extra in `pyproject.toml`, not a core one. Only one module (`telemetry/langfuse_tracer.py`) may import it, and the factory that picks the tracer must not import it unless `HA_TRACING=langfuse`. The "imports at the top of the file" rule needs one documented exception for this; add the ruff per-file ignore and write the exception in `docs/00_decisions.md` as an Open question for the owner to confirm. If you can satisfy the rule another way (for example by always installing the package but never importing it when tracing is off), say so and pick that.
- Every new setting goes in `content/tuning.yaml` with a field in a `*Tuning` model: the export queue size, the flush timeout, the maximum recorded length of one prompt section (if truncation is needed, record that it was truncated and the full length), and which spans are recorded at full detail.
- **Attributing a call to a run.** Do not take the run from the gateway or the cassette. As finding API-1 in the repo sweep notes, one `Gateway` and one `Cassette` are shared by every run in a process. Carry the run id explicitly in the request context passed to the tracer, so two runs in one process produce two sessions.
- Context propagation with `asyncio`: spans must stay correctly parented when work runs in tasks (`asyncio.gather` in cognition, background exchange and prose tasks, streaming). Test it.

## Read first

- `docs/09_backend_architecture.md` §3 (the gateway, priorities, repair, cassette and hashes) and §6 (evals).
- `backend/hidden_agenda/llm/gateway.py`: `Gateway.call`, `attempts`, `complete`, `record`, and `llm/models.py` (`LlmRequest`, `CallRecord`, `CallState`).
- `backend/hidden_agenda/runtime/turn.py`: `advance`, `step_tick`, `resolve_tick`, `run_proposal`, `minds_step`, `social_step`, `objectives_step`.
- `backend/hidden_agenda/runtime/cognition.py`: `prepare_cognition`, `plan_tick`, `ask_strategist`, `speculate`, `decision_outcome`, `fallback_proposal`.
- `backend/hidden_agenda/runtime/conversation.py`, `runtime/exchange.py`, `runtime/storyteller.py`, `agents/talker.py` (the disclosure gate), `llm/moderation.py`.
- `backend/hidden_agenda/api/session.py` (where commands and conversation lines enter) and `api/app.py` (startup, shutdown).
- Langfuse's current Python SDK documentation for traces, sessions, observation types, links and flushing. The SDK changes between major versions, so read the docs for the version you install and record it in `pyproject.toml`.

## Files to touch

- New: `backend/hidden_agenda/telemetry/` (`models.py` for the span and attribute types, `tracer.py` with `Tracer` and `NullTracer`, `langfuse_tracer.py`, `factory.py`).
- `llm/gateway.py` (instrument calls, attempts and repairs), `runtime/turn.py`, `runtime/cognition.py`, `runtime/conversation.py`, `runtime/exchange.py`, `runtime/storyteller.py`, `runtime/context.py` or wherever `RunContext` is built.
- `api/app.py` and `api/routes/system.py` (build the tracer, flush on shutdown), a dev-only route for the trace URL.
- `content/tuning.yaml` and `content_schemas/models.py` (new tuning keys), `pyproject.toml` (extra and import-linter contracts), `tools/packaging/` (exclude the package and ignore the env var in the build).
- `tools/evals.py`: when tracing is on, tag each eval run's session with the seed and attach the leak, repair and fallback metrics as Langfuse scores.
- Docs: `docs/09_backend_architecture.md` (new section on observability), `README.md` (how to turn it on), `docs/00_decisions.md` (the Open question above).
- New: `tools/observability/README.md` explaining how to run Langfuse locally, pointing at Langfuse's own self-hosting guide. Do not copy secrets or keys into the repo.

## Steps

1. Define the `Tracer` interface and the `NullTracer`. Thread the tracer through `RunContext` and the gateway without changing any behaviour. Run the golden test to confirm nothing moved.
2. Build `LangfuseTracer` on the SDK, with the bounded background export and the flush on shutdown. Build the factory and the environment handling.
3. Instrument the gateway first: one generation per attempt, with the full input, routing, timing and outcome fields above. This alone gives the most useful view.
4. Instrument the tick: trace per player action, then spans for the tick steps, then the per-NPC `agent` spans with the view, options, decision and fallback spans.
5. Instrument the rule path (`action:<id>` with the validation result and produced events), the guards (moderation, disclosure gate, keyword guard, semantic checks), and the hooks (reactive rules, inference rules, deck cards, Storyteller powers).
6. Instrument conversation lines, exchanges, generation and the debrief, then the speculative links.
7. Add the privacy tests, the replay-equality tests and the failure-mode tests below.
8. Wire the eval harness scores.
9. Write the docs.

## Tests to add

Use a fake tracer that records spans in memory (no network, no Langfuse server in CI), plus the `MockProvider`.

- **Structure:** play a scripted run through `advance`. Assert the tree for one tick: a trace per action, `tick` → `npc` → `view.build`, `options.build`, `llm:strategist` → `decision.map` → `action:<id>` → `events.commit`.
- **Model-call detail:** for one strategist call, the recorded input equals `LlmRequest.messages` exactly; the schema name, sampling, priority, budget bucket, request hash and occurrence are present; tokens and latency are recorded. A call forced to fail schema validation shows a parent generation with a repair child and the validation error. A timeout shows the fallback reason.
- **Hooks:** a run in which a Storyteller hold, a reactive rule and an inference rule fire shows a `hook:` span for each with the rule id.
- **Speculation:** a speculative call used in a later tick is linked to that tick and marked as used; an unused one is marked unused.
- **Run attribution:** two runs driven in one process give two sessions, and no span from run A appears in run B (the API-1 case).
- **Privacy:** across a whole mock run with remote-provider settings and an API key and token set to canary values, no recorded span attribute contains the canary key or token. A hard-blocked player line produces a `guard` span with the category and no trace of the blocked text anywhere.
- **No effect on the game:** the golden hash and the event log are identical with tracing off, with the fake tracer on, and with a tracer that raises on every call. A tracer that blocks for 5 s on export does not slow a tick (the exporter queue absorbs it and drops).
- **Replay:** replaying the cassette with tracing on gives the same event log and the same request hashes.
- **Gating:** with `HA_TRACING` unset, no Langfuse module is imported (assert on `sys.modules`). With it set but keys missing, one warning is logged and the run proceeds.
- **Architecture:** the import-linter contracts for `telemetry/` pass, and the existing invariant tests (`test_invariants.py`, `test_import_contracts.py`, `test_content_not_hardcoded.py`) still pass.
- **Client:** no `/v1/` response or WebSocket message contains a trace id (extend the wire test if it exists by then).

## Done when

```
cd backend
.venv/bin/python -m pytest -q
.venv/bin/python -m mypy hidden_agenda
.venv/bin/python -m ruff check . && .venv/bin/python -m ruff format --check .
.venv/bin/lint-imports
.venv/bin/python -m hidden_agenda.tools.export_schemas --check
```

All pass, and in addition this manual check against a running Langfuse (local or cloud) with the MockProvider:

1. Set `HA_TRACING=langfuse` and the three Langfuse variables, start the server, create a run and play five actions including one conversation line.
2. In Langfuse, the run appears as one session with one trace per action and per conversation line.
3. Open one action's trace: you can follow it from the player's command, through each NPC's turn and every model call (with the full prompt sections visible), to the rule that validated and executed each action and the events committed, in the right order and nesting.
4. A forced bad-JSON answer and a forced timeout each show the repair attempt or the fallback reason.
5. Stopping the Langfuse server mid-run does not slow or break the game.
6. With `HA_TRACING` unset the run behaves exactly as before and the Langfuse package is not imported.
7. Search the Langfuse data for your API key and `HA_TOKEN`: neither appears.

## Notes for the implementer

- If a requirement cannot be met without inventing a game rule or changing a documented invariant, do not do it silently. Add a row to "Open questions" in `docs/00_decisions.md`, implement the smallest safe version, and say so in your summary.
- Keep span attribute names consistent and prefixed `ha.` (for example `ha.actor`, `ha.tick`, `ha.priority`) so a developer can filter on them in Langfuse.
- Truncation, if any, must be explicit: record the full length and a `truncated` flag. Never silently cut a prompt, because the point of the card is to see exactly what the model saw.


