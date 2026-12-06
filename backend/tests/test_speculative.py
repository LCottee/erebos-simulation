"""Tests speculative strategist calls, made for the next tick while the player is still reading (docs/03 §8.2).

A speculative answer is used only if the next tick sends exactly the same request; otherwise it is
thrown away and the call is made again. Replays never speculate but still produce the same events.
In the recorded calls, priority 1 is a normal blocking call and priority 2 a speculative one.
"""

import asyncio
import json

from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.cognition import speculate
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import AdvanceOptions
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance
from tests.builders import WorldBuilder, content

OKAFOR = "char:okafor"
VAHL = "char:vahl"
TICKS = 8


def hold(_request: LlmRequest) -> str:
    """Answers every mock strategic decision by holding with option A."""
    return json.dumps({"thought": "Hold.", "choice": "A"})


def station(cassette: Cassette | None = None) -> tuple[RunContext, MockProvider, Gateway]:
    """Starts a run with Okafor and Vahl driven by the model, returning the run, the mock provider and a gateway.

    When `cassette` is a replay recording, the gateway answers only from it and never calls the mock.
    """
    ctx = new_run(content(), WorldBuilder.start().build(), 1)
    for actor in (OKAFOR, VAHL):
        ctx.state.world.actors[actor].controller = "llm"
    mock = MockProvider(responders={"StrategicDecision": hold})
    provider = None if cassette is not None and cassette.replay else mock
    return (
        ctx,
        mock,
        Gateway(provider, cassette or Cassette(), "mock", ctx.content.llm.repair_message, parallel=2),
    )


def strategist_records(gateway: Gateway, actor: str) -> list[tuple[bool, int]]:
    """Returns (committed, priority) for each recorded strategist call made for the actor."""
    return [
        (record.committed, record.priority)
        for record in gateway.cassette.records
        if record.actor == actor and record.schema_name == "StrategicDecision"
    ]


def strategist_calls(mock: MockProvider, actor: str) -> int:
    """Counts the strategist requests the mock provider received for the actor."""
    return sum(1 for request in mock.calls if request.actor == actor and request.schema_name == "StrategicDecision")


def test_an_unchanged_view_uses_the_speculation_without_a_second_call() -> None:
    """If nothing Okafor knows changes, the speculative answer is committed and no second call is made."""
    ctx, mock, gateway = station()

    speculated = asyncio.run(speculate(ctx, gateway))
    asyncio.run(advance(ctx, 5, gateway=gateway, options=AdvanceOptions(speculated=speculated)))

    assert strategist_calls(mock, OKAFOR) == 1
    assert strategist_records(gateway, OKAFOR) == [(True, 2)]
    assert gateway.cassette.pending == []


def test_a_changed_view_discards_the_speculation_and_calls_again() -> None:
    """If Vahl moves before the tick, the speculative answer is dropped uncommitted and a normal call is made."""
    ctx, mock, gateway = station()

    speculated = asyncio.run(speculate(ctx, gateway))
    ctx.state.world.actors[VAHL].location = "loc:quarters"
    asyncio.run(advance(ctx, 5, gateway=gateway, options=AdvanceOptions(speculated=speculated)))

    assert strategist_calls(mock, OKAFOR) == 2
    assert strategist_records(gateway, OKAFOR) == [(True, 1), (False, 2)]


def test_replay_reproduces_a_speculating_run_without_speculating() -> None:
    """A run that used speculative answers replays to the same events without speculating."""
    live, _, gateway = station()
    for _ in range(TICKS):
        speculated = asyncio.run(speculate(live, gateway))
        asyncio.run(advance(live, 5, gateway=gateway, options=AdvanceOptions(speculated=speculated)))

    replay, _, replayer = station(Cassette(gateway.cassette.records, replay=True))
    for _ in range(TICKS):
        asyncio.run(advance(replay, 5, gateway=replayer))

    assert any(record.committed and record.priority == 2 for record in gateway.cassette.records)
    assert [e.model_dump() for e in replay.events] == [e.model_dump() for e in live.events]
