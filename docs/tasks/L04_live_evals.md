# L04 — Live eval suites and surprise metrics

**Area:** tools/evals · **Depends on:** L01 · **Size:** M · **Needs:** the GPU machine

## Goal

Finish and validate the docs/09 §6 eval suites and metrics, then evaluate the candidate model across five seeds.

## Current status and remaining work

The harness now distinguishes logical requests from repair records, schema
fallbacks from timeouts and provider failures, and records real P0 first-token
latency. A fresh five-seed Qwen 3 4B dev-tier run is leak-free, but records
69.3% timeout fallback and 8.4% schema repair (Q-33). It is not a certification
report because the locked thresholds are missed, no P0 conversation samples
were produced, and actual 8 GB-min behaviour remains unmeasured.

Tune or replace the model/runtime policy, then re-run the five-seed report with
P0 samples and verify an actual 8 GB machine. Preserve the human "I could retell
this" notes; automated surprise proxies are not a substitute.

## Read first

- `docs/09_backend_architecture.md` lines 261–304 (§6 eval harness, §6.1 metrics, §6.2 suites).
- `docs/10_roadmap.md` lines 147–158 (M6).
- `backend/hidden_agenda/tools/evals.py`, `tools/models.py`.

## Original requirements

1. Add each metric in §6.1 that is missing (for example: share of NPC actions that were not the top-utility option; distinct intentions per NPC; actions involving the player per act). Put thresholds in `content/tuning.yaml` under a new `eval:` block.
2. Add `--suite smoke|live|leak` per §6.2.
3. Run `HA_PROVIDER=local ... .venv/bin/python -m hidden_agenda.tools.evals --seeds 0-4 --provider-env --suite live --out eval/live_<model>.json` on the dev GPU. Commit the report.
4. Run the same on an 8 GB card (or with `HA_HARDWARE_TIER=min`) and commit, or write the gap in `docs/00_decisions.md`. A tier setting alone does not demonstrate performance on 8 GB hardware.

## Done when

- `tests/test_evals.py` covers each new metric with the mock provider.
- `eval/` holds at least one live report with leak rate 0.

