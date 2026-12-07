"""Applies committed events to the run state; this is the only code allowed to change it (docs/02 §1.4).

Rules never edit the world directly. They return events, and each event carries a list of typed
state changes (`StateChange`). `apply_event` walks that list and writes each change into the
physical truth (`World`) or into the characters' minds (`Minds`: facts, beliefs, memories,
relationships). The private helpers below just split the big `match` by area.
"""

from hidden_agenda.core.models import Relationship
from hidden_agenda.epistemics.models import (
    AssertionAdded,
    BeliefSalience,
    BeliefSet,
    ClaimAdded,
    FactAdded,
    KnowledgeAdded,
    MemoryAdded,
    Minds,
    ProfileUpdated,
    RecordSeenAdded,
    RelationshipDelta,
    RelationshipLabel,
    SalienceSet,
    ToldDropped,
)
from hidden_agenda.sim.models import (
    AbilityGranted,
    AbilityStateSet,
    AbilityUnlocked,
    AbilityUsed,
    ActorAccess,
    ActorActivity,
    ActorEscaped,
    ActorExposure,
    ActorImpaired,
    ActorMoved,
    ActorStatusChanged,
    ActorStress,
    ActorSuspicion,
    AvoidSet,
    CameraBroken,
    CameraOnline,
    ChannelsSet,
    ClockSet,
    CommandChanged,
    CommitmentChanged,
    ConversationChanged,
    ConversationProseSet,
    ConversationRecorded,
    CooldownSet,
    DeckChanged,
    DirectorChanged,
    DoorLocked,
    DoorPicked,
    Event,
    FavourChanged,
    FlagSet,
    FootageErased,
    IntentionSet,
    ItemCreated,
    ItemDestroyed,
    ItemMoved,
    ItemPropertyAdded,
    LeverageChanged,
    LogAppended,
    LogErased,
    ManifestChanged,
    MeetingArchived,
    MeetingChanged,
    MessageRead,
    MessageSent,
    ObjectiveAdded,
    ObjectiveChanged,
    OrderIssued,
    PickFailed,
    RadioReceived,
    RadioUsed,
    ReactionChanged,
    RecordingAdded,
    RunState,
    SearchMemoSet,
    SecretAssigned,
    SecretExposed,
    SignalReceived,
    StateChange,
    TickPaused,
    WarningRecorded,
    World,
)

ActorChange = (
    ActorMoved
    | ActorStatusChanged
    | ActorEscaped
    | ActorImpaired
    | ActorActivity
    | ActorAccess
    | ActorSuspicion
    | ActorStress
    | ActorExposure
    | AbilityUsed
    | AbilityUnlocked
    | AbilityGranted
    | AbilityStateSet
)
StationSystemsChange = (
    ItemCreated
    | ItemMoved
    | ItemPropertyAdded
    | ItemDestroyed
    | DoorLocked
    | DoorPicked
    | CameraOnline
    | CameraBroken
    | RecordingAdded
    | FootageErased
    | LogAppended
    | LogErased
    | MessageRead
)
StationChange = (
    FlagSet
    | CommandChanged
    | ManifestChanged
    | SecretExposed
    | SecretAssigned
    | LeverageChanged
    | FavourChanged
    | CommitmentChanged
    | IntentionSet
    | OrderIssued
    | MessageSent
    | MeetingChanged
    | MeetingArchived
)
RunChange = (
    ObjectiveChanged
    | ObjectiveAdded
    | ReactionChanged
    | TickPaused
    | CooldownSet
    | WarningRecorded
    | PickFailed
    | RadioUsed
    | RadioReceived
    | SignalReceived
    | DeckChanged
    | DirectorChanged
    | ConversationChanged
    | ConversationRecorded
    | ConversationProseSet
    | AvoidSet
    | SearchMemoSet
    | ChannelsSet
    | ClockSet
)


def apply_event(state: RunState, event: Event) -> None:
    """Applies every state change an event carries, in order.

    Args:
        state: The run state (world truth plus minds), changed in place.
        event: An event that has already been committed to the event log.
    """
    for change in event.changes:
        apply_change(state, change)


