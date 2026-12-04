"""Data models shared across packages, including both sides of the epistemic firewall (docs/02 §1.1, docs/09 §1).

The epistemic firewall keeps the true world state away from NPC cognition: the agent code may only
see what a character could know. Types that both sides need, such as propositions, condition trees,
proposals and each actor's `KnownWorld`, live here so neither side has to import the other. This
module imports nothing from the rest of the package.
"""

from typing import Annotated, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from hidden_agenda.core.ids import (
    ActorId,
    CameraId,
    ClaimId,
    ContainerId,
    DoorId,
    EventId,
    FactId,
    HolderId,
    IdSet,
    IncidentId,
    ItemId,
    LocationId,
    ObjectiveId,
    SecretId,
)

ActorStatus = Literal[
    "free", "restrained", "incapacitated", "critical", "detained", "dead", "departed"
]
SuspicionLevel = Literal["clear", "suspect", "guilty"]
Channel = Literal["sight", "audio", "feed", "log", "trace", "told", "station_audio"]
Charge = Literal["suspect", "guilty", "clear", "no_confidence", "strike_seat"]
StationFlagName = Literal[
    "lockdown",
    "lockdown_until_t",
    "martial_law",
    "radio_up",
    "power",
    "power_restore_t",
    "brownout_cameras",
    "outdoor_visibility",
    "project_leaked",
    "meeting_cooldown_until",
    "alarm_cooldown_until",
]
FlagValue = bool | int | str | list[str] | None
EntityRef = Annotated[str, StringConstraints(max_length=40)]
DemandKind = Literal[
    "give_item",
    "back_successor",
    "vote",
    "stay_silent",
    "grant_access",
    "open_door",
    "be_at",
    "assign_seat",
    "strike_seat",
    "nominate",
]


class Traits(BaseModel):
    """A character's personality values, each from 0 to 1. Each one is read by at least one rule (docs/02 §1.2)."""

    caution: float
    ambition: float
    empathy: float
    loyalty: float
    credulity: float
    perceptiveness: float
    assertiveness: float
    volatility: float
    vindictiveness: float
    honesty: float


class Skills(BaseModel):
    """A character's skill levels, each from 0 (untrained) to 3."""

    medical: int = 0
    technical: int = 0
    persuasion: int = 0
    stealth: int = 0
    science: int = 0
    combat: int = 0


class ItemProperty(BaseModel):
    """A physical trace on an item, as a key and value, such as a bloodstain or whose keycard it is."""

    model_config = ConfigDict(frozen=True)

    key: str
    value: str


class Proposition(BaseModel):
    """One structured statement, such as "Reyes was in the cold store from 01:30 to 02:30" (docs/02 §2.1).

    The predicate comes from the closed vocabulary in `predicates.yaml` (`was_at`, `took`,
    `is_culprit_of`...), which makes statements machine-comparable. Facts (what really happened) and
    claims (what someone says or concludes) both carry one. `t_from` and `t_to` are game minutes; a
    missing bound means "any time".
    """

    model_config = ConfigDict(frozen=True)

    subject: str
    predicate: str
    object: str | None = None
    t_from: int | None = None
    t_to: int | None = None
    negated: bool = False


class PropositionPattern(BaseModel):
    """A proposition used as a search pattern: omitted fields match anything (docs/04 §15).

    Subject and object may be tokens such as `self` or `$name`, or `?variables` in inference rules.
    `min_confidence` is used only when matching beliefs.
    """

    model_config = ConfigDict(extra="forbid")

    subject: str | None = None
    predicate: str
    object: str | None = None
    t_from: int | None = None
    t_to: int | None = None
    negated: bool = False
    min_confidence: float | None = None


# The docstring is sent to the LLM as part of the output JSON Schema.
class PropositionRef(BaseModel):
    """A proposition as an LLM writes it, with a time-slot name instead of minutes."""

    model_config = ConfigDict(extra="forbid")

    subject: EntityRef
    predicate: EntityRef
    object: EntityRef | None = None
    when: EntityRef | None = None
    negated: bool = False


