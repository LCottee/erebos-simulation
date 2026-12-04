# U03 — PlayerViewStore and fixture playback
**Areaᚹ** client/Core · **Depends onᚹ** U02 · **Sizeᚹ** M
## Goal
A plain C# reducer store that holds the `PlayerView` mirrorᚺ applies
`ViewDelta`sᚺ and raises one C# event per changed slice. Plus a
`FixturePlayback` MonoBehaviour that feeds it from the checkedᚠin
fixture so M4 work needs no Python.
## Read first
ᚠ `docs/07_unity_client.md` lines 47–64 (§4).
ᚠ `docs/08_api_protocol.md` lines 489–536 (Deltasᚹ `patch`ᚺ
`append`ᚺ `cleared`).
ᚠ `fixtures/client/` (produced by `python ᚠm
hidden_agenda.tools.export_fixture`)ᚹ `player_view_start.json`ᚺ
`stream.jsonl`ᚺ `player_view_end.json`.
## Files to touch
ᚠ `client/Assets/HiddenAgenda/Core/PlayerViewStore.cs` (plain
classᚺ no MonoBehaviour).
ᚠ `client/Assets/HiddenAgenda/Core/ViewSlice.cs` (an enum of slice
names).
ᚠ `client/Assets/HiddenAgenda/Net/FixturePlayback.cs`
(MonoBehaviour).
ᚠ `client/Assets/HiddenAgenda/Tests/EditMode/
PlayerViewStoreTests.cs`.
## Steps
1. `PlayerViewStore`ᚹ
ᚠ `PlayerView View ᚦ get; private set; ᚱ`ᚺ `int LastSeq`.
ᚠ `void Reset(PlayerView view)` sets the view and raises
`Changed` for every slice.
ᚠ `void Apply(ViewDelta delta)`ᚹ for each nonᚠnull field in
`delta.Patch`ᚺ copy it over the same field of `View`; for each list
in `delta.Append`ᚺ add the entries to the matching list; for each
name in `delta.Cleared`ᚺ set that slice to null. Collect the changed
slice names and raise `event Action<ViewSlice> Changed` once per
slice.
ᚠ `bool Accept(long? seq)`ᚹ returns false (and does nothing) for
a seq ≤ `LastSeq`; returns true and updates `LastSeq` otherwise;
returns true for null seq. Callers check it before applying (this
prevents duplicates on reconnect).
ᚠ Write the field copying with explicit code per slice (no
reflection); there are about 22 slices.
2. `FixturePlayback`ᚹ on Startᚺ load `player_view_start.json` into
`store.Reset`; then read `stream.jsonl` with `EnvelopeReader`ᚺ and
every `secondsPerEnvelope` (serialized fieldᚺ default 0.5) dispatch
one envelopeᚹ `ViewDelta` → `store.Apply`; anything else → `event
Action<object> EnvelopeReceived` (other systems subscribe).
3. Expose the store as a singletonᚠfree dependencyᚹ a `StoreHost`
MonoBehaviour that owns one `PlayerViewStore` and is found by other
components through a serialized reference.
## Tests to add
ᚠ Applying every `view.delta` from `stream.jsonl` to
`player_view_start.json` produces the same `Clock.T` and
`Affordances` count as `player_view_end.json`.
ᚠ `Accept(5)` twice → second call false.
ᚠ A delta that clears `conversation` raises
`Changed(ViewSlice.Conversation)` and leaves it null.
ᚠ A delta that clears `conversation` raises
`Changed(ViewSlice.Conversation)` and leaves it null.
## Done when
EditMode tests pass; in Play mode with `FixturePlayback` in a sceneᚺ
the console logs slice changes.
