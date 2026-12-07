"""Step functions the tick loop calls: advancing the clock, finishing activities, ordering actions.

Game time moves in fixed ticks (`rules.tick_min` minutes, 5 by default). Each tick the runtime
advances the clock and expires timers, completes multi-tick activities that are due, and
resolves everyone's proposed actions in a fixed order of "bands" (docs/04 §11): for example
protection before movement, and movement before aggression, so a guard posted this tick can
stop an attack this tick. See docs/02 §7 for the full tick loop.
"""

from hidden_agenda.content_schemas.models import RulesTuning
from hidden_agenda.core.models import Proposal, Proposition
from hidden_agenda.sim.derived import has_ability
from hidden_agenda.sim.models import (
    ActorImpaired,
    ActorStatusChanged,
    ClockSet,
    CommandChanged,
    DoorPicked,
    Event,
    FlagSet,
    IntentionSet,
    LogAppended,
    LogRecord,
    RuleContext,
    StateChange,
    World,
)
from hidden_agenda.sim.rules.common import PENDING_EVENT, Pending

BANDS = ["instant", "protection", "movement", "covert", "aggression", "information", "social"]
TIMED_STATUSES = {"restrained", "incapacitated"}
CLOCK_TYPE = "tick"
COLD_IMMUNITY = "cold_immunity"
FROSTBITE = "frostbite"
GONE_STATUSES = {"dead", "departed"}


def clock_step(world: World, rules: RulesTuning) -> Event:
    """Builds the event that advances the clock one tick and expires every timer that ran out.

    Restrained and incapacitated actors whose time is up go free, a critically injured actor left
    untreated too long dies, picked doors close again, expired intentions are dropped, station
    timers (lockdown, brownout, backing for a successor) end, and frostbite is applied.

    Args:
        world: The world before the tick.
        rules: The `rules` section of tuning.

    Returns:
        The tick event, stamped with the new game time.
    """
    new_t = world.t + rules.tick_min
    changes: list[StateChange] = [ClockSet(t=new_t, deadline_t=world.deadline_t)]
    for actor in sorted(world.actors.values(), key=lambda a: a.id):
        status_ends_t = actor.status_until_t
        if actor.status in TIMED_STATUSES and status_ends_t is not None and status_ends_t <= new_t:
            status = actor.status_before_incapacitated if actor.status == "incapacitated" else "free"
            until_t = actor.status_before_incapacitated_until_t if actor.status == "incapacitated" else None
            held_by = actor.held_by_before_incapacitated if actor.status == "incapacitated" else None
            if until_t is not None and until_t <= new_t:
                status, until_t, held_by = "free", None, None
            changes.append(
                ActorStatusChanged(
                    actor=actor.id,
                    status=status or "free",
                    until_t=until_t,
                    by=held_by,
                )
            )
        critical_since_t = actor.critical_since_t
        if (
            actor.status == "critical"
            and critical_since_t is not None
            and new_t - critical_since_t >= rules.critical_to_dead_min
        ):
            changes.append(ActorStatusChanged(actor=actor.id, status="dead"))
    for door in sorted(world.doors.values(), key=lambda d: d.id):
        if door.picked_until_t is not None and door.picked_until_t <= new_t:
            changes.append(DoorPicked(door=door.id, by=None, until_t=None))
    for actor_id, intention in sorted(world.intentions.items()):
        if intention.expires_t <= new_t:
            changes.append(IntentionSet(actor=actor_id, intention=None))
    changes += station_expiry(world, new_t) + frostbite_changes(world, new_t, rules)
    return Event(id=PENDING_EVENT, t=new_t, type=CLOCK_TYPE, changes=changes)


