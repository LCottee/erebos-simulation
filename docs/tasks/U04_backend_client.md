# U04 — BackendClient (HTTP), EventStream (WebSocket), MainThreadDispatcher

**Area:** client/Net · **Depends on:** fixture store (completed) · **Size:** M

## Goal

Talk to a running backend: HTTP commands and queries with the bearer token and protocol header, a WebSocket stream with reconnect and `since=seq` resync, and a dispatcher that moves results onto Unity's main thread.

## Current status and remaining work

The client, stream, dispatcher and EditMode tests exist. Connect them to a
usable scene and run the live-backend check below, including reconnect and
resync; the existing fake-handler tests do not prove the full Unity-to-backend
flow.

## Read first

- `docs/08_api_protocol.md` lines 5–18 (§1 rules), 48–74 (§3 HTTP catalogue), 172–222 (§5, §6), 537–609 (§8), 719–741 (§11 errors).
- `backend/hidden_agenda/api/routes/player.py` (actual routes) and `api/app.py` → `require_token`: both HTTP and the WebSocket read `Authorization: Bearer <token>`. On `ClientWebSocket` set it with `Options.SetRequestHeader("Authorization", "Bearer " + token)`. A bad token closes the socket with code 1008. Send `X-HA-Protocol: 1` on every request: any other value gets `409 protocol_mismatch`, and every route but `/v1/health` returns `503 starting` until the backend has finished starting (docs/08 §9).

## Files to touch (all in `client/Assets/HiddenAgenda/Net/`)

- `MainThreadDispatcher.cs`: MonoBehaviour with a `ConcurrentQueue<Action>`; `Enqueue(Action)`; `Update()` drains it.
- `BackendClient.cs`: plain class. Constructor `(Uri baseUrl, string token, HttpClient http)`. Methods (all `async Task<T>`): `Health()`, `CreateRun(CreateRun)`, `ListRuns()`, `GetRun(id)`, `Resume(id)`, `GetView(id)`, `GetViewSince(id, seq)`, `Submit(id, Command)`, `PutNotes(id, PlayerNotes)`, `GetDebriefManifest(id)`, `GetDebriefSection(id, name)`, `Shutdown()`. Every request sets `Authorization: Bearer` and `X-HA-Protocol: 1`. A non-2xx response throws `BackendError { Status, Code, Message }` parsed from `ErrorBody`.
- `EventStream.cs`: plain class around `ClientWebSocket`. `ConnectAsync(runId, CancellationToken)`; a receive loop that reassembles frames, calls `EnvelopeReader.Read`, and enqueues to the dispatcher. On close or a 40 s silence (no message, pings count) reconnect with backoff 0.5 s, 1 s, 2 s, max 5 s, then call `GetViewSince(store.LastSeq)`: if `gap` is false replay its envelopes, else `store.Reset(view)`.
- `Tests/EditMode/BackendClientTests.cs`: use a fake `HttpMessageHandler`.

## Rules

- Never block the main thread (`.Result`, `.Wait()` are forbidden).
- Every envelope with a seq goes through `store.Accept(seq)` before it is applied (no duplicates after reconnect).
- `Command.client_cmd_id` is a new GUID per player click; a retry of the same click reuses it (idempotency).

## Tests to add

- A 409 response with an `ErrorBody` throws `BackendError` with that code.
- Headers include the bearer token and `X-HA-Protocol: 1`.
- Replaying envelopes with seqs 3,4,4,5 applies 3 of them.

## Done when

EditMode tests pass. Manual: start the backend (`cd backend && HA_TOKEN=<32 chars> .venv/bin/python -m hidden_agenda.main --port 47613 --dev`), point a test scene at it with `HA_BACKEND_URL`, create a run, and see `view.delta` envelopes logged.

