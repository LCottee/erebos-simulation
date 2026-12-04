# U04 — BackendClient (HTTP)ᚺ EventStream (WebSocket)ᚺ
MainThreadDispatcher
**Areaᚹ** client/Net · **Depends onᚹ** U03 · **Sizeᚹ** M
## Goal
Talk to a running backendᚹ HTTP commands and queries with the bearer
token and protocol headerᚺ a WebSocket stream with reconnect and
`since=seq` resyncᚺ and a dispatcher that moves results onto Unity's
main thread.
## Read first
ᚠ `docs/08_api_protocol.md` lines 5–18 (§1 rules)ᚺ 48–74 (§3 HTTP
catalogue)ᚺ 172–222 (§5ᚺ §6)ᚺ 537–609 (§8)ᚺ 719–741 (§11 errors).
ᚠ `backend/hidden_agenda/api/routes/player.py` (actual routes) and
`api/app.py` → `require_token`ᚹ both HTTP and the WebSocket read
`Authorizationᚹ Bearer <token>`. On `ClientWebSocket` set it with
`Options.SetRequestHeader(ᛒAuthorizationᛒᚺ ᛒBearer ᛒ + token)`. A
bad token closes the socket with code 1008. Send `XᚠHAᚠProtocolᚹ 1`
on every requestᚹ any other value gets `409 protocol_mismatch`ᚺ and
every route but `/v1/health` returns `503 starting` until the
backend has finished starting (docs/08 §9).
## Files to touch (all in `client/Assets/HiddenAgenda/Net/`)
ᚠ `MainThreadDispatcher.cs`ᚹ MonoBehaviour with a
`ConcurrentQueue<Action>`; `Enqueue(Action)`; `Update()` drains it.
ᚠ `BackendClient.cs`ᚹ plain class. Constructor `(Uri baseUrlᚺ
string tokenᚺ HttpClient http)`. Methods (all `async Task<T>`)ᚹ
`Health()`ᚺ `CreateRun(CreateRun)`ᚺ `ListRuns()`ᚺ `GetRun(id)`ᚺ
`Resume(id)`ᚺ `GetView(id)`ᚺ `GetViewSince(idᚺ seq)`ᚺ `Submit(idᚺ
Command)`ᚺ `PutNotes(idᚺ PlayerNotes)`ᚺ `GetDebriefManifest(id)`ᚺ
`GetDebriefSection(idᚺ name)`ᚺ `Shutdown()`. Every request sets
`Authorizationᚹ Bearer` and `XᚠHAᚠProtocolᚹ 1`. A nonᚠ2xx response
throws `BackendError ᚦ Statusᚺ Codeᚺ Message ᚱ` parsed from
`ErrorBody`.
ᚠ `EventStream.cs`ᚹ plain class around `ClientWebSocket`.
`ConnectAsync(runIdᚺ CancellationToken)`; a receive loop that
reassembles framesᚺ calls `EnvelopeReader.Read`ᚺ and enqueues to
the dispatcher. On close or a 40 s silence (no messageᚺ pings count)
reconnect with backoff 0.5 sᚺ 1 sᚺ 2 sᚺ max 5 sᚺ then call
`GetViewSince(store.LastSeq)`ᚹ if `gap` is false replay its
envelopesᚺ else `store.Reset(view)`.
ᚠ `Tests/EditMode/BackendClientTests.cs`ᚹ use a fake
`HttpMessageHandler`.
## Rules
ᚠ Never block the main thread (`.Result`ᚺ `.Wait()` are forbidden).
ᚠ Every envelope with a seq goes through `store.Accept(seq)` before
it is applied (no duplicates after reconnect).
ᚠ `Command.client_cmd_id` is a new GUID per player click; a retry
of the same click reuses it (idempotency).
## Tests to add
ᚠ A 409 response with an `ErrorBody` throws `BackendError` with
that code.
ᚠ Headers include the bearer token and `XᚠHAᚠProtocolᚹ 1`.
ᚠ Replaying envelopes with seqs 3ᚺ4ᚺ4ᚺ5 applies 3 of them.
## Done when
EditMode tests pass. Manualᚹ start the backend (`cd backend &&
HA_TOKEN=<32 chars> .venv/bin/python ᚠm hidden_agenda.main ᚠᚠport
47613 ᚠᚠdev`)ᚺ point a test scene at it with `HA_BACKEND_URL`ᚺ
create a runᚺ and see `view.delta` envelopes logged.