# The docstring is sent to the LLM as part of the output JSON Schema.
class DemandRef(BaseModel):
    """The compact form of a demand inside LLM output (docs/03 §4.3)."""

    model_config = ConfigDict(extra="forbid")

    kind: DemandKind
    target: EntityRef | None = None
    item: EntityRef | None = None
    secret: EntityRef | None = None
    access_tag: EntityRef | None = None
    vote_yes: bool | None = None
    charge: Charge | None = None


# The docstring is sent to the LLM as part of the output JSON Schema.
class TurnDecision(BaseModel):
    """One thing an NPC committed to in a conversation turn (docs/03 §6.2)."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal[
        "accept_request",
        "refuse_request",
        "counter_offer",
        "make_promise",
        "assert_claim",
        "reveal_secret",
        "lie",
        "ask_back",
        "threaten",
    ]
    prop: PropositionRef | None = None
    demand: DemandRef | None = None
    request_index: int | None = None


class Demand(BaseModel):
    """A demand one character makes of another, from a fixed list of kinds (docs/04 §6).

    Only the fields the kind needs are set. `by_t` is the deadline in game minutes.
    """

    model_config = ConfigDict(extra="forbid")

    kind: DemandKind
    target: ActorId | None = None
    item: ItemId | None = None
    location: LocationId | None = None
    door: DoorId | None = None
    access_tag: str | None = None
    secret: SecretId | None = None
    vote_yes: bool | None = None
    charge: Charge | None = None
    by_t: int | None = None


class PublicLine(BaseModel):
    """One step of a conversation between NPCs as a listener hears it (docs/03 §7).

    It carries what was said, never whether it was sincere or what the speaker privately decided.
    """

    model_config = ConfigDict(extra="forbid")

    speaker: ActorId
    act: Literal[
        "share", "ask", "answer", "evade", "request", "offer", "threaten", "accept", "refuse"
    ]
    prop: Proposition | None = None
    demand: Demand | None = None


class ExchangePlan(BaseModel):
    """A conversation between NPCs, already worked out, attached to the `converse` action's proposal.

    The action's executor turns it into events: each speaker's goal and the lines in order.
    """

    model_config = ConfigDict(extra="forbid")

    goals: dict[ActorId, str] = {}
    lines: list[PublicLine] = []


class ProseLine(BaseModel):
    """One line of conversation rendered as prose.

    Prose is written only when someone can hear it (the player, or a recording) or for the debrief.
    """

    model_config = ConfigDict(extra="forbid")

    speaker: ActorId
    text: str = Field(max_length=240)


class ActionParams(BaseModel):
    """The parameter values of one action, such as its target, item or location (docs/04 §5.0).

    The action definition says which fields the action uses; the rest stay empty.
    """

    model_config = ConfigDict(extra="forbid")

    target: ActorId | None = None
    item: ItemId | None = None
    location: LocationId | None = None
    container: ContainerId | None = None
    door: DoorId | None = None
    cameras: list[CameraId] = []
    secret: SecretId | None = None
    leverage: str | None = None
    demand: Demand | None = None
    charge: Charge | None = None
    vote_yes: bool | None = None
    record: str | None = None
    successor: ActorId | None = None
    ability_id: str | None = None
    choice: str | None = None
    minutes: int | None = None
    t_from: int | None = None
    t_to: int | None = None
    text: str | None = None
    claims: list[Proposition] = []
    exchange: ExchangePlan | None = None
    relent: bool | None = None


class ActionOption(BaseModel):
    """One legal way to take an action, with its parameters filled in, as offered to an actor.

    `success` and `risk` are probabilities, `advances` names the kinds of objective test it can help
    with (such as `at` or `believes`), `entities` lists the ids it involves, and `def_id` is the action
    definition it comes from.
    """

    option_id: str
    def_id: str
    params: ActionParams
    label: str
    success: float
    risk: float
    advances: list[str]
    entities: list[str]
    targets_player: bool


class Proposal(BaseModel):
    """An action an actor wants to take. The rules validate it before anything happens.

    `intent_id` is the actor's private intention at the time, `rationale` its stated reason, and `source`
    which part of the game produced the proposal.
    """

    id: str | None = None
    actor: ActorId
    def_id: str
    params: ActionParams
    intent_id: str | None
    rationale: str | None
    causes: list[EventId]
    source: Literal["player", "strategic", "reactive", "routine", "script", "storyteller"]


class Intention(BaseModel):
    """An actor's private plan in one sentence, shown back to it on later turns (docs/04 §14).

    It is never executed: actions come only from the legal options. It expires at `expires_t`.
    """

    id: str
    actor: ActorId
    text: str = Field(max_length=200)
    targets: list[str] = Field(max_length=3)
    t: int
    expires_t: int


class PredicateNode(BaseModel):
    """One test in a condition tree, such as "the actor holds the item" (docs/04 §15).

    `pred` names the test and decides which of the other fields it reads. Entity fields hold tokens
    (`self`, `player`, `$name`) or literal ids. `in` lists accepted values for status-like tests.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    pred: Literal[
        "at",
        "holds",
        "status",
        "alive",
        "departed_with",
        "commander_is",
        "backed_successor_is",
        "on_manifest",
        "suspicion",
        "has_access",
        "flag",
        "door_locked",
        "destroyed",
        "believes",
        "knows",
        "told",
        "asserted_publicly",
        "rel",
        "voted",
        "nominated",
        "commitment_status",
        "secret_exposed",
        "time",
        "event_count",
        "npc_approached_player",
    ]
    type: str | None = None
    at_least: int | None = None
    actor: str | None = None
    target: str | None = None
    item: str | None = None
    location: str | None = None
    secret: str | None = None
    flag: StationFlagName | None = None
    prop: PropositionPattern | None = None
    who: Literal["actor", "majority", "all"] | None = None
    dim: Literal["trust", "affinity", "fear"] | None = None
    door: str | None = None
    charge: Charge | None = None
    vote_yes: bool | None = None
    commitment: str | None = None
    op: Literal["==", "!=", ">=", "<=", ">", "<"] | None = None
    value: float | int | str | bool | None = None
    in_: list[str] | None = Field(default=None, alias="in")
    negated: bool = False


