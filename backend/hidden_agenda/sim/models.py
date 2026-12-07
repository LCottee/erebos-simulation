"""Data models for the simulation: the true world state, events, state changes and the rule context (docs/02 §1).

`World` is the ground truth of the station (who is where, who holds what, which doors are
locked). It is never shown to NPC prompts or to the client during a run. An `Event` records one
thing that happened and carries the typed state changes it makes; the `StateChange` union lists
every kind of write, and `sim.apply` is the only code that applies them. `RuleContext` is the
read-only bundle passed to every rule. All game times (`t`, `*_t` fields) are integer minutes
since 00:00 on day 1.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from hidden_agenda.content_schemas.models import ContentBundle, FeedAnim, Tuning
from hidden_agenda.core.ids import (
    ActorId,
    CameraId,
    ContainerId,
    DoorId,
    EventId,
    HolderId,
    IdSet,
    ItemId,
    LocationId,
    SecretId,
    SpotId,
)
from hidden_agenda.core.models import (
    ActionParams,
    ActorStatus,
    Channel,
    Charge,
    CommandState,
    Commitment,
    ConversationRecord,
    DeckState,
    DirectorState,
    FlagValue,
    Intention,
    ItemProperty,
    ObjectiveState,
    PendingReaction,
    Proposal,
    Proposition,
    ProseLine,
    Skills,
    StationFlagName,
    SuspicionLevel,
    Traits,
)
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
from hidden_agenda.sim.rolls import Rolls


class AbilityState(BaseModel):
    """One ability from an actor's ability card (docs/04 §4).

    `uses_left` is None for unlimited use. Reveal powers start with `unlocked` False and unlock
    when the holder confesses. `ready_t` is when a cooldown ability can be used again.
    """

    ability_id: str
    uses_left: int | None = None
    unlocked: bool = True
    ready_t: int | None = None


class PrivateFactInput(BaseModel):
    """One actor's private fact to add during rule execution."""

    actor_id: ActorId
    prop: Proposition
    unreliable: bool = False


class SpokenClaimInput(BaseModel):
    """One speaker's claims and listeners for rule execution."""

    speaker: str
    props: list[Proposition]
    listeners: list[str]
    text: str | None


class Activity(BaseModel):
    """An action that takes several ticks, in progress; its effects apply at `ends_t`.

    `action_id` is the id of the proposal that started it, and `source` says which part of the
    game proposed it (the player, NPC planning, a reactive rule, a routine, a script or the Storyteller).
    """

    action_id: str
    action_def_id: str
    params: ActionParams
    started_t: int
    ends_t: int
    intent_id: str | None = None
    source: Literal["player", "strategic", "reactive", "routine", "script", "storyteller"] = "script"


class Actor(BaseModel):
    """A person on the station: an NPC or the player.

    `controller` says who proposes its actions (human player, language model or script); rules
    treat all three alike. `seat_order` breaks ties in turn order. `access` holds door access tags
    such as `science` or `security`. `held_by` is who restrained or detained it. The `exposure_*`
    fields are only used by the anomalous-sample scenario.
    """

    id: ActorId
    name: str
    controller: Literal["human", "llm", "script"]
    seat_order: int
    location: LocationId
    spot: SpotId | None = None
    status: ActorStatus = "free"
    status_until_t: int | None = None
    held_by: ActorId | None = None
    status_before_incapacitated: ActorStatus | None = None
    status_before_incapacitated_until_t: int | None = None
    held_by_before_incapacitated: ActorId | None = None
    critical_since_t: int | None = None
    impaired_until_t: int | None = None
    access: IdSet = set()
    item_limit: int = 3
    activity: Activity | None = None
    traits: Traits
    skills: Skills = Skills()
    stress: float = 0.0
    abilities: list[AbilityState] = []
    suspicion: SuspicionLevel = "clear"
    exposure_level: int = 0
    exposure_minutes: int = 0
    outside_since_t: int | None = None
    escaped: bool = False


