"""Data models for what characters know, believe and remember, and the changes that update them.

These are the game's epistemic models (docs/02 §1.3, §2), kept apart from the true world state:

- A fact is something that really happened, as a proposition with a time range. Facts never change.
- Knowledge is a fact an actor perceived directly (saw, heard, watched on a feed).
- A claim is a statement someone made or concluded. It may be false.
- A belief is an actor's confidence, from 0 to 1, that a claim is true.
- An assertion is one actor telling a claim to others, sincerely or as a lie.

`Minds` holds all of this for every actor. It changes only through the `MindChange` records below.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from hidden_agenda.core.ids import ActorId, ClaimId, EventId, FactId
from hidden_agenda.core.models import (
    ActionOption,
    Channel,
    Commitment,
    Intention,
    KnownWorld,
    Memory,
    PerceivedEvent,
    PlayerProfile,
    PlayerRecord,
    Proposition,
    Relationship,
    UtilityTerm,
)


class Fact(BaseModel):
    """A true statement about a moment or time window. Facts are history, so they never change."""

    id: FactId
    prop: Proposition
    created_by: EventId | Literal["scenario"]


class Claim(BaseModel):
    """A statement someone said or concluded, which may be false.

    `origin` is who first made it. `matches_fact` links it to the fact it agrees with; that link is truth
    and is never shown to agents.
    """

    id: ClaimId
    prop: Proposition
    origin: ActorId | Literal["perception", "inference"]
    matches_fact: FactId | None = None


class KnowledgeEntry(BaseModel):
    """A fact the actor perceived directly, and through which channel.

    `unreliable` flags a reading the actor got while impaired or that the Storyteller falsified.
    """

    fact_id: FactId
    channel: Channel
    t: int
    unreliable: bool = False


class RecordSeen(BaseModel):
    """A log line or recording entry the actor has read or reviewed.

    Reading a record is not knowledge, because the record may be forged. `swapped_actor`, when set, is
    the actor the reader saw in place of the record's real subject.
    """

    kind: Literal["log", "recording"]
    record_id: str
    t: int
    unreliable: bool = False
    swapped_actor: ActorId | None = None


class Belief(BaseModel):
    """How confident (0..1) an actor is that a claim is true.

    `sources` lists who or what the belief came from (speaker ids, inference rule ids, assertion ids), so
    the debrief can trace a rumour back to where it started. `salience` is how much the belief matters
    to the actor, used to rank beliefs in its prompt.
    """

    claim_id: ClaimId
    confidence: float
    sources: list[str]
    salience: float = 0.0
    t_updated: int


class Assertion(BaseModel):
    """One actor telling a claim to one or more listeners.

    `sincere` says whether the speaker believed it; it is truth and never shown to agents.
    `confabulated` marks a false statement the model produced by misremembering rather than choosing to
    lie. `evidence` means an item, log or recording was presented with it. `tell` means the player saw a
    nervous tell on the speaker's portrait.
    """

    id: str
    speaker: ActorId
    listeners: list[ActorId]
    claim_id: ClaimId
    t: int
    sincere: bool
    utterance: str | None = None
    confabulated: bool = False
    evidence: bool = False
    tell: bool = False


class ToldEntry(BaseModel):
    """One line of a speaker's told ledger: the record of which claims it told to whom, and when."""

    listener: ActorId
    claim_id: ClaimId
    t: int
    sincere: bool


class Minds(BaseModel):
    """Everything every actor knows, believes, remembers and feels, plus the facts and claims it refers to."""

    facts: dict[FactId, Fact] = {}
    claims: dict[ClaimId, Claim] = {}
    knowledge: dict[ActorId, list[KnowledgeEntry]] = {}
    records_seen: dict[ActorId, list[RecordSeen]] = {}
    beliefs: dict[ActorId, dict[ClaimId, Belief]] = {}
    assertions: list[Assertion] = []
    told: dict[ActorId, list[ToldEntry]] = {}
    memories: dict[ActorId, list[Memory]] = {}
    relationships: dict[ActorId, dict[ActorId, Relationship]] = {}
    player_profiles: dict[ActorId, PlayerProfile] = {}
    salience: dict[ActorId, float] = {}


class FactAdded(BaseModel):
    """Change record that adds a fact to `Minds.facts`."""

    kind: Literal["fact_added"] = "fact_added"
    fact: Fact


class ClaimAdded(BaseModel):
    """Change record that adds a claim to `Minds.claims`."""

    kind: Literal["claim_added"] = "claim_added"
    claim: Claim


class KnowledgeAdded(BaseModel):
    """Change record that gives an actor knowledge of a fact."""

    kind: Literal["knowledge_added"] = "knowledge_added"
    actor: ActorId
    entry: KnowledgeEntry


class RecordSeenAdded(BaseModel):
    """Change record that notes an actor read a log line or reviewed a recording entry."""

    kind: Literal["record_seen"] = "record_seen"
    actor: ActorId
    seen: RecordSeen


class BeliefSet(BaseModel):
    """Change record that sets an actor's belief in a claim, whether raising or lowering it."""

    kind: Literal["belief_set"] = "belief_set"
    actor: ActorId
    belief: Belief


class AssertionAdded(BaseModel):
    """Change record that adds an assertion and the speaker's told-ledger lines, one per listener."""

    kind: Literal["assertion_added"] = "assertion_added"
    assertion: Assertion
    told_entries: list[ToldEntry]


