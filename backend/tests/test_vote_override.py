"""Tests the language-model vote call made for an NPC whose intention names the meeting's nominee (docs/04 §7.2).

Meeting votes normally come from a fixed formula. Only an NPC whose current private intention names the
nominee gets a model call, and that call may vote against what the formula would have chosen.
"""

import asyncio
import json
import re

from hidden_agenda.core.models import Intention
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.turn import advance
from tests.builders import proposal
from tests.test_meeting import HALE, PLAYER, QUINLAN, REYES
from tests.test_votes import guilty_meeting


def vote_no(request: LlmRequest) -> str:
    """Answers a mock decision request by picking the lettered "Vote no" option, or "none" if there is none."""
    found = re.search(r"^([A-H])\. Vote no", request.messages[-1].content, re.MULTILINE)
    return json.dumps({"thought": "Not yet.", "choice": found.group(1) if found else "none"})


def test_an_npc_whose_intention_names_the_nominee_may_vote_against_its_formula() -> None:
    """Only Quinlan, who intends to keep Hale aboard, gets a vote call; Quinlan votes no while Reyes votes yes."""
    ctx = guilty_meeting()
    world = ctx.state.world
    assert world.meeting is not None and world.meeting.phase == "voting"
    world.actors[QUINLAN].controller = "llm"
    world.actors[REYES].controller = "llm"
    world.intentions[QUINLAN] = Intention(
        id="intent:q",
        actor=QUINLAN,
        text="Keep Hale aboard",
        targets=[HALE],
        t=world.t,
        expires_t=world.t + 60,
    )
    mock = MockProvider(responders={"StrategicDecision": vote_no})
    gateway = Gateway(mock, Cassette(), "mock", ctx.content.llm.repair_message, parallel=2)

    vote = proposal(PLAYER, "vote", vote_yes=True).model_copy(update={"source": "player"})
    asyncio.run(advance(ctx, 5, vote, gateway=gateway))

    votes = {e.actor: e.outcome for e in ctx.events if e.type == "vote"}
    prompt = mock.calls[0].messages[-1].content
    assert [(call.profile, call.actor) for call in mock.calls] == [("vote", QUINLAN)]
    assert votes[QUINLAN] == "failure"
    assert votes[REYES] == "success"
    assert "Vote yes (your inclination)" in prompt
    assert any(e.type == "vote_override" for e in ctx.events)