class Door(BaseModel):
    """A door between two adjacent locations `a` and `b`.

    `locked` is the door's own lock; whether it is really locked right now also depends on
    lockdown, lock picks and brownouts (see `derived.door_locked_for`). `logged` doors write a log
    line when someone passes, `fail_safe` doors unlock during a brownout, `restricted` doors only
    open with their access tag, and `cell` marks the isolation cell door.
    """

    id: DoorId
    a: LocationId
    b: LocationId
    locked: bool = False
    required_access: str | None = None
    logged: bool = False
    fail_safe: bool = False
    restricted: bool = False
    cell: bool = False
    picked_by: ActorId | None = None
    picked_until_t: int | None = None


class Camera(BaseModel):
    """One security camera covering one location. `online` is switched at a terminal; `broken` needs a repair."""

    id: CameraId
    location: LocationId
    label: str
    online: bool = True
    broken: bool = False


class Container(BaseModel):
    """A place in a room where an item can be stored or hidden, such as a locker or freezer.

    `required_access` is the access tag needed to open it; None means anyone in the room can.
    """

    id: ContainerId
    location: LocationId
    required_access: str | None = None


class Location(BaseModel):
    """A room or outdoor area; locations and their `adjacent` lists form the map actors move on.

    `spots` are standing positions for camera feeds and scenes. `audio_pickup` means a built-in
    microphone the player can listen to. `boarding` marks where the relief aircraft is boarded.
    """

    id: LocationId
    name: str
    adjacent: list[LocationId]
    spots: list[SpotId] = []
    camera: CameraId | None = None
    audio_pickup: bool = False
    outdoor: bool = False
    has_terminal: bool = False
    boarding: bool = False


class Item(BaseModel):
    """A physical object, including evidence and bodies.

    `holder` (an actor, container or location id) is the only record of where it is.
    `concealment` runs from 0 (in plain sight) to 3 (well hidden) and is what searches roll
    against. Destroyed items stay in the world so the debrief can show them.
    """

    id: ItemId
    kind: str
    name: str
    holder: HolderId
    concealment: int = 0
    properties: list[ItemProperty] = []
    tags: IdSet = set()
    destroyed: bool = False


class LogRecord(BaseModel):
    """One line in a station system log (doors, cameras, terminals, radio, alarms, environment).

    `prop` is what the line states and `text_key` picks its display template. `forged` lines were
    written by someone faking the log, so what they state may be false. `erased` lines are hidden
    from players and NPCs but kept for the debrief.
    """

    id: str
    t: int
    source: Literal["door", "camera", "terminal", "radio", "alarm", "environment"]
    prop: Proposition
    text_key: str
    forged: bool = False
    erased: bool = False


class RecordedFeedCue(BaseModel):
    """The visible animation state captured by a camera at one event."""

    actor_id: ActorId
    spot: SpotId | None = None
    anim: FeedAnim
    carry_desc: str | None = None


class RecordingEntry(BaseModel):
    """One event a camera captured, with the ids of the public facts it shows."""

    camera: CameraId
    t: int
    event_id: EventId
    audio: bool = False
    facts: list[str] = []
    cues: list[RecordedFeedCue] = []


class ErasedWindow(BaseModel):
    """A stretch of one camera's footage that someone erased; recordings in [t_from, t_to) no longer play back.

    `logged` is True when the erasure also wrote a terminal log line (anyone without admin rights).
    """

    camera: CameraId
    t_from: int
    t_to: int
    by: ActorId
    logged: bool


class StationFlags(BaseModel):
    """Station-wide switches such as lockdown, power state and radio, set by actions and event-deck cards."""

    lockdown: bool = False
    lockdown_until_t: int | None = None
    martial_law: bool = False
    radio_up: bool = True
    power: Literal["normal", "brownout"] = "normal"
    power_restore_t: int | None = None
    brownout_cameras: list[CameraId] = []
    outdoor_visibility: Literal["good", "low"] = "good"
    project_leaked: bool = False
    meeting_cooldown_until: int | None = None
    alarm_cooldown_until: int | None = None


class SecretState(BaseModel):
    """One secret dealt to one actor this run; the secret's text lives in content.

    `self_aware` is False when the holder does not know it (e.g. an unaware synthetic crew member).
    `cover` is the holder's prepared cover story. `about` is another actor the secret concerns, if any.
    """

    id: SecretId
    holder: ActorId
    self_aware: bool = True
    cover: list[Proposition] = []
    about: ActorId | None = None


