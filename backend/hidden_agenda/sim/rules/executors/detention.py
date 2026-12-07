"""Executors for detaining a character, escorting them to the isolation cell, and escaping (docs/04 §7.3)."""

from hidden_agenda.core.models import ActionParams, Proposal
from hidden_agenda.sim.derived import cell_door, route_next
from hidden_agenda.sim.models import (
    Activity,
    ActorActivity,
    ActorEscaped,
    ActorMoved,
    ActorStatusChanged,
    ActorSuspicion,
    DoorLocked,
    Event,
    RuleContext,
    StateChange,
)
from hidden_agenda.sim.rules.common import Pending, make_event
from hidden_agenda.sim.rules.executors.base import register_executor

ESCORT = "escort"
GUARD = "guard"


def activity_for(ctx: RuleContext, proposal: Proposal, def_id: str, target: str, minutes: int) -> Activity:
    """Builds a multi-tick activity for the proposal's actor, aimed at the target.

    Args:
        def_id: The action definition the activity runs when it ends, such as `escort` or `guard`.
        minutes: How long the activity lasts from now.
        ctx: The active run or rule context.
        proposal: The proposal being resolved.
        target: The target actor id.
    """
    return Activity(
        action_id=proposal.id or "",
        action_def_id=def_id,
        params=ActionParams(target=target),
        started_t=ctx.world.t,
        ends_t=ctx.world.t + minutes,
        intent_id=proposal.intent_id,
        source=proposal.source,
    )


def arrival(ctx: RuleContext, proposal: Proposal, target: str) -> list[StateChange]:
    """Returns the changes for a detainee reaching the cell: the cell door locks and the escort ends.

    A detainee who had escaped before is recaptured: the detainer then stands guard for
    `rules.redetain_guard_min` minutes instead of simply finishing.
    """
    door = cell_door(ctx.world)
    changes: list[StateChange] = [DoorLocked(door=door.id, locked=True)] if door else []
    if ctx.world.actors[target].escaped:
        guard = activity_for(ctx, proposal, GUARD, target, ctx.tuning.rules.redetain_guard_min)
        return [*changes, ActorActivity(actor=proposal.actor, activity=guard)]
    return [*changes, ActorActivity(actor=proposal.actor, activity=None)]


@register_executor("detain")
def detain(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Detains the target and starts escorting them to the isolation cell, one room per tick.

    A target already in the cell is locked in straight away.
    """
    del pending
    world = ctx.world
    target = proposal.params.target or ""
    door = cell_door(world)
    cell = door.b if door else world.actors[target].location
    changes: list[StateChange] = [ActorStatusChanged(actor=target, status="detained", by=proposal.actor)]
    if world.actors[target].location == cell:
        changes += arrival(ctx, proposal, target)
    else:
        escort = activity_for(ctx, proposal, ESCORT, target, ctx.tuning.rules.tick_min)
        changes.append(ActorActivity(actor=proposal.actor, activity=escort))
    return [make_event(ctx, proposal, changes, targets=[target])]


@register_executor("escort")
def escort(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Moves the detainer and detainee one room closer to the cell, or waits if the route is blocked.

    The escort stops if the detainee is no longer detained or no longer in the detainer's room.
    Otherwise it renews itself each tick until they reach the cell.
    """
    del pending
    world = ctx.world
    target = world.actors[proposal.params.target or ""]
    detainer = world.actors[proposal.actor]
    door = cell_door(world)
    if door is None or target.status != "detained" or target.location != detainer.location:
        return [
            make_event(
                ctx,
                proposal,
                [ActorActivity(actor=detainer.id, activity=None)],
                targets=[target.id],
            )
        ]
    next_room = route_next(world, detainer.id, door.b)
    changes: list[StateChange] = []
    if next_room is not None:
        changes += [
            ActorMoved(actor=detainer.id, location=next_room),
            ActorMoved(actor=target.id, location=next_room),
        ]
    if next_room == door.b:
        changes += arrival(ctx, proposal, target.id)
        changes = [change for change in changes if not (isinstance(change, ActorMoved) and change.actor == detainer.id)]
    elif next_room is not None:
        renewed = activity_for(ctx, proposal, ESCORT, target.id, ctx.tuning.rules.tick_min)
        changes.append(ActorActivity(actor=detainer.id, activity=renewed))
    else:
        changes.append(ActorActivity(actor=detainer.id, activity=None))
    return [make_event(ctx, proposal, changes, targets=[target.id])]


@register_executor("escape")
def escape(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Slips out through the picked cell door.

    The escapee is free again but publicly marked `suspect` (or stays `guilty` if already convicted).
    """
    del pending
    world = ctx.world
    actor = world.actors[proposal.actor]
    door = cell_door(world)
    if door is None:
        return [make_event(ctx, proposal, [], targets=[])]
    outside = door.a if actor.location == door.b else door.b
    level = "guilty" if actor.suspicion == "guilty" else "suspect"
    changes: list[StateChange] = [
        ActorMoved(actor=actor.id, location=outside),
        ActorStatusChanged(actor=actor.id, status="free"),
        ActorSuspicion(actor=actor.id, level=level),
        ActorEscaped(actor=actor.id),
    ]
    return [make_event(ctx, proposal, changes, targets=[door.id])]