class MemoryAdded(BaseModel):
    """Change record that adds a memory and drops the memories listed in `forget`.

    `forget` keeps each actor at most `memory.max_kept` memories.
    """

    kind: Literal["memory_added"] = "memory_added"
    actor: ActorId
    memory: Memory
    forget: list[str] = []


class RelationshipDelta(BaseModel):
    """Change record that moves how actor `a` feels about actor `b` on one dimension.

    Applying it clamps the result to the dimension's range.
    """

    kind: Literal["relationship_delta"] = "relationship_delta"
    a: ActorId
    b: ActorId
    dim: Literal["trust", "affinity", "fear"]
    delta: float


class RelationshipLabel(BaseModel):
    """Change record that adds or removes a label (such as an alliance) on how `a` relates to `b`."""

    kind: Literal["relationship_label"] = "relationship_label"
    a: ActorId
    b: ActorId
    label: str
    present: bool


class ProfileUpdated(BaseModel):
    """Change record that replaces an NPC's running read of the player."""

    kind: Literal["profile_updated"] = "profile_updated"
    actor: ActorId
    profile: PlayerProfile


class BeliefSalience(BaseModel):
    """Change record that sets how much one belief matters to its actor (its salience)."""

    kind: Literal["belief_salience"] = "belief_salience"
    actor: ActorId
    claim_id: ClaimId
    salience: float


class ToldDropped(BaseModel):
    """Change record that drops one line from a speaker's own told ledger.

    Used when the player clarifies something they said (docs/03 §6.3).
    """

    kind: Literal["told_dropped"] = "told_dropped"
    actor: ActorId
    claim_id: ClaimId
    t: int


class SalienceSet(BaseModel):
    """Change record that sets an actor's accumulated salience.

    Accumulated salience is how much has happened to an NPC that matters to it; above a threshold the
    NPC gets a strategic decision turn.
    """

    kind: Literal["salience_set"] = "salience_set"
    actor: ActorId
    value: float


MindChange = Annotated[
    FactAdded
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


class LogFact(BaseModel):
    """A log record an actor read this tick, with the proposition the record states."""

    record_id: str
    prop: Proposition


class CulpritCap(BaseModel):
    """The Storyteller's culprit cap (handicap S4, docs/06 §A2).

    While it is in force, no NPC other than `exempt` may believe `culprit` is guilty (`is_culprit_of`)
    with confidence above `ceiling`, so NPCs cannot solve the mystery ahead of the player.
    """

    culprit: ActorId
    ceiling: float
    exempt: ActorId


class MindsInput(BaseModel):
    """Everything a minds step (inference, belief updates, relationships, memory) may read for one tick.

    It never contains the true world state. `events` are this tick's events as each actor perceived
    them, `known` is each actor's own picture of the world, `records_read` are log records read this
    tick, and `persuasion` is each speaker's persuasion skill level.
    """

    model_config = ConfigDict(frozen=True)

    t: int
    events: list[PerceivedEvent]
    minds: Minds
    known: dict[ActorId, KnownWorld]
    records_read: dict[ActorId, list[LogFact]] = {}
    persuasion: dict[ActorId, int] = {}
    culprit_cap: CulpritCap | None = None


class MindsResult(BaseModel):
    """The changes one minds step produced, plus the ids of the events that caused them."""

    changes: list[MindChange]
    causes: list[EventId]


class SecretView(BaseModel):
    """One of the actor's own secrets, as shown in its strategic decision prompt.

    `cover` is the cover story the actor tells instead of the truth.
    """

    id: str
    text: str
    tags: list[str]
    cover: list[Proposition]
    entities: list[str]


class ObjectiveView(BaseModel):
    """One of the actor's own open objectives, as shown in its prompts.

    `believed_met` says whether the actor thinks the objective is already achieved, judged from its own
    knowledge; `unmet_predicates` names the condition tests it thinks still stand in the way.
    """

    id: str
    text: str
    kind: Literal["core", "secondary", "situational"]
    priority: float
    entities: list[str]
    predicates: list[str]
    believed_met: bool
    unmet_predicates: list[str] = []


class TimelineEntry(BaseModel):
    """Where the actor was during one named time slot, according to the facts it knows."""

    slot: str
    location: str
    fact_ids: list[FactId] = []


class KnowledgeView(BaseModel):
    """Everything an NPC's prompt may contain: its own perceptions, mind and legal options (docs/02 §8).

    This is the epistemic firewall: prompt builders receive only a `KnowledgeView`, never the true
    world state, so an NPC cannot leak what it could not know. It is built only by `runtime.views`.
    """

    actor: ActorId
    known: KnownWorld
    options: list[ActionOption]
    names: dict[str, str]
    secrets: list[SecretView] = []
    objectives: list[ObjectiveView] = []
    relationships: dict[ActorId, Relationship] = {}
    memories: list[Memory] = []
    intention: Intention | None = None
    last_choices: list[str] = []
    triggers: list[str] = []
    trigger_entities: list[str] = []
    commitments: list[Commitment] = []
    obligations: dict[ActorId, float] = {}
    terms: list[UtilityTerm] = []
    intrusions: list[str] = []
    act_target_defs: list[str] = []
    timeline: list[TimelineEntry] = []
    player_id: ActorId
    player_profile: PlayerProfile = PlayerProfile()
    player_record: PlayerRecord | None = None
    perceived: list[PerceivedEvent] = []