def frostbite_changes(world: World, now: int, rules: RulesTuning) -> list[StateChange]:
    """Impairs everyone who has been outdoors longer than `rules.outdoor_safe_min` minutes.

    The impairment is renewed every tick they stay out, so it wears off
    `rules.frostbite_impaired_min` minutes after they come back in. The environment log records
    the frostbite once, on the first tick it applies. An actor with the `cold_immunity` ability,
    even a still-locked one, is never affected (docs/02 §1).

    Args:
        world: The world before the tick.
        now: The new game time, in minutes since 00:00 on day 1.
        rules: The `rules` section of tuning.
    """
    pending = Pending()
    changes: list[StateChange] = []
    for actor in sorted(world.actors.values(), key=lambda a: a.id):
        outside_since_t = actor.outside_since_t
        exposed = outside_since_t is not None and now - outside_since_t > rules.outdoor_safe_min
        if (
            not exposed
            or actor.status in GONE_STATUSES
            or has_ability(world, actor.id, COLD_IMMUNITY, unlocked_only=False)
        ):
            continue
        changes.append(ActorImpaired(actor=actor.id, until_t=now + rules.frostbite_impaired_min))
        if now - rules.tick_min - (outside_since_t or 0) <= rules.outdoor_safe_min:
            proposition = Proposition(subject=actor.id, predicate=FROSTBITE, t_from=now, t_to=now + rules.tick_min)
            record = LogRecord(
                id=pending.next("log"),
                t=now,
                source="environment",
                prop=proposition,
                text_key=FROSTBITE,
            )
            changes.append(LogAppended(record=record))
    return changes


def station_expiry(world: World, now: int) -> list[StateChange]:
    """Ends a lockdown or power brownout whose timer ran out, and drops expired backing for a successor.

    Backing is support for someone to take over command, which lasts only until its expiry time.

    Args:
        world: The world before the tick.
        now: The new game time, in minutes since 00:00 on day 1.
    """
    flags, command = world.flags, world.command
    changes: list[StateChange] = []
    if flags.lockdown and flags.lockdown_until_t is not None and flags.lockdown_until_t <= now:
        changes += [
            FlagSet(flag="lockdown", value=False),
            FlagSet(flag="lockdown_until_t", value=None),
        ]
    if flags.power == "brownout" and flags.power_restore_t is not None and flags.power_restore_t <= now:
        changes += [
            FlagSet(flag="power", value="normal"),
            FlagSet(flag="power_restore_t", value=None),
        ]
    expires = command.backing_expires_t
    if command.backed_successor is not None and expires is not None and expires <= now:
        cleared = command.model_copy(update={"backed_successor": None, "backing_expires_t": None})
        changes.append(CommandChanged(command=cleared))
    return changes


def due_activities(world: World) -> list[Proposal]:
    """Returns a proposal to complete each multi-tick activity whose end time has been reached.

    The proposal reuses the activity's original action id, parameters and intention, so the
    completed action is validated and executed like any other.
    """
    return [
        Proposal(
            id=actor.activity.action_id,
            actor=actor.id,
            def_id=actor.activity.action_def_id,
            params=actor.activity.params,
            intent_id=actor.activity.intent_id,
            rationale=None,
            causes=[],
            source=actor.activity.source,
        )
        for actor in sorted(world.actors.values(), key=lambda a: a.id)
        if actor.activity is not None and actor.activity.ends_t <= world.t
    ]


def resolution_order(ctx: RuleContext, proposals: list[Proposal]) -> list[Proposal]:
    """Sorts proposed actions into the order they resolve within a tick.

    Ordered by the action's band (its position in `BANDS`), then the player first, then the most
    assertive actor, then the lowest seat order.
    """
    actors = ctx.world.actors

    def key(proposal: Proposal) -> tuple[int, int, float, int]:
        actor = actors[proposal.actor]
        band = BANDS.index(ctx.content.actions[proposal.def_id].band)
        return (
            band,
            0 if actor.controller == "human" else 1,
            -actor.traits.assertiveness,
            actor.seat_order,
        )

    return sorted(proposals, key=key)


def boarding_changes(world: World) -> list[StateChange]:
    """Returns the changes for the relief aircraft's departure at the deadline.

    Everyone who is free, waiting at a boarding location, has a seat on the manifest and is not
    `guilty` leaves on it. The aircraft only lands if the radio is up to clear it in; otherwise
    nobody leaves (docs/01 §3).
    """
    if not world.flags.radio_up:
        return []
    boarding_locations = {location.id for location in world.locations.values() if location.boarding}
    return [
        ActorStatusChanged(actor=actor.id, status="departed")
        for actor in sorted(world.actors.values(), key=lambda a: a.id)
        if actor.status == "free"
        and actor.location in boarding_locations
        and actor.id in world.manifest
        and actor.suspicion != "guilty"
    ]
