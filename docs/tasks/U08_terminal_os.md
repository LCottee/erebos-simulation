# U08 — HTAS/OS terminal and apps
**Areaᚹ** client/UI · **Depends onᚹ** U03ᚺ U07 · **Sizeᚹ** L (do one
app per sessionᚹ shell firstᚺ then CAMNETᚺ PERSONNELᚺ COMMSᚺ then
the rest)
## Goal
A fake OS built with UI Toolkitᚺ rendered to a RenderTexture on the
terminal CRTᚺ with pointer input mapped through the mesh UV. Apps
read store slices; buttons come only from `affordances`.
## Read first
ᚠ `docs/07_unity_client.md` lines 68–73 (§5.1 apps list) and 60–64
(affordances drive UI).
ᚠ `docs/08_api_protocol.md` lines 249–488 (§7 slicesᚹ read the slice
each app shows).
## Files to touch
ᚠ `UI/Terminal/TerminalPanel.cs`ᚹ owns a `PanelSettings` with
`targetTexture` = the CRT RTᚺ and `SetScreenToPanelSpaceFunction`
that raycasts the mouse onto the CRT mesh and converts
`hit.textureCoord` to panel pixels.
ᚠ `UI/Terminal/Shell.uxml` + `Shell.uss`ᚹ a top bar (clock from
`Clock.T`ᚺ station name)ᚺ an app launcher listᚺ an app area.
ᚠ One `UI/Terminal/Apps/<App>App.cs` + `.uxml` per appᚹ `CAMNET`
(feedsᚺ `reels` with overwrite countdown)ᚺ `ACCESS` (doorsᚺ
`logsRead`)ᚺ `PERSONNEL` (`dossiers`ᚺ `testimony` per person)ᚺ
`COMMS` (`messages`ᚺ `radioLog`ᚺ `me.commitments`)ᚺ `SIGINT`
(`signalLog`; hidden when empty)ᚺ `NOTES` (free text → `PutNotes`)ᚺ
`EVIDENCE` (`evidence`)ᚺ `STATEMENTS` (`testimony` with filters and
a sideᚠbyᚠside compare of two accounts of one window)ᚺ `JOURNAL`
(`journal`).
ᚠ Each app subscribes to `store.Changed` for its slices and
rebuilds its list.
## Rules
ᚠ Phosphor green `#7FBF8E` text on void `#07080A`ᚺ amber `#E0A040`
for interactive highlights; monospace font recorded in `client/
THIRD_PARTY.md`.
ᚠ An action button exists only if an affordance with that verb (and
target) is in `store.View.Affordances`. Clicking it calls U14's
`AffordanceInvoker`.
## Done when
On the fixtureᚹ open PERSONNEL and see each dossier; open COMMS and
see messages; CAMNET lists feeds. Editᚠmode testᚹ a `PersonnelApp`
viewᚠmodel built from `player_view_start.json` has one row per
dossier.