class AttackCooldown(BaseModel):
    """Bars an attacker from attacking the same target again until `until_t`, after a failed or pleaded attack."""

    attacker: ActorId
    target: ActorId
    until_t: int


class PlayerWarning(BaseModel):
    """A record that the player saw or heard `attacker` make a threat, an accusation or an attack.

    The `player_warned` check reads these: an NPC may only attack the player after such a
    warning (docs/04 §16, Storyteller rule S6).
    """

    attacker: ActorId
    t: int
    kind: Literal["threat", "accusation", "attack"]


class PickFailure(BaseModel):
    """A failed lock-pick attempt; the `no_pick_retry` check reads it to make the actor wait before retrying."""

    actor: ActorId
    door: DoorId
    t: int


class PausedTick(BaseModel):
    """A tick paused part-way to wait for the player, either to react to an attack or to take a meeting turn.

    `awaiting` says which meeting choice is needed. `band` is the index of the resolution band
    being resolved (see `tick.BANDS`), and `remaining` holds the proposals still to resolve, in order.
    """

    reason: Literal["reaction", "meeting_turn"]
    awaiting: Literal["nominate", "vote", "address"] | None = None
    band: int
    remaining: list[Proposal]
    tick_id: str | None = None


class Leverage(BaseModel):
    """Proof that `holder` has of `about`'s secret, usable for blackmail or exposure.

    `proof_ids` are the items or log records that prove it; `spent` is set once it is used.
    """

    id: str
    holder: ActorId
    about: ActorId
    secret_id: SecretId
    proof_ids: list[str]
    spent: bool = False


class Favour(BaseModel):
    """A favour owed: the debtor owes the creditor one, until it is spent."""

    id: str
    creditor: ActorId
    debtor: ActorId
    spent: bool = False


class Order(BaseModel):
    """An instruction from the commander to one actor; obeying it is the target's choice."""

    id: str
    issuer: ActorId
    target: ActorId
    text: str
    t: int


class Message(BaseModel):
    """A message sent between station terminals.

    `shown_sender` differs from `sender` when the sender spoofed it. `claims` are ids of the claims
    the message makes.
    """

    id: str
    t: int
    sender: ActorId
    shown_sender: ActorId
    recipient: ActorId
    text: str
    claims: list[str] = []
    read: bool = False


class PlayerChannels(BaseModel):
    """The camera feeds the player is watching and the rooms they are listening to right now."""

    cameras: list[CameraId] = []
    audio: list[LocationId] = []


class SearchMemo(BaseModel):
    """The remembered result of one actor searching for one item.

    The roll is made once per searcher and item; a new roll is only allowed after the item's
    holder or concealment changes.
    """

    searcher: ActorId
    item: ItemId
    concealment: int
    holder: HolderId
    found: bool


class TranscriptLine(BaseModel):
    """One line of the player's current conversation.

    `taken_as` is a short readable summary of how the line was interpreted (e.g. "accused Hale").
    """

    t: int
    speaker: ActorId
    text: str
    taken_as: list[str] = []


class OpenConversation(BaseModel):
    """The player's current conversation with one NPC (docs/03 §6).

    `patience` runs from 0 to 1 and the NPC ends the conversation at 0. `topics_asked` counts how
    often the player pressed each topic. `disclosure` is the rules' decision this turn on how the
    NPC handles each of its secrets: conceal, give the cover story, evade or reveal.
    """

    id: str
    partner: ActorId
    channel: Literal["in_person", "intercom", "radio"]
    started_t: int
    transcript: list[TranscriptLine] = []
    patience: float
    topics_asked: dict[str, int] = {}
    disclosure: dict[SecretId, Literal["conceal", "cover", "evade", "reveal"]] = {}


class Nomination(BaseModel):
    """One nomination at a meeting: who accused whom of what, the evidence shown and the votes (docs/04 §7.2).

    `successor` is only set for a `no_confidence` charge. `overrides` holds votes NPCs decided with
    a language-model call instead of the vote formula.
    """

    nominator: ActorId
    nominee: ActorId
    charge: Charge
    successor: ActorId | None = None
    evidence_event_ids: list[EventId] = []
    votes_yes: list[ActorId] = []
    votes_no: list[ActorId] = []
    overrides: dict[ActorId, bool] = {}
    voted_t: int | None = None
    passed: bool = False


