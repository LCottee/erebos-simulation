# B05 — Verify the packaged backend on the target OS
**Area:** tools · **Depends on:** — · **Size:** S · **Needs:** the
target OS (build on Windows for the Windows client), a llama-server
binary for it
## Goal
The packaging is written and builds: `tools/packaging/
build_backend.py` runs PyInstaller with `tools/packaging/
backend.spec` and lays out `dist/hidden-agenda-backend/` with
`content/`, `schemas/`, `models/` and `llama-server` beside the
executable. A frozen app finds those folders next to its executable
(`api.settings.app_root`) and uses the bundled `llama-server` by
default.
What is left is running the built executable. The build machine's
security policy killed any new unsigned binary, so the smoke test
never ran there.
What is left is running the built executable. The build machine's
security policy killed any new unsigned binary, so the smoke test
never ran there.
## Read first
- `docs/09_backend_architecture.md` §8 (packaging).
- `docs/07_unity_client.md` §7 (sidecar flags).
- `tools/packaging/build_backend.py`, `tools/packaging/
backend.spec`.
## Steps
1. `cd backend && .venv/bin/pip install pyinstaller` (it is in the
dev dependency group).
2. From the repo root: `backend/.venv/bin/python tools/packaging/
build_backend.py --llama-binary <path to llama-server(.exe)>`. On
Windows use `backend\.venv\Scripts\python`.
3. Run the checks below. If the executable fails on a missing
module, add it to `hiddenimports` in `backend.spec`; if it fails on
a missing file, add it to `datas`.
4. Add the llama-server version and licence to `backend/
THIRD_PARTY.md` (docs/09 §8).
## Done when
- `HA_TOKEN=<32 chars> dist/hidden-agenda-backend/
hidden-agenda-backend --port 47613 --data-dir /tmp/ha` serves
`GET /v1/health` with the token (`status: "ready"`).
- Without `--dev`, `GET /v1/dev/runs/x/truth` returns 404.
- `POST /v1/runs` with `{"seed": 3, "player_name": "Ash"}` reaches
`active` (`GET /v1/runs`).
- With a packaged GGUF in `models/` and the provider set to local,
`/v1/health` reports `llama.status: "ready"`.
- `POST /v1/system/shutdown` exits with code 0.