class AllNode(BaseModel):
    """A condition that holds when every child condition holds."""

    model_config = ConfigDict(extra="forbid")

    all: list["ConditionNode"]


class AnyNode(BaseModel):
    """A condition that holds when at least one child condition holds."""

    model_config = ConfigDict(extra="forbid")

    any: list["ConditionNode"]


class NotNode(BaseModel):
    """A condition that holds when its child condition does not."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    not_: "ConditionNode" = Field(alias="not")


class CountNode(BaseModel):
    """A condition that holds when at least `at_least` of its children hold."""

    model_config = ConfigDict(extra="forbid")

    count: list["ConditionNode"]
    at_least: int


ConditionNode = PredicateNode | AllNode | AnyNode | NotNode | CountNode


class BeliefSummary(BaseModel):
    """A belief as condition evaluation sees it: the proposition believed and the confidence (0..1)."""

    prop: Proposition
    confidence: float


class ToldSummary(BaseModel):
    """One entry of an actor's told ledger (what it told whom, and when), as condition evaluation sees it."""

    listener: ActorId
    prop: Proposition
    t: int


class MeetingAct(BaseModel):
    """One nomination or vote at a crew meeting, as the `voted` and `nominated` predicates read it."""

    actor: ActorId
    act: Literal["voted", "nominated"]
    nominee: ActorId
    charge: Charge
    vote_yes: bool | None = None
    t: int


