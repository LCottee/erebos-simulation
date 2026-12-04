"""Defines the anomaly modules, the uncanny element woven into each run, registered by id (docs/05 §6).

There are three: a possibly synthetic crew member, an anomalous research sample, and a radio
signal from outside. Each run uses one. A module draws its hidden truth when the scenario is
generated, and its `tick` returns the events the runtime commits in step 2 of every simulation
tick. A visible clue (a "tell") is an event using a `who: system` action definition from
`content/anomalies/<id>/actions/`, so perception treats it like anything else that happens in a
room. The registry is filled at import time and never written afterwards (docs/09 §5).
"""

from collections.abc import Callable
from typing import Protocol

import numpy as np

from hidden_agenda.content_schemas.models import Tuning
from hidden_agenda.core.models import Traits
from hidden_agenda.scenario.draft import clock_minutes
from hidden_agenda.scenario.models import AnomalyTruth
from hidden_agenda.sim.derived import camera_effectively_online, has_ability, item_location
from hidden_agenda.sim.models import (
    Actor,
    ActorExposure,
    ActorImpaired,
    Event,
    RuleContext,
    SignalEntry,
    SignalReceived,
    StateChange,
    World,
)
from hidden_agenda.sim.rules.common import PENDING_EVENT

CASED = "cased"
GONE_STATUSES = {"dead", "departed"}
SIGNS_EVENT = "exposure_signs"
EXPOSURE_EVENT = "exposure"
GLITCH_EVENT = "feed_glitch"
SIGNAL_EVENT = "signal_received"


class AnomalyModule(Protocol):
    """The interface of one anomaly module. Its actions, rules and cards are content under content/anomalies/<id>/."""

    id: str

    def setup(self, world: World, rng: np.random.Generator, tuning: Tuning) -> AnomalyTruth:
        """Draws the module's hidden truth and writes any effects of it into the draft world."""
        ...

    def tick(self, ctx: RuleContext, truth: AnomalyTruth) -> list[Event]:
        """Returns the module's events for the tick that just ended, reading only the world and the module's truth."""
        ...


ANOMALIES: dict[str, AnomalyModule] = {}


def register_anomaly[M: type](anomaly_id: str) -> Callable[[M], M]:
    """Returns a class decorator that registers one instance of an anomaly module class under `anomaly_id`."""

    def wrap(cls: M) -> M:
        ANOMALIES[anomaly_id] = cls()
        return cls

    return wrap


def npc_ids(world: World) -> list[str]:
    """Returns the ids of all non-player actors, sorted."""
    return sorted(a.id for a in world.actors.values() if a.controller != "human")


@register_anomaly("synthetic")
class Synthetic:
    """Anomaly "Is everyone human?": with probability `anomaly.synthetic_p` one NPC is synthetic (docs/05 §6.1).

    The visible clue is a `feed_glitch` event on the first tick of a power brownout, on every
    camera still recording in the synthetic's room. The medical scan result is handled by the
    `medical_scan` action executor, not here.
    """

    id = "synthetic"

    def setup(self, world: World, rng: np.random.Generator, tuning: Tuning) -> AnomalyTruth:
        """Draws whether a synthetic exists, which NPC it is, and whether it knows it is synthetic."""
        if rng.random() >= tuning.anomaly.synthetic_p:
            return AnomalyTruth(id=self.id, details={"exists": "false"})
        npcs = npc_ids(world)
        synthetic_id = npcs[int(rng.integers(len(npcs)))]
        aware = rng.random() < tuning.anomaly.synthetic_aware_p
        return AnomalyTruth(
            id=self.id,
            details={"exists": "true", "actor": synthetic_id, "aware": str(aware).lower()},
        )

    def tick(self, ctx: RuleContext, truth: AnomalyTruth) -> list[Event]:
        """Returns a feed glitch on the cameras in the synthetic's room if a brownout began during the last tick."""
        world, rules = ctx.world, ctx.tuning.rules
        synthetic_id, restore_t = truth.details.get("actor"), world.flags.power_restore_t
        if synthetic_id is None or world.flags.power != "brownout" or restore_t is None:
            return []
        brownout_start_t = restore_t - rules.brownout_min
        actor = world.actors[synthetic_id]
        cameras = sorted(
            c.id
            for c in world.cameras.values()
            if c.location == actor.location and camera_effectively_online(world, c.id)
        )
        if (
            not world.t - rules.tick_min <= brownout_start_t < world.t
            or actor.status in GONE_STATUSES
            or not cameras
        ):
            return []
        return [
            Event(
                id=PENDING_EVENT, t=world.t, type=GLITCH_EVENT, actor=synthetic_id, targets=cameras
            )
        ]


