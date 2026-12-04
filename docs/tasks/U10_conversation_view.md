# U10 — Conversation view
**Areaᚹ** client/UI · **Depends onᚹ** U03 (U04 for live) · **Sizeᚹ**
M
## Goal
The portrait conversation overlayᚹ portrait with six expressionsᚺ
streaming transcriptᚺ player input (max 400 chars)ᚺ clock and
perᚠexchange costᚺ ᛒtaken asᛒ lines with clarifyᚺ patience body
languageᚺ commitment stamps.
## Read first
ᚠ `docs/07_unity_client.md` lines 90–99 (§5.4) — implement each
bullet.
ᚠ `docs/07_unity_client.md` lines 90–99 (§5.4) — implement each
bullet.
ᚠ `docs/08_api_protocol.md` §7 `conversation` slice and §8
`dialogue.token`ᚺ `dialogue.line`ᚺ `dialogue.emotion`.
## Files to touch
ᚠ `UI/Conversation/ConversationView.uxml/.uss/.cs` (screenᚠspace UI
Toolkit overlay).
ᚠ `UI/Conversation/PortraitSet.cs` (ScriptableObjectᚹ character id →
6 spritesᚹ neutralᚺ smileᚺ frownᚺ fearᚺ angerᚺ shock; plus
`corrupted`).
ᚠ `UI/Conversation/TranscriptModel.cs` (plain classᚺ testable).
## Rules
ᚠ Tokens (`dialogue.token`ᚺ no seq) append to the current NPC line
at a typewriter cadence. When `dialogue.line` arrives it
**replaces** the streamed text (the line wins over tokens; docs/10
M5).
ᚠ The view opens when `store.View.Conversation` becomes nonᚠnull
and closes when it is clearedᚺ after showing the exit line and the
note (ᛒX has had enough of your questions for nowᛒ) if the NPC ended
it.
ᚠ Sending text = the `say` affordance with `text`; ending =
`end_conversation`; clicking a ᛒtaken asᛒ line = `clarify` (only if
that affordance is listed).
ᚠ Remote (intercom) conversations show a waveform instead of the
portrait.
ᚠ Never show internal NPC fields — only what the slice contains.
## Tests to add (edit modeᚺ on `TranscriptModel`)
ᚠ Tokens ᛒHelᛒᚺ ᛒloᛒ then line ᛒHello.ᛒ → one transcript entry
ᛒHello.ᛒ.
ᚠ Playing `fixtures/client/stream.jsonl` yields 2 NPC lines.
## Done when
On the fixtureᚺ a conversation plays through and the portrait
changes expression (the fixture's NPC answers with emotion `frown`).
