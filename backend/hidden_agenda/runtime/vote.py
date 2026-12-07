"""Lets an NPC with a personal stake choose its meeting vote with an LLM call (docs/04 §7.2).

Meeting votes normally come from a deterministic formula. The exception is an NPC whose current
private intention names the nominee or the nominator: it gets one `vote` call, and the answer
overrides the formula for that NPC.
"""

import asyncio
from functools import partial

from pydantic import BaseModel

from hidden_agenda.agents.decisions import chosen_option, invalid_choice_reason
from hidden_agenda.agents.models import StrategicDecision
from hidden_agenda.agents.prompts import PromptKit, render_messages
from hidden_agenda.core.models import ActionOption, ActionParams
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P1_BLOCKING, RequestSpec
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.sim.derived import meeting_present
from hidden_agenda.sim.meeting import vote_of
from hidden_agenda.sim.models import Nomination

PROFILE = "vote"
VOTE_DEF = "vote"
VOTING = "voting"
LLM = "llm"


class VoteOverride(BaseModel):
    """An NPC's chosen vote on the current nomination, which the meeting rules use instead of the formula."""

    voter: str
    yes: bool


def override_voters(ctx: RunContext) -> list[str]:
    """Returns NPCs controlled by the meeting override model.

    Returns the LLM-controlled NPCs at the meeting who have not voted yet and whose unexpired
    intention names the nominee or the nominator. Empty unless the meeting is in its voting phase.
    """
    world = ctx.state.world
    meeting = world.meeting
    current = meeting.current if meeting is not None and meeting.phase == VOTING else None
    if current is None:
        return []
    named = {current.nominee, current.nominator}
    already_voted = {*current.votes_yes, *current.votes_no, *current.overrides}
    return [
        actor_id
        for actor_id in sorted(meeting_present(world))
        if actor_id not in already_voted
        and world.actors[actor_id].controller == LLM
        and (intention := world.intentions.get(actor_id)) is not None
        and intention.expires_t > world.t
        and named & set(intention.targets)
    ]


async def ask_vote(ctx: RunContext, gateway: Gateway, voter: str, nomination: Nomination) -> VoteOverride:
    """Asks one voter how it votes, with one LLM call that the coming tick waits for.

    The yes and no options are shown in an order drawn from the voter's own random stream, and the
    option the formula would pick is labelled as the voter's inclination. If the call fails, the
    formula's vote is used.
    """
    world = ctx.state.world
    template = ctx.content.prompts[PROFILE]
    labels = template.alt_tasks
    leaning = vote_of(ctx.rules(), voter, nomination).yes
    order = [bool(index == 0) for index in ctx.rolls.agent_stream(voter).permutation(2)]
    shown = [
        ActionOption(
            option_id=f"{VOTE_DEF}:{yes}",
            def_id=VOTE_DEF,
            params=ActionParams(vote_yes=yes),
            label=labels["yes" if yes else "no"] + (labels["inclination"] if yes == leaning else ""),
            success=1.0,
            risk=0.0,
            advances=[],
            entities=[nomination.nominee],
            targets_player=nomination.nominee == ctx.player_id,
        )
        for yes in order
    ]
    view = build_knowledge_view(ctx, voter, ctx.runtime.cognition.get(voter, CognitionState()), world.t)
    kit = PromptKit(ctx.content.characters[voter], ctx.tuning.prompt, ctx.tuning.odds, shown)
    names = view.names
    fields = {
        "nominee": names.get(nomination.nominee, nomination.nominee),
        "nominator": names.get(nomination.nominator, nomination.nominator),
        "charge": nomination.charge,
    }
    messages = render_messages(template, view, kit, fields=fields)
    request = build_request(
        RequestSpec(
            profile=PROFILE,
            sampling=ctx.content.llm.profiles[PROFILE],
            priority=P1_BLOCKING,
            actor=voter,
            t=world.t,
        ),
        messages,
        StrategicDecision,
    )
    result = await gateway.call(
        request,
        StrategicDecision,
        check=partial(invalid_choice_reason, shown=shown),
        timeout_s=ctx.tuning.latency.commit_cap_s,
        run_id=ctx.run_id,
        trace=ctx.active_trace,
    )
    option = chosen_option(result.value, shown) if result.value is not None else None
    return VoteOverride(
        voter=voter,
        yes=option.params.vote_yes if option and option.params.vote_yes is not None else leaning,
    )


async def vote_overrides(ctx: RunContext, gateway: Gateway | None) -> list[VoteOverride]:
    """Runs the vote calls for every voter with a stake in the current nomination; none without a gateway."""
    meeting = ctx.state.world.meeting
    current = meeting.current if meeting is not None else None
    if gateway is None or current is None:
        return []
    return list(await asyncio.gather(*(ask_vote(ctx, gateway, voter, current) for voter in override_voters(ctx))))
