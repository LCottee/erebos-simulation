# Task cards for finishing the prototype

Each file in this folder describes work that remains. Work on **one card at a time**. Read its current status first, then its requirements and "Read first" files. Existing code may be a partial implementation; do not redo completed work.

## How to work a card

1. Read the card fully. Check its "Depends on" line: outstanding prerequisites must be done first; completed prerequisites no longer have cards.
2. Read the "Read first" files. Line ranges and section numbers are given so you can skip the rest.
3. Make the remaining changes, using the listed files as a starting point. Update directly related files and documentation when needed.
4. Add the tests listed under "Tests to add".
5. Run the "Done when" commands. All of them must pass before you stop.
6. If the card is unclear or a doc contradicts it, do not invent a game rule. Add a row to "Open questions" in `docs/00_decisions.md`, implement the smallest placeholder, and say so in your summary.

Backend commands run from `backend/` with the virtualenv:

```
cd backend
.venv/bin/python -m pytest -q          # every test
.venv/bin/python -m mypy hidden_agenda # strict type check
```

If `.venv` is missing: `python3 -m venv .venv && .venv/bin/pip install -e . pytest mypy httpx types-PyYAML pyflakes`.
On Windows, use `.venv\Scripts\python.exe` instead of `.venv/bin/python`.

## Rules every card must follow

These come from `AGENTS.md` and `docs/11_code_standards.md`. Code review rejects changes that break them.

- **The LLM never writes world state.** Only rule executors and effects change state, and only by returning `StateChange`s inside `Event`s. `sim/apply.py::apply_event` is the only function that mutates `World`.
- **Epistemic firewall.** Nothing under `hidden_agenda/agents/` or `hidden_agenda/director/` may import `hidden_agenda.sim`. Prompt builders receive a `KnowledgeView`, never a `World`. `tests/test_import_contracts.py` enforces this.
- **The client never receives truth during a run.** Player routes return `PlayerView` slices only.
- **Replay must be exact.** Never iterate a `set` or `dict` in hash order where it affects output; sort first. Random draws use the seeded streams in `ctx.rolls` (see `sim/rolls.py`). Ids come from `runtime/ids.py`.
- **Content is data.** No content ids (`char:hale`, `loc:lab_b`, ...) in Python. `tests/test_content_not_hardcoded.py` fails if you add one. New content goes in YAML under `content/` with a Pydantic schema in `content_schemas/models.py`.
- **Every number is in `content/tuning.yaml`.** Add a key there and a field in the matching `*Tuning` model; `docs/09_backend_architecture.md` §10 points at that file rather than copying it.
- Every structured value is a Pydantic v2 model in the package's `models.py`. No dataclasses, `TypedDict` or `dict[str, Any]`.
- Imports at the top of the file only. At most 3 nested blocks per function. No one-use 1–3 line helpers.
- Google-style docstrings, short and plain. Comments only for constraints the code cannot show.
- Tests run real code and assert on results. Use `tests/builders.py` (`content()`, `WorldBuilder`, `proposal()`), and `MockProvider` (`llm/providers/mock.py`) for anything that calls a model.
- If you add a DTO field under `api/dto/`, regenerate schemas: `.venv/bin/python -m hidden_agenda.tools.export_schemas`.

## Where things live (short map)

| Package | What it holds |
|---|---|
| `core/` | ids, `Proposal`, `ActionParams`, `KnownWorld`, `Intention`, `Commitment` |
| `sim/` | `World` (`sim/models.py`), `apply_event`, perception, rolls, `sim/rules/` (checks, effects, executors, legal options, validate) |
| `epistemics/` | facts, claims, beliefs, inference, `KnowledgeView` |
| `agents/` | option scoring, prompts, talker, routine and reactive fallbacks |
| `runtime/` | `RunContext`, `turn.py` (the tick loop), `cognition.py`, `conversation.py`, `player.py`, `start.py` |
| `scenario/` | generator, validator, anomaly modules |
| `debrief/` | thread extraction and report sections |
| `llm/` | gateway, providers, cassette, budget |
| `api/` | FastAPI app, `session.py` (live runs), routes, `project.py` (PlayerView builder) |
| `tools/` | `play.py` (terminal client), `evals.py`, `run_headless.py`, `export_schemas.py`, `export_fixture.py` |
| `fixtures/client/` (repo root) | Unity fixtures: `player_view_start.json`, `stream.jsonl` (recorded envelopes), `player_view_end.json`. Regenerate with `python -m hidden_agenda.tools.export_fixture` after a DTO change |

## Card index

