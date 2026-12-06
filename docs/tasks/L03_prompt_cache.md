# L03 — Prompt cache and slot pinning

**Area:** llm · **Depends on:** L01 for live validation · **Size:** M · **Needs:** the GPU machine to measure

## Goal

docs/09 §3.4: keep each actor's static prompt prefix (persona, rules) identical across calls and pin an actor to a llama-server slot so its KV cache is reused. Measure the latency win.

## Current status and remaining work

Local requests enable caching and stable actor slot selection, and the static
strategist prefix and slot assignment have tests. `backend/eval/prompt_cache.md`
records 50 calls per mode on the 1.5B model, with no measured latency win.
That benchmark repeats a simplified prompt rather than exercising real
strategist prompts across actors. Measure representative calls with and without
pinning, document the setup and results, and investigate any regression; do not
assume slot pinning helps based on the existing numbers.

## Read first

- `docs/09_backend_architecture.md` lines 164–174 (§3.4) and `docs/03_agent_runtime.md` §8.5 (lines 469–505).
- `backend/hidden_agenda/agents/prompts.py` → `render_messages` (section order decides the shared prefix).
- `backend/hidden_agenda/llm/providers/openai_compatible.py` → request body (llama-server accepts `id_slot` and `cache_prompt`).

## Original requirements

1. Make sure static sections come first in every strategist and talker prompt and that nothing time-varying (clock, perceived events) appears before them.
2. Add `cache_prompt: true` and `id_slot: <n>` to the local request body; map actor → slot with a stable hash modulo `tier.parallel - 1` (slot 0 is reserved for P0).
3. Record p50/p95 latency for 50 strategist calls with and without pinning using `tools/evals.py --provider-env`; write the numbers in `eval/prompt_cache.md`.

## Done when

- Unit test: the first N characters of two consecutive strategist prompts for the same actor are identical (N = the static prefix length).
- The eval note shows the measured difference.

