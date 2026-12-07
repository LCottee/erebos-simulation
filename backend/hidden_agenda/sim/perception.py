"""Decides who saw, heard or recorded each committed event, and what facts they learn from it (docs/02 §6).

Characters only know what they perceive. After an event is applied, this module works out who
noticed it (people in the room, listening bugs, eavesdroppers, working cameras, the player
watching a camera feed) and builds a follow-up `perceived` event that adds the event's facts
to each perceiver's knowledge. Each action definition sets its perception scope: `local` (the
room), `station_audio` (the public address system, heard by everyone) or `target` (only the
people it was aimed at).
"""

from typing import Literal

from pydantic import BaseModel

from hidden_agenda.content_schemas.models import ActionDef
from hidden_agenda.core.models import Channel
from hidden_agenda.epistemics.models import FactAdded, KnowledgeAdded, KnowledgeEntry
from hidden_agenda.sim.derived import (
    bugs_in,
    camera_effectively_online,
    has_ability,
    human_id,
    watched_cameras,
)
from hidden_agenda.sim.models import (
    Actor,
    ActorStatusChanged,
    Event,
    Perception,
    PlayerWarning,
    RecordedFeedCue,
    RecordingAdded,
    RecordingEntry,
    RuleContext,
    StateChange,
    WarningRecorded,
)
from hidden_agenda.sim.rules.common import PENDING_EVENT
from hidden_agenda.sim.rules.validate import STARTED_SUFFIX

AWAKE = {"free", "restrained", "detained"}
GONE_STATUSES = {"dead", "departed"}
PERCEIVED_TYPE = "perceived"
AUDIBLE_BAND = "social"
OVERLOOKED = "overlooked"
EAVESDROP = "eavesdrop"
ATTACK_BAND = "aggression"
WarningKind = Literal["threat", "accusation", "attack"]


class PerceptionResult(BaseModel):
    """Who perceived an event, and the follow-up `perceived` event giving them its facts (None if nothing to add)."""

    perceptions: list[Perception]
    event: Event | None


def notice_chance(ctx: RuleContext, observer: Actor, actor: Actor) -> float:
    """Returns the probability that an observer notices an actor's stealthy action.

    It rises with the observer's perceptiveness and falls with the actor's stealth skill.
    NPC observers get a bonus, and an actor with the `overlooked` ability is harder to notice.
    """
    rolls = ctx.tuning.rolls
    bonus = rolls.npc_notice_bonus if observer.controller != "human" else 0.0
    overlooked = rolls.overlooked_bonus if has_ability(ctx.world, actor.id, OVERLOOKED) else 0.0
    return (
        rolls.notice_base
        + rolls.notice_per_perceptiveness * observer.traits.perceptiveness
        - rolls.notice_per_stealth * actor.skills.stealth
        + bonus
        - overlooked
    )


def notices(ctx: RuleContext, observer: Actor, actor: Actor) -> bool:
    """Rolls on the perception random stream whether an observer notices a stealthy action."""
    return ctx.rolls.chance("perception", notice_chance(ctx, observer, actor))


def local_perceivers(ctx: RuleContext, event: Event, stealthy: bool) -> list[Perception]:
    """Returns the awake actors who see an event in their room, in id order.

    The event's room and any location it targets (e.g. the room someone moved into) both count.
    For a stealthy action each observer must pass a notice roll.
    """
    world = ctx.world
    places = {event.location, *(target for target in event.targets if target in world.locations)}
    actor = world.actors[event.actor or ""]
    seen: list[Perception] = []
    for observer in sorted(world.actors.values(), key=lambda a: a.id):
        if observer.id == actor.id or observer.status not in AWAKE or observer.location not in places:
            continue
        if not stealthy or notices(ctx, observer, actor):
            seen.append(Perception(actor=observer.id, channel="sight"))
    return seen


def bug_listeners(ctx: RuleContext, event: Event, present: list[Perception]) -> list[Perception]:
    """Returns who hears an event remotely: owners of listening bugs in the room and eavesdroppers next door.

    Only awake listeners count, and anyone already in `present` (who perceived it directly) is skipped.
    """
    world = ctx.world
    already_perceived = {perception.actor for perception in present}
    room = event.location or ""
    eavesdroppers = [
        other.id
        for other in world.actors.values()
        if other.activity is not None
        and other.activity.action_def_id == EAVESDROP
        and other.activity.params.location == room
    ]
    return [
        Perception(actor=listener, channel="audio")
        for listener in sorted({*bugs_in(world, room), *eavesdroppers})
        if listener not in already_perceived and world.actors[listener].status in AWAKE
    ]


def feed_changes(ctx: RuleContext, event: Event, perceivers: list[Perception], facts: list[str]) -> list[StateChange]:
    """Records the event and its public facts on every working camera covering its rooms.

    If the awake player is watching one of those camera feeds, the player is appended to
    `perceivers` (this list is modified in place) with the `feed` channel.

    Args:
        ctx: The rule context.
        event: The committed event.
        perceivers: Everyone who has perceived the event so far; may gain the player.
        facts: Ids of the event's public facts, stored with each recording.

    Returns:
        One `RecordingAdded` change per camera that captured the event.
    """
    world = ctx.world
    changes: list[StateChange] = []
    cues = recording_cues(ctx, event)
    places = {target for target in event.targets if target in world.locations}
    if event.location is not None:
        places.add(event.location)
    for place in sorted(places):
        camera = world.locations[place].camera
        if camera is None or not camera_effectively_online(world, camera):
            continue
        changes.append(
            RecordingAdded(
                entry=RecordingEntry(
                    camera=camera,
                    t=event.t,
                    event_id=event.id,
                    facts=facts,
                    cues=cues,
                )
            )
        )
        player = next((a for a in world.actors.values() if a.controller == "human"), None)
        watching = player is not None and camera in watched_cameras(world)
        if watching and player is not None and all(perception.actor != player.id for perception in perceivers):
            perceivers.append(Perception(actor=player.id, channel="feed"))
    return changes


