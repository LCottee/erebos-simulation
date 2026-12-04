"""Tests the plea turn, where a player under attack talks to the attacker to try to stop them (docs/04 §16).

The attacker's model reply includes a `relent` flag; that recorded flag decides whether the attack stops,
both in the live run and when the run is replayed from recorded responses.
"""

import asyncio
import json

from hidden_agenda.core.models import Relationship
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.turn import advance
from tests.builders import proposal
from tests.test_combat import PLAYER, REYES, player_under_attack

PLEA = "Reyes, it's me. You know me."


def relent(request: LlmRequest) -> str:
    """Answers a mock plea turn with a shocked attacker who relents."""
    return json.dumps({"emotion": "shock", "say": "I... no. Go.", "relent": True})


def plead(ctx: RunContext, gateway: Gateway) -> None:
    """Submits the player's plea as a reaction command and resolves it immediately."""
    command = proposal(PLAYER, "react", choice="plead", text=PLEA).model_copy(
        update={"source": "player"}
    )
    asyncio.run(advance(ctx, 0, command, gateway=gateway))


def gateway_for(ctx: RunContext, mock: MockProvider | None, cassette: Cassette) -> Gateway:
    """Builds a model gateway over a mock provider (None when replaying only from the cassette recording)."""
    return Gateway(mock, cassette, "mock", ctx.content.llm.repair_message, parallel=2)


def test_a_relenting_attacker_stops_and_replay_repeats_it() -> None:
    """A relenting attacker frees the player, gets a cooldown and warmer feelings, and replay yields the same events."""
    live = player_under_attack()
    gateway = gateway_for(live, MockProvider(responders={"PleaTurn": relent}), Cassette())
    before = live.state.minds.relationships.get(REYES, {}).get(PLAYER, Relationship()).affinity
    moved = next(
        rule.affinity for rule in live.content.relationship_rules if rule.id == "plead_success"
    )

    plead(live, gateway)

    replay = player_under_attack()
    plead(replay, gateway_for(replay, None, Cassette(gateway.cassette.records, replay=True)))
    feeling = live.state.minds.relationships.get(REYES, {}).get(PLAYER, Relationship())
    assert live.state.world.actors[PLAYER].status == "free"
    assert any(cooldown.attacker == REYES for cooldown in live.state.world.attack_cooldowns)
    assert abs(feeling.affinity - (before + moved)) < 1e-9
    assert [e.model_dump() for e in replay.events] == [e.model_dump() for e in live.events]
    assert PLEA in gateway.cassette.records[0].messages[-1].content


def test_a_plea_that_times_out_does_not_stop_the_attack() -> None:
    """If the attacker's reply misses the conversation timeout, the attack goes ahead and the player dies."""
    ctx = player_under_attack()
    ctx.tuning = ctx.tuning.model_copy(
        update={"latency": ctx.tuning.latency.model_copy(update={"p0_timeout_s": 0.05})}
    )
    mock = MockProvider(
        replies={
            "PleaTurn": [
                "SLEEP:0.5",
                json.dumps({"emotion": "neutral", "say": "No.", "relent": True}),
            ]
        }
    )

    plead(ctx, gateway_for(ctx, mock, Cassette()))

    assert ctx.state.world.actors[PLAYER].status == "dead"