@runtime_checkable
class ConditionSource(Protocol):
    """The questions the condition evaluator can ask about the world (docs/09 §2).

    One implementation answers from the true state of the run, another from a single actor's
    `KnownWorld`, so the same condition can be checked as it really is or as a character believes it is.
    Methods return None when the answer is unknown to the source.
    """

    def now(self) -> int:
        """Returns the current game time in minutes since 00:00 day 1."""

    def deadline(self) -> int:
        """Returns the current deadline (the relief aircraft's landing) in game minutes."""

    def location_of(self, actor_id: str) -> str | None:
        """Returns the actor's location, or None if unknown."""

    def holder_of(self, item_id: str) -> str | None:
        """Returns the item's holder, or None if unknown."""

    def status_of(self, actor_id: str) -> ActorStatus | None:
        """Returns the actor's status, or None if unknown."""

    def is_destroyed(self, item_id: str) -> bool | None:
        """Returns whether the item is destroyed, or None if unknown."""

    def commander(self) -> str | None:
        """Returns the station commander's actor id, or None if nobody holds command."""

    def flag_value(self, flag: StationFlagName) -> FlagValue:
        """Returns a station flag's value."""

    def door_is_locked(self, door_id: str) -> bool | None:
        """Returns the door's effective lock state, or None if unknown."""

    def secret_is_exposed(self, secret_id: str) -> bool:
        """Returns whether the secret is public."""

    def suspicion_of(self, actor_id: str) -> SuspicionLevel | None:
        """Returns the actor's public suspicion level."""

    def on_manifest(self, actor_id: str) -> bool:
        """Returns whether the actor has a seat on the aircraft."""

    def beliefs_of(self, actor_id: str) -> list[BeliefSummary]:
        """Returns the beliefs of an actor this source can see."""

    def known_props(self, actor_id: str) -> list[Proposition]:
        """Returns the propositions an actor knows as fact."""

    def told_by(self, actor_id: str) -> list[ToldSummary]:
        """Returns what an actor has told others."""

    def commitment_status(self, commitment_id: str) -> str | None:
        """Returns a commitment's status, or None if unknown."""

    def count_events(self, event_type: str) -> int:
        """Returns how many events of a type this source can see."""

    def backed_successor(self) -> str | None:
        """Returns the actor the crew has backed to take over command, if any."""

    def access_of(self, actor_id: str) -> set[str] | None:
        """Returns the actor's access tags, or None if unknown."""

    def meeting_acts(self) -> list[MeetingAct]:
        """Returns the nominations and votes this source can see, oldest first."""


class CommandState(BaseModel):
    """Who runs the station and what command powers have been used (docs/04 §9).

    `backed_successor` is the actor the crew has backed to take over, until `backing_expires_t`.
    """

    commander: ActorId | None
    backed_successor: ActorId | None = None
    backing_expires_t: int | None = None
    security_assents: bool = False
    veto_used: bool = False
    lockdown_used: bool = False


class PublicBoard(BaseModel):
    """The public security board everyone can see: command, suspicion levels, the aircraft manifest and exposed secrets.

    Built fresh for each view.
    """

    command: CommandState
    suspicion: dict[ActorId, SuspicionLevel]
    manifest: list[ActorId]
    exposed_secrets: IdSet
    announced: dict[ActorId, Literal["detained", "departed"]]
    meeting_location: LocationId | None = None


class SelfState(BaseModel):
    """An actor's own state as it sees it: location, status, inventory, access, traits and skills."""

    id: ActorId
    name: str
    location: LocationId
    status: ActorStatus
    inventory: list[ItemId]
    item_limit: int
    access: IdSet
    abilities: list[str]
    stress: float
    traits: Traits
    skills: Skills
    busy_with: str | None


