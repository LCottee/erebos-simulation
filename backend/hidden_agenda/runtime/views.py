"""Builds firewall-safe views of a run: an actor's `KnownWorld` and its perceived events (docs/04 §5.0).

The firewall means an NPC's prompt and option list are built only from what that NPC knows, never
from the true world state. `KnownWorld` is one actor's picture of the world; a `PerceivedEvent` is
one event as one witness experienced it.
"""

from hidden_agenda.core.models import (
    BeliefSummary,
    KnownWorld,
    PerceivedEvent,
    PublicBoard,
    PublicIncident,
    SelfState,
    ToldSummary,
)
from hidden_agenda.epistemics.models import ClaimAdded, FactAdded, KnowledgeAdded, Minds
from hidden_agenda.sim.derived import inventory
from hidden_agenda.sim.models import Event, RunState, World

AWAKE = {"free", "restrained", "detained"}
SCALAR_FLAGS = ("lockdown", "martial_law", "radio_up", "power", "outdoor_visibility")


def self_state(world: World, actor_id: str) -> SelfState:
    """Returns what an actor knows about itself: location, status, inventory, access, skills and current activity."""
    actor = world.actors[actor_id]
    return SelfState(
        id=actor.id,
        name=actor.name,
        location=actor.location,
        status=actor.status,
        inventory=inventory(world, actor_id),
        item_limit=actor.item_limit,
        access=actor.access,
        abilities=[ability.ability_id for ability in actor.abilities if ability.unlocked],
        stress=actor.stress,
        traits=actor.traits,
        skills=actor.skills,
        busy_with=actor.activity.action_def_id if actor.activity else None,
    )


def board(world: World) -> PublicBoard:
    """Returns the public security board everyone can see: who is in command, suspicion levels,
    the aircraft manifest, exposed secrets and where a meeting is being held.
    """
    meeting = world.meeting
    return PublicBoard(
        command=world.command,
        suspicion={actor.id: actor.suspicion for actor in world.actors.values()},
        manifest=world.manifest,
        exposed_secrets=world.exposed_secrets,
        announced={},
        meeting_location=meeting.location if meeting and meeting.phase != "ended" else None,
    )


def build_known_world(
    state: RunState, actor_id: str, incident: PublicIncident | None
) -> KnownWorld:
    """Builds what one actor currently believes about the world, from its knowledge and its senses.

    Where items and other actors are comes from the facts the actor knows, with later facts
    overriding earlier ones. Its own inventory, the items lying in the open or carried openly in its
    room, and who is in the room with it come from its senses right now (only while it is awake).
    An item's properties are listed once the actor knows a `has_property` fact for that value.

    Args:
        state: The run state (world truth and minds).
        actor_id: The actor whose view to build, e.g. `char:okafor`.
        incident: What the briefing said about the incident, shown to everyone.
    """
    world, minds = state.world, state.minds
    me = world.actors[actor_id]
    entries = sorted(minds.knowledge.get(actor_id, []), key=lambda entry: entry.t)
    props = [minds.facts[entry.fact_id].prop for entry in entries]
    holders: dict[str, str] = {}
    places: dict[str, str] = {}
    seen_values: dict[str, set[str]] = {}
    doors: dict[str, bool] = {}
    for prop in props:
        if prop.predicate == "has" and prop.object:
            holders[prop.object] = prop.subject
        elif prop.predicate == "is_in" and prop.object:
            holders[prop.subject] = prop.object
        elif prop.predicate == "was_at" and prop.object:
            places[prop.subject] = prop.object
        elif prop.predicate == "has_property" and prop.object:
            seen_values.setdefault(prop.subject, set()).add(prop.object)
        elif prop.predicate == "door_seen" and prop.object:
            doors[prop.subject] = prop.object == "locked"
    awake = me.status in AWAKE
    here = [
        actor.id
        for actor in world.actors.values()
        if actor.location == me.location and actor.id != actor_id and awake
    ]
    holders |= {item_id: actor_id for item_id in inventory(world, actor_id)}
    holders |= {
        item.id: item.holder
        for item in world.items.values()
        if (item.holder == me.location or item.holder in here)
        and item.concealment == 0
        and not item.destroyed
    }
    places |= {other: me.location for other in here} | {actor_id: me.location}
    properties = {
        item_id: [prop for prop in world.items[item_id].properties if prop.value in values]
        for item_id, values in seen_values.items()
    }
    return KnownWorld(
        actor=actor_id,
        t=world.t,
        deadline_t=world.deadline_t,
        me=self_state(world, actor_id),
        item_holders=holders,
        item_kinds={
            item_id: world.items[item_id].kind
            for item_id in sorted(set(holders) | set(properties))
            if item_id in world.items
        },
        item_properties=properties,
        actor_locations=places,
        actor_statuses={other: world.actors[other].status for other in [*here, actor_id]},
        occupants=sorted(here),
        container_locations={
            container.id: container.location for container in world.containers.values()
        },
        door_locked=doors,
        flags={flag: getattr(world.flags, flag) for flag in SCALAR_FLAGS},
        board=board(world),
        incident=incident,
        known_props=props,
        beliefs=[
            BeliefSummary(prop=minds.claims[claim_id].prop, confidence=belief.confidence)
            for claim_id, belief in sorted(minds.beliefs.get(actor_id, {}).items())
        ],
        told=[
            ToldSummary(listener=told.listener, prop=minds.claims[told.claim_id].prop, t=told.t)
            for told in minds.told.get(actor_id, [])
        ],
    )


def perceived_events(events: list[Event], minds: Minds) -> list[PerceivedEvent]:
    """Returns one `PerceivedEvent` per witness of each event, with the facts and claims that witness got.

    A fact the event granted privately to one actor (for example a search find) is only listed for
    witnesses who actually know it.
    """
    result: list[PerceivedEvent] = []
    for event in events:
        fact_ids = [change.fact.id for change in event.changes if isinstance(change, FactAdded)]
        claim_ids = [change.claim.id for change in event.changes if isinstance(change, ClaimAdded)]
        for perception in event.perceived_by:
            private = {
                change.entry.fact_id
                for change in event.changes
                if isinstance(change, KnowledgeAdded)
            }
            visible = [
                f for f in fact_ids if f not in private or f in known_by(minds, perception.actor)
            ]
            result.append(
                PerceivedEvent(
                    event_id=event.id,
                    perceiver=perception.actor,
                    channel=perception.channel,
                    t=event.t,
                    type=event.type,
                    actor=event.actor,
                    targets=event.targets,
                    location=event.location,
                    outcome=event.outcome,
                    fact_ids=visible,
                    claim_ids=claim_ids,
                )
            )
    return result


def known_by(minds: Minds, actor_id: str) -> set[str]:
    """Returns the ids of the facts an actor knows."""
    return {entry.fact_id for entry in minds.knowledge.get(actor_id, [])}
