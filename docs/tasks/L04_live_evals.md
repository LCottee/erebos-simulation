# L04 — Live eval suites and surprise metrics

**Area:** tools/evals · **Depends on:** L01 · **Size:** M · **Needs:** the GPU machine

## Goal

Finish and validate the docs/09 §6 eval suites and metrics, then evaluate the candidate model across five seeds.

## Current status and remaining work

The harness has suite and metric scaffolding and a tracked, leak-free 1.5B
seed-0 report. The attempted five-seed 1.5B run did not finish in 40 minutes
(Q-32). A local, ignored `backend/eval/live_qwen3-4b.json` contains five ended
runs with no reported leaks, but its model/settings provenance has not been
verified and it is not a committed certification report.

Before interpreting either report, fix and test metric definitions: cassette
records are not necessarily logical requests; schema and timeout fallbacks
must be separate; the current commit-cap breach value is a fallback ratio; and
record latency is not a measurement of P0 first-token latency. The existing
reports have no P0 first-token samples. Re-run or substantiate the five-seed
report with the selected model and tier, include its configuration, and assess
the specified thresholds without treating these proxy values as certification.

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