class PublicIncident(BaseModel):
    """What the morning briefing tells everyone about the incident (the missing sample).

    `window_from` and `window_to` bound, in game minutes, when it is thought to have happened.
    """

    id: IncidentId
    item: ItemId
    scene: LocationId
    window_from: int
    window_to: int


class KnownWorld(BaseModel):
    """One actor's picture of the world: what it last perceived, which may be out of date (docs/04 §5.0).

    Legal actions and the actor's own condition checks read this instead of the true state, so an actor
    is never offered to take an item it has not found. Built fresh each tick and never stored.
    """

    actor: ActorId
    t: int
    deadline_t: int
    me: SelfState
    item_holders: dict[ItemId, HolderId] = {}
    item_kinds: dict[ItemId, str] = {}
    item_properties: dict[ItemId, list[ItemProperty]] = {}
    destroyed_items: IdSet = set()
    actor_locations: dict[ActorId, LocationId] = {}
    actor_statuses: dict[ActorId, ActorStatus] = {}
    occupants: list[ActorId] = []
    container_locations: dict[ContainerId, LocationId] = {}
    door_locked: dict[DoorId, bool] = {}
    camera_online: dict[CameraId, bool] = {}
    flags: dict[str, FlagValue] = {}
    board: PublicBoard
    incident: PublicIncident | None = None
    known_props: list[Proposition] = []
    beliefs: list[BeliefSummary] = []
    told: list[ToldSummary] = []


class Relationship(BaseModel):
    """How one actor feels about another; A's view of B can differ from B's view of A (docs/02 §3).

    Trust and fear are 0..1, affinity is -1..1. `labels` are tags such as an alliance.
    """

    trust: float = 0.5
    affinity: float = 0.0
    fear: float = 0.0
    labels: IdSet = set()


CommitmentKind = Literal["promise", "deal", "threat", "alliance", "silence", "vote", "demand"]


class Commitment(BaseModel):
    """A promise, deal, threat or demand from a debtor, who must do something, to a creditor (docs/02 §4).

    `terms` are conditions. An `achieve` commitment is kept once they hold before `deadline_t`; a
    `maintain` commitment is broken as soon as they stop holding. `known_broken_by` lists the actors who
    know it was broken.
    """

    id: str
    debtor: ActorId
    creditor: ActorId
    kind: CommitmentKind
    mode: Literal["achieve", "maintain"]
    terms: list[ConditionNode]
    after_t: int
    deadline_t: int
    void_if_no_meeting: bool = False
    status: Literal["open", "kept", "broken", "void"]
    known_broken_by: IdSet = set()


class PlayerProfile(BaseModel):
    """One NPC's running impression of the player's style: how investigative and how confrontational (docs/02 §5)."""

    investigative: float = 0.0
    confrontational: float = 0.0
    notes: list[str] = []


class PlayerRecord(BaseModel):
    """Counts of how the player has behaved (promises kept, lies caught...).

    Computed from the records each time a view is built, and never stored.
    """

    promises_kept: int
    promises_broken: int
    lies_caught: int
    threats_made: int
    favours_done: int


class Memory(BaseModel):
    """One moment an actor remembers, with a short text summary usually filled from a template (docs/03 §5).

    `importance` decides which memories are kept and shown; `event_ids` are the events it came from.
    """

    id: str
    actor: ActorId
    t: int
    kind: Literal["observation", "conversation", "action", "reflection"]
    summary: str = Field(max_length=700)
    entities: IdSet
    importance: float
    event_ids: list[EventId]
    cites: list[str] = []


class ObjectiveState(BaseModel):
    """One objective dealt to one actor this run, and its progress (docs/04 §15).

    `bindings` fill the objective template's `$name` tokens. `self_aware` is False when the actor does
    not know it holds the objective.
    """

    objective_id: ObjectiveId
    bindings: dict[str, str] = {}
    priority: float
    status: Literal["open", "succeeded", "failed"] = "open"
    resolved_by_event: EventId | None = None
    self_aware: bool = True


