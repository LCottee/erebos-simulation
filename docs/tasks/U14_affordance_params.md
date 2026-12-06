# U14 — Affordance invoker and parameter pickers

**Area:** client/UI · **Depends on:** U04; fixture store completed · **Size:** M

## Goal

One component turns an affordance into a `Command`: it renders a picker for each `ParamSpec`, builds `params`, and submits. Hotspots, terminal buttons and conversation input all go through it.

## Current status and remaining work

The builder, picker and invoker exist, with builder tests. Connect the invoker
to the live session and to hotspots, terminal and conversation controls;
ensure errors are shown to the player. Verify every required parameter kind
and complete the live door-movement check below.

## Read first

- `docs/07_unity_client.md` lines 60–64 (affordances drive UI; the ParamSpec kinds).
- `docs/08_api_protocol.md` lines 75–171 (§4 shared shapes: `Affordance`, `ParamSpec`) and 202–248 (§6 actions, verb ids).
- `schemas/v1/PlayerView.json` (`Affordance`, `ParamSpec`) and `schemas/v1/Command.json`.

## Files to touch

- `UI/Affordances/AffordanceInvoker.cs` (MonoBehaviour facade) and `CommandBuilder.cs` (plain class, testable).
- `UI/Affordances/ParamPicker.uxml/.cs`: `id`/`choice` → list of `options`; `id_list` → multi-select; `int` → stepper within min/max; `bool` → toggle; `text` → input with `max_length`; `demand` → two steps (kind, then target or item).

## Rules

- `InvokeFor(targetId)`: find affordances whose `target_id == targetId`; one → use it; several → show a small verb menu; none → do nothing.
- Show the affordance's `cost_min` as a preview ("+15 min") — preview only; the server decides.
- `client_cmd_id` = new GUID per click.
- On `BackendError` show the server's message diegetically (a terminal beep + line); never change local state because of a rejection.

## Tests to add (edit mode, on `CommandBuilder`)

- An affordance with one `text` param and input "hi" builds `params.text == "hi"`.
- Text longer than `max_length` is refused before sending.
- For every affordance in `fixtures/client/player_view_start.json`, `CommandBuilder` can build a command with default picks (no exceptions).

## Done when

Tests pass; in a live dev session, clicking the Lab B door hotspot moves the player (server confirms with a `view.delta`).

