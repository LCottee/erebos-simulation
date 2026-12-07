"""Asks an attacking NPC whether it relents when the player pleads with it (docs/04 §16).

When an NPC attacks the player, the player gets a reaction window and may plead. The LLM only
answers yes or no to `relent`; the combat rules read that answer as data and decide the outcome.
"""

from hidden_agenda.agents.models import PleaTurn
from hidden_agenda.agents.prompts import PromptKit, render_messages
from hidden_agenda.core.models import Proposal
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P0_CONVERSATION, RequestSpec
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.sim.rules.executors.combat import plea_disposition

PROFILE = "plea"
PLEAD = "plead"
REACT = "react"


async def pleaded(ctx: RunContext, gateway: Gateway | None, react: Proposal) -> Proposal:
    """Returns the player's `react` proposal with the attacker's `relent` answer filled in, if it is a plea.

    Makes one highest-priority (player conversation) LLM call; a timeout or invalid answer means the
    attacker does not relent. Without a gateway `relent` stays unset and the rules roll on the
    attacker's disposition instead. Any other reaction is returned unchanged.
    """
    world = ctx.state.world
    if gateway is None or react.params.choice != PLEAD or not world.pending_reactions:
        return react
    reaction = world.pending_reactions[0]
    attacker = reaction.attacker
    earlier_pleas = sum(
        1 for e in ctx.events if e.type == REACT and e.actor == ctx.player_id and attacker in e.targets and e.text
    )
    leaning = plea_disposition(ctx.rules(), reaction, earlier_pleas)
    odds = ctx.tuning.odds
    template = ctx.content.prompts[PROFILE]
    words = template.alt_tasks
    disposition = (
        words["inclined"]
        if leaning >= odds.medium_below
        else words["torn"]
        if leaning >= odds.low_below
        else words["set"]
    )
    view = build_knowledge_view(ctx, attacker, ctx.runtime.cognition.get(attacker, CognitionState()), world.t)
    kit = PromptKit(ctx.content.characters[attacker], ctx.tuning.prompt, ctx.tuning.odds, [])
    fields = {
        "action": reaction.action,
        "disposition": disposition,
        "plea": react.params.text or "",
    }
    messages = render_messages(template, view, kit, fields=fields)
    request = build_request(
        RequestSpec(
            profile=PROFILE,
            sampling=ctx.content.llm.profiles[PROFILE],
            priority=P0_CONVERSATION,
            actor=attacker,
            t=world.t,
        ),
        messages,
        PleaTurn,
    )
    result = await gateway.call(
        request,
        PleaTurn,
        timeout_s=ctx.tuning.latency.p0_timeout_s,
        run_id=ctx.run_id,
        trace=ctx.active_trace,
    )
    relent = result.value is not None and result.value.relent
    return react.model_copy(update={"params": react.params.model_copy(update={"relent": relent})})
