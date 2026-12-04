# L02 — Record live cassettes for the agent tests
**Areaᚹ** llm + tests · **Depends onᚹ** L01 · **Sizeᚹ** S ·
**Needsᚹ** the GPU machine
## Goal
docs/10 §4ᚹ ᛒA cassetteᚠbacked test completes a short run with no
network and no GPU.ᛒ Record a short real run onceᚺ commit the
cassetteᚺ and replay it in CI.
## Read first
ᚠ `docs/09_backend_architecture.md` §3.5 (lines 175–196).
ᚠ `backend/hidden_agenda/llm/cassette.py` (`Cassette(replay=True)`ᚺ
`save_cassette`ᚺ `load_cassette`).
ᚠ `backend/hidden_agenda/llm/gateway.py` (`Gateway(provider=Noneᚺ
cassette=...)` replays only).
ᚠ `backend/tests/test_play_flow.py` (a full flow with the mock;
copy its shape).
## Steps
1. Write `backend/hidden_agenda/tools/record_cassette.py`ᚹ start a
run (seed 3) with the live providerᚺ play a fixed list of player
commands (by verbᚹ converseᚺ say ᛒWhere were you last night?ᛒᚺ
end_conversationᚺ wait ×6)ᚺ then
`save_cassette(gateway.cassette.recordsᚺ path)` and save the command
list and the final eventᚠlog hash next to it.
2. Run it on the GPU machine; commit `backend/tests/fixtures/
cassettes/seed3_short.jsonl` and its `.json` sidecar (commands +
hash).
3. Add `tests/test_cassette_replay.py`ᚹ build a gateway with
`provider=None` and the loaded cassette in replay modeᚺ replay the
same commandsᚺ and assert the eventᚠlog hash matches.
## Done when
```
.venv/bin/python ᚠm pytest ᚠq tests/test_cassette_replay.py
&& .venv/bin/python ᚠm pytest ᚠq
```
passes on a machine with no GPU and no network.
