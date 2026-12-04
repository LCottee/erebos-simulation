# Task cards for finishing the prototype
Each file in this folder is one smallᚺ selfᚠcontained job. Work on
**one card at a time**. Read the cardᚺ then only the files it lists
under ᛒRead firstᛒ. You do not need the rest of the repo in your
head.
## How to work a card
1. Read the card fully. Check its ᛒDepends onᛒ lineᚹ those cards
must be done first.
2. Read the ᛒRead firstᛒ files. Line ranges and section numbers are
given so you can skip the rest.
3. Make the changes listed under ᛒFiles to touchᛒ. Do not edit other
files unless the card says so.
4. Add the tests listed under ᛒTests to addᛒ.
5. Run the ᛒDone whenᛒ commands. All of them must pass before you
stop.
6. If the card is unclear or a doc contradicts itᚺ do not invent a
game rule. Add a row to ᛒOpen questionsᛒ in `docs/00_decisions.md`ᚺ
implement the smallest placeholderᚺ and say so in your summary.
All commands run from `backend/` with the virtualenvᚹ
```
cd backend
.venv/bin/python ᚠm pytest ᚠq # every test
.venv/bin/python ᚠm mypy hidden_agenda # strict type check
```
If `.venv` is missingᚹ `python3 ᚠm venv .venv && .venv/bin/pip
install ᚠe . pytest mypy httpx typesᚠPyYAML pyflakes`.
## Rules every card must follow
These come from `AGENTS.md` and `docs/11_code_standards.md`. Code
review rejects changes that break them.
ᚠ **The LLM never writes world state.** Only rule executors and
effects change stateᚺ and only by returning `StateChange`s inside
`Event`s. `sim/apply.pyᚹᚹapply_event` is the only function that
mutates `World`.
ᚠ **Epistemic firewall.** Nothing under `hidden_agenda/agents/` or
`hidden_agenda/director/` may import `hidden_agenda.sim`. Prompt
builders receive a `KnowledgeView`ᚺ never a `World`. `tests/
test_import_contracts.py` enforces this.
ᚠ **Epistemic firewall.** Nothing under `hidden_agenda/agents/` or
`hidden_agenda/director/` may import `hidden_agenda.sim`. Prompt
builders receive a `KnowledgeView`ᚺ never a `World`. `tests/
test_import_contracts.py` enforces this.
ᚠ **The client never receives truth during a run.** Player routes
return `PlayerView` slices only.
ᚠ **Replay must be exact.** Never iterate a `set` or `dict` in hash
order where it affects output; sort first. Random draws use the
seeded streams in `ctx.rolls` (see `sim/rolls.py`). Ids come from
`runtime/ids.py`.
ᚠ **Content is data.** No content ids (`charᚹhale`ᚺ
`locᚹlab_b`ᚺ ...) in Python. `tests/test_content_not_hardcoded.py`
fails if you add one. New content goes in YAML under `content/` with
a Pydantic schema in `content_schemas/models.py`.
ᚠ **Every number is in `content/tuning.yaml`.** Add a key there and
a field in the matching `*Tuning` model; `docs/
09_backend_architecture.md` §10 points at that file rather than
copying it.
ᚠ Every structured value is a Pydantic v2 model in the package's
`models.py`. No dataclassesᚺ `TypedDict` or `dictᚲstrᚺ Anyᚷ`.
ᚠ Imports at the top of the file only. At most 3 nested blocks per
function. No oneᚠuse 1–3 line helpers.
ᚠ Googleᚠstyle docstringsᚺ short and plain. Comments only for
constraints the code cannot show.
ᚠ Tests run real code and assert on results. Use `tests/
builders.py` (`content()`ᚺ `WorldBuilder`ᚺ `proposal()`)ᚺ and
`MockProvider` (`llm/providers/mock.py`) for anything that calls a
model.
ᚠ If you add a DTO field under `api/dto/`ᚺ regenerate schemasᚹ
`.venv/bin/python ᚠm hidden_agenda.tools.export_schemas`.
## Where things live (short map)
| Package | What it holds |
|ᚠᚠᚠ|ᚠᚠᚠ|
| `core/` | idsᚺ `Proposal`ᚺ `ActionParams`ᚺ `KnownWorld`ᚺ
`Intention`ᚺ `Commitment` |
| `sim/` | `World` (`sim/models.py`)ᚺ `apply_event`ᚺ perceptionᚺ
rollsᚺ `sim/rules/` (checksᚺ effectsᚺ executorsᚺ legal optionsᚺ
validate) |
| `epistemics/` | factsᚺ claimsᚺ beliefsᚺ inferenceᚺ
`KnowledgeView` |
| `agents/` | option scoringᚺ promptsᚺ talkerᚺ routine and reactive
fallbacks |
| `runtime/` | `RunContext`ᚺ `turn.py` (the tick loop)ᚺ
`cognition.py`ᚺ `conversation.py`ᚺ `player.py`ᚺ `start.py` |
| `scenario/` | generatorᚺ validatorᚺ anomaly modules |
| `debrief/` | thread extraction and report sections |
| `llm/` | gatewayᚺ providersᚺ cassetteᚺ budget |
| `api/` | FastAPI appᚺ `session.py` (live runs)ᚺ routesᚺ
`project.py` (PlayerView builder) |
| `tools/` | `play.py` (terminal client)ᚺ `evals.py`ᚺ
`run_headless.py`ᚺ `export_schemas.py`ᚺ `export_fixture.py` |
| `fixtures/client/` (repo root) | Unity fixturesᚹ
`player_view_start.json`ᚺ `stream.jsonl` (recorded envelopes)ᚺ
`player_view_end.json`. Regenerate with `python ᚠm
hidden_agenda.tools.export_fixture` after a DTO change |
| `fixtures/client/` (repo root) | Unity fixturesᚹ
`player_view_start.json`ᚺ `stream.jsonl` (recorded envelopes)ᚺ
`player_view_end.json`. Regenerate with `python ᚠm
hidden_agenda.tools.export_fixture` after a DTO change |
## Card index
Every simulationᚺ agentᚺ Storytellerᚺ scenarioᚺ debrief and API
card is done and its file deleted. What is left needs something the
build machine did not haveᚹ a real modelᚺ Unityᚺ the target OSᚺ or
working lint binaries.
| Card | Title | Depends on | Needs |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| **API and backend** | | | |
| ᚲB05ᚷ(B05_packaging.md) | Run the packaged backend on the target
OS | — | target OSᚺ llamaᚠserver binary |
| **Live model** | | | |
| ᚲL01ᚷ(L01_llama_server_verify.md) | Verify llamaᚠserver with a
real GGUF | — | GPUᚺ GGUF |
| ᚲL02ᚷ(L02_live_cassettes.md) | Record live cassettes for the
agent tests | L01 | GPUᚺ GGUF |
| ᚲL03ᚷ(L03_prompt_cache.md) | Prompt cache and slot pinning | L01
| GPUᚺ GGUF |
| ᚲL04ᚷ(L04_live_evals.md) | Live eval suites and surprise metrics
| L01 | GPUᚺ GGUF |
| **Unity client** | | | |
| ᚲU01ᚷ(U01_project_setup.md) | Project and assemblies | — | Unity
6 |
| ᚲU02ᚷ(U02_codegen.md) | JSON Schema → C# codegen | U01 | Unity 6
|
| ᚲU03ᚷ(U03_player_view_store.md) | `PlayerViewStore` with a
fixture | U02 | Unity 6 |
| ᚲU04ᚷ(U04_backend_client.md) | HTTP clientᚺ event streamᚺ
dispatcher | U03 | Unity 6 |
| ᚲU05ᚷ(U05_backend_process.md) | Sidecar launcher | U04 | Unity 6
|
| ᚲU06ᚷ(U06_crt_shader.md) | CRT/VHS material and effects slider |
U01 | Unity 6 |
| ᚲU07ᚷ(U07_control_room.md) | Control room and look targets | U06
| Unity 6 |
| ᚲU08ᚷ(U08_terminal_os.md) | HTAS/OS terminal and apps | U03ᚺ U07
| Unity 6 |
| ᚲU09ᚷ(U09_feed_rig.md) | Feed rigᚺ standᚠinsᚺ spot validator |
U03ᚺ U06 | Unity 6 |
| ᚲU10ᚷ(U10_conversation_view.md) | Conversation view | U03 | Unity
6 |
| ᚲU11ᚷ(U11_timelapse.md) | Timeᚠlapse | U04 | Unity 6 |
| ᚲU12ᚷ(U12_lab_b_scene.md) | Lab B scene and hotspots | U03 |
Unity 6 |
| ᚲU13ᚷ(U13_debrief_viewer.md) | Debrief viewer and share card |
U04 | Unity 6 |
| ᚲU14ᚷ(U14_affordance_params.md) | Affordance param pickers | U03
| Unity 6 |
| ᚲU15ᚷ(U15_dev_god_view.md) | Dev god view | U04 | Unity 6 |
| **Quality** | | | |
| ᚲQ01ᚷ(Q01_ruff_import_linter.md) | ruff and importᚠlinter pass |
— | ruffᚺ importᚠlinter |
## What is already done (do not redo)
ᚠ M0ᚹ content schemasᚺ DTOsᚺ JSON Schema exportᚺ authᚺ error
bodies.
ᚠ M1ᚹ every primitive in `content/actions/` with its checks and
effects; perceptionᚺ beliefsᚺ inferenceᚺ commitmentsᚺ objectives;
the suspicion trackᚺ meetings and formula votesᚺ combat with
reaction windowsᚺ detentionᚺ command successionᚺ boarding and end
reasons; leverageᚺ favours and ability cards; interruptible
activities with refunds; `scenario_min.yaml` and the committed
golden hash (`tests/test_golden.py`ᚺ refresh with `python ᚠm
tests.update_golden`).
ᚠ M2ᚹ LLM gateway (prioritiesᚺ repairᚺ fallbacksᚺ cassetteᚺ budgetᚺ
moderation)ᚺ both providersᚺ `MockProvider`ᚺ every prompt profileᚺ
disclosure gateᚺ followᚠthroughᚺ memories and reflectionᚺ NPC
exchanges with lazy proseᚺ the interpreterᚺ talker followᚠupsᚺ
speculative jobsᚺ vote override and plea; Storyteller metricsᚺ all
powersᚺ event deck and opportunity cards.
ᚠ M3ᚹ executorᚠdriven night with all six incident templatesᚺ the
full validatorᚺ anomaly modules with playerᚠvisible tellsᚺ the
flavour passᚺ the Sᚠerased interlock; debrief with thread prose (P3
pass)ᚺ the You section and the dev trace page.
ᚠ M5 backend sideᚹ live sessions with conversation holdback and
serverᚠdriven timeᚺ provider settings (key fileᚺ probeᚺ apply)ᚺ run
list and resume after restartᚺ protocol header and 503 while
startingᚺ feed cuesᚺ alertsᚺ reelsᚺ radio and overheard slices;
PyInstaller build scripts in `tools/packaging/`.
ᚠ M6ᚹ `tools/evals.py` with prompt and view leak checks.
ᚠ Decisions made while building are in `docs/00_decisions.md` (Iᚠ23
onward)ᚺ with open questions Qᚠ15 to Qᚠ31 and a ᛒKnown gapsᛒ list.
ᚠ M4 prepᚹ client fixtures in `fixtures/client/` from `tools/
export_fixture.py` (MockProviderᚺ seed 3)ᚺ so Unity work can start
without Python.
