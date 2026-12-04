# L03 — Prompt cache and slot pinning
**Areaᚹ** llm · **Depends onᚹ** L01 · **Sizeᚹ** M · **Needsᚹ** the
GPU machine to measure
## Goal
docs/09 §3.4ᚹ keep each actor's static prompt prefix (personaᚺ
rules) identical across calls and pin an actor to a llamaᚠserver
slot so its KV cache is reused. Measure the latency win.
## Read first
ᚠ `docs/09_backend_architecture.md` lines 164–174 (§3.4) and `docs/
03_agent_runtime.md` §8.5 (lines 469–505).
ᚠ `backend/hidden_agenda/agents/prompts.py` → `render_messages`
(section order decides the shared prefix).
ᚠ `backend/hidden_agenda/llm/providers/openai_compatible.py` →
request body (llamaᚠserver accepts `id_slot` and `cache_prompt`).
## Steps
1. Make sure static sections come first in every strategist and
talker prompt and that nothing timeᚠvarying (clockᚺ perceived
events) appears before them.
2. Add `cache_promptᚹ true` and `id_slotᚹ <n>` to the local request
body; map actor → slot with a stable hash modulo `tier.parallel ᚠ
1` (slot 0 is reserved for P0).
2. Add `cache_promptᚹ true` and `id_slotᚹ <n>` to the local request
body; map actor → slot with a stable hash modulo `tier.parallel ᚠ
1` (slot 0 is reserved for P0).
3. Record p50/p95 latency for 50 strategist calls with and without
pinning using `tools/evals.py ᚠᚠproviderᚠenv`; write the numbers in
`eval/prompt_cache.md`.
## Done when
ᚠ Unit testᚹ the first N characters of two consecutive strategist
prompts for the same actor are identical (N = the static prefix
length).
ᚠ The eval note shows the measured difference.