class Meeting(BaseModel):
    """A station meeting and how far it has progressed (docs/04 §7.2).

    `intercom` lists attendees who joined remotely because their route was locked. `nominated_by`
    and `nominated` track who has nominated and been nominated. `passed` holds every nomination
    heard so far, each with its own `passed` flag; `round_done` lists who has had a floor turn
    this round.
    """

    id: str
    kind: Literal["briefing", "called", "boarding"]
    caller: ActorId | None
    location: LocationId
    opens_t: int
    closes_by_t: int | None = None
    phase: Literal["assembling", "open", "nomination", "voting", "resolved", "ended"]
    intercom: IdSet = set()
    nominated_by: IdSet = set()
    nominated: IdSet = set()
    current: Nomination | None = None
    passed: list[Nomination] = []
    passes_without_nomination: int = 0
    round_done: IdSet = set()
    round_nominated: bool = False
    resolution: str | None = None


class RadioEntry(BaseModel):
    """One radio transmission from outside the station."""

    t: int
    party: Literal["hq", "aircraft"]
    text: str


class SignalEntry(BaseModel):
    """One outside signal transmission and who could hear it."""

    t: int
    text: str
    frequency_label: str
    heard_by: list[ActorId]


class World(BaseModel):
    """The whole true state of the station: people, places, items, logs, command and the run's schedule.

    Never passed to NPC prompt builders, which only see each NPC's own knowledge.
    """

    t: int
    deadline_t: int
    actors: dict[ActorId, Actor]
    locations: dict[LocationId, Location]
    doors: dict[DoorId, Door]
    cameras: dict[CameraId, Camera]
    containers: dict[ContainerId, Container]
    items: dict[ItemId, Item]
    logs: list[LogRecord] = []
    recordings: list[RecordingEntry] = []
    erased: list[ErasedWindow] = []
    command: CommandState
    flags: StationFlags = StationFlags()
    manifest: list[ActorId] = []
    secrets: dict[SecretId, SecretState] = {}
    exposed_secrets: IdSet = set()
    leverage: dict[str, Leverage] = {}
    favours: dict[str, Favour] = {}
    commitments: dict[str, Commitment] = {}
    intentions: dict[ActorId, Intention] = {}
    orders: list[Order] = []
    messages: list[Message] = []
    meeting: Meeting | None = None
    past_meetings: list[Meeting] = []
    objectives: dict[ActorId, list[ObjectiveState]] = {}
    pending_reactions: list[PendingReaction] = []
    paused_tick: PausedTick | None = None
    attack_cooldowns: list[AttackCooldown] = []
    warnings: list[PlayerWarning] = []
    pick_failures: list[PickFailure] = []
    radio_used: IdSet = set()
    radio_log: list[RadioEntry] = []
    signal_log: list[SignalEntry] = []
    deck: DeckState = DeckState()
    director: DirectorState = DirectorState()
    conversation: OpenConversation | None = None
    conversation_records: list[ConversationRecord] = []
    avoiding: dict[ActorId, int] = {}
    searched: list[SearchMemo] = []
    player_channels: PlayerChannels = PlayerChannels()


class RunState(BaseModel):
    """The whole changeable state of a run: the true world plus every character's mind."""

    world: World
    minds: Minds


class ActorMoved(BaseModel):
    """Moves an actor to a location and standing spot; also starts or clears its outdoor timer."""

    kind: Literal["actor_moved"] = "actor_moved"
    actor: ActorId
    location: LocationId
    spot: SpotId | None = None


class ActorStatusChanged(BaseModel):
    """Sets an actor's status, when a timed status ends, and who is holding it (who restrained or detained it)."""

    kind: Literal["actor_status"] = "actor_status"
    actor: ActorId
    status: ActorStatus
    until_t: int | None = None
    by: ActorId | None = None


class ActorEscaped(BaseModel):
    """Records that the actor has escaped detention (possible only once per run)."""

    kind: Literal["actor_escaped"] = "actor_escaped"
    actor: ActorId


class ActorImpaired(BaseModel):
    """Sets when an actor's impairment ends (None to clear it)."""

    kind: Literal["actor_impaired"] = "actor_impaired"
    actor: ActorId
    until_t: int | None


