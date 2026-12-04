# L04 — Live eval suites and surprise metrics
**Areaᚹ** tools/evals · **Depends onᚹ** L01 · **Sizeᚹ** M ·
**Needsᚹ** the GPU machine
## Goal
`tools/evals.py` measures leaksᚺ fallbacks and latency. Add the
docs/09 §6 suites and metricsᚹ surprise metricsᚺ the latency budget
per tierᚺ and a committed report under `eval/`.
## Read first
ᚠ `docs/09_backend_architecture.md` lines 261–304 (§6 eval harnessᚺ
§6.1 metricsᚺ §6.2 suites).
ᚠ `docs/10_roadmap.md` lines 147–158 (M6).
ᚠ `backend/hidden_agenda/tools/evals.py`ᚺ `tools/models.py`.
## Steps
1. Add each metric in §6.1 that is missing (for exampleᚹ share of
NPC actions that were not the topᚠutility option; distinct
intentions per NPC; actions involving the player per act). Put
thresholds in `content/tuning.yaml` under a new `evalᚹ` block.
2. Add `ᚠᚠsuite smoke|live|leak` per §6.2.
3. Run `HA_PROVIDER=local ... .venv/bin/python ᚠm
hidden_agenda.tools.evals ᚠᚠseeds 0ᚠ4 ᚠᚠproviderᚠenv ᚠᚠsuite live
ᚠᚠout eval/live_<model>.json` on the dev GPU. Commit the report.
4. Run the same on a 12 GB card (or with `HA_HARDWARE_TIER=min`) and
commitᚺ or write the gap in `docs/00_decisions.md`.
## Done when
ᚠ `tests/test_evals.py` covers each new metric with the mock
provider.
ᚠ `eval/` holds at least one live report with leak rate 0.
