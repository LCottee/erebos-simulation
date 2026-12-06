# L01 — Verify llama-server with a real GGUF

**Area:** llm (live) · **Depends on:** — · **Size:** S · **Needs:** the GPU machine, a llama.cpp build, one GGUF

## Goal

Verify the real-model path in an actual text-client conversation.

## Current status and remaining work

The local server, schema-constrained streaming, restart recovery and opt-in
`tests/test_live_llama.py` have been exercised with real GGUFs, including the
4B model. A short live run was also recorded for offline replay. The remaining
check is to play a conversation through the text client and confirm it returns
real model output. Re-run the opt-in test for the model and binary being used.

## Read first

- `docs/09_backend_architecture.md` lines 122–202 (§3 gateway, §3.1 llama-server).
- `backend/hidden_agenda/llm/providers/llama_cpp.py`, `llm/providers/openai_compatible.py`, `llm/manifest.py`, `api/providers.py`.
- `content/llm.yaml` (`hardware` tiers: `ctx`, `parallel`).

## Original requirements

1. If changing models, put a GGUF in `models/` and update `models/manifest.json`:
  `{"models": [{"model_id": "...", "label": "...", "filename": "x.gguf", "size_bytes": N, "sha256": "...", "min_vram_gb": 8, "licence": "..."}]}`. Get the hash with `.venv/bin/python -c "from hidden_agenda.llm.manifest import file_sha256; from pathlib import Path; print(file_sha256(Path('models/x.gguf')))"`.
2. Run the text client against it:
  `HA_PROVIDER=local HA_LLAMA_BINARY=/path/llama-server HA_LOCAL_MODEL_ID=<id> HA_HARDWARE_TIER=dev .venv/bin/python -m hidden_agenda.tools.play --seed 3 --name Ash`
3. Check: the server starts and becomes ready; a conversation streams tokens; `response_format` JSON-schema mode is accepted by your llama-server version (if not, switch to its `json_schema` field — check `llama-server --help`); `repeat_penalty` is accepted.
4. Kill the llama-server process mid-run and check the restart path (`LlamaServer.restart`) recovers; if the gateway does not call `restart` on a provider error yet, add that to `LlamaCppProvider.complete` (one restart attempt, then a fallback).
5. Add an opt-in test `tests/test_live_llama.py` skipped unless `HA_LIVE_LLAMA=1`, that starts the server and makes one `ConversationTurn` call.

## Done when

- The text client completes a conversation with real model output.
- `HA_LIVE_LLAMA=1 .venv/bin/python -m pytest -q tests/test_live_llama.py` passes on the GPU machine; the normal suite still passes without it.

