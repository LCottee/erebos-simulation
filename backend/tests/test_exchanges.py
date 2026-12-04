"""Tests conversations between two NPCs, which resolve as structured exchanges (docs/03 §7).

Each side first states a private intent (its goal, what it will share, what it will ask for). A resolver
turns the two intents into an exchange of claims and requests. Spoken prose is only written if the player
can hear it, for example through a bug planted in the room.
"""

import asyncio
import json
import re

from hidden_agenda.agents.exchange import answer_ask
from hidden_agenda.api.project import overheard
from hidden_agenda.core.models import ItemProperty, Proposition, Relationship
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance
from hidden_agenda.sim.models import Item, SecretState
from tests.builders import WorldBuilder, content

OKAFOR = "char:okafor"
VAHL = "char:vahl"
PLAYER = "char:player"
RUMOUR = {"subject": "char:hale", "predicate": "was_at", "object": "loc:lab_b"}


def talk_to_vahl(request: LlmRequest) -> str:
    """Answers a mock strategic decision by choosing the option to talk to Vahl."""
    found = re.search(r"^([A-H])\. Talk to .*Vahl", request.messages[-1].content, re.MULTILINE)
    return json.dumps({"thought": "Ask Vahl.", "choice": found.group(1) if found else "none"})


def intents(request: LlmRequest) -> str:
    """Answers mock intent requests: Okafor shares a rumour and asks Vahl to keep quiet; Vahl wants information."""
    if request.actor == OKAFOR:
        silence = {"kind": "stay_silent", "secret": "secret:debt"}
        return json.dumps(
            {"goal": "Keep Vahl quiet", "share": [{"prop": RUMOUR}], "request": silence}
        )
    return json.dumps({"goal": "Find out what Okafor knows"})


def accept(request: LlmRequest) -> str:
    """Answers every mock exchange response by accepting."""
    return json.dumps({"thought": "Fine.", "decision": "accept"})


def scene(request: LlmRequest) -> str:
    """Answers a mock prose request with two fixed lines between Okafor and Vahl."""
    return json.dumps(
        {
            "lines": [
                {"speaker": OKAFOR, "text": "Hale was down in Lab B."},
                {"speaker": VAHL, "text": "Was he."},
            ]
        }
    )


def station(player_at: str, bugged: bool = False) -> tuple[RunContext, MockProvider, Gateway]:
    """Starts a run with Okafor and Vahl alone in the mess, each holding a secret.

    Returns the run, the mock provider and the gateway.

    Args:
        player_at: Location id where the player is.
        bugged: If true, a listening bug belonging to the player is planted in the mess.
    """
    builder = WorldBuilder.start().at(OKAFOR, "loc:mess").at(VAHL, "loc:mess")
    for actor in builder.world.actors:
        if actor not in {OKAFOR, VAHL}:
            builder = builder.at(actor, "loc:quarters")
    builder = builder.at(PLAYER, player_at)
    ctx = new_run(content(), builder.build(), 1)
    world = ctx.state.world
    world.actors[OKAFOR].controller = "llm"
    world.secrets["secret:debt"] = SecretState(id="secret:debt", holder=OKAFOR)
    world.secrets["secret:erased"] = SecretState(id="secret:erased", holder=VAHL)
    if bugged:
        bug = Item(
            id="item:test_bug",
            kind="bug",
            name="Bug",
            holder="loc:mess",
            properties=[ItemProperty(key="bug_of", value=PLAYER)],
        )
        world.items[bug.id] = bug
    responders = {
        "StrategicDecision": talk_to_vahl,
        "ConversationIntent": intents,
        "ExchangeResponse": accept,
        "ExchangeProse": scene,
    }
    mock = MockProvider(responders=responders)  # type: ignore[arg-type]
    return ctx, mock, Gateway(mock, Cassette(), "mock", ctx.content.llm.repair_message, parallel=2)


def schemas(mock: MockProvider) -> list[str]:
    """Returns the response schema name of each call the mock received, in order."""
    return [call.schema_name for call in mock.calls]


