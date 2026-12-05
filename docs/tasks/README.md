# Task cards for finishing the prototype
Each file in this folder is one small, self-contained job. Work on
**one card at a time**. Read the card, then only the files it lists
under "Read first". You do not need the rest of the repo in your
head.
## How to work a card
1. Read the card fully. Check its "Depends on" line: those cards
must be done first.
2. Read the "Read first" files. Line ranges and section numbers are
given so you can skip the rest.
3. Make the changes listed under "Files to touch". Do not edit other
files unless the card says so.
4. Add the tests listed under "Tests to add".
5. Run the "Done when" commands. All of them must pass before you
stop.
6. If the card is unclear or a doc contradicts it, do not invent a
game rule. Add a row to "Open questions" in `docs/00_decisions.md`,
implement the smallest placeholder, and say so in your summary.
All commands run from `backend/` with the virtualenv:
```
cd backend
.venv/bin/python -m pytest -q # every test
.venv/bin/python -m mypy hidden_agenda # strict type check
```
If `.venv` is missing: `python3 -m venv .venv && .venv/bin/pip
install -e . pytest mypy httpx types-PyYAML pyflakes`.
## Rules every card must follow
These come from `AGENTS.md` and `docs/11_code_standards.md`. Code
review rejects changes that break them.
- **The LLM never writes world state.** Only rule executors and
effects change state, and only by returning `StateChange`s inside
`Event`s. `sim/apply.py::apply_event` is the only function that
mutates `World`.
- **Epistemic firewall.** Nothing under `hidden_agenda/agents/` or
`hidden_agenda/director/` may import `hidden_agenda.sim`. Prompt
builders receive a `KnowledgeView`, never a `World`. `tests/
test_import_contracts.py` enforces this.
- **Epistemic firewall.** Nothing under `hidden_agenda/agents/` or
`hidden_agenda/director/` may import `hidden_agenda.sim`. Prompt
builders receive a `KnowledgeView`, never a `World`. `tests/
test_import_contracts.py` enforces this.
- **The client never receives truth during a run.** Player routes
return `PlayerView` slices only.
- **Replay must be exact.** Never iterate a `set` or `dict` in hash
order where it affects output; sort first. Random draws use the
seeded streams in `ctx.rolls` (see `sim/rolls.py`). Ids come from
`runtime/ids.py`.
- **Content is data.** No content ids (`char:hale`,
`loc:lab_b`, ...) in Python. `tests/test_content_not_hardcoded.py`
fails if you add one. New content goes in YAML under `content/` with
a Pydantic schema in `content_schemas/models.py`.
- **Every number is in `content/tuning.yaml`.** Add a key there and
a field in the matching `*Tuning` model; `docs/
09_backend_architecture.md` §10 points at that file rather than
copying it.
- Every structured value is a Pydantic v2 model in the package's
`models.py`. No dataclasses, `TypedDict` or `dict[str, Any]`.
- Imports at the top of the file only. At most 3 nested blocks per
function. No one-use 1–3 line helpers.
- Google-style docstrings, short and plain. Comments only for
constraints the code cannot show.
- Tests run real code and assert on results. Use `tests/
builders.py` (`content()`, `WorldBuilder`, `proposal()`), and
`MockProvider` (`llm/providers/mock.py`) for anything that calls a
model.
- If you add a DTO field under `api/dto/`, regenerate schemas:
`.venv/bin/python -m hidden_agenda.tools.export_schemas`.
## Where things live (short map)
| Package | What it holds |
|---|---|
| `core/` | ids, `Proposal`, `ActionParams`, `KnownWorld`,
`Intention`, `Commitment` |
| `sim/` | `World` (`sim/models.py`), `apply_event`, perception,
rolls, `sim/rules/` (checks, effects, executors, legal options,
validate) |
| `epistemics/` | facts, claims, beliefs, inference,
`KnowledgeView` |
| `agents/` | option scoring, prompts, talker, routine and reactive
fallbacks |
| `runtime/` | `RunContext`, `turn.py` (the tick loop),
`cognition.py`, `conversation.py`, `player.py`, `start.py` |
| `scenario/` | generator, validator, anomaly modules |
| `debrief/` | thread extraction and report sections |
| `llm/` | gateway, providers, cassette, budget |
| `api/` | FastAPI app, `session.py` (live runs), routes,
`project.py` (PlayerView builder) |
| `tools/` | `play.py` (terminal client), `evals.py`,
`run_headless.py`, `export_schemas.py`, `export_fixture.py` |
| `fixtures/client/` (repo root) | Unity fixtures:
`player_view_start.json`, `stream.jsonl` (recorded envelopes),
`player_view_end.json`. Regenerate with `python -m
hidden_agenda.tools.export_fixture` after a DTO change |
| `fixtures/client/` (repo root) | Unity fixtures:
`player_view_start.json`, `stream.jsonl` (recorded envelopes),
`player_view_end.json`. Regenerate with `python -m
hidden_agenda.tools.export_fixture` after a DTO change |
## Card index
Every simulation, agent, Storyteller, scenario, debrief and API
card is done and its file deleted. What is left needs something the
build machine did not have: a real model, Unity, the target OS, or
working lint binaries.
| Card | Title | Depends on | Needs |
|---|---|---|---|
| **API and backend** | | | |
| [B05](B05_packaging.md) | Run the packaged backend on the target
OS | — | target OS, llama-server binary |
| **Live model** | | | |
| [L01](L01_llama_server_verify.md) | Verify llama-server with a
real GGUF | — | GPU, GGUF |
| [L02](L02_live_cassettes.md) | Record live cassettes for the
agent tests | L01 | GPU, GGUF |
| [L03](L03_prompt_cache.md) | Prompt cache and slot pinning | L01
| GPU, GGUF |
| [L04](L04_live_evals.md) | Live eval suites and surprise metrics
| L01 | GPU, GGUF |
| **Unity client** | | | |
| [U01](U01_project_setup.md) | Project and assemblies | — | Unity
6 |
| [U02](U02_codegen.md) | JSON Schema → C# codegen | U01 | Unity 6
|
| [U03](U03_player_view_store.md) | `PlayerViewStore` with a
fixture | U02 | Unity 6 |
| [U04](U04_backend_client.md) | HTTP client, event stream,
dispatcher | U03 | Unity 6 |
| [U05](U05_backend_process.md) | Sidecar launcher | U04 | Unity 6
|
| [U06](U06_crt_shader.md) | CRT/VHS material and effects slider |
U01 | Unity 6 |
| [U07](U07_control_room.md) | Control room and look targets | U06
| Unity 6 |
| [U08](U08_terminal_os.md) | HTAS/OS terminal and apps | U03, U07
| Unity 6 |
| [U09](U09_feed_rig.md) | Feed rig, stand-ins, spot validator |
U03, U06 | Unity 6 |
| [U10](U10_conversation_view.md) | Conversation view | U03 | Unity
6 |
| [U11](U11_timelapse.md) | Time-lapse | U04 | Unity 6 |
| [U12](U12_lab_b_scene.md) | Lab B scene and hotspots | U03 |
Unity 6 |
| [U13](U13_debrief_viewer.md) | Debrief viewer and share card |
U04 | Unity 6 |
| [U14](U14_affordance_params.md) | Affordance param pickers | U03
| Unity 6 |
| [U15](U15_dev_god_view.md) | Dev god view | U04 | Unity 6 |
| **Quality** | | | |
| [Q01](Q01_ruff_import_linter.md) | ruff and import-linter pass |
— | ruff, import-linter |
## What is already done (do not redo)
- M0: content schemas, DTOs, JSON Schema export, auth, error
bodies.
- M1: every primitive in `content/actions/` with its checks and
effects; perception, beliefs, inference, commitments, objectives;
the suspicion track, meetings and formula votes, combat with
reaction windows, detention, command succession, boarding and end
reasons; leverage, favours and ability cards; interruptible
activities with refunds; `scenario_min.yaml` and the committed
golden hash (`tests/test_golden.py`, refresh with `python -m
tests.update_golden`).
- M2: LLM gateway (priorities, repair, fallbacks, cassette, budget,
moderation), both providers, `MockProvider`, every prompt profile,
disclosure gate, follow-through, memories and reflection, NPC
exchanges with lazy prose, the interpreter, talker follow-ups,
speculative jobs, vote override and plea; Storyteller metrics, all
powers, event deck and opportunity cards.
- M3: executor-driven night with all six incident templates, the
full validator, anomaly modules with player-visible tells, the
flavour pass, the S-erased interlock; debrief with thread prose (P3
pass), the You section and the dev trace page.
- M5 backend side: live sessions with conversation holdback and
server-driven time, provider settings (key file, probe, apply), run
list and resume after restart, protocol header and 503 while
starting, feed cues, alerts, reels, radio and overheard slices;
PyInstaller build scripts in `tools/packaging/`.
- M6: `tools/evals.py` with prompt and view leak checks.
- Decisions made while building are in `docs/00_decisions.md` (I-23
onward), with open questions Q-15 to Q-31 and a "Known gaps" list.
- M4 prep: client fixtures in `fixtures/client/` from `tools/
export_fixture.py` (MockProvider, seed 3), so Unity work can start
without Python.
