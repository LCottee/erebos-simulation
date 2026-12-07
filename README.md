# Hidden Agenda (working title)

A social deduction game where the story is not written in advance. It emerges from AI-driven characters scheming inside a rules-based simulation.

You are the Communications & Systems Officer on **Erebus Deep Field Station**, an isolated Antarctic research base in a retro-futurist 1980s. A research sample has gone missing overnight. Six crew members each have their own secrets, goals and beliefs, and they lie to, ally with and betray each other while you investigate and pursue a hidden objective of your own. Each run also includes one randomly chosen uncanny element: a crew member who may not be human, an anomalous sample, or a signal from outside.

A run is one in-game day, from 06:00 until the relief aircraft lands at 18:00, and takes about 30–45 real minutes. Time only moves forward when you act. At the end, a classified debrief reveals everything you did not see.

## How it works

The project has two parts:

- **Backend (`backend/`, Python 3.12, FastAPI)**: the authoritative simulation. It owns the world state, the game rules, what each character knows and believes, the scenario generator and the debrief.
- **Client (`client/`, Unity 6)**: presentation only. It shows camera feeds, terminals and scenes, and it never sees hidden information during a run. Much of its live integration and presentation remains unfinished.

The client starts the backend as a local process and talks to it over HTTP and a WebSocket on `127.0.0.1`.

Characters think using a language model, which can be a GGUF model running locally through `llama-server` or any OpenAI-compatible API. The model only *proposes* actions; the rules decide what actually happens. With no model configured, characters fall back to rule-based behaviour, so everything except the conversations can be played and tested without a GPU.

Start with [`AGENTS.md`](AGENTS.md) for the architecture and its rules, and [`docs/`](docs/) for the full design. [`docs/00_decisions.md`](docs/00_decisions.md) records the decisions made so far and the open questions.

## Repository layout

| Path | Contents |
|---|---|
| `backend/hidden_agenda/` | The simulation backend, one package per area (`sim`, `epistemics`, `agents`, `llm`, `runtime`, `scenario`, `director`, `debrief`, `api`, `persistence`, `tools`) |
| `backend/tests/` | The test suite |
| `content/` | All game data as YAML: characters, actions, secrets, objectives, prompts, the Erebus scenario, anomalies and every tuning number (`tuning.yaml`) |
| `schemas/v1/` | JSON Schemas generated from the API's data types; the Unity client's C# types are generated from these |
| `fixtures/client/` | Sample API output for building the Unity client without running the backend |
| `client/` | Unity project, fixture previews and client code |
| `tools/packaging/` | PyInstaller build for the standalone backend |
| `docs/` | Design documents; `docs/tasks/` lists the work still to do |

## Setup

You need Python 3.12 or newer. All commands below run from `backend/`.

