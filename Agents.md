# AGENTS.md — Hidden Agenda (working title)

This file is the entry point for any coding agent working on this repository. Read it fully before writing code, then read the design doc(s) relevant to your task. When this file and a design doc disagree, **the decision log (`docs/00_decisions.md`) wins**, then the specific design doc, then this file. If something is unspecified, do not invent game rules — add an entry to the Open Questions section of `docs/00_decisions.md` and implement the smallest reasonable placeholder behind a clearly named config flag.

---

## 1. What we are building

An LLM-native social simulation game. The player is the **Communications & Systems Officer** on **Erebus Deep Field Station**, an isolated Antarctic research station in a retro-futurist alternate 1980s. Six autonomous NPCs, each with their own secrets, objectives, beliefs and intentions, scheme, lie, ally and betray one another while the player investigates a central incident (a missing research sample) and pursues their own hidden objective. One randomly selected uncanny element (a possible synthetic crew member, an anomalous sample, or a signal from outside) is woven into each run's hidden truth.

The story is not authored. It emerges from agents acting inside a rules-based simulation. NPC choices come from a sampled LLM and the player's choices are their own, so no two runs play out the same, even with the same seed. A run lasts **30–45 real minutes** (one in-game day, 06:00 → 18:00 deadline when the relief aircraft lands) and ends with a **classified debrief** revealing everything the player did not see.

The player experiences the station through a **diegetic control room** (CRT camera feeds, terminals, intercom, logs) plus **fixed-camera cinematic scenes** they visit in person. Time only advances when the player acts (**action-costed clock**).

## 2. Architecture in one paragraph

