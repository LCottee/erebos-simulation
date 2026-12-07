# U11 — Time-lapse, interrupts, waiting states

**Area:** client/Presentation · **Depends on:** U07 (completed); fixture store completed · **Size:** M

## Goal

On action commit the CRT clock fast-forwards and the observable events scroll as log lines, 1–3 s, skippable; an interrupt stops it and pulls focus; long waits play feeds as fast-forward VHS paced by real ticks; incapacitation fades to a muffled time-lapse.

## Current status and remaining work

The queue and controller are connected to fixture and live envelope delivery,
and a play-mode test sees fixture conversation/time-lapse lines. The clock
continues to update through the shared PlayerView store. Replace the console
warning/basic log overlay with the CRT interrupt, waiting and incapacitation
presentation described below.

## Read first

- `docs/07_unity_client.md` lines 101–113 (§5.5) — every paragraph is a requirement.
- `docs/08_api_protocol.md` lines 223–233 (clock and interruption), §8 `action.accepted`, `timelapse.line`, `action.completed`, `action.interrupted`.

## Files to touch

- `Presentation/TimeLapse/TimeLapseController.cs` (MonoBehaviour) and `TimeLapseQueue.cs` (plain class, testable).

## Rules

- Start on `action.accepted` (it carries `cost_min`); enqueue `timelapse.line`s; end on `action.completed` or `action.interrupted`.
- Duration = clamp(lines × 0.25 s, `timelapseMinS`, `timelapseMaxS`); click/space skips to the end **of what has arrived** — never run ahead of the backend.
- `action.interrupted` → stop immediately, red light sweep + klaxon (Audio stub), focus the relevant feed.
- While waiting for the backend, never show a bare spinner: spin the clock, keep feeds animating.
- Frame cap drops to `frameCapWaiting` during time-lapse (`Application.targetFrameRate`), back to `frameCapInteractive` after.
- `mode == "resolving"` with no affordances and an incapacitated/critical status → fade to dark, show only lines as they arrive, fade back when the mode returns.

## Tests to add (edit mode, on `TimeLapseQueue`)

- Playing `fixtures/client/stream.jsonl` produces one time-lapse per `action.accepted`, each closed by its `action.completed`.
- Skip does not dequeue lines that have not arrived.

## Done when

On the fixture, committing (simulated by playback) shows the scrolling lines and the clock jumps to the delta's time.

