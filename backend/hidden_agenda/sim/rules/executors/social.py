"""Executors for blackmail and calling in a favour (docs/04 §6).

Both pick a demand from a fixed menu (for example "stay silent" or "vote for X"). If the target
accepts, the demand becomes a commitment: an obligation with a deadline that the target can keep
or break.
"""

from hidden_agenda.core.models import Commitment, CommitmentKind, Demand, Proposal, Relationship
from hidden_agenda.sim.demands import MEETING_KINDS, demand_terms
from hidden_agenda.sim.derived import owed_favour
from hidden_agenda.sim.models import (
    CommitmentChanged,
    Event,
    FavourChanged,
    RuleContext,
    StateChange,
)
from hidden_agenda.sim.rules.common import Pending, make_event
from hidden_agenda.sim.rules.executors.base import register_executor

HUMAN = "human"


def demand_commitment(
    ctx: RuleContext,
    proposal: Proposal,
    kind: CommitmentKind,
    pending: Pending,
) -> Commitment:
    """Builds the open commitment the target takes on by accepting the demand bound on the proposal.

    The proposal's actor is the creditor and its `target` the debtor. "Stay silent" must be kept
    until the deadline; any other demand must be done by then. The deadline is the demand's `by_t`,
    else `social.commitment_default_min` minutes from now. A demand tied to a meeting is void if no
    meeting happens.
    """
    demand = proposal.params.demand or Demand(kind="stay_silent")
    debtor = proposal.params.target or ""
    now = ctx.world.t
    return Commitment(
        id=pending.next("commit"),
        debtor=debtor,
        creditor=proposal.actor,
        kind=kind,
        mode="maintain" if demand.kind == "stay_silent" else "achieve",
        terms=demand_terms(demand, debtor, proposal.actor),
        after_t=now,
        deadline_t=demand.by_t or now + ctx.tuning.social.commitment_default_min,
        void_if_no_meeting=demand.kind in MEETING_KINDS,
        status="open",
    )


def feeling(ctx: RuleContext, actor_id: str, other_id: str) -> Relationship:
    """Returns how the actor feels about the other character, or a neutral default if they have no history."""
    return ctx.minds.relationships.get(actor_id, {}).get(other_id, Relationship())


def answered(event: Event, accepted: bool, score: float) -> Event:
    """Returns a copy of the event whose outcome is the target's answer, with the score behind it."""
    return event.model_copy(
        update={
            "outcome": "success" if accepted else "failure",
            "utility_breakdown": {"accept": round(score, 3)},
        }
    )


@register_executor("blackmail")
def blackmail(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Threatens to expose the target's secret unless they meet the demand.

    An NPC target gives in when `blackmail_base + blackmail_fear * fear - blackmail_vindictive *
    vindictiveness` reaches `accept_threshold` (all in `tuning.social`). The player always takes on
    the commitment; whether to honour it is up to them.
    """
    social = ctx.tuning.social
    target = ctx.world.actors[proposal.params.target or ""]
    fear = feeling(ctx, target.id, proposal.actor).fear
    score = (
        social.blackmail_base
        + social.blackmail_fear * fear
        - social.blackmail_vindictive * target.traits.vindictiveness
    )
    accepted = target.controller == HUMAN or score >= social.accept_threshold
    changes: list[StateChange] = (
        [CommitmentChanged(commitment=demand_commitment(ctx, proposal, "threat", pending))]
        if accepted
        else []
    )
    event = make_event(ctx, proposal, changes, targets=[target.id], text=proposal.params.text)
    return [answered(event, accepted, score)]


@register_executor("call_in_favour")
def call_in_favour(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Asks the target to repay a favour they owe by meeting a demand; the favour is spent only if they agree.

    An NPC target agrees when `favour_base + favour_loyalty * loyalty + favour_trust * trust`
    reaches `accept_threshold` (all in `tuning.social`). The player always takes on the commitment.
    """
    world, social = ctx.world, ctx.tuning.social
    target = world.actors[proposal.params.target or ""]
    trust = feeling(ctx, target.id, proposal.actor).trust
    score = (
        social.favour_base
        + social.favour_loyalty * target.traits.loyalty
        + social.favour_trust * trust
    )
    accepted = target.controller == HUMAN or score >= social.accept_threshold
    favour_id = owed_favour(world, proposal.actor, target.id)
    changes: list[StateChange] = []
    if accepted and favour_id is not None:
        spent = world.favours[favour_id].model_copy(update={"spent": True})
        changes = [
            CommitmentChanged(commitment=demand_commitment(ctx, proposal, "demand", pending)),
            FavourChanged(favour=spent),
        ]
    event = make_event(ctx, proposal, changes, targets=[target.id], text=proposal.params.text)
    return [answered(event, accepted, score)]
