# U05 — BackendProcess: sidecar launcher and Boot scene

**Area:** client/Net · **Depends on:** U04; Windows package smoke test completed · **Size:** M

## Goal

Implement docs/07 §7 exactly: launch the packaged backend, pass the token through the environment, wait for health, show the diegetic boot states, shut down cleanly.

## Current status and remaining work

The launcher is wired into Boot, and the packaged Windows sidecar and both
models are installed under ignored `StreamingAssets/backend/`. A direct
packaged smoke test reached health, created a run, projected a view and shut
down with code 0; a standalone package launch with Qwen 3 4B reached `ready`.
The package now selects the smallest eligible manifest model without hardcoding
an id, and health becomes available while the model loads. On this machine the
Unity Editor job prevents a child sidecar from accepting loopback connections.
`tools/run_unity_dev.ps1` starts the backend outside that sandbox, launches
Unity with dev loopback credentials and shuts it down after Unity exits; the
same Boot/health path passes an opt-in Unity test against that process. The
user confirmed the launcher reaches MainMenu and starts a run. Remaining work
is the deliberate bad-GGUF/integrity-failure smoke check and equivalent checks
on the other target operating systems.

## Read first

- `docs/07_unity_client.md` lines 137–145 (§7) — follow every numbered step.
- `docs/08_api_protocol.md` lines 611–662 (§9 health and model states).
- `backend/hidden_agenda/main.py` (flags; exit code 3 means the data dir is locked by another backend).

## Files to touch

- `client/Assets/HiddenAgenda/Net/BackendProcess.cs` (plain class) and `BootController.cs` (MonoBehaviour in the Boot scene).
- `client/Assets/HiddenAgenda/Tests/EditMode/BackendProcessTests.cs`.

## Steps

1. Path: `Path.Combine(Application.streamingAssetsPath, "backend", exeName)` where `exeName` is `hidden-agenda-backend.exe` on Windows, else `hidden-agenda-backend`.
2. Free port: bind a `TcpListener` on `IPAddress.Loopback`, port 0, read the port, stop it.
3. Token: 32 random bytes from `RandomNumberGenerator`, hex-encoded.
4. `ProcessStartInfo`: args `--port P --parent-pid <Process.GetCurrentProcess().Id> --data-dir "<persistentDataPath>/runs" --models-dir "<streamingAssets>/backend/models"`; `Environment["HA_TOKEN"] = token`; `UseShellExecute = false`; redirect stdout/stderr and append them to `<persistentDataPath>/logs/backend.log`. Never put the token in args.
5. Poll `Health()` every 0.25 s until `status == "ready"` or `ClientConfig.healthTimeoutS`. If the process exits with code 3, show "STATION ALREADY IN USE".
6. `llama.status`: `missing` → "PAYLOAD MISSING"; `error` → "PAYLOAD FAILED INTEGRITY"; `loading` → "BRINGING SYSTEMS ONLINE" until `ready` or `modelLoadTimeoutS`; `ready` → load MainMenu.
7. Quit (`Application.quitting`): `Shutdown()`, wait up to `shutdownGraceS`, then `process.Kill(entireProcessTree: true)`.
8. Dev mode: `#if HA_DEV`, if env `HA_BACKEND_URL` is set and its host is `127.0.0.1` or `localhost`, skip launching and use it (token from env `HA_TOKEN`). Release builds ignore it.

## Tests to add

- The built argument string never contains the token.
- `HA_BACKEND_URL=http://example.com` is rejected (non-loopback).

## Done when

- In a dev build with B05's output copied into `StreamingAssets/backend/`, Boot reaches MainMenu.
- Replacing the GGUF with a different file shows "PAYLOAD FAILED INTEGRITY" and does not offer New Run.
- Quitting leaves no `hidden-agenda-backend` or `llama-server` process (check Task Manager / `ps`).

