# L04 — Live eval suites and surprise metrics

**Area:** tools/evals · **Depends on:** L01 · **Size:** M · **Needs:** the GPU machine

## Goal

`tools/evals.py` measures leaks, fallbacks and latency. Add the docs/09 §6 suites and metrics: surprise metrics, the latency budget per tier, and a committed report under `eval/`.

## Read first

- `docs/09_backend_architecture.md` lines 261–304 (§6 eval harness, §6.1 metrics, §6.2 suites).
- `docs/10_roadmap.md` lines 147–158 (M6).
- `backend/hidden_agenda/tools/evals.py`, `tools/models.py`.

## Steps

1. Add each metric in §6.1 that is missing (for example: share of NPC actions that were not the top-utility option; distinct intentions per NPC; actions involving the player per act). Put thresholds in `content/tuning.yaml` under a new `eval:` block.
2. Add `--suite smoke|live|leak` per §6.2.
3. Run `HA_PROVIDER=local ... .venv/bin/python -m hidden_agenda.tools.evals --seeds 0-4 --provider-env --suite live --out eval/live_<model>.json` on the dev GPU. Commit the report.
4. Run the same on a 12 GB card (or with `HA_HARDWARE_TIER=min`) and commit, or write the gap in `docs/00_decisions.md`.

## Done when

- `tests/test_evals.py` covers each new metric with the mock provider.
- `eval/` holds at least one live report with leak rate 0.