class ActorActivity(BaseModel):
    """Starts or clears an actor's multi-tick activity."""

    kind: Literal["actor_activity"] = "actor_activity"
    actor: ActorId
    activity: Activity | None


class ActorAccess(BaseModel):
    """Grants or revokes one access tag."""

    kind: Literal["actor_access"] = "actor_access"
    actor: ActorId
    tag: str
    granted: bool


class ActorSuspicion(BaseModel):
    """Sets an actor's official suspicion level (clear, suspect or guilty)."""

    kind: Literal["actor_suspicion"] = "actor_suspicion"
    actor: ActorId
    level: SuspicionLevel


class ActorStress(BaseModel):
    """Sets an actor's stress level (0 to 1)."""

    kind: Literal["actor_stress"] = "actor_stress"
    actor: ActorId
    stress: float


class ActorExposure(BaseModel):
    """Sets an actor's exposure to the anomalous sample and the personality traits it has shifted."""

    kind: Literal["actor_exposure"] = "actor_exposure"
    actor: ActorId
    level: int
    minutes: int
    traits: Traits


class AbilityUsed(BaseModel):
    """Spends one use of an ability with limited uses."""

    kind: Literal["ability_used"] = "ability_used"
    actor: ActorId
    ability_id: str


class AbilityUnlocked(BaseModel):
    """Unlocks a reveal power (an ability that becomes usable after its holder confesses)."""

    kind: Literal["ability_unlocked"] = "ability_unlocked"
    actor: ActorId
    ability_id: str


class AbilityGranted(BaseModel):
    """Gives an actor a new ability."""

    kind: Literal["ability_granted"] = "ability_granted"
    actor: ActorId
    ability: AbilityState


class AbilityStateSet(BaseModel):
    """Sets an ability's remaining uses and the time its cooldown ends."""

    kind: Literal["ability_state_set"] = "ability_state_set"
    actor: ActorId
    ability_id: str
    uses_left: int | None
    ready_t: int | None


class ItemCreated(BaseModel):
    """Creates a new item in the world."""

    kind: Literal["item_created"] = "item_created"
    item: Item


class ItemMoved(BaseModel):
    """Moves an item to a new holder and sets how well it is hidden."""

    kind: Literal["item_moved"] = "item_moved"
    item: ItemId
    holder: HolderId
    concealment: int


class ItemPropertyAdded(BaseModel):
    """Adds a physical trace (such as a bloodstain or fingerprints) to an item."""

    kind: Literal["item_property_added"] = "item_property_added"
    item: ItemId
    property: ItemProperty


class ItemDestroyed(BaseModel):
    """Destroys an item; it stays in the world, flagged as destroyed."""

    kind: Literal["item_destroyed"] = "item_destroyed"
    item: ItemId


class DoorLocked(BaseModel):
    """Locks or unlocks a door's own lock."""

    kind: Literal["door_locked"] = "door_locked"
    door: DoorId
    locked: bool


class DoorPicked(BaseModel):
    """Holds a door open until `until_t` after a successful lock pick; None values close it again."""

    kind: Literal["door_picked"] = "door_picked"
    door: DoorId
    by: ActorId | None
    until_t: int | None


class CameraOnline(BaseModel):
    """Switches a camera on or off."""

    kind: Literal["camera_online"] = "camera_online"
    camera: CameraId
    online: bool


class CameraBroken(BaseModel):
    """Breaks or repairs a camera."""

    kind: Literal["camera_broken"] = "camera_broken"
    camera: CameraId
    broken: bool


class RecordingAdded(BaseModel):
    """Stores an event a camera captured."""

    kind: Literal["recording_added"] = "recording_added"
    entry: RecordingEntry


class FootageErased(BaseModel):
    """Records a stretch of camera footage that someone erased."""

    kind: Literal["footage_erased"] = "footage_erased"
    window: ErasedWindow


class LogAppended(BaseModel):
    """Adds a line to a station system log."""

    kind: Literal["log_appended"] = "log_appended"
    record: LogRecord


class LogErased(BaseModel):
    """Erases a line from a station system log (it stays in truth for the debrief)."""

    kind: Literal["log_erased"] = "log_erased"
    record_id: str


