"""Answers condition queries from the true run state, for checking objectives and commitments.

Objective conditions, commitment terms and action preconditions are evaluated by one shared
evaluator that reads through the `ConditionSource` protocol. There are two sources: one
character's limited knowledge (used when an NPC reasons), and this one, which reads the actual
world and every mind. It is used where the game itself must judge what really happened.
"""

from pydantic import BaseModel

from hidden_agenda.core.models import (
    ActorStatus,
    BeliefSummary,
    FlagValue,
    MeetingAct,
    Proposition,
    StationFlagName,
    SuspicionLevel,
    ToldSummary,
)
from hidden_agenda.sim.models import Event, RunState


class TruthSource(BaseModel):
    """A condition source backed by the full true run state.

    `events` is the event log to count over in `count_events`; it may be just this tick's events.
    """

    state: RunState
    events: list[Event] = []

    def now(self) -> int:
        """Returns the current game time in minutes since 00:00 on day 1."""
        return self.state.world.t

    def deadline(self) -> int:
        """Returns the game time the relief aircraft lands, which ends the run."""
        return self.state.world.deadline_t

    def location_of(self, actor_id: str) -> str | None:
        """Returns the actor's true location, or None if the actor does not exist."""
        actor = self.state.world.actors.get(actor_id)
        return actor.location if actor else None

    def holder_of(self, item_id: str) -> str | None:
        """Returns the id of whatever holds the item (actor, container or location), or None if no such item."""
        item = self.state.world.items.get(item_id)
        return item.holder if item else None

    def status_of(self, actor_id: str) -> ActorStatus | None:
        """Returns the actor's true status (free, detained, dead, ...), or None if the actor does not exist."""
        actor = self.state.world.actors.get(actor_id)
        return actor.status if actor else None

    def is_destroyed(self, item_id: str) -> bool | None:
        """Returns whether the item is destroyed, or None if the item does not exist."""
        item = self.state.world.items.get(item_id)
        return item.destroyed if item else None

    def commander(self) -> str | None:
        """Returns the actor id of the current station commander, or None if nobody holds command."""
        return self.state.world.command.commander

    def flag_value(self, flag: StationFlagName) -> FlagValue:
        """Returns the current value of a station-wide flag such as `lockdown` or `power`."""
        value: FlagValue = getattr(self.state.world.flags, flag)
        return value

    def door_is_locked(self, door_id: str) -> bool | None:
        """Returns the door's own lock setting, ignoring lockdowns, picks and brownouts; None if no such door."""
        door = self.state.world.doors.get(door_id)
        return door.locked if door else None

    def secret_is_exposed(self, secret_id: str) -> bool:
        """Returns whether the secret has been exposed to the whole station."""
        return secret_id in self.state.world.exposed_secrets

    def suspicion_of(self, actor_id: str) -> SuspicionLevel | None:
        """Returns the actor's official suspicion level (clear, suspect or guilty), or None if no such actor."""
        actor = self.state.world.actors.get(actor_id)
        return actor.suspicion if actor else None

    def on_manifest(self, actor_id: str) -> bool:
        """Returns whether the actor has a seat on the relief aircraft's manifest."""
        return actor_id in self.state.world.manifest

    def beliefs_of(self, actor_id: str) -> list[BeliefSummary]:
        """Returns every belief the actor holds, as the claimed proposition and the actor's confidence in it."""
        minds = self.state.minds
        return [
            BeliefSummary(prop=minds.claims[claim_id].prop, confidence=belief.confidence)
            for claim_id, belief in sorted(minds.beliefs.get(actor_id, {}).items())
        ]

    def known_props(self, actor_id: str) -> list[Proposition]:
        """Returns the propositions of every fact the actor knows."""
        minds = self.state.minds
        return [minds.facts[entry.fact_id].prop for entry in minds.knowledge.get(actor_id, [])]

    def told_by(self, actor_id: str) -> list[ToldSummary]:
        """Returns what the actor has told others: each listener, the claim's proposition and when it was said."""
        minds = self.state.minds
        return [
            ToldSummary(listener=entry.listener, prop=minds.claims[entry.claim_id].prop, t=entry.t)
            for entry in minds.told.get(actor_id, [])
        ]

    def commitment_status(self, commitment_id: str) -> str | None:
        """Returns a commitment's status (e.g. open, kept, broken), or None if no such commitment."""
        commitment = self.state.world.commitments.get(commitment_id)
        return commitment.status if commitment else None

    def count_events(self, event_type: str) -> int:
        """Counts the events of a given type in `events`, the event log this source was built with."""
        return sum(1 for event in self.events if event.type == event_type)

    def backed_successor(self) -> str | None:
        """Returns who has been backed to take over command, or None if nobody is or the backing has expired."""
        command = self.state.world.command
        live = command.backing_expires_t is None or command.backing_expires_t > self.state.world.t
        return command.backed_successor if live else None

    def access_of(self, actor_id: str) -> set[str] | None:
        """Returns a copy of the actor's door access tags, or None if no such actor."""
        actor = self.state.world.actors.get(actor_id)
        return set(actor.access) if actor else None

    def meeting_acts(self) -> list[MeetingAct]:
        """Returns every nomination made and vote cast today, from finished meetings and the one in progress.

        A nomination not yet voted on is stamped with the current game time.
        """
        world = self.state.world
        meetings = [
            *world.past_meetings,
            *([world.meeting] if world.meeting and world.meeting.phase != "ended" else []),
        ]
        acts: list[MeetingAct] = []
        for meeting in meetings:
            heard = [*meeting.passed, *([meeting.current] if meeting.current else [])]
            for nomination in heard:
                act_t = nomination.voted_t if nomination.voted_t is not None else world.t
                acts.append(
                    MeetingAct(
                        actor=nomination.nominator,
                        act="nominated",
                        nominee=nomination.nominee,
                        charge=nomination.charge,
                        t=act_t,
                    )
                )
                acts += [
                    MeetingAct(
                        actor=voter,
                        act="voted",
                        nominee=nomination.nominee,
                        charge=nomination.charge,
                        vote_yes=vote_yes,
                        t=act_t,
                    )
                    for vote_yes, voters in (
                        (True, nomination.votes_yes),
                        (False, nomination.votes_no),
                    )
                    for voter in voters
                ]
        return acts
