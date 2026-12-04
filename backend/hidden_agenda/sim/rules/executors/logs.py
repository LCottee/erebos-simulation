"""Executor for `read_logs`: reading the station's system log (door badges, terminal edits) for a time window."""

from hidden_agenda.core.models import Proposal
from hidden_agenda.epistemics.models import RecordSeen, RecordSeenAdded
from hidden_agenda.sim.models import Event, RuleContext, StateChange
from hidden_agenda.sim.rules.common import Pending, false_reading, is_impaired, make_event
from hidden_agenda.sim.rules.executors.base import register_executor


@register_executor("read_logs")
def read_logs(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Records every non-erased log line in the bound window as seen by the actor.

    The window defaults to the start of the day until now. An impaired reader may misread one line
    that names a character, seeing a different character who is still on the station instead
    (Storyteller rule S7, docs/06).
    """
    del pending
    world = ctx.world
    t_from = proposal.params.t_from or 0
    t_to = proposal.params.t_to if proposal.params.t_to is not None else world.t
    lines = [record for record in world.logs if t_from <= record.t < t_to and not record.erased]
    lines_naming_actor = [record for record in lines if record.prop.subject in world.actors]
    misread_index = false_reading(ctx, proposal.actor, len(lines_naming_actor))
    swapped_actor_by_line: dict[str, str] = {}
    if misread_index is not None:
        misread = lines_naming_actor[misread_index]
        others = sorted(
            actor_id
            for actor_id in world.actors
            if actor_id != misread.prop.subject and world.actors[actor_id].status != "departed"
        )
        swapped_actor_by_line = (
            {misread.id: others[int(ctx.rolls.streams["director"].integers(len(others)))]}
            if others
            else {}
        )
    unreliable = is_impaired(world, proposal.actor)
    changes: list[StateChange] = [
        RecordSeenAdded(
            actor=proposal.actor,
            seen=RecordSeen(
                kind="log",
                record_id=record.id,
                t=world.t,
                unreliable=unreliable,
                swapped_actor=swapped_actor_by_line.get(record.id),
            ),
        )
        for record in lines
    ]
    return [make_event(ctx, proposal, changes, targets=[])]