class MessageRead(BaseModel):
    """Flags a terminal message as read."""

    kind: Literal["message_read"] = "message_read"
    message_id: str


class FlagSet(BaseModel):
    """Sets one station-wide flag."""

    kind: Literal["flag_set"] = "flag_set"
    flag: StationFlagName
    value: FlagValue


class CommandChanged(BaseModel):
    """Replaces the chain-of-command state (commander, backed successor, used powers)."""

    kind: Literal["command_changed"] = "command_changed"
    command: CommandState


class ManifestChanged(BaseModel):
    """Gives an actor a seat on the relief aircraft's manifest, or removes it."""

    kind: Literal["manifest_changed"] = "manifest_changed"
    actor: ActorId
    seated: bool


class SecretExposed(BaseModel):
    """Records that a secret is now known to the whole station."""

    kind: Literal["secret_exposed"] = "secret_exposed"
    secret_id: SecretId


class SecretAssigned(BaseModel):
    """Deals a secret to an actor, or replaces a dealt secret's state."""

    kind: Literal["secret_assigned"] = "secret_assigned"
    secret: SecretState


class LeverageChanged(BaseModel):
    """Adds or replaces a piece of leverage (proof of someone's secret)."""

    kind: Literal["leverage_changed"] = "leverage_changed"
    leverage: Leverage


class FavourChanged(BaseModel):
    """Adds or replaces a favour owed between two actors."""

    kind: Literal["favour_changed"] = "favour_changed"
    favour: Favour


class CommitmentChanged(BaseModel):
    """Adds or replaces a commitment (a promise, deal, threat or demand)."""

    kind: Literal["commitment_changed"] = "commitment_changed"
    commitment: Commitment


class IntentionSet(BaseModel):
    """Sets an actor's private one-sentence plan, or drops it when `intention` is None."""

    kind: Literal["intention_set"] = "intention_set"
    actor: ActorId
    intention: Intention | None


class OrderIssued(BaseModel):
    """Records an order the commander gave."""

    kind: Literal["order_issued"] = "order_issued"
    order: Order


class MessageSent(BaseModel):
    """Sends a terminal message."""

    kind: Literal["message_sent"] = "message_sent"
    message: Message


class MeetingChanged(BaseModel):
    """Replaces the current meeting's state, or clears it when `meeting` is None."""

    kind: Literal["meeting_changed"] = "meeting_changed"
    meeting: Meeting | None


class MeetingArchived(BaseModel):
    """Moves a finished meeting into the meeting history, so objectives can still check its votes."""

    kind: Literal["meeting_archived"] = "meeting_archived"
    meeting: Meeting


class ObjectiveChanged(BaseModel):
    """Sets an objective's status (open, succeeded or failed) and the event that decided it."""

    kind: Literal["objective_changed"] = "objective_changed"
    actor: ActorId
    objective_id: str
    status: Literal["open", "succeeded", "failed"]
    resolved_by_event: EventId | None


class ObjectiveAdded(BaseModel):
    """Gives an actor a new objective."""

    kind: Literal["objective_added"] = "objective_added"
    actor: ActorId
    state: ObjectiveState


class ReactionChanged(BaseModel):
    """Replaces the list of attacks on the player waiting for the player's reaction."""

    kind: Literal["reaction_changed"] = "reaction_changed"
    pending: list[PendingReaction]


class TickPaused(BaseModel):
    """Pauses the current tick to wait for the player, or resumes it when `paused` is None."""

    kind: Literal["tick_paused"] = "tick_paused"
    paused: PausedTick | None


class CooldownSet(BaseModel):
    """Bars an attacker from retrying an attack on the same target for a while."""

    kind: Literal["cooldown_set"] = "cooldown_set"
    cooldown: AttackCooldown


class WarningRecorded(BaseModel):
    """Records that the player perceived a threat, accusation or attack."""

    kind: Literal["warning_recorded"] = "warning_recorded"
    warning: PlayerWarning


class PickFailed(BaseModel):
    """Records a failed lock-pick attempt."""

    kind: Literal["pick_failed"] = "pick_failed"
    failure: PickFailure