def apply_change(state: RunState, change: StateChange) -> None:
    """Applies one typed state change, routing it to the world or the minds by its type."""
    world = state.world
    match change:
        case ActorMoved() | ActorStatusChanged() | ActorImpaired() | ActorActivity() | ActorAccess():
            _apply_actor(world, change)
        case ActorSuspicion() | ActorStress() | ActorExposure() | AbilityUsed() | AbilityUnlocked():
            _apply_actor(world, change)
        case AbilityGranted() | AbilityStateSet() | ActorEscaped():
            _apply_actor(world, change)
        case ItemCreated() | ItemMoved() | ItemPropertyAdded() | ItemDestroyed():
            _apply_item(world, change)
        case DoorLocked() | DoorPicked() | CameraOnline() | CameraBroken() | RecordingAdded():
            _apply_station_systems(world, change)
        case FootageErased() | LogAppended() | LogErased() | MessageRead():
            _apply_station_systems(world, change)
        case (
            FlagSet()
            | CommandChanged()
            | ManifestChanged()
            | SecretExposed()
            | SecretAssigned()
            | LeverageChanged()
            | FavourChanged()
            | CommitmentChanged()
            | IntentionSet()
            | OrderIssued()
            | MessageSent()
            | MeetingChanged()
            | MeetingArchived()
        ):
            _apply_station(world, change)
        case (
            ObjectiveChanged()
            | ObjectiveAdded()
            | ReactionChanged()
            | TickPaused()
            | CooldownSet()
            | WarningRecorded()
            | PickFailed()
            | RadioUsed()
            | RadioReceived()
            | SignalReceived()
            | DeckChanged()
            | DirectorChanged()
            | ConversationChanged()
            | ConversationRecorded()
            | ConversationProseSet()
            | AvoidSet()
            | SearchMemoSet()
            | ChannelsSet()
            | ClockSet()
        ):
            _apply_run(world, change)
        case _:
            apply_mind_change(state.minds, change)


def _apply_actor(world: World, change: ActorChange) -> None:
    """Applies a change to an actor's position, status, activity or access tags.

    Moving outdoors starts the actor's outdoor timer (used for frostbite); coming in clears it.
    """
    actor = world.actors[change.actor]
    match change:
        case ActorMoved():
            was_outdoor = world.locations[actor.location].outdoor
            now_outdoor = world.locations[change.location].outdoor
            actor.location = change.location
            actor.spot = change.spot
            if now_outdoor and not was_outdoor:
                actor.outside_since_t = world.t
            elif not now_outdoor:
                actor.outside_since_t = None
        case ActorStatusChanged():
            actor.critical_since_t = world.t if change.status == "critical" else None
            if change.status == "incapacitated" and actor.status != "incapacitated":
                actor.status_before_incapacitated = actor.status
                actor.status_before_incapacitated_until_t = actor.status_until_t
                actor.held_by_before_incapacitated = actor.held_by
            if actor.status == "incapacitated" and change.status != "incapacitated":
                actor.status_before_incapacitated = None
                actor.status_before_incapacitated_until_t = None
                actor.held_by_before_incapacitated = None
            actor.status = change.status
            actor.status_until_t = change.until_t
            actor.held_by = change.by
        case ActorImpaired():
            actor.impaired_until_t = change.until_t
        case ActorActivity():
            actor.activity = change.activity
        case ActorAccess():
            actor.access = actor.access | {change.tag} if change.granted else actor.access - {change.tag}
        case _:
            _apply_actor_condition(world, change)


def _apply_actor_condition(world: World, change: ActorChange) -> None:
    """Applies a change to an actor's suspicion, stress, anomaly exposure or escape record."""
    actor = world.actors[change.actor]
    match change:
        case ActorSuspicion():
            actor.suspicion = change.level
        case ActorStress():
            actor.stress = change.stress
        case ActorExposure():
            actor.exposure_level, actor.exposure_minutes, actor.traits = (
                change.level,
                change.minutes,
                change.traits,
            )
        case ActorEscaped():
            actor.escaped = True
        case _:
            _apply_ability(world, change)


def _apply_ability(world: World, change: ActorChange) -> None:
    """Adds an ability card to an actor, or updates the uses, lock or cooldown of one it holds."""
    actor = world.actors[change.actor]
    if isinstance(change, AbilityGranted):
        actor.abilities.append(change.ability)
        return
    for ability in actor.abilities:
        if not isinstance(change, AbilityUsed | AbilityUnlocked | AbilityStateSet):
            return
        if ability.ability_id != change.ability_id:
            continue
        match change:
            case AbilityUsed():
                ability.uses_left = None if ability.uses_left is None else ability.uses_left - 1
            case AbilityUnlocked():
                ability.unlocked = True
            case AbilityStateSet():
                ability.uses_left, ability.ready_t = change.uses_left, change.ready_t