def recording_cues(ctx: RuleContext, event: Event) -> list[RecordedFeedCue]:
    """Captures the visible actors, spots and carried look for one recorded event."""
    if event.actor is None:
        return []
    definition = ctx.content.actions.get(event.type.removesuffix(STARTED_SUFFIX))
    if definition is None:
        return []
    world = ctx.world
    looks = [
        item_def.carried_look
        for item in sorted(world.items.values(), key=lambda entry: entry.id)
        if item.holder == event.actor
        and not item.destroyed
        and item.concealment == 0
        and (item_def := ctx.content.items.get(item.id)) is not None
    ]
    look = next((value for value in looks if value), None)
    anim = "carry" if look and definition.anim == "walk" else definition.anim
    cues = [
        RecordedFeedCue(
            actor_id=event.actor,
            spot=world.actors[event.actor].spot,
            anim=anim,
            carry_desc=look,
        )
    ]
    if definition.target_anim is not None:
        cues += [
            RecordedFeedCue(
                actor_id=target,
                spot=world.actors[target].spot,
                anim=definition.target_anim,
            )
            for target in event.targets
            if target in world.actors
        ]
    return cues


def warning_changes(
    ctx: RuleContext, event: Event, definition: ActionDef, perceptions: list[Perception]
) -> list[StateChange]:
    """Records a warning for the player when they perceive an attack on anyone, or a threat or accusation aimed at them.

    An NPC may normally only attack the player if the player was recently warned this way about
    that NPC, so an attack never comes out of nowhere (docs/04 §16, Storyteller rule S6).
    Returns an empty list when no warning applies.
    """
    player = human_id(ctx.world)
    actor = event.actor
    if actor is None or actor == player or player not in {perception.actor for perception in perceptions}:
        return []
    kind: WarningKind | None = None
    if definition.band == ATTACK_BAND:
        kind = "attack"
    elif definition.warns is not None and player in event.targets:
        kind = definition.warns
    if kind is None:
        return []
    return [WarningRecorded(warning=PlayerWarning(attacker=actor, t=event.t, kind=kind))]


def perceive(ctx: RuleContext, event: Event) -> PerceptionResult:
    """Decides who perceived a committed event and builds the knowledge they gain from it.

    The actor always perceives its own action. Facts the event already gave to one actor directly
    (what an inspection or search found) stay private to that actor and are not shared.

    Args:
        ctx: The rule context, after the event was applied.
        event: The committed event.

    Returns:
        The perceptions, and a `perceived` event that adds knowledge, camera recordings and player
        warnings. The event is None when the action has no definition or no actor, or nothing changed.
    """
    definition = ctx.content.actions.get(event.type.removesuffix(STARTED_SUFFIX))
    if definition is None or event.actor is None:
        return PerceptionResult(perceptions=[], event=None)
    world = ctx.world
    perceptions = [Perception(actor=event.actor, channel="sight")]
    attacked_awake = {
        change.actor
        for change in event.changes
        if isinstance(change, ActorStatusChanged)
        and change.status in {"incapacitated", "critical", "dead"}
        and change.actor != event.actor
    }
    perceptions += [Perception(actor=actor_id, channel="sight") for actor_id in sorted(attacked_awake)]
    changes: list[StateChange] = []
    private = {change.entry.fact_id for change in event.changes if isinstance(change, KnowledgeAdded)}
    public = [
        change.fact.id for change in event.changes if isinstance(change, FactAdded) and change.fact.id not in private
    ]
    match definition.perception_scope:
        case "local":
            stealthy = definition.stealthy and event.outcome == "success"
            perceptions += local_perceivers(ctx, event, stealthy)
            if world.meeting is not None and event.location == world.meeting.location:
                heard = {perception.actor for perception in perceptions}
                perceptions += [
                    Perception(actor=actor_id, channel="audio")
                    for actor_id in sorted(world.meeting.intercom)
                    if actor_id not in heard and world.actors[actor_id].status not in GONE_STATUSES
                ]
            if definition.band == AUDIBLE_BAND:
                perceptions += bug_listeners(ctx, event, perceptions)
            changes += feed_changes(ctx, event, perceptions, public)
        case "station_audio":
            perceptions += [
                Perception(actor=listener.id, channel="station_audio")
                for listener in sorted(world.actors.values(), key=lambda a: a.id)
                if listener.id != event.actor and listener.status not in GONE_STATUSES
            ]
        case "target":
            perceptions += [
                Perception(actor=target, channel="told")
                for target in event.targets
                if target in world.actors and target != event.actor
            ]
        case _:
            pass
    for perception in perceptions:
        channel: Channel = perception.channel
        changes += [
            KnowledgeAdded(
                actor=perception.actor,
                entry=KnowledgeEntry(fact_id=fact_id, channel=channel, t=event.t),
            )
            for fact_id in public
        ]
    changes += warning_changes(ctx, event, definition, perceptions)
    perceived = Event(
        id=PENDING_EVENT,
        t=event.t,
        type=PERCEIVED_TYPE,
        targets=[event.id],
        location=event.location,
        causes=[event.id],
        changes=changes,
    )
    return PerceptionResult(perceptions=perceptions, event=perceived if changes else None)
