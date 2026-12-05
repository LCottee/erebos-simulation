# U03 — PlayerViewStore and fixture playback
**Area:** client/Core · **Depends on:** U02 · **Size:** M
## Goal
A plain C# reducer store that holds the `PlayerView` mirror, applies
`ViewDelta`s, and raises one C# event per changed slice. Plus a
`FixturePlayback` MonoBehaviour that feeds it from the checked-in
fixture so M4 work needs no Python.
## Read first
- `docs/07_unity_client.md` lines 47–64 (§4).
- `docs/08_api_protocol.md` lines 489–536 (Deltas: `patch`,
`append`, `cleared`).
- `fixtures/client/` (produced by `python -m
hidden_agenda.tools.export_fixture`): `player_view_start.json`,
`stream.jsonl`, `player_view_end.json`.
## Files to touch
- `client/Assets/HiddenAgenda/Core/PlayerViewStore.cs` (plain
class, no MonoBehaviour).
- `client/Assets/HiddenAgenda/Core/ViewSlice.cs` (an enum of slice
names).
- `client/Assets/HiddenAgenda/Net/FixturePlayback.cs`
(MonoBehaviour).
- `client/Assets/HiddenAgenda/Tests/EditMode/
PlayerViewStoreTests.cs`.
## Steps
1. `PlayerViewStore`:
- `PlayerView View { get; private set; }`, `int LastSeq`.
- `void Reset(PlayerView view)` sets the view and raises
`Changed` for every slice.
- `void Apply(ViewDelta delta)`: for each non-null field in
`delta.Patch`, copy it over the same field of `View`; for each list
in `delta.Append`, add the entries to the matching list; for each
name in `delta.Cleared`, set that slice to null. Collect the changed
slice names and raise `event Action<ViewSlice> Changed` once per
slice.
- `bool Accept(long? seq)`: returns false (and does nothing) for
a seq ≤ `LastSeq`; returns true and updates `LastSeq` otherwise;
returns true for null seq. Callers check it before applying (this
prevents duplicates on reconnect).
- Write the field copying with explicit code per slice (no
reflection); there are about 22 slices.
2. `FixturePlayback`: on Start, load `player_view_start.json` into
`store.Reset`; then read `stream.jsonl` with `EnvelopeReader`, and
every `secondsPerEnvelope` (serialized field, default 0.5) dispatch
one envelope: `ViewDelta` → `store.Apply`; anything else → `event
Action<object> EnvelopeReceived` (other systems subscribe).
3. Expose the store as a singleton-free dependency: a `StoreHost`
MonoBehaviour that owns one `PlayerViewStore` and is found by other
components through a serialized reference.
## Tests to add
- Applying every `view.delta` from `stream.jsonl` to
`player_view_start.json` produces the same `Clock.T` and
`Affordances` count as `player_view_end.json`.
- `Accept(5)` twice → second call false.
- A delta that clears `conversation` raises
`Changed(ViewSlice.Conversation)` and leaves it null.
- A delta that clears `conversation` raises
`Changed(ViewSlice.Conversation)` and leaves it null.
## Done when
EditMode tests pass; in Play mode with `FixturePlayback` in a scene,
the console logs slice changes.
