# U13 — Debrief viewer and share card

**Area:** client/UI · **Depends on:** U04 · **Size:** M

## Goal

After `run.ended`, the Debrief scene shows the classified report on a CRT: fetch the manifest, then each section as it becomes ready, render blocks (prose, portraits, timeline marks), and export a share card image.

## Current status and remaining work

The scene is connected to `run.ended`, debrief section-ready events and the
live `GameSession`. A packaged rules-only run reached the end, and all eight
manifest sections were fetched successfully. Share-card export is now
Windows-safe and has a PNG regression test. Automated visual tests now render
timeline, portrait-badge and objective-outcome blocks. Verify the complete CRT
composition and final portrait badges against a live ended run after art is
available.

## Read first

- `docs/08_api_protocol.md` lines 663–718 (§10 debrief).
- `docs/06_director_and_debrief.md` (part B: the eight sections and their intent).
- `backend/hidden_agenda/debrief/report.py` (section names and block shapes actually produced).
- `backend/hidden_agenda/api/routes/debrief.py` (409 `run_still_active` before the end).

## Files to touch

- `Scenes/Debrief.unity`, `UI/Debrief/DebriefView.uxml/.uss/.cs`, `UI/Debrief/ShareCard.cs`.

## Steps

1. On `run.ended`, load the Debrief scene. Call `GetDebriefManifest`; list sections in manifest order with a "DECLASSIFYING…" state.
2. For each section whose status is ready (or on `debrief.section_ready`), call `GetDebriefSection` and render its blocks: prose paragraphs; `portrait_ids` as small badge photos (from U10's `PortraitSet`); time marks formatted with `TimeFormat.Hhmm`.
3. Institutional blue `#3E5872` forms on the CRT; redaction bars animate away when a section loads.
4. Share card: render a fixed 1200×630 UI Toolkit panel (run seed, the culprit's portrait, one headline line from the first section) into a RenderTexture, `ReadPixels`, `EncodeToPNG`, save to `persistentDataPath/sharecards/`.

## Done when

Against a backend run that has ended (dev: start a run, then fast-forward with the dev routes or let the text client finish), every section renders and the share card PNG is written. Debrief requests before the end show nothing (they return 409).

