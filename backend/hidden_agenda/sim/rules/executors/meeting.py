"""Executors for what one character does at a crew meeting: speak, pass, nominate, vote, veto, adjourn.

A meeting is the station's formal vote: someone nominates a crew member on a charge (such as
`suspect` or `no_confidence` in the commander), attendees vote, and a passed nomination takes effect.
The speaking order, NPC turns and vote counting live in `sim.meeting` (docs/04 §7.2).
"""

from hidden_agenda.core.models import Proposal
from hidden_agenda.epistemics.models import RelationshipDelta
from hidden_agenda.sim.derived import meeting_present
from hidden_agenda.sim.models import (
    CommandChanged,
    Event,
    Meeting,
    MeetingChanged,
    Nomination,
    RuleContext,
    StateChange,
)
from hidden_agenda.sim.rules.common import Pending, make_event
from hidden_agenda.sim.rules.executors.base import register_executor
from hidden_agenda.sim.rules.executors.talk import assertion_changes

NO_CONFIDENCE = "no_confidence"


def open_meeting_of(ctx: RuleContext) -> Meeting:
    """Returns the meeting in progress.

    Raises:
        ValueError: If no meeting is running. The action definitions' `in_meeting` check should
            make this impossible.
    """
    if ctx.world.meeting is None:
        raise ValueError("no meeting is running")
    return ctx.world.meeting


@register_executor("address_room")
def address_room(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Speaks to the whole meeting; each claim is asserted to every other attendee."""
    listeners = [attendee for attendee in meeting_present(ctx.world) if attendee != proposal.actor]
    changes = assertion_changes(ctx, proposal, listeners, pending)
    return [make_event(ctx, proposal, changes, targets=listeners, text=proposal.params.text)]


@register_executor("address_person")
def address_person(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Speaks to one attendee in front of the room; the claims are still asserted to every attendee."""
    target = proposal.params.target or ""
    listeners = [attendee for attendee in meeting_present(ctx.world) if attendee != proposal.actor]
    changes = assertion_changes(ctx, proposal, listeners, pending)
    return [make_event(ctx, proposal, changes, targets=[target], text=proposal.params.text)]


@register_executor("pass_turn")
def pass_turn(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Gives up the actor's speaking turn for this round of the meeting."""
    del pending
    meeting = open_meeting_of(ctx)
    done = meeting.model_copy(update={"round_done": {*meeting.round_done, proposal.actor}})
    return [make_event(ctx, proposal, [MeetingChanged(meeting=done)], targets=[])]


@register_executor("nominate")
def nominate(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Puts a nomination of the target up for a vote, which uses up the actor's turn.

    The charge comes from the `charge` parameter (default `suspect`), except for the `no_confidence`
    action, whose charge is always `no_confidence` and which also names the proposed successor.
    """
    del pending
    meeting = open_meeting_of(ctx)
    params = proposal.params
    charge = NO_CONFIDENCE if proposal.def_id == NO_CONFIDENCE else params.charge or "suspect"
    nomination = Nomination(
        nominator=proposal.actor,
        nominee=params.target or "",
        charge=charge,
        successor=params.successor if charge == NO_CONFIDENCE else None,
    )
    updated = meeting.model_copy(
        update={
            "phase": "nomination",
            "current": nomination,
            "round_done": {*meeting.round_done, proposal.actor},
            "round_nominated": True,
            "nominated_by": {*meeting.nominated_by, proposal.actor},
            "nominated": {*meeting.nominated, nomination.nominee},
        }
    )
    return [
        make_event(ctx, proposal, [MeetingChanged(meeting=updated)], targets=[nomination.nominee])
    ]


@register_executor("vote")
def vote(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Casts the actor's yes or no vote on the nomination currently up for a vote.

    The event's outcome encodes the vote, `success` for yes and `failure` for no, matching the
    events the meeting step writes for NPC votes.

    Raises:
        ValueError: If no nomination is up for a vote.
    """
    del pending
    meeting = open_meeting_of(ctx)
    current = meeting.current
    if current is None:
        raise ValueError("no nomination on the floor")
    side = "votes_yes" if proposal.params.vote_yes else "votes_no"
    voted = current.model_copy(update={side: [*getattr(current, side), proposal.actor]})
    changes: list[StateChange] = [
        MeetingChanged(meeting=meeting.model_copy(update={"current": voted}))
    ]
    event = make_event(ctx, proposal, changes, targets=[current.nominee])
    return [
        event.model_copy(update={"outcome": "success" if proposal.params.vote_yes else "failure"})
    ]


@register_executor("veto")
def veto(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Overturns the most recent nomination that passed. Usable once per run.

    Every other attendee loses `meeting.veto_trust_cost` trust in the actor.
    """
    del pending
    world = ctx.world
    meeting = open_meeting_of(ctx)
    decided = list(meeting.passed)
    index = max(i for i, nomination in enumerate(decided) if nomination.passed)
    decided[index] = decided[index].model_copy(update={"passed": False})
    cost = ctx.tuning.meeting.veto_trust_cost
    changes: list[StateChange] = [
        MeetingChanged(meeting=meeting.model_copy(update={"passed": decided})),
        CommandChanged(command=world.command.model_copy(update={"veto_used": True})),
    ]
    changes += [
        RelationshipDelta(a=attendee, b=proposal.actor, dim="trust", delta=-cost)
        for attendee in meeting_present(world)
        if attendee != proposal.actor
    ]
    return [make_event(ctx, proposal, changes, targets=[decided[index].nominee])]


@register_executor("adjourn")
def adjourn(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Ends the debate. The most recent passed nomination takes effect at the next meeting step."""
    del pending
    meeting = open_meeting_of(ctx)
    closed = meeting.model_copy(update={"phase": "resolved", "current": None})
    return [make_event(ctx, proposal, [MeetingChanged(meeting=closed)], targets=[])]
