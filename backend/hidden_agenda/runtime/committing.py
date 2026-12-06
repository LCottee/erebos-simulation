"""Commits events to a run: the only way an event changes state and enters the event log (docs/02 §1.4).

Committing an event gives it permanent ids, applies its state changes and appends it to the log.
Perception (who saw or heard the event) is worked out right after, against the updated state.
"""

from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.ids import commit_ids
from hidden_agenda.sim.apply import apply_event
from hidden_agenda.sim.models import Event, StateChange
from hidden_agenda.sim.perception import perceive
from hidden_agenda.sim.rules.common import PENDING_EVENT


def commit(ctx: RunContext, event: Event) -> Event:
    """Commits one event to the run.

    Replaces the event's placeholder ids with real ones, applies it to the state and appends it
    to the log. Returns the committed event.
    """
    committed = commit_ids(event, ctx.runtime.counters)
    apply_event(ctx.state, committed)
    ctx.events.append(committed)
    return committed


def system_event(
    ctx: RunContext,
    event_type: str,
    changes: list[StateChange],
    causes: list[str],
    text: str | None = None,
) -> Event:
    """Commits one runtime-created event.

    Commits an event that the runtime itself creates rather than an actor, such as the belief
    updates written by the end-of-tick minds step.

    Args:
        ctx: The live run context.
        event_type: The event type string, e.g. `beliefs_updated`.
        changes: The state changes the event carries.
        causes: Ids of the events that caused this one.
        text: An optional human-readable note for logs and the debrief.
    """
    event = Event(
        id=PENDING_EVENT,
        t=ctx.state.world.t,
        type=event_type,
        causes=causes,
        changes=changes,
        text=text,
    )
    return commit(ctx, event)


def commit_perceived(ctx: RunContext, events: list[Event]) -> list[Event]:
    """Commits events in order and records who perceived each one.

    Perception can produce a follow-up `perceived` event that writes what the witnesses learned and
    any recordings; that event is committed too but is not included in the returned list.
    """
    committed: list[Event] = []
    for event in events:
        committed_event = commit(ctx, event)
        perception = perceive(ctx.rules(), committed_event)
        committed_event.perceived_by = perception.perceptions
        committed.append(committed_event)
        if perception.event is not None:
            commit(ctx, perception.event)
    return committed
