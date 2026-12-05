# L03 — Prompt cache and slot pinning
**Area:** llm · **Depends on:** L01 · **Size:** M · **Needs:** the
GPU machine to measure
## Goal
docs/09 §3.4: keep each actor's static prompt prefix (persona,
rules) identical across calls and pin an actor to a llama-server
slot so its KV cache is reused. Measure the latency win.
## Read first
- `docs/09_backend_architecture.md` lines 164–174 (§3.4) and `docs/
03_agent_runtime.md` §8.5 (lines 469–505).
- `backend/hidden_agenda/agents/prompts.py` → `render_messages`
(section order decides the shared prefix).
- `backend/hidden_agenda/llm/providers/openai_compatible.py` →
request body (llama-server accepts `id_slot` and `cache_prompt`).
## Steps
1. Make sure static sections come first in every strategist and
talker prompt and that nothing time-varying (clock, perceived
events) appears before them.
2. Add `cache_prompt: true` and `id_slot: <n>` to the local request
body; map actor → slot with a stable hash modulo `tier.parallel -
1` (slot 0 is reserved for P0).
2. Add `cache_prompt: true` and `id_slot: <n>` to the local request
body; map actor → slot with a stable hash modulo `tier.parallel -
1` (slot 0 is reserved for P0).
3. Record p50/p95 latency for 50 strategist calls with and without
pinning using `tools/evals.py --provider-env`; write the numbers in
`eval/prompt_cache.md`.
## Done when
- Unit test: the first N characters of two consecutive strategist
prompts for the same actor are identical (N = the static prefix
length).
- The eval note shows the measured difference.
