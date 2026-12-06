"""Tests when an NPC makes a strategic model call, and follow-through between calls (docs/03 §3, §3.1).

A strategic call is the model call where an NPC picks its next action and intention. Calls are spaced by a
minimum gap, shortened when something urgent happens (such as being given an order). Follow-through lets an
NPC keep moving toward its intention's target by rule, without a new call.
"""

import asyncio
import json
import re

from hidden_agenda.agents.follow import follow_through_option
from hidden_agenda.agents.models import ScoredOption
from hidden_agenda.core.models import ActionOption, ActionParams
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.cognition import strategic_due
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import CognitionState, ScriptStep
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance
from hidden_agenda.runtime.views import build_known_world
from tests.builders import WorldBuilder, content

OKAFOR = "char:okafor"
VAHL = "char:vahl"


def hold(request: LlmRequest) -> str:
    """Answers every mock strategic decision by holding with option A."""
    return json.dumps({"thought": "Hold.", "choice": "A"})


def head_for_lab_b(request: LlmRequest) -> str:
    """Answers a mock strategic decision by choosing the move to Corridor A, with the intention to reach Lab B."""
    prompt = request.messages[-1].content
    found = re.search(r"^([A-H])\. Go to Corridor A", prompt, re.MULTILINE)
    choice = found.group(1) if found else "A"
    return json.dumps(
        {
            "thought": "To the lab.",
            "intention": "Get to Lab B",
            "intention_targets": ["loc:lab_b"],
            "choice": choice,
        }
    )


def station(responder: object, alone: bool = False) -> tuple[RunContext, MockProvider, Gateway]:
    """Starts a run with model-driven Okafor and commander Vahl in the mess, returning the run, mock and gateway.

    Args:
        responder: Mock answer function for strategic decisions.
        alone: If true, everyone except Okafor (Vahl included) is moved to the quarters.
    """
    builder = WorldBuilder.start().at(OKAFOR, "loc:mess").at(VAHL, "loc:mess")
    others = [actor for actor in builder.world.actors if actor != OKAFOR] if alone else []
    for actor in others:
        builder = builder.at(actor, "loc:quarters")
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.actors[OKAFOR].controller = "llm"
    ctx.state.world.command.commander = VAHL
    mock = MockProvider(responders={"StrategicDecision": responder})  # type: ignore[dict-item]
    return ctx, mock, Gateway(mock, Cassette(), "mock", ctx.content.llm.repair_message, parallel=2)


def calls_by(mock: MockProvider, actor: str) -> list[int]:
    """Returns the game times of the strategist calls the mock received for the actor."""
    return [
        call.t
        for call in mock.calls
        if call.actor == actor and call.schema_name == "StrategicDecision"
    ]


def test_strategist_static_prompt_prefix_is_stable() -> None:
    """System and persona text remain byte-identical across strategist calls."""
    ctx, mock, gateway = station(hold)

    asyncio.run(advance(ctx, 120, gateway=gateway))

    prompts = [
        call.messages
        for call in mock.calls
        if call.actor == OKAFOR and call.schema_name == "StrategicDecision"
    ]
    assert len(prompts) >= 2
    first = prompts[0][0].content + prompts[0][1].content.split("[GOALS]")[0]
    second = prompts[1][0].content + prompts[1][1].content.split("[GOALS]")[0]
    assert first == second


def test_an_ordered_npc_makes_an_urgent_strategic_call_within_the_urgent_gap() -> None:
    """After Vahl gives Okafor an order, Okafor makes a second call sooner than the normal minimum gap."""
    ctx, mock, gateway = station(hold)
    start = ctx.state.world.t
    order = ActionParams(target=OKAFOR, text="Stay in the mess.")
    ctx.scripts = [ScriptStep(at_t=start + 10, actor=VAHL, def_id="order", params=order)]

    asyncio.run(advance(ctx, 25, gateway=gateway))

    cognition = ctx.tuning.cognition
    times = calls_by(mock, OKAFOR)
    assert times[0] == start
    assert len(times) == 2
    assert times[1] - (start + 10) <= cognition.urgent_gap_min
    assert times[1] - times[0] < cognition.min_gap_min


def test_without_a_trigger_the_npc_waits_for_the_normal_gap() -> None:
    """With nothing urgent happening, Okafor makes only one call in 25 minutes."""
    ctx, mock, gateway = station(hold)

    asyncio.run(advance(ctx, 25, gateway=gateway))

    assert len(calls_by(mock, OKAFOR)) == 1


def test_a_strategic_move_is_followed_through_toward_the_intention_without_a_call() -> None:
    """After one call to head for Lab B, Okafor reaches Lab B by follow-through moves with no further call."""
    ctx, mock, gateway = station(head_for_lab_b, alone=True)
    okafor = ctx.state.world.actors[OKAFOR]
    okafor.traits = okafor.traits.model_copy(
        update={"ambition": 0.0, "assertiveness": 0.0, "honesty": 1.0}
    )

    asyncio.run(advance(ctx, 10, gateway=gateway))

    moves = [event for event in ctx.events if event.actor == OKAFOR and event.type == "move"]
    assert [move.rationale for move in moves][-1] == "follow-through"
    assert ctx.state.world.actors[OKAFOR].location == "loc:lab_b"
    assert len(calls_by(mock, OKAFOR)) == 1
    assert ctx.runtime.cognition[OKAFOR].followup_chain == 1


def test_a_follow_through_job_runs_after_the_short_gap() -> None:
    """A pending follow-through call is due exactly once the short follow-up gap has passed, and not before."""
    ctx, _, _ = station(hold)
    cognition = ctx.tuning.cognition
    now = 600
    waiting = CognitionState(last_strategic_t=now - cognition.followup_gap_min, followup_due=True)
    early = waiting.model_copy(update={"last_strategic_t": now - cognition.followup_gap_min + 1})

    assert strategic_due(waiting, now, ctx)
    assert not strategic_due(early, now, ctx)
    assert not strategic_due(waiting.model_copy(update={"followup_due": False}), now, ctx)


def option(
    def_id: str, location: str | None = None, entities: list[str] | None = None
) -> ActionOption:
    """Builds a certain, riskless option for an action definition, optionally with a destination location."""
    return ActionOption(
        option_id=f"opt:{def_id}:{location}", def_id=def_id, params=ActionParams(location=location),
        label=def_id, success=1.0, risk=0.0, advances=[], targets_player=False,
        entities=entities or ([location] if location else []),
    )  # fmt: skip


def test_follow_through_needs_a_clear_margin_and_a_step_toward_a_target() -> None:
    """Follow-through picks a move only if it steps toward a target and beats the next option by the margin."""
    ctx, _, _ = station(hold)
    known = build_known_world(ctx.state, OKAFOR, None)
    locations = ctx.content.locations
    toward = ScoredOption(option=option("move", "loc:corridor_a"), utility=1.0)
    idle = ScoredOption(option=option("wait"), utility=0.5)
    close = ScoredOption(option=option("wait"), utility=0.9)
    away = ScoredOption(option=option("move", "loc:quarters"), utility=1.0)

    assert (
        follow_through_option(known, ["loc:lab_b"], [toward, idle], locations, 0.25)
        == toward.option
    )
    assert follow_through_option(known, ["loc:lab_b"], [toward, close], locations, 0.25) is None
    assert follow_through_option(known, ["loc:mess"], [toward, idle], locations, 0.25) is None
    assert follow_through_option(known, [], [toward, idle], locations, 0.25) is None
    assert follow_through_option(known, ["loc:lab_b"], [away, idle], locations, 0.25) is None