def _apply_item(world: World, change: ItemCreated | ItemMoved | ItemPropertyAdded | ItemDestroyed) -> None:
    """Creates, moves, tags or destroys a physical item."""
    match change:
        case ItemCreated():
            world.items[change.item.id] = change.item
        case ItemMoved():
            item = world.items[change.item]
            item.holder, item.concealment = change.holder, change.concealment
        case ItemPropertyAdded():
            world.items[change.item].properties.append(change.property)
        case ItemDestroyed():
            world.items[change.item].destroyed = True


def _apply_station_systems(world: World, change: StationSystemsChange) -> None:
    """Applies a change to a door, a camera, camera footage, a system log or a terminal message."""
    match change:
        case DoorLocked():
            world.doors[change.door].locked = change.locked
        case DoorPicked():
            door = world.doors[change.door]
            door.picked_by, door.picked_until_t = change.by, change.until_t
        case CameraOnline():
            world.cameras[change.camera].online = change.online
        case CameraBroken():
            world.cameras[change.camera].broken = change.broken
        case _:
            _apply_record(world, change)


def _apply_record(world: World, change: StationSystemsChange) -> None:
    """Adds or erases camera footage and log lines, or marks a terminal message as read."""
    match change:
        case RecordingAdded():
            world.recordings.append(change.entry)
        case FootageErased():
            world.erased.append(change.window)
        case LogAppended():
            world.logs.append(change.record)
        case LogErased():
            for record in world.logs:
                record.erased = record.erased or record.id == change.record_id
        case MessageRead():
            for message in world.messages:
                message.read = message.read or message.id == change.message_id


def _apply_station(world: World, change: StationChange) -> None:
    """Applies a change to station flags, the chain of command, the aircraft manifest or secrets."""
    match change:
        case FlagSet():
            setattr(world.flags, change.flag, change.value)
        case CommandChanged():
            world.command = change.command
        case ManifestChanged():
            other_seated = [actor for actor in world.manifest if actor != change.actor]
            world.manifest = [*other_seated, change.actor] if change.seated else other_seated
        case SecretExposed():
            world.exposed_secrets = world.exposed_secrets | {change.secret_id}
        case SecretAssigned():
            world.secrets[change.secret.id] = change.secret
        case _:
            _apply_ledger(world, change)


def _apply_ledger(world: World, change: StationChange) -> None:
    """Records leverage, favours, commitments, intentions, orders, messages and meeting state."""
    match change:
        case LeverageChanged():
            world.leverage[change.leverage.id] = change.leverage
        case FavourChanged():
            world.favours[change.favour.id] = change.favour
        case CommitmentChanged():
            world.commitments[change.commitment.id] = change.commitment
        case IntentionSet():
            _apply_intention(world, change)
        case OrderIssued():
            world.orders.append(change.order)
        case MessageSent():
            world.messages.append(change.message)
        case MeetingChanged():
            world.meeting = change.meeting
        case MeetingArchived():
            world.past_meetings.append(change.meeting)


def _apply_intention(world: World, change: IntentionSet) -> None:
    """Sets an actor's private intention, or drops it when the change carries None."""
    if change.intention is None:
        world.intentions.pop(change.actor, None)
    else:
        world.intentions[change.actor] = change.intention


def _apply_run(world: World, change: RunChange) -> None:
    """Applies a change to run flow: objectives, reaction windows, pauses, cooldowns and conversations."""
    match change:
        case ObjectiveChanged() | ObjectiveAdded():
            _apply_objective(world, change)
        case ReactionChanged():
            world.pending_reactions = change.pending
        case TickPaused():
            world.paused_tick = change.paused
        case CooldownSet():
            world.attack_cooldowns.append(change.cooldown)
        case ConversationChanged():
            world.conversation = change.conversation
        case ConversationRecorded():
            world.conversation_records.append(change.record)
        case AvoidSet():
            world.avoiding[change.actor] = change.until_t
        case ConversationProseSet():
            world.conversation_records = [
                record.model_copy(update={"prose": change.prose}) if record.id == change.record_id else record
                for record in world.conversation_records
            ]
        case _:
            _apply_bookkeeping(world, change)


def _apply_objective(world: World, change: ObjectiveChanged | ObjectiveAdded) -> None:
    """Applies one objective status or addition."""
    if isinstance(change, ObjectiveAdded):
        world.objectives.setdefault(change.actor, []).append(change.state)
        return
    for objective in world.objectives.get(change.actor, []):
        if objective.objective_id == change.objective_id:
            objective.status, objective.resolved_by_event = (
                change.status,
                change.resolved_by_event,
            )


