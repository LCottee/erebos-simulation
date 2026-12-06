# U10 — Conversation view

**Area:** client/UI · **Depends on:** U04 for live; fixture store completed · **Size:** M

## Goal

The portrait conversation overlay: portrait with six expressions, streaming transcript, player input (max 400 chars), clock and per-exchange cost, "taken as" lines with clarify, patience body language, commitment stamps.

## Current status and remaining work

The view and transcript model exist, with EditMode tests for transcript
handling. The view and its envelope/command events still need to be wired into
a scene and exercised with fixture playback and live affordances. Supply the
portrait expressions and verify all presentation and exit behaviour below.

## Read first

- `docs/07_unity_client.md` lines 90–99 (§5.4) — implement each bullet.
- `docs/08_api_protocol.md` §7 `conversation` slice and §8 `dialogue.token`, `dialogue.line`, `dialogue.emotion`.

## Files to touch

- `UI/Conversation/ConversationView.uxml/.uss/.cs` (screen-space UI Toolkit overlay).
- `UI/Conversation/PortraitSet.cs` (ScriptableObject: character id → 6 sprites: neutral, smile, frown, fear, anger, shock; plus `corrupted`).
- `UI/Conversation/TranscriptModel.cs` (plain class, testable).

## Rules

- Tokens (`dialogue.token`, no seq) append to the current NPC line at a typewriter cadence. When `dialogue.line` arrives it **replaces** the streamed text (the line wins over tokens; docs/10 M5).
- The view opens when `store.View.Conversation` becomes non-null and closes when it is cleared, after showing the exit line and the note ("X has had enough of your questions for now") if the NPC ended it.
- Sending text = the `say` affordance with `text`; ending = `end_conversation`; clicking a "taken as" line = `clarify` (only if that affordance is listed).
- Remote (intercom) conversations show a waveform instead of the portrait.
- Never show internal NPC fields — only what the slice contains.

## Tests to add (edit mode, on `TranscriptModel`)

- Tokens "Hel", "lo" then line "Hello." → one transcript entry "Hello.".
- Playing `fixtures/client/stream.jsonl` yields 2 NPC lines.

## Done when

On the fixture, a conversation plays through and the portrait changes expression (the fixture's NPC answers with emotion `frown`).