With [uv](https://docs.astral.sh/uv/) (what CI uses):

```bash
cd backend
uv sync --group dev
```

Or with plain pip:

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/pip install pytest mypy types-PyYAML pyflakes httpx
```

The commands below use `.venv/bin/python`. With uv you can use `uv run python` instead.

## Run modes

### 1. Play in the terminal (text client)

This is the quickest way to play. The terminal client runs the same session code as the HTTP API, but calls it directly.

```bash
.venv/bin/python -m hidden_agenda.tools.play --seed 5 --name Ash
```

Each turn lists the actions available to you with their time cost; type a number to act, or `q` to quit. Leave out `--seed` for a random run. Without a language model the characters act on rules alone; see [Choosing a language model](#choosing-a-language-model) to give them a mind.

### 2. Backend server (what the Unity client runs)

```bash
HA_TOKEN=$(openssl rand -hex 16) .venv/bin/python -m hidden_agenda.main --data-dir ./saves
```

The server listens on `127.0.0.1:47613` by default. Every request needs the header `Authorization: Bearer <HA_TOKEN>`; the token must be at least 16 characters and is only ever read from the environment, never from a command-line flag. Check it is up with:

```bash
curl -H "Authorization: Bearer $HA_TOKEN" http://127.0.0.1:47613/v1/health
```

| Flag | Meaning |
|---|---|
| `--port N` | Listen on another port |
| `--data-dir PATH` | Where saved runs and the provider settings are stored. A lock file stops two backends from sharing one folder; the second exits with code 3 |
| `--models-dir PATH` | Folder holding packaged GGUF models and their `manifest.json` (default `models/` at the repo root) |
| `--parent-pid PID` | Shut down when this process exits (the Unity client passes its own process id) |
| `--dev` | Developer mode; see below |

The HTTP and WebSocket protocol is described in [`docs/08_api_protocol.md`](docs/08_api_protocol.md).

### 3. Developer mode (`--dev`)

```bash
HA_TOKEN=dev-token-0123456789 .venv/bin/python -m hidden_agenda.main --dev --data-dir ./saves
```

Developer mode adds routes under `/v1/dev/` that expose the hidden truth: each character's knowledge, beliefs and intentions, and every recorded language-model call with its prompt and reply. Open the trace viewer in a browser at:

```
http://127.0.0.1:47613/v1/dev/trace?token=dev-token-0123456789
```

Without `--dev` these routes return 404. The `?token=` query parameter is only accepted on dev routes and only in developer mode.

### 4. Headless rules sandbox

Runs the rules on the station map with no client and no language model, and prints the event log. Characters do nothing unless a script tells them to, which makes it useful for checking a rule in isolation.

```bash
.venv/bin/python -m hidden_agenda.tools.run_headless --seed 3 --minutes 60 --scripts steps.yaml
```

A script is a YAML list of actions proposed at fixed game times, given in minutes since midnight (06:05 is 365):

```yaml
- { at_t: 365, actor: "char:hale", def_id: move, params: { location: "loc:corridor_a" } }
```

Scripted actions still go through validation, so an illegal action fails just as it would in play. `--all` also prints tick and perception events, and `--db run.sqlite` saves the run.

### 5. Evaluation harness

Plays whole runs to the deadline and reports secret leaks, how often characters fell back to rule-based behaviour, and model latency.

```bash
.venv/bin/python -m hidden_agenda.tools.evals --seeds 0-9 --out report.json
```

Without `--provider-env` the characters run on rules only, so only the check that hidden information never reaches the player's view means much. With `--provider-env`, the model is configured from the `HA_*` variables below.

### 6. Packaged build

`tools/packaging/build_backend.py` builds a standalone backend executable with PyInstaller (included in the `dev` dependency group). It bundles `content/`, `schemas/`, `models/` and a `llama-server` binary:

```bash
# from the repo root
backend/.venv/bin/python tools/packaging/build_backend.py --llama-binary /path/to/llama-server
```

The output goes to `dist/hidden-agenda-backend/`. Build on the operating system you are targeting; a Windows build must be made on Windows.

### Optional Langfuse tracing

Tracing is off by default and is for developer inspection only. It is not bundled in the packaged player build.

```bash
export HA_TRACING=langfuse
export LANGFUSE_PUBLIC_KEY=...
export LANGFUSE_SECRET_KEY=...
export LANGFUSE_HOST=http://127.0.0.1:3000
```

Start the backend with `--dev`, create a run, and open
`http://127.0.0.1:47613/v1/dev/runs/<run-id>/trace` for the Langfuse URL.
No API key, bearer token, blocked text or provider credentials are sent as trace data.

## Choosing a language model

The terminal client, the evaluation harness and the server all read the same `HA_*` environment variables. In the running game, the Unity client sets the provider through `PUT /v1/system/provider` instead. That route tests the model with a short call before saving public provider settings to `provider.json`; the API key is kept in the operating-system credential store and is never returned or logged.

| Mode | Variables | Notes |
|---|---|---|
| None (default) | `HA_PROVIDER=none` | Characters use rule-based behaviour only |
| Remote API | `HA_PROVIDER=remote`, `HA_REMOTE_BASE_URL`, `HA_REMOTE_MODEL`, `HA_REMOTE_KEY` | Any OpenAI-compatible endpoint. Must be `https`, except on localhost |
| Local model | `HA_PROVIDER=local`, `HA_LOCAL_MODEL_ID`, `HA_LLAMA_BINARY`, optionally `HA_HARDWARE_TIER` (`min`, `rec` or `dev`) | Runs a GGUF model with `llama-server`. The model must be listed in `models/manifest.json` with its size and SHA-256, and is verified before use. Plan on 8 GB of VRAM at minimum, 16 GB recommended |

Example with a remote API:

```bash
export HA_PROVIDER=remote
export HA_REMOTE_BASE_URL=https://api.openai.com/v1
export HA_REMOTE_MODEL=gpt-4o-mini
export HA_REMOTE_KEY=sk-...
.venv/bin/python -m hidden_agenda.tools.play
```

Other settings: `HA_PORT`, `HA_DATA_DIR`, `HA_MODELS_DIR` and `HA_CONTENT_DIR`, which loads game data from another folder.

## Unity scene previews

Open `client` in Unity 6000.6.11f1 and open scenes from `Assets/HiddenAgenda/Scenes`.
`CrtFeedPreview` shows a test pattern; use its slider to compare the CRT effects.
`ControlRoom` uses fixture data: click a hotspot to look closer, and right-click or
press Escape to return to the seat. The terminal buttons open fixture-backed apps.
Use the arrow keys to switch `LabB` shots. Both spaces are greybox placeholders.
`Debrief` shows an empty state until a report is supplied; this preview is not
wired to a live completed run.

For a full sidecar-backed play test on Windows, close Unity and run
`tools/run_unity_dev.ps1`. It starts the backend outside Unity's editor-process
sandbox, waits for the model, launches this project with loopback credentials,
then shuts the backend down when Unity exits. The default is the smaller
packaged 1.5B model; pass `-Provider none` for rules-only testing or
`-ModelId <manifest id>` for another packaged model.

## Tests and checks

```bash
.venv/bin/python -m pytest -q                 # the whole suite, about 30 s
.venv/bin/python -m mypy hidden_agenda tests  # strict type checking
uv run ruff check . && uv run lint-imports    # lint and the import contracts (as in CI)
```

Tests that involve the language model use a mock provider or recorded replies, so the suite needs no GPU or API key. Regenerate generated files after changing the matching code:

| After changing | Run |
|---|---|
| API data types (`api/dto/`) | `.venv/bin/python -m hidden_agenda.tools.export_schemas` (`--check` only verifies) |
| Anything the client fixtures show | `.venv/bin/python -m hidden_agenda.tools.export_fixture` |
| Rules or content that change the replay test's event log | `.venv/bin/python -m tests.update_golden` |

Coding standards are in [`docs/11_code_standards.md`](docs/11_code_standards.md) and are enforced in CI.

## Status

The backend simulation, agent runtime, scenario generator, debrief and HTTP
API are implemented and tested. Windows packaging, real 4B streaming/restart,
a text-client conversation and live Unity HTTP/WebSocket commands have been
exercised. Ruff, import-linter, tests and strict mypy are clean. Still to do,
as listed in [`docs/tasks/README.md`](docs/tasks/README.md):

- checking the packaged backend on other target operating systems;
- tuning/replacing the 4B model policy because the corrected five-seed live
  eval misses the repair and timeout targets despite zero leaks;
- completing Unity presentation, final art, manual scene acceptance and Boot
  hardware/error-path checks.
- remaining non-prototype feed stages: the Control Room, Lab B and Mess feed
  path is functional, while other camera locations need visual stages.