def _apply_bookkeeping(world: World, change: RunChange) -> None:
    """Applies run records: warnings, failed lock picks, radio, the event deck, search results and the clock.

    Setting the clock also drops attack cooldowns and Storyteller terms that have run out.
    """
    match change:
        case WarningRecorded():
            world.warnings.append(change.warning)
        case PickFailed():
            world.pick_failures.append(change.failure)
        case RadioUsed():
            world.radio_used = world.radio_used | {change.script_id}
        case RadioReceived():
            world.radio_log.append(change.entry)
        case SignalReceived():
            world.signal_log.append(change.entry)
        case DeckChanged():
            world.deck = change.deck
        case DirectorChanged():
            world.director = change.director
        case SearchMemoSet() | ChannelsSet() | ClockSet():
            _apply_transient(world, change)


def _apply_transient(world: World, change: SearchMemoSet | ChannelsSet | ClockSet) -> None:
    """Applies search records, viewed channels and advancing game time."""
    match change:
        case SearchMemoSet():
            memo = change.memo
            kept = [
                existing
                for existing in world.searched
                if (existing.searcher, existing.item) != (memo.searcher, memo.item)
            ]
            world.searched = [*kept, memo]
        case ChannelsSet():
            world.player_channels = change.channels
        case ClockSet():
            world.t, world.deadline_t = change.t, change.deadline_t
            world.attack_cooldowns = [cooldown for cooldown in world.attack_cooldowns if cooldown.until_t > change.t]
            world.director.terms = [term for term in world.director.terms if term.until_t > change.t]


def apply_mind_change(minds: Minds, change: StateChange) -> None:
    """Applies one change to the characters' minds: facts, claims, knowledge, beliefs, memories.

    `MemoryAdded` also forgets the memories it lists in `forget`, so a memory can be replaced.
    """
    match change:
        case FactAdded():
            minds.facts[change.fact.id] = change.fact
        case ClaimAdded():
            minds.claims[change.claim.id] = change.claim
        case KnowledgeAdded():
            minds.knowledge.setdefault(change.actor, []).append(change.entry)
        case RecordSeenAdded():
            minds.records_seen.setdefault(change.actor, []).append(change.seen)
        case BeliefSet():
            minds.beliefs.setdefault(change.actor, {})[change.belief.claim_id] = change.belief
        case AssertionAdded():
            minds.assertions.append(change.assertion)
            minds.told.setdefault(change.assertion.speaker, []).extend(change.told_entries)
        case MemoryAdded():
            kept = [memory for memory in minds.memories.get(change.actor, []) if memory.id not in change.forget]
            minds.memories[change.actor] = [*kept, change.memory]
        case _:
            _apply_social(minds, change)


def _apply_social(minds: Minds, change: StateChange) -> None:
    """Applies a change to relationships, NPC models of the player, belief salience or the told ledger.

    The told ledger lists which claims each speaker has told to whom; `ToldDropped` removes one entry.
    """
    match change:
        case RelationshipDelta() | RelationshipLabel():
            _apply_relationship(minds, change)
        case ProfileUpdated():
            minds.player_profiles[change.actor] = change.profile
        case BeliefSalience():
            minds.beliefs[change.actor][change.claim_id].salience = change.salience
        case SalienceSet():
            minds.salience[change.actor] = change.value
        case ToldDropped():
            minds.told[change.actor] = [
                entry
                for entry in minds.told.get(change.actor, [])
                if (entry.claim_id, entry.t) != (change.claim_id, change.t)
            ]


def _apply_relationship(minds: Minds, change: RelationshipDelta | RelationshipLabel) -> None:
    """Adds or removes a relationship label, or shifts one relationship dimension by a delta.

    Relationships are one-way (how `a` feels about `b`). Affinity is clamped to [-1, 1];
    trust and fear are clamped to [0, 1].
    """
    relationship = minds.relationships.setdefault(change.a, {}).setdefault(change.b, Relationship())
    if isinstance(change, RelationshipLabel):
        relationship.labels = (
            relationship.labels | {change.label} if change.present else relationship.labels - {change.label}
        )
        return
    lowest = -1.0 if change.dim == "affinity" else 0.0
    value = getattr(relationship, change.dim) + change.delta
    setattr(relationship, change.dim, min(1.0, max(lowest, value)))