class ConversationRecord(BaseModel):
    """The full true record of a conversation between NPCs, including private goals and decisions (docs/03 §7)."""

    id: str
    participants: list[ActorId]
    location: LocationId | None
    channel: Literal["in_person", "intercom", "radio"]
    t_start: int
    duration_min: int
    goals: dict[ActorId, str] = {}
    assertion_ids: list[str] = []
    commitment_ids: list[str] = []
    lines: list[PublicLine] = []
    decisions: list[TurnDecision] = []
    prose: list[ProseLine] = []


class PublicConversationRecord(BaseModel):
    """The part of a conversation between NPCs that a listener could have heard (docs/03 §7)."""

    id: str
    participants: list[ActorId]
    location: LocationId | None
    channel: str
    t_start: int
    lines: list[PublicLine]
    prose: list[ProseLine] = []


class PerceivedEvent(BaseModel):
    """An event as one actor perceived it (docs/02 §1.4).

    It holds only what the perceiver could observe, so the agent code may read it without seeing the
    true world state.
    """

    event_id: EventId
    perceiver: ActorId
    channel: Channel
    t: int
    type: str
    actor: ActorId | None
    targets: list[str]
    location: LocationId | None
    outcome: Literal["success", "failure", "partial", "interrupted"]
    fact_ids: list[FactId] = []
    claim_ids: list[ClaimId] = []


class HeldAction(BaseModel):
    """A dramatic NPC action the Storyteller is delaying until the player can witness it (docs/06 §A5b).

    `holds_used` counts the ticks it has waited; it goes ahead when the player can see or hear it or when
    the hold limit is reached.
    """

    proposal: Proposal
    holds_used: int


ReactionAction = Literal["kill", "incapacitate", "restrain", "detain"]
EndReason = Literal[
    "deadline", "stranded", "you_died", "player_departed", "decisive_objective", "station_collapse"
]


class PendingReaction(BaseModel):
    """An attack on the player, paused so the player can react, for example by fleeing (docs/04 §16)."""

    attack_proposal: Proposal
    attacker: ActorId
    action: ReactionAction
    location: LocationId
    flee_destinations: list[LocationId]
    responders: list[ActorId] = []


class DeckState(BaseModel):
    """Which Storyteller event deck cards have been drawn, fired, queued, dealt or lapsed this run (docs/06 §A3).

    `fire_at` gives the game minute each scheduled card fires.
    """

    drawn: list[str] = []
    fired: list[str] = []
    fire_at: dict[str, int] = {}
    queued: list[str] = []
    dealt: list[str] = []
    lapsed: list[str] = []


class UtilityTerm(BaseModel):
    """A bonus added to the score of an actor's matching action options.

    The Storyteller uses these to steer NPCs toward the player; the anomalous sample (ERB-7) uses
    `names_entity` to pull an exposed actor toward it (docs/05 §6.2). With `aggression` False the bonus
    never applies to aggressive options aimed at the player.
    """

    applies_to: Literal["targets_player", "meets_act_target", "visits_player", "names_entity"]
    bonus: float
    aggression: bool = True
    entities: list[str] = []


class ActiveTerm(BaseModel):
    """A utility term applied to one actor until game minute `until_t`."""

    actor: ActorId
    term: UtilityTerm
    until_t: int


class DirectorState(BaseModel):
    """The Storyteller's saved state: active terms, held actions and pacing timers (docs/06 §A5b).

    The Storyteller is the pacing director that steers NPCs toward the player's drama.
    """

    terms: list[ActiveTerm] = []
    priority: list[ActorId] = []
    held: list[HeldAction] = []
    hold_starts: list[int] = []
    high_tension_since_t: int | None = None
    last_deal_t: int | None = None


AllNode.model_rebuild()
AnyNode.model_rebuild()
NotNode.model_rebuild()
CountNode.model_rebuild()
Commitment.model_rebuild()