@register_anomaly("sample")
class Sample:
    """Anomaly "What is ERB-7 doing to us?": the research sample affects people near it.

    The sample is loose while it is not inside a container. Carrying a loose sample exposes an
    unexposed actor. An already exposed actor in the same room as a loose sample gains one exposure
    level for every `exposure_room_min` minutes spent there. Each level gained shifts their traits
    and shows as a visible `exposure_signs` event; from `impaired_at_level` the actor is impaired
    until the deadline.
    """

    id = "sample"

    def setup(self, world: World, rng: np.random.Generator, tuning: Tuning) -> AnomalyTruth:
        """Draws the NPC who was exposed two days before the run, and gives them exposure level 1."""
        npcs = npc_ids(world)
        exposed_id = npcs[int(rng.integers(len(npcs)))]
        actor = world.actors[exposed_id]
        actor.exposure_level = 1
        actor.traits = shifted(actor.traits, 1, tuning)
        return AnomalyTruth(id=self.id, details={"exposed": exposed_id})

    def tick(self, ctx: RuleContext, truth: AnomalyTruth) -> list[Event]:
        """Returns this tick's exposure changes for every actor still at the station, if a sample is loose."""
        del truth
        world = ctx.world
        loose = sorted(
            i.id for i in world.items.values()
            if not i.destroyed and i.holder not in world.containers and any(p.key == CASED for p in i.properties)
        )  # fmt: skip
        if not loose:
            return []
        events: list[Event] = []
        for actor in sorted(world.actors.values(), key=lambda a: a.id):
            events += [] if actor.status in GONE_STATUSES else exposure_events(ctx, actor, loose)
        return events


def shifted(traits: Traits, levels: int, tuning: Tuning) -> Traits:
    """Returns traits shifted by `levels` exposure levels, with volatility and empathy clamped to 0..1."""
    anomaly = tuning.anomaly
    return traits.model_copy(
        update={
            "volatility": min(
                1.0, max(0.0, traits.volatility + levels * anomaly.exposure_volatility)
            ),
            "empathy": min(1.0, max(0.0, traits.empathy + levels * anomaly.exposure_empathy)),
        }
    )


def exposure_events(ctx: RuleContext, actor: Actor, loose: list[str]) -> list[Event]:
    """Returns one actor's exposure event for this tick, or an empty list when nothing changed.

    A gained level is a visible `exposure_signs` event by the actor; a change without a new level
    is a hidden `exposure` event.

    Args:
        loose: Ids of the sample items not inside a container.
    """
    world, anomaly, tick = ctx.world, ctx.tuning.anomaly, ctx.tuning.rules.tick_min
    level, minutes = actor.exposure_level, actor.exposure_minutes
    if level == 0 and any(world.items[i].holder == actor.id for i in loose):
        level = 1
    elif 0 < level < anomaly.exposure_max_level and any(
        item_location(world, i) == actor.location for i in loose
    ):
        minutes += tick
        level, minutes = (
            (level + 1, minutes - anomaly.exposure_room_min)
            if minutes >= anomaly.exposure_room_min
            else (level, minutes)
        )
    gained = level - actor.exposure_level
    changes: list[StateChange] = []
    if (level, minutes) != (actor.exposure_level, actor.exposure_minutes):
        traits = shifted(actor.traits, gained, ctx.tuning)
        changes.append(ActorExposure(actor=actor.id, level=level, minutes=minutes, traits=traits))
    if level >= anomaly.impaired_at_level and actor.impaired_until_t != world.deadline_t:
        changes.append(ActorImpaired(actor=actor.id, until_t=world.deadline_t))
    if not changes:
        return []
    event_type, event_actor = (SIGNS_EVENT, actor.id) if gained else (EXPOSURE_EVENT, None)
    return [Event(id=PENDING_EVENT, t=world.t, type=event_type, actor=event_actor, changes=changes)]


@register_anomaly("signal")
class Signal:
    """Anomaly "Someone is out there": radio transmissions arrive on a schedule set in content.

    Each transmission carries the line written for the signal's secretly drawn origin (`hoax`,
    `buyer` or `unexplained`). Only actors holding the schedule's `heard_with` ability
    hear them.
    """

    id = "signal"
    origins = ("hoax", "buyer", "unexplained")

    def setup(self, world: World, rng: np.random.Generator, tuning: Tuning) -> AnomalyTruth:
        """Draws the signal's origin: `hoax`, `buyer` or `unexplained`."""
        del world, tuning
        origin = self.origins[int(rng.integers(len(self.origins)))]
        return AnomalyTruth(id=self.id, details={"origin": origin})

    def tick(self, ctx: RuleContext, truth: AnomalyTruth) -> list[Event]:
        """Returns one `signal_received` event per transmission scheduled within the tick that just ended."""
        schedule = ctx.content.anomalies[self.id].signal
        world, tick = ctx.world, ctx.tuning.rules.tick_min
        if schedule is None:
            return []
        heard = sorted(
            a.id
            for a in world.actors.values()
            if a.status not in GONE_STATUSES and has_ability(world, a.id, schedule.heard_with)
        )
        return [
            Event(
                id=PENDING_EVENT,
                t=world.t,
                type=SIGNAL_EVENT,
                changes=[
                    SignalReceived(
                        entry=SignalEntry(
                            t=world.t,
                            text=transmission.lines[truth.details["origin"]],
                            frequency_label=schedule.frequency_label,
                            heard_by=heard,
                        )
                    )
                ],
            )  # fmt: skip
            for transmission in schedule.transmissions
            if world.t - tick < clock_minutes(transmission.at) <= world.t
        ]
