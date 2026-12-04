# U05 — BackendProcessᚹ sidecar launcher and Boot scene
**Areaᚹ** client/Net · **Depends onᚹ** U04ᚺ B05 (for a packaged
build; a dev path works without it) · **Sizeᚹ** M
## Goal
Implement docs/07 §7 exactlyᚹ launch the packaged backendᚺ pass the
token through the environmentᚺ wait for healthᚺ show the diegetic
boot statesᚺ shut down cleanly.
## Read first
ᚠ `docs/07_unity_client.md` lines 137–145 (§7) — follow every
numbered step.
ᚠ `docs/08_api_protocol.md` lines 611–662 (§9 health and model
states).
ᚠ `backend/hidden_agenda/main.py` (flags; exit code 3 means the
data dir is locked by another backend).
## Files to touch
ᚠ `client/Assets/HiddenAgenda/Net/BackendProcess.cs` (plain class)
and `BootController.cs` (MonoBehaviour in the Boot scene).
ᚠ `client/Assets/HiddenAgenda/Tests/EditMode/
BackendProcessTests.cs`.
## Steps
1. Pathᚹ `Path.Combine(Application.streamingAssetsPathᚺ ᛒbackendᛒᚺ
exeName)` where `exeName` is `hiddenᚠagendaᚠbackend.exe` on
Windowsᚺ else `hiddenᚠagendaᚠbackend`.
2. Free portᚹ bind a `TcpListener` on `IPAddress.Loopback`ᚺ port 0ᚺ
read the portᚺ stop it.
3. Tokenᚹ 32 random bytes from `RandomNumberGenerator`ᚺ
hexᚠencoded.
4. `ProcessStartInfo`ᚹ args `ᚠᚠport P ᚠᚠparentᚠpid
<Process.GetCurrentProcess().Id> ᚠᚠdataᚠdir ᛒ<persistentDataPath>/
runsᛒ ᚠᚠmodelsᚠdir ᛒ<streamingAssets>/backend/modelsᛒ`;
`EnvironmentᚲᛒHA_TOKENᛒᚷ = token`; `UseShellExecute = false`;
redirect stdout/stderr and append them to `<persistentDataPath>/
logs/backend.log`. Never put the token in args.
5. Poll `Health()` every 0.25 s until `status == ᛒreadyᛒ` or
`ClientConfig.healthTimeoutS`. If the process exits with code 3ᚺ
show ᛒSTATION ALREADY IN USEᛒ.
6. `llama.status`ᚹ `missing` → ᛒPAYLOAD MISSINGᛒ; `error` → ᛒPAYLOAD
FAILED INTEGRITYᛒ; `loading` → ᛒBRINGING SYSTEMS ONLINEᛒ until
`ready` or `modelLoadTimeoutS`; `ready` → load MainMenu.
7. Quit (`Application.quitting`)ᚹ `Shutdown()`ᚺ wait up to
`shutdownGraceS`ᚺ then `process.Kill(entireProcessTreeᚹ true)`.
8. Dev modeᚹ `#if HA_DEV`ᚺ if env `HA_BACKEND_URL` is set and its
host is `127.0.0.1` or `localhost`ᚺ skip launching and use it (token
from env `HA_TOKEN`). Release builds ignore it.
## Tests to add
ᚠ The built argument string never contains the token.
ᚠ `HA_BACKEND_URL=httpᚹ//example.com` is rejected (nonᚠloopback).
## Done when
ᚠ In a dev build with B05's output copied into `StreamingAssets/
backend/`ᚺ Boot reaches MainMenu.
ᚠ Replacing the GGUF with a different file shows ᛒPAYLOAD FAILED
INTEGRITYᛒ and does not offer New Run.
ᚠ Quitting leaves no `hiddenᚠagendaᚠbackend` or `llamaᚠserver`
process (check Task Manager / `ps`).
