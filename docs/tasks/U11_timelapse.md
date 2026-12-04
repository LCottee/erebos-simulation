# U11 — Timeᚠlapseᚺ interruptsᚺ waiting states
**Areaᚹ** client/Presentation · **Depends onᚹ** U03ᚺ U07 · **Sizeᚹ**
M
## Goal
On action commit the CRT clock fastᚠforwards and the observable
events scroll as log linesᚺ 1–3 sᚺ skippable; an interrupt stops it
and pulls focus; long waits play feeds as fastᚠforward VHS paced by
real ticks; incapacitation fades to a muffled timeᚠlapse.
## Read first
ᚠ `docs/07_unity_client.md` lines 101–113 (§5.5) — every paragraph
is a requirement.
ᚠ `docs/08_api_protocol.md` lines 223–233 (clock and interruption)ᚺ
§8 `action.accepted`ᚺ `timelapse.line`ᚺ `action.completed`ᚺ
`action.interrupted`.
## Files to touch
ᚠ `Presentation/TimeLapse/TimeLapseController.cs` (MonoBehaviour)
and `TimeLapseQueue.cs` (plain classᚺ testable).
## Rules
ᚠ Start on `action.accepted` (it carries `cost_min`); enqueue
`timelapse.line`s; end on `action.completed` or
`action.interrupted`.
ᚠ Duration = clamp(lines × 0.25 sᚺ `timelapseMinS`ᚺ
`timelapseMaxS`); click/space skips to the end **of what has
arrived** — never run ahead of the backend.
ᚠ `action.interrupted` → stop immediatelyᚺ red light sweep + klaxon
(Audio stub)ᚺ focus the relevant feed.
ᚠ While waiting for the backendᚺ never show a bare spinnerᚹ spin
the clockᚺ keep feeds animating.
ᚠ Frame cap drops to `frameCapWaiting` during timeᚠlapse
(`Application.targetFrameRate`)ᚺ back to `frameCapInteractive`
after.
ᚠ `mode == ᛒresolvingᛒ` with no affordances and an incapacitated/
critical status → fade to darkᚺ show only lines as they arriveᚺ
fade back when the mode returns.
## Tests to add (edit modeᚺ on `TimeLapseQueue`)
ᚠ Playing `fixtures/client/stream.jsonl` produces one timeᚠlapse
per `action.accepted`ᚺ each closed by its `action.completed`.
ᚠ Skip does not dequeue lines that have not arrived.
## Done when
On the fixtureᚺ committing (simulated by playback) shows the
scrolling lines and the clock jumps to the delta's time.
