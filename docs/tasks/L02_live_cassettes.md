# L02 — Record live cassettes for the agent tests

**Area:** llm + tests · **Depends on:** L01 · **Size:** S · **Needs:** the GPU machine

## Goal

docs/10 §4: "A cassette-backed test completes a short run with no network and no GPU." Record a short real run once, commit the cassette, and replay it in CI.

## Read first

- `docs/09_backend_architecture.md` §3.5 (lines 175–196).
- `backend/hidden_agenda/llm/cassette.py` (`Cassette(replay=True)`, `save_cassette`, `load_cassette`).
- `backend/hidden_agenda/llm/gateway.py` (`Gateway(provider=None, cassette=...)` replays only).
- `backend/tests/test_play_flow.py` (a full flow with the mock; copy its shape).

## Steps

1. Write `backend/hidden_agenda/tools/record_cassette.py`: start a run (seed 3) with the live provider, play a fixed list of player commands (by verb: converse, say "Where were you last night?", end_conversation, wait ×6), then `save_cassette(gateway.cassette.records, path)` and save the command list and the final event-log hash next to it.
2. Run it on the GPU machine; commit `backend/tests/fixtures/cassettes/seed3_short.jsonl` and its `.json` sidecar (commands + hash).
3. Add `tests/test_cassette_replay.py`: build a gateway with `provider=None` and the loaded cassette in replay mode, replay the same commands, and assert the event-log hash matches.

## Done when

```
.venv/bin/python -m pytest -q tests/test_cassette_replay.py && .venv/bin/python -m pytest -q
```
passes on a machine with no GPU and no network.