def test_the_receiver_believes_what_it_was_told_and_takes_on_the_accepted_request() -> None:
    """Vahl believes Okafor's rumour and, having accepted the request, owes Okafor a commitment."""
    ctx, mock, gateway = station("loc:quarters")

    asyncio.run(advance(ctx, 5, gateway=gateway))

    minds = ctx.state.minds
    record = ctx.state.world.conversation_records[0]
    heard = [minds.claims[claim_id].prop for claim_id in minds.beliefs.get(VAHL, {})]
    commitment = (
        ctx.state.world.commitments[record.commitment_ids[0]] if record.commitment_ids else None
    )
    assert ("char:hale", "was_at", "loc:lab_b") in [
        (prop.subject, prop.predicate, prop.object) for prop in heard
    ]
    assert record.goals == {OKAFOR: "Keep Vahl quiet", VAHL: "Find out what Okafor knows"}
    assert [line.act for line in record.lines] == ["share", "request", "accept"]
    assert commitment is not None and (commitment.debtor, commitment.creditor) == (VAHL, OKAFOR)
    assert schemas(mock).count("ConversationIntent") == 2


def test_with_no_player_channel_no_prose_is_written() -> None:
    """When the player cannot hear the exchange, no prose call is made and no prose is stored."""
    ctx, mock, gateway = station("loc:quarters")

    asyncio.run(advance(ctx, 5, gateway=gateway))

    assert ctx.state.world.conversation_records
    assert "ExchangeProse" not in schemas(mock)
    assert ctx.state.world.conversation_records[0].prose == []


def test_a_bugged_room_gets_prose_and_the_player_hears_the_lines() -> None:
    """In a bugged room the exchange gets prose, the player overhears it, and the prose prompt holds no secret."""
    ctx, mock, gateway = station("loc:quarters", bugged=True)

    asyncio.run(advance(ctx, 5, gateway=gateway))

    lines = overheard(ctx)
    prompt = (
        next(call for call in mock.calls if call.schema_name == "ExchangeProse")
        .messages[-1]
        .content
    )
    assert [(line.speaker_id, line.text, line.via) for line in lines] == [
        (OKAFOR, "Hale was down in Lab B.", "bug"),
        (VAHL, "Was he.", "bug"),
    ]
    assert "Keep Vahl quiet" in prompt
    assert "debts" not in prompt


def test_neither_negotiator_prompt_holds_the_other_sides_secret() -> None:
    """Each side's intent prompt may hold its own secret but never the other side's."""
    ctx, mock, gateway = station("loc:quarters")

    asyncio.run(advance(ctx, 5, gateway=gateway))

    secrets = ctx.content.secrets
    prompts = {
        call.actor: call.messages[-1].content
        for call in mock.calls
        if call.schema_name == "ConversationIntent"
    }
    assert secrets["secret:debt"].text.strip() in prompts[OKAFOR]
    assert secrets["secret:debt"].text.strip() not in prompts[VAHL]
    assert secrets["secret:erased"].text.strip() not in prompts[OKAFOR]


def test_a_question_about_a_secret_gets_the_cover_story_from_a_dishonest_npc_and_low_trust_evades_the_rest() -> (
    None
):
    """A dishonest Okafor answers a question touching the secret with its cover story, and evades a distrusted asker."""
    ctx, _, _ = station("loc:quarters")
    cover = Proposition(subject=OKAFOR, predicate="was_at", object="loc:mess")
    ctx.state.world.secrets["secret:debt"].cover = [cover]
    okafor = ctx.state.world.actors[OKAFOR]
    okafor.traits = okafor.traits.model_copy(update={"honesty": 0.1})
    view = build_knowledge_view(ctx, OKAFOR, CognitionState(), ctx.state.world.t)
    tuning = ctx.tuning.disclosure
    touchy = Proposition(subject=OKAFOR, predicate="was_at", object="loc:lab_b")
    other = Proposition(subject="char:hale", predicate="was_at")
    wary = view.model_copy(
        update={"relationships": {VAHL: Relationship(trust=tuning.min_trust - 0.1)}}
    )

    covered = answer_ask(view, touchy, VAHL, tuning)
    evaded = answer_ask(wary, other, VAHL, tuning)

    assert (covered.mode, covered.prop, covered.touchy) == ("cover", cover, True)
    assert (evaded.mode, evaded.prop, evaded.touchy) == ("evade", None, False)