A **Unity 6 (URP, C#) client** handles presentation only. A **Python 3.12 backend** (FastAPI + Pydantic v2 + asyncio + SQLAlchemy/SQLite) is the **authoritative simulation**. The backend runs as a **local sidecar process** launched by the client and talks to it over **HTTP (commands) + WebSocket (event stream)** on `127.0.0.1`. NPC cognition goes through one provider interface: a **packaged local GGUF via `llama-server`**, or an **OpenAI-compatible API the player pays for**. Target player hardware for the local path is **12 GB VRAM minimum / 16 GB recommended**. The dev rig is a single 24 GB GPU.

```
┌──────────── Unity client (C#) ────────────┐      ┌────────────── Python backend ───────────────┐
│ Control room · Scenes · Conversation UI    │ HTTP │ api/  → commands, queries                    │
│ Feed renderer · Dossiers · Debrief viewer  │◄────►│ sim/  → world truth, rules, ticks, events    │
│ PlayerView mirror (never sees truth)       │  WS  │ epistemics/ → knowledge, beliefs, claims     │
│ BackendProcess launcher                    │      │ agents/ → NPC cognition (LLM + rules)        │
└────────────────────────────────────────────┘      │ scenario/ → generator, anomaly modules       │
                                                    │ director/ · debrief/ · llm/ gateway          │
                                                    │ persistence/ → SQLite event log + snapshots  │
                                                    └──────────────┬───────────────────────────────┘
                                                                   │ OpenAI-compatible chat + JSON schema
                                                    ┌──────────────┴──────────────┐
                                                    │ llama-server (packaged GGUF) │
                                                    │ or the player's provider     │
                                                    └──────────────────────────────┘
```

## 3. Non-negotiable invariants

These are architectural laws. Code review (human or agent) must reject changes that violate them. Each has an associated automated test (see `docs/09_backend_architecture.md` §7).

1. **The LLM never writes world state.** LLM outputs are *proposals* (structured JSON). Only `sim/rules` validators and executors mutate state, and only by appending `Event`s to the event log.
2. **Epistemic firewall.** An NPC's prompt is built exclusively from that NPC's `KnowledgeView` (its knowledge, beliefs, memories, its own secrets). Prompt builders receive a `KnowledgeView`, never a `World`. The type system enforces this: `agents/` must not import anything from `hidden_agenda.sim` (enforced by an import-linter contract; shared types come from `core`).
3. **The client never receives truth during a run.** The API serves the player's `PlayerView` only. Truth is exposed only by `/debrief` after `run.ended`.
4. **Replayable, not predictable.** Live runs are meant to vary: the LLM samples at temperature > 0 and the player does what they like. What must hold is that **a run that already happened can be replayed exactly**:
   - the rules code adds no hidden randomness of its own; dice rolls use the seeded named RNG streams;
   - every LLM response and every player command is recorded.

   Seed + player commands + recorded LLM responses reproduce the same event log. This is for debugging, tests and the debrief, not a gameplay feature.
5. **Facts come from the scenario or from executed events, nothing else.** No LLM may introduce a new world fact during play. LLMs may introduce *claims* (things characters say or believe), which may be false.
6. **Every event records its cause.** `Event.causes` (event IDs) and, for an agent-originated event, `Event.intent_id` (the private intention current at the time) are required. The debrief and debugging depend on this.
7. **Player-facing latency beats background cognition.** The LLM gateway's priority queue always serves player-conversation requests first. Background cognition must degrade gracefully (rule-based fallback) and never block the player for more than the configured cap (default 4 s).
8. **The player is just another actor.** The player's actions go through the same `propose → validate → execute` pipeline as NPCs. This keeps multiplayer possible later.
9. **Content is data.** Characters, roles, secrets, objectives, locations, items, actions and anomaly modules live in YAML under `content/`, validated by Pydantic schemas. No scenario facts are hardcoded in Python or C#.

## 4. Repository layout

```
hidden-agenda/
├── AGENTS.md                  ← you are here
├── docs/                      ← design docs (source of truth for behaviour)
├── content/                   ← YAML game data (file list: docs/05 §8)
│   ├── tuning.yaml            ← every balance number (docs/09 §10)
│   ├── predicates.yaml  inference_rules.yaml
│   ├── characters/
│   ├── roles/  secrets/  objectives/
│   ├── actions/               ← primitive action definitions (the only tools)
│   ├── prompts/               ← prompt text per LLM profile (docs/03 §9.1)
│   ├── storyteller/           ← opportunity cards, act targets, situational templates
│   ├── scenarios/erebus/      ← locations, items, incident templates, event deck, radio
│   └── anomalies/             ← synthetic/, sample/, signal/
├── backend/
│   ├── pyproject.toml         ← uv-managed; ruff, mypy --strict, pytest
│   └── hidden_agenda/
│       ├── core/              ← ids, IdSet, value types shared across the firewall (docs/09 §1)
│       ├── api/               ← FastAPI app, routes, websocket hub, DTOs
│       ├── sim/               ← models, apply, tick (step functions), clock, perception, rolls, rules/
│       ├── epistemics/        ← models (KnowledgeView), claims, knowledge, beliefs, inference, conditions (the one ConditionNode evaluator)
│       ├── social/            ← relationships, commitments, conversations, gossip
│       ├── agents/            ← runtime, options, prompts, decisions, memory, reactive, routine, player_model
│       ├── runtime/           ← RunContext, turn (owns the tick loop), views (builds KnowledgeView), ids
│       ├── objectives/        ← objective resolution, the truth source for conditions
│       ├── scenario/          ← generator, validator (solvability), anomaly module interface
│       ├── director/          ← pacing metrics, event deck
│       ├── debrief/           ← thread extraction, report rendering
│       ├── llm/               ← gateway, providers (llama_cpp, openai_compatible), schemas, cassette, budget
│       ├── persistence/       ← SQLAlchemy tables, event store, snapshots
│       ├── content_schemas/   ← Pydantic models for every content file, loader
│       ├── tools/             ← CLI: text client, headless runner, eval harness
│       └── main.py
│   └── tests/                 ← sibling of hidden_agenda/, not inside it
├── client/                    ← Unity project (see docs/07)
│   └── Assets/HiddenAgenda/...
├── schemas/                   ← generated JSON Schema from Pydantic DTOs (committed)
└── tools/                     ← codegen (JSON Schema → C#), packaging (the allowlisted GGUFs ship in the build)
```

## 5. Doc index

| Doc | Read when you are working on |
|---|---|
| `docs/00_decisions.md` | Anything. Locked decisions + open questions. |
| `docs/01_game_design.md` | Player experience, verbs, time costs, the loop, end conditions |
| `docs/02_simulation_model.md` | World truth, epistemics (truth/knowledge/belief/intent/assertion), relationships, perception, ticks |
| `docs/03_agent_runtime.md` | NPC cognition, prompts, memory, LLM budget, small-model strategy |
| `docs/04_actions_and_plans.md` | The board-game rules: abilities, primitives and what they write, suspicion, meetings, leverage, resolution order, objectives |
| `docs/05_scenario_erebus.md` | The prototype scenario, cast, role pools, anomaly modules, generator |
| `docs/06_director_and_debrief.md` | The Storyteller (player-first pacing and NPC handicaps), event deck, the post-game debrief |
| `docs/07_unity_client.md` | Unity architecture, control room, feeds, scenes, visual pipeline |
| `docs/08_api_protocol.md` | HTTP + WebSocket contract, DTOs, versioning |
| `docs/09_backend_architecture.md` | Python stack, LLM gateway, persistence, packaging, testing & evals |
| `docs/10_roadmap.md` | Milestones, order of work, acceptance criteria |
| `docs/11_code_standards.md` | Any code. Typing, layout, config, docstrings, nesting, tests, ruff config |

## 6. Build order (summary — details in docs/10)

1. **M0 Contracts**: repo skeleton, content schemas, DTOs, codegen pipeline, CI.
2. **M1 Headless simulation, no LLM**: world, clock, actions, perception, epistemics, scripted agents. Fully testable.
3. **M2 LLM cognition + text client**: llama.cpp gateway, NPC cognition loop, player conversations in a terminal UI. **Prove it is fun in text before investing in Unity integration.**
4. **M3 Scenario generator + anomalies + debrief (text)**.
5. **M4 Unity aesthetic slice** (can start in parallel with M1 using fake data): control room, CRT feeds, Lab B scene, conversation UI.
6. **M5 Integration**: Unity ↔ backend, sidecar launcher, packaged model verified at boot.
7. **M6 Tuning & evals**: surprise metrics, leak detection, latency budget on 12 GB hardware.

## 7. Coding conventions

**Full rules: `docs/11_code_standards.md` (binding, CI-enforced).** The short version:

**Python**: 3.12, `uv`, `ruff` (format + lint, config in docs/11 §2), `mypy --strict` on the whole package.
- Every structured value is a Pydantic v2 model in the package's `models.py`. No dataclasses, `TypedDict` or `dict[str, Any]`.
- Imports go at the top of the file only.
- `_name` is private to its module. If another module imports it, drop the underscore.
- At most 3 nested blocks per function. A call chain from an entry point is at most 5 levels deep.
- No single-use 1–3 line helpers and no forwarding wrappers.
- Every tunable number is in `content/tuning.yaml`. It is read once into `RunContext`, and functions receive the sub-model they need as a parameter.
- Google-style docstrings, short and plain.
- Tests run real code and assert on results.
- Rules are pure functions (`validate(ctx: RuleContext, proposal) -> ValidationResult`, `execute(ctx, proposal) -> list[Event]`). The only state mutation is `apply_event` (docs/02 §1.4).
- No mutable global state, except the import-time registries (docs/09 §5). Async only in api, llm, persistence and `runtime/`.

**C#**: Unity 6 LTS, URP, assembly definitions per module (`HA.Core`, `HA.Net`, `HA.UI`, `HA.Presentation`, `HA.Audio`, `HA.Editor`). DTOs are **generated** from `schemas/` — never hand-edit `HA.Core/Generated/`. No gameplay rules in C#. The client may *preview* (e.g., show an action's time cost from the affordance list) but never *decide*.

**IDs**: stable string slugs with type prefixes: `char:okafor`, `loc:lab_b`, `item:sample_erb7`, `evt:000123`, `claim:…`, `obj:…`, `secret:…`. Game time is integer **minutes since 00:00 Day 1**.

**Tests**: every rule has unit tests; every content file is schema-validated in CI; LLM-dependent tests use the cassette or the `MockProvider`.

## 8. Definition of done (any task)

- Behaviour matches the relevant doc; if you deviated, the doc is updated in the same change.
- Tests added/updated and passing; invariants test suite green. Tests assert behaviour (docs/11 §11).
- ruff, mypy `--strict` and import-linter pass. The docs/11 §13 checklist holds.
- No new hardcoded content; new content has schema validation.
- New LLM prompts have a JSON schema for output, a token budget, a fallback, and at least one cassette-backed test.
- Logs/traces: new event types appear in the debrief/trace viewer with readable summaries.

## 9. Things agents commonly get wrong here (read twice)

- Putting `World` into a prompt builder "just to look something up". Don't. Add the needed info to `KnowledgeView` via perception/communication rules instead.
- Letting the LLM free-write actions. NPCs choose from **enumerated, pre-validated primitives** (docs/03 §4, docs/04). Free text is dialogue, a private intention, or an action's `text_param`. An intention is not executed.
- Generating NPC↔NPC dialogue prose eagerly. Conversations resolve as structured exchanges; prose is rendered **lazily** only if the player can hear it (live audio or recording) or for the debrief.
- Giving the Storyteller powers beyond docs/06 §A2. It may tilt NPCs toward the player's drama (hold an action for the player to see, cap NPC competence, deal a pre-generated opportunity card). It may not write facts, write beliefs directly, teleport characters, or show the player a false system screen.
- Making NPC meeting votes an LLM call per character. Votes are a deterministic formula unless that NPC's intention names the nominee or nominator (docs/04 §7.2).
- Blocking the Unity main thread on network calls. All network I/O is async with main-thread dispatch.
- Mutating `World` inside an executor. Executors return events that carry typed `StateChange`s. Only `apply_event` changes state (docs/02 §1.4).
- Inventing a number in code. Every probability, threshold and duration is in `content/tuning.yaml` (docs/09 §10).
- Listing options from truth. `legal_actions` binds params from the actor's `KnownWorld`, so an NPC is never offered "take the item you have not found" (docs/04 §5.0). `validate` then checks truth.
- Breaking replay by accident: iterating a `set` or `dict` in hash order, or giving a speculative job an id before it is committed. Use `IdSet` and sorted iteration; ids come from `runtime.ids` only (docs/02 §1.1, §6).
- Putting a secret's text into the talker prompt. The disclosure gate (docs/03 §6.1) decides per secret; the talker sees the cover story or a "keep this private" note unless the mode is reveal.
- Adding an actor or relationship attribute that nothing reads. Every stored field needs a rule or a prompt section that uses it (D-39, docs/02 trait table). Prefer computing a value (obligation, the player record) over storing a second copy.
- Parsing condition strings. Objective conditions and action preconditions are structured YAML nodes (docs/04 §5.0, §15).