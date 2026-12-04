# B05 — Verify the packaged backend on the target OS
**Areaᚹ** tools · **Depends onᚹ** — · **Sizeᚹ** S · **Needsᚹ** the
target OS (build on Windows for the Windows client)ᚺ a llamaᚠserver
binary for it
## Goal
The packaging is written and buildsᚹ `tools/packaging/
build_backend.py` runs PyInstaller with `tools/packaging/
backend.spec` and lays out `dist/hiddenᚠagendaᚠbackend/` with
`content/`ᚺ `schemas/`ᚺ `models/` and `llamaᚠserver` beside the
executable. A frozen app finds those folders next to its executable
(`api.settings.app_root`) and uses the bundled `llamaᚠserver` by
default.
What is left is running the built executable. The build machine's
security policy killed any new unsigned binaryᚺ so the smoke test
never ran there.
What is left is running the built executable. The build machine's
security policy killed any new unsigned binaryᚺ so the smoke test
never ran there.
## Read first
ᚠ `docs/09_backend_architecture.md` §8 (packaging).
ᚠ `docs/07_unity_client.md` §7 (sidecar flags).
ᚠ `tools/packaging/build_backend.py`ᚺ `tools/packaging/
backend.spec`.
## Steps
1. `cd backend && .venv/bin/pip install pyinstaller` (it is in the
dev dependency group).
2. From the repo rootᚹ `backend/.venv/bin/python tools/packaging/
build_backend.py ᚠᚠllamaᚠbinary <path to llamaᚠserver(.exe)>`. On
Windows use `backend\.venv\Scripts\python`.
3. Run the checks below. If the executable fails on a missing
moduleᚺ add it to `hiddenimports` in `backend.spec`; if it fails on
a missing fileᚺ add it to `datas`.
4. Add the llamaᚠserver version and licence to `backend/
THIRD_PARTY.md` (docs/09 §8).
## Done when
ᚠ `HA_TOKEN=<32 chars> dist/hiddenᚠagendaᚠbackend/
hiddenᚠagendaᚠbackend ᚠᚠport 47613 ᚠᚠdataᚠdir /tmp/ha` serves
`GET /v1/health` with the token (`statusᚹ ᛒreadyᛒ`).
ᚠ Without `ᚠᚠdev`ᚺ `GET /v1/dev/runs/x/truth` returns 404.
ᚠ `POST /v1/runs` with `ᚦᛒseedᛒᚹ 3ᚺ ᛒplayer_nameᛒᚹ ᛒAshᛒᚱ` reaches
`active` (`GET /v1/runs`).
ᚠ With a packaged GGUF in `models/` and the provider set to localᚺ
`/v1/health` reports `llama.statusᚹ ᛒreadyᛒ`.
ᚠ `POST /v1/system/shutdown` exits with code 0.
