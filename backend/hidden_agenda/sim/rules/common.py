"""Shared helpers for the action rules: parameter tokens, action costs, placeholder ids and event building.

Rules build events before they are committed to the event log, so new ids inside an event are placeholders
(`evt:pending`, `fact:pending_1`, ...) that the runtime swaps for real ids when it commits the event.
"""

import math

from pydantic import BaseModel

from hidden_agenda.content_schemas.models import ActionDef, Tuning
from hidden_agenda.core.models import Proposal, Proposition
from hidden_agenda.epistemics.models import Fact, FactAdded
from hidden_agenda.sim.models import Event, RuleContext, StateChange, World

PENDING_EVENT = "evt:pending"
TRAVEL_COST = "travel"
WINDOW_COST_PREFIX = "window_rate:"
PARAM_COST_PREFIX = "param:"


class Pending(BaseModel):
    """Counter that numbers the placeholder ids created while building one event.

    The runtime replaces each placeholder with a real id when it commits the event.
    """

    n: int = 0

    def next(self, prefix: str) -> str:
        """Returns a fresh placeholder id such as `fact:pending_3`."""
        self.n += 1
        return f"{prefix}:pending_{self.n}"


def resolve_token(token: str | None, proposal: Proposal) -> str | None:
    """Resolves a parameter token from an action definition against a proposal.

    `$actor` becomes the proposing actor's id and `$<name>` becomes the proposal's parameter of that
    name (None if it is unset or not a string). Values without a `$` are returned unchanged.
    """
    if token is None or not token.startswith("$"):
        return token
    if token == "$actor":
        return proposal.actor
    value = getattr(proposal.params, token[1:], None)
    return value if isinstance(value, str) else None


def action_cost(definition: ActionDef, proposal: Proposal, world: World, tuning: Tuning) -> int:
    """Returns how many game minutes an action takes.

    The action definition's `cost_min` is one of: a plain number; `travel` (the move cost, longer when
    either room is outdoors); `param:<field>` (the value of a bound parameter such as `minutes`);
    `window_rate:<key>` (the tuning value `<key>` minutes for each `rules.review_span_min` of the chosen
    time window, e.g. for reviewing camera footage); or `<section>.<key>`, a tuning value such as
    `rules.move_min` or `meeting.address_min`.
    """
    cost = definition.cost_min
    if isinstance(cost, int):
        return cost
    if cost == TRAVEL_COST:
        origin = world.locations[world.actors[proposal.actor].location]
        destination = world.locations.get(proposal.params.location or "", origin)
        outdoor = origin.outdoor or destination.outdoor
        return tuning.rules.outdoor_move_min if outdoor else tuning.rules.move_min
    if cost.startswith(WINDOW_COST_PREFIX):
        window_minutes = (proposal.params.t_to or 0) - (proposal.params.t_from or 0)
        rate = int(getattr(tuning.rules, cost.removeprefix(WINDOW_COST_PREFIX)))
        return max(rate, math.ceil(window_minutes / tuning.rules.review_span_min) * rate)
    if cost.startswith(PARAM_COST_PREFIX):
        value = getattr(proposal.params, cost.removeprefix(PARAM_COST_PREFIX))
        return int(value) if isinstance(value, int) else tuning.rules.tick_min
    section, _, key = cost.partition(".")
    return int(getattr(getattr(tuning, section), key))


def ticks_for(minutes: int, tick_min: int) -> int:
    """Returns how many simulation ticks an action lasting `minutes` spans: at least 1, or 0 for an instant action."""
    return max(1, math.ceil(minutes / tick_min)) if minutes > 0 else 0


def is_impaired(world: World, actor_id: str) -> bool:
    """Checks whether the actor is currently impaired (after a sedative, a head blow or anomaly exposure).

    Impaired actors can get false results from information actions such as searches (docs/04 §12).
    """
    until = world.actors[actor_id].impaired_until_t
    return until is not None and until > world.t


def false_reading(ctx: RuleContext, actor_id: str, reading_count: int) -> int | None:
    """Picks which of an impaired actor's readings comes out wrong, if any (storyteller rule S7, docs/06).

    An impaired actor has a `rolls.impaired_false_reading` chance of getting exactly one of
    `reading_count` observations wrong; the dice come from the seeded "director" random stream.

    Returns:
        The index of the wrong reading, or None when every reading is true.
    """
    if reading_count == 0 or not is_impaired(ctx.world, actor_id):
        return None
    if not ctx.rolls.chance("director", ctx.tuning.rolls.impaired_false_reading):
        return None
    return int(ctx.rolls.streams["director"].integers(reading_count))


def activity_share(ctx: RuleContext, actor_id: str) -> float:
    """Returns the fraction of the actor's current multi-tick activity that has been completed.

    This is 1.0 when there is no activity or it has reached its end, and less when the activity is
    being cut short, so partial work (e.g. a search) yields proportionally less (docs/04 §5).
    """
    activity = ctx.world.actors[actor_id].activity
    tick = ctx.tuning.rules.tick_min
    if activity is None or activity.ends_t <= ctx.world.t:
        return 1.0
    return (ctx.world.t - activity.started_t + tick) / (activity.ends_t - activity.started_t + tick)


def make_event(
    ctx: RuleContext,
    proposal: Proposal,
    changes: list[StateChange],
    targets: list[str],
    text: str | None = None,
) -> Event:
    """Builds the event recording an actor's proposed action, with a placeholder id until the runtime commits it."""
    return Event(
        id=PENDING_EVENT,
        t=ctx.world.t,
        type=proposal.def_id,
        actor=proposal.actor,
        targets=targets,
        location=ctx.world.actors[proposal.actor].location,
        causes=proposal.causes,
        intent_id=proposal.intent_id,
        rationale=proposal.rationale,
        text=text,
        changes=changes,
    )


def current_fact(
    ctx: RuleContext, predicate: str, subject: str, object_value: str | None = None
) -> Proposition:
    """Returns a proposition such as `is_in(item:wrench, loc:lab_b)` that holds for the current tick only."""
    now = ctx.world.t
    return Proposition(
        subject=subject,
        predicate=predicate,
        object=object_value,
        t_from=now,
        t_to=now + ctx.tuning.rules.tick_min,
    )


def fact_added(prop: Proposition, pending: Pending) -> FactAdded:
    """Returns the state change that records a proposition as a new world fact created by the event being built."""
    return FactAdded(fact=Fact(id=pending.next("fact"), prop=prop, created_by=PENDING_EVENT))
