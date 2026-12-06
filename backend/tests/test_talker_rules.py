"""Tests the rules applied after an NPC's conversation reply (the "talker" model call) (docs/03 §6).

Covers an NPC losing patience and avoiding the player, an accepted request being carried out, the
spoken line winning when it contradicts the structured decisions, and the player's `clarify` action.
"""

import asyncio
import json
from collections.abc import Callable

from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.conversation import exchange_proposals, npc_reply
from hidden_agenda.runtime.models import AdvanceOptions
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance, run_instant, run_proposal
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
KEYCARD = "item:keycard_hale"
ASK_CARD = {"act": "request", "demand": {"kind": "give_item", "item": KEYCARD}, "sentiment": 0.0}
RUMOUR = {"subject": "char:reyes", "predicate": "was_at", "object": "loc:lab_b"}


def reply(
    say: str,
    acts: list[dict[str, object]] | None = None,
    decisions: list[dict[str, object]] | None = None,
) -> Callable[[LlmRequest], str]:
    """Builds a mock talker that always answers with this line, interpreted speech acts and decisions."""

    def respond(_request: LlmRequest) -> str:
        return json.dumps(
            {
                "emotion": "neutral",
                "say": say,
                "interpreted_acts": acts or [],
                "decisions": decisions or [],
            }
        )

    return respond


def talking_to_hale(talker: Callable[[LlmRequest], str]) -> tuple[RunContext, Gateway]:
    """Starts a run where the player opens an in-person conversation with Hale, answered by the given talker."""
    ctx = new_run(content(), WorldBuilder.start().build(), 1)
    mock = MockProvider(responders={"ConversationTurn": talker})
    gateway = Gateway(mock, Cassette(), "mock", ctx.content.llm.repair_message, parallel=2)
    asyncio.run(advance(ctx, 5, command=proposal(PLAYER, "converse", target=HALE, choice="in_person")))
    assert ctx.state.world.conversation is not None
    return ctx, gateway


def say(ctx: RunContext, gateway: Gateway, text: str) -> str:
    """Runs one conversation exchange the way `RunSession.exchange` does and returns Hale's line."""

    async def exchange() -> str:
        outcome = await npc_reply(ctx, gateway, text, None)
        said, replies = exchange_proposals(ctx, proposal(PLAYER, "say", text=text), outcome)
        await advance(
            ctx,
            ctx.tuning.rules.conversation_exchange_min,
            command=said,
            gateway=gateway,
            options=AdvanceOptions(extra=replies),
        )
        if outcome.end and ctx.state.world.conversation is not None:
            run_instant(ctx, proposal(HALE, "end_conversation"))
        return outcome.say

    return asyncio.run(exchange())


def test_pressing_the_same_question_four_times_gets_the_player_shown_the_door() -> None:
    """On the fourth identical question Hale says an exit line, ends the talk, and refuses to talk for a while."""
    ctx, gateway = talking_to_hale(reply("I was asleep."))
    exits = ctx.content.characters[HALE].exit_lines

    replies = [say(ctx, gateway, "Where was Hale last night?") for _ in range(4)]

    world = ctx.state.world
    assert replies[:3] == ["I was asleep."] * 3
    assert replies[3] == exits[0]
    assert world.conversation is None
    assert world.avoiding[HALE] == world.t + ctx.tuning.talker.avoid_min
    again = run_proposal(ctx, proposal(PLAYER, "converse", target=HALE, choice="in_person"))
    assert again[0].outcome == "failure"


def test_an_accepted_request_that_can_be_done_now_happens_next_tick() -> None:
    """Hale accepting the keycard request records a commitment and hands the keycard over on the next tick."""
    ctx, gateway = talking_to_hale(
        reply("Here, take it.", [ASK_CARD], [{"kind": "accept_request", "request_index": 0}])
    )

    say(ctx, gateway, "Can I have your keycard?")
    holder_after_reply = ctx.state.world.items[KEYCARD].holder
    asyncio.run(advance(ctx, 5, gateway=gateway))

    commitments = [commitment for commitment in ctx.state.world.commitments.values() if commitment.debtor == HALE]
    assert holder_after_reply == HALE
    assert ctx.state.world.items[KEYCARD].holder == PLAYER
    assert [(commitment.creditor, commitment.kind) for commitment in commitments] == [(PLAYER, "demand")]


def test_a_line_that_accepts_wins_over_decisions_that_refuse() -> None:
    """When Hale's line agrees but the decisions refuse, the agreement stands and a give action is queued."""
    ctx, gateway = talking_to_hale(
        reply("Fine. It's yours.", [ASK_CARD], [{"kind": "refuse_request", "request_index": 0}])
    )

    say(ctx, gateway, "Can I have your keycard?")

    assert [commitment.debtor for commitment in ctx.state.world.commitments.values()] == [HALE]
    assert ctx.runtime.queued[0].def_id == "give"


def test_clarify_drops_the_players_reading_but_what_the_npc_heard_stands() -> None:
    """Clarifying removes a claim from what the player is recorded as having said, but Hale still believes it."""
    ctx, gateway = talking_to_hale(reply("Is that so.", [{"act": "assert", "prop": RUMOUR, "sentiment": 0.0}]))

    say(ctx, gateway, "Reyes was in Lab B.")
    minds = ctx.state.minds
    claim = next(claim.id for claim in minds.claims.values() if claim.prop.subject == "char:reyes")
    told_before = [told.claim_id for told in minds.told.get(PLAYER, [])]
    run_instant(ctx, proposal(PLAYER, "clarify", choice="0"))

    assert claim in told_before
    assert claim not in [told.claim_id for told in ctx.state.minds.told.get(PLAYER, [])]
    assert claim in ctx.state.minds.beliefs[HALE]