The Unity project and many components exist, but several remain incomplete or
need live and visual acceptance checks. Keep a card until its requirements and
done-when checks are met. Completed prerequisites are named in the cards but
are not listed as outstanding dependencies below.

| Card | Remaining work | Outstanding dependencies | Needs |
|---|---|---|---|
| **Live model** | | | |
| [L03](L03_prompt_cache.md) | Measure representative prompt caching | — | GPU, GGUF |
| [L04](L04_live_evals.md) | Tune model performance and certify five seeds | — | GPU, GGUF |
| **Unity client** | | | |
| [U12](U12_lab_b_scene.md) | Lab B art and live hotspots | U14 (hotspots) | Unity 6, art |
| [U13](U13_debrief_viewer.md) | Debrief visual acceptance | — | Unity 6 |
| [U14](U14_affordance_params.md) | Live location hotspot acceptance | — | Unity 6 |
| [U15](U15_dev_god_view.md) | Dev god view manual check | — | Unity 6 |

## What is already done (do not redo)

- M0: content schemas, DTOs, JSON Schema export, auth, error bodies.
- M1: every primitive in `content/actions/` with its checks and effects; perception, beliefs, inference, commitments, objectives; the suspicion track, meetings and formula votes, combat with reaction windows, detention, command succession, boarding and end reasons; leverage, favours and ability cards; interruptible activities with refunds; `scenario_min.yaml` and the committed golden hash (`tests/test_golden.py`, refresh with `python -m tests.update_golden`).
- M2: LLM gateway (priorities, repair, fallbacks, cassette, budget, moderation), both providers, `MockProvider`, every prompt profile, disclosure gate, follow-through, memories and reflection, NPC exchanges with lazy prose, the interpreter, talker follow-ups, speculative jobs, vote override and plea; Storyteller metrics, all powers, event deck and opportunity cards.
- M3: executor-driven night with all six incident templates, the full validator, anomaly modules with player-visible tells, the flavour pass, the S-erased interlock; debrief with thread prose (P3 pass), the You section and the dev trace page.
- M5 backend side: live sessions with conversation holdback and server-driven time, provider settings (key file, probe, apply), run list and resume after restart, protocol header and 503 while starting, feed cues, alerts, reels, radio and overheard slices; PyInstaller build scripts in `tools/packaging/`.
- M6: `tools/evals.py` with prompt and view leak checks.
- Windows packaged-backend build, healthy boot, corrupt-payload rejection and
  clean shutdown checks (B05/U05); repeat the package build on other target
  operating systems.
- Real-model cassette recording and offline replay (L02).
- Real-model server streaming/restart and a live 4B text-client conversation
  (L01), plus Unity live HTTP/WebSocket run creation, catch-up and command
  submission (U04).
- Ruff formatting/lint, seven import contracts, 408 backend tests and strict
  mypy pass (Q01).
- Unity project and assemblies (U01), schema-to-C# codegen (U02), and the fixture-backed `PlayerViewStore` (U03).
- Control-room greybox, five look targets, terminal/radio access, selected
  feed, Door framing and return-to-seat flow were manually exercised (U07).
- The terminal apps, note persistence, statement comparison, commitment
  display and reel countdowns are implemented and tested (U08).
- Feed stages, stand-in placeholder animation states, occupancy handling,
  selected feeds and live Mess rendering are implemented and tested (U09).
- Time-lapse, interrupt, waiting, skip and incapacitation presentation are
  implemented with fixture/play-mode coverage (U11).
- CRT/VHS intensity, static, timestamps, reduced tracking suppression and the
  one-pass shader were automated; Unity GPU profiling measured the Preview Feed
  Camera at 0.006-0.007 ms, below the 0.1 ms target (U06).
- Live dev-client route/header coverage exists for Truth, Actors and LLM;
  a packaged `--dev` backend served all three routes successfully, and the
  release build excludes `HA.Dev.dll` (U15 code path).
- Portrait sheets for all six crew members were imported into a seven-state
  sprite contract and wired behind a replaceable presenter seam (U10).
- The Windows packaged backend rejects a deliberately missing/corrupt GGUF
  with `llama.status=error`, refuses new runs and exits cleanly on shutdown
  (U05/B05).
- Decisions and open questions, including the live-eval gap, are in `docs/00_decisions.md`; see also its "Known gaps" list.
- T01 Langfuse tracing: opt-in gateway/runtime/export instrumentation, bounded
  queue, privacy gates, dev trace URL and eval scores are implemented. A live
  Langfuse instance is still required for manual acceptance.
- Client fixtures in `fixtures/client/` come from `tools/export_fixture.py` (MockProvider, seed 3).

