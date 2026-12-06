# U08 — HTAS/OS terminal and apps

**Area:** client/UI · **Depends on:** U07; fixture store completed · **Size:** L

## Goal

A fake OS built with UI Toolkit, rendered to a RenderTexture on the terminal CRT, with pointer input mapped through the mesh UV. Apps read store slices; buttons come only from `affordances`.

## Current status and remaining work

The user confirmed launcher clicks and personnel dossier navigation work. The
launcher now scrolls without a large visible scrollbar, CAMNET uses feed labels
rather than raw IDs, known actor IDs are rendered as names, and empty apps show
an explicit status. SIGINT is hidden until the signal log has data. Recheck
scrolling and dossier clicks in the Editor.
Complete the other app-specific behaviour below: in particular notes editing
and persistence, statement comparison, conditional SIGINT and affordance-backed
controls; the current simple row views alone do not satisfy those requirements.

## Read first

- `docs/07_unity_client.md` lines 68–73 (§5.1 apps list) and 60–64 (affordances drive UI).
- `docs/08_api_protocol.md` lines 249–488 (§7 slices: read the slice each app shows).

## Files to touch

- `UI/Terminal/TerminalPanel.cs`: owns a `PanelSettings` with `targetTexture` = the CRT RT, and `SetScreenToPanelSpaceFunction` that raycasts the mouse onto the CRT mesh and converts `hit.textureCoord` to panel pixels.
- `UI/Terminal/Shell.uxml` + `Shell.uss`: a top bar (clock from `Clock.T`, station name), an app launcher list, an app area.
- One `UI/Terminal/Apps/<App>App.cs` + `.uxml` per app: `CAMNET` (feeds, `reels` with overwrite countdown), `ACCESS` (doors, `logsRead`), `PERSONNEL` (`dossiers`, `testimony` per person), `COMMS` (`messages`, `radioLog`, `me.commitments`), `SIGINT` (`signalLog`; hidden when empty), `NOTES` (free text → `PutNotes`), `EVIDENCE` (`evidence`), `STATEMENTS` (`testimony` with filters and a side-by-side compare of two accounts of one window), `JOURNAL` (`journal`).
- Each app subscribes to `store.Changed` for its slices and rebuilds its list.

## Rules

- Phosphor green `#7FBF8E` text on void `#07080A`, amber `#E0A040` for interactive highlights; monospace font recorded in `client/THIRD_PARTY.md`.
- An action button exists only if an affordance with that verb (and target) is in `store.View.Affordances`. Clicking it calls U14's `AffordanceInvoker`.

## Done when

On the fixture: open PERSONNEL and see each dossier; open COMMS and see messages; CAMNET lists feeds. Edit-mode test: a `PersonnelApp` view-model built from `player_view_start.json` has one row per dossier.

