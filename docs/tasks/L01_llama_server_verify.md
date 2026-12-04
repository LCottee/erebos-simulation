# L01 — Verify llamaᚠserver with a real GGUF
**Areaᚹ** llm (live) · **Depends onᚹ** — · **Sizeᚹ** S · **Needsᚹ**
the GPU machineᚺ a llama.cpp buildᚺ one GGUF
## Goal
`llm/providers/llama_cpp.py` (startᚺ health pollᚺ restart with
backoffᚺ stop) and the `local` path in `api/providers.pyᚹᚹbuild_llm`
have never run against a real binary. Verify them and fix what
breaks.
## Read first
ᚠ `docs/09_backend_architecture.md` lines 122–202 (§3 gatewayᚺ §3.1
llamaᚠserver).
ᚠ `backend/hidden_agenda/llm/providers/llama_cpp.py`ᚺ `llm/
providers/openai_compatible.py`ᚺ `llm/manifest.py`ᚺ `api/
providers.py`.
ᚠ `backend/hidden_agenda/llm/providers/llama_cpp.py`ᚺ `llm/
providers/openai_compatible.py`ᚺ `llm/manifest.py`ᚺ `api/
providers.py`.
ᚠ `content/llm.yaml` (`hardware` tiersᚹ `ctx`ᚺ `parallel`).
## Steps
1. Put a GGUF in `models/` and write `models/manifest.json`ᚹ
`ᚦᛒmodelsᛒᚹ ᚲᚦᛒmodel_idᛒᚹ ᛒ...ᛒᚺ ᛒlabelᛒᚹ ᛒ...ᛒᚺ ᛒfilenameᛒᚹ
ᛒx.ggufᛒᚺ ᛒsize_bytesᛒᚹ Nᚺ ᛒsha256ᛒᚹ ᛒ...ᛒᚺ ᛒmin_vram_gbᛒᚹ 12ᚺ
ᛒlicenceᛒᚹ ᛒ...ᛒᚱᚷᚱ`. Get the hash with `.venv/bin/python ᚠc ᛒfrom
hidden_agenda.llm.manifest import file_sha256; from pathlib import
Path; print(file_sha256(Path('models/x.gguf')))ᛒ`.
2. Run the text client against itᚹ
`HA_PROVIDER=local HA_LLAMA_BINARY=/path/llamaᚠserver
HA_LOCAL_MODEL_ID=<id> HA_HARDWARE_TIER=dev .venv/bin/python ᚠm
hidden_agenda.tools.play ᚠᚠseed 3 ᚠᚠname Ash`
3. Checkᚹ the server starts and becomes ready; a conversation
streams tokens; `response_format` JSONᚠschema mode is accepted by
your llamaᚠserver version (if notᚺ switch to its `json_schema`
field — check `llamaᚠserver ᚠᚠhelp`); `repeat_penalty` is accepted.
4. Kill the llamaᚠserver process midᚠrun and check the restart path
(`LlamaServer.restart`) recovers; if the gateway does not call
`restart` on a provider error yetᚺ add that to
`LlamaCppProvider.complete` (one restart attemptᚺ then a fallback).
5. Add an optᚠin test `tests/test_live_llama.py` skipped unless
`HA_LIVE_LLAMA=1`ᚺ that starts the server and makes one
`ConversationTurn` call.
## Done when
ᚠ The text client completes a conversation with real model output.
ᚠ `HA_LIVE_LLAMA=1 .venv/bin/python ᚠm pytest ᚠq tests/
test_live_llama.py` passes on the GPU machine; the normal suite
still passes without it.
