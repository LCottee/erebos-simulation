# U15 — Dev god-view overlay

**Area:** client/Dev · **Depends on:** U04 · **Size:** S

## Goal

A debug overlay, compiled only with the `HA_DEV` define, that shows the backend's dev routes: the hidden truth, every actor's state, and the LLM call log. Release builds must not contain it.

## Current status and remaining work

The dev assembly, client and a runtime bootstrap now connect the overlay to
the live session; the overlay builds its UI without scene coupling. A Windows
release build succeeded with no `HA.Dev.dll`, and the normal backend returns
404 for truth. DevClient tests cover Truth, Actors and LLM routes plus auth and
protocol headers. Manually verify F12, refresh and all three tabs visually
against a running dev backend. A packaged `--dev` backend was exercised
end-to-end and returned valid Truth, Actors and LLM responses.

## Read first

- `backend/hidden_agenda/api/dev.py` (routes and the `TruthDump`, `ActorDump` shapes; mounted only with `--dev`).
- `docs/07_unity_client.md` line 32 (`HA.Dev` compiled only with `HA_DEV`).
- `docs/10_roadmap.md` lines 140–145 (release build must get 404 from the truth route).

## Files to touch

- `Dev/GodView.cs` + `GodView.uxml` (toggle with F12).
- `Dev/DevClient.cs`: GET `/v1/dev/runs/{id}/truth`, `/v1/dev/runs/{id}/actors/{actor_id}` (one call per actor id from the view's dossiers), `/v1/dev/runs/{id}/llm` (paths as in `api/dev.py`; check the router prefix in `api/app.py`). Parse with `JObject` — these shapes are not in `schemas/` on purpose.

## Rules

- Every file in `Dev/` sits inside the `HA.Dev` assembly with the `HA_DEV` define constraint. Nothing outside `Dev/` references it.
- Tabs: Truth (roles, night steps, evidence), Actors (location, status, intention, beliefs count), LLM (schema name, actor, latency, fallback flag). Refresh button; no auto-poll.

## Done when

- Dev build + backend `--dev`: F12 shows all three tabs with data.
- Release build: the `HA.Dev` assembly is absent from `Managed/` in the build output, and a manual `curl` to the truth route on a non-dev backend returns 404.