class RadioUsed(BaseModel):
    """Records that a scripted radio reply has been used, so it is not played again (P-16)."""

    kind: Literal["radio_used"] = "radio_used"
    script_id: str


class DeckChanged(BaseModel):
    """Replaces the event deck's state (which Storyteller cards are drawn, queued or fired)."""

    kind: Literal["deck_changed"] = "deck_changed"
    deck: DeckState


class DirectorChanged(BaseModel):
    """Replaces the Storyteller's saved state."""

    kind: Literal["director_changed"] = "director_changed"
    director: DirectorState


class ConversationChanged(BaseModel):
    """Replaces the player's open conversation."""

    kind: Literal["conversation_changed"] = "conversation_changed"
    conversation: OpenConversation | None


class ConversationRecorded(BaseModel):
    """Stores the record of a conversation between two NPCs."""

    kind: Literal["conversation_recorded"] = "conversation_recorded"
    record: ConversationRecord


class AvoidSet(BaseModel):
    """Makes an NPC refuse to talk to the player until `until_t`, after its patience ran out (docs/03 §6.1)."""

    kind: Literal["avoid_set"] = "avoid_set"
    actor: ActorId
    until_t: int


class RadioReceived(BaseModel):
    """Adds a received transmission to the radio log."""

    kind: Literal["radio_received"] = "radio_received"
    entry: RadioEntry


class SignalReceived(BaseModel):
    """Adds a received signal transmission to the signal log."""

    kind: Literal["signal_received"] = "signal_received"
    entry: SignalEntry


class ConversationProseSet(BaseModel):
    """Stores the dialogue text for an NPC-to-NPC conversation, generated only when someone needs to read it."""

    kind: Literal["conversation_prose"] = "conversation_prose"
    record_id: str
    prose: list[ProseLine]


class SearchMemoSet(BaseModel):
    """Stores the result of a search roll, replacing any earlier one for the same searcher and item."""

    kind: Literal["search_memo"] = "search_memo"
    memo: SearchMemo


class ChannelsSet(BaseModel):
    """Replaces the set of camera feeds and audio the player is monitoring."""

    kind: Literal["channels_set"] = "channels_set"
    channels: PlayerChannels


class ClockSet(BaseModel):
    """Sets the current game time and the deadline."""

    kind: Literal["clock_set"] = "clock_set"
    t: int
    deadline_t: int


StateChange = Annotated[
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
    | ItemCreated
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
    | FlagSet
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
    | ObjectiveChanged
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
    | FactAdded
    | ClaimAdded
    | KnowledgeAdded
    | RecordSeenAdded
    | BeliefSet
    | AssertionAdded
    | MemoryAdded
    | RelationshipDelta
    | RelationshipLabel
    | ProfileUpdated
    | BeliefSalience
    | SalienceSet
    | ToldDropped,
    Field(discriminator="kind"),
]


class Perception(BaseModel):
    """One actor who perceived an event, and through which channel (sight, audio, camera feed, ...)."""

    actor: ActorId
    channel: Channel


class Event(BaseModel):
    """One thing that happened in the run, with every state change it makes (docs/02 §1.4).

    `causes` lists the ids of the events that led to it and `intent_id` the private intention the
    actor held at the time, so the debrief can explain why it happened. `utility_breakdown` holds
    the scoring terms behind a formula decision such as a meeting vote.
    """

    id: EventId
    t: int
    type: str
    actor: ActorId | None = None
    targets: list[str] = []
    location: LocationId | None = None
    outcome: Literal["success", "failure", "partial", "interrupted"] = "success"
    causes: list[EventId] = []
    intent_id: str | None = None
    rationale: str | None = None
    utility_breakdown: dict[str, float] | None = None
    text: str | None = None
    changes: list[StateChange] = []
    perceived_by: list[Perception] = []


class ValidationResult(BaseModel):
    """Whether a proposed action is allowed right now, and if not, the reason."""

    ok: bool
    reason: str | None = None


class RuleContext(BaseModel):
    """Everything a rule may read: the world, the minds, content definitions, tuning numbers and the random streams.

    Frozen so rules cannot replace its parts; rules change state only by returning events.
    """

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    world: World
    minds: Minds
    content: ContentBundle
    tuning: Tuning
    rolls: Rolls
