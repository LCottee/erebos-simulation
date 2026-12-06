"""Data models for the Storyteller: what it reads each tick, what it measures and what it decides (docs/06 §A4, §A5b).

The runtime builds `DirectorInputs` from the true world state, so the director package itself
never imports the simulation (`sim`).
"""

from typing import Literal

from pydantic import BaseModel

from hidden_agenda.core.ids import ActorId, IdSet, LocationId
from hidden_agenda.core.models import (
    ActorStatus,
    DeckState,
    DirectorState,
    Proposal,
    SuspicionLevel,
    UtilityTerm,
)


class PendingInfo(BaseModel):
    """One NPC action proposed this tick, as the Storyteller sees it when deciding whether to hold it (S1).

    `dramatic` marks actions such as `kill` or `plant_item` that the Storyteller may hold back until
    the player can witness them; `holds_used` counts the ticks it has already been held.
    """

    proposal: Proposal
    location: LocationId
    dramatic: bool
    holds_used: int = 0


class DirectorInputs(BaseModel):
    """Everything the Storyteller may read for one tick (docs/06 §A5b). All times are game minutes since 00:00 day 1.

    `player_channels` are the rooms the player can see or hear through cameras and audio. An
    adrift NPC (`npcs_adrift`) has no objective left worth pursuing. `act_option_counts` counts each
    NPC's options that would meet an unmet act target.
    """

    t: int
    start_t: int
    deadline_t: int
    culprit: ActorId | None
    player: ActorId
    player_location: LocationId
    player_channels: list[LocationId]
    player_in_person: list[LocationId]
    npc_locations: dict[ActorId, LocationId]
    pending: list[PendingInfo] = []
    player_in_conversation_at: LocationId | None = None
    player_warned_by: IdSet = set()
    player_status: ActorStatus
    player_suspicion: SuspicionLevel
    player_evidence_for: dict[ActorId, int] = {}
    open_threads: list[ActorId] = []
    npcs_adrift: list[ActorId] = []
    npcs_with_objectives: list[ActorId] = []
    open_threats: int = 0
    broken_commitments: int = 0
    mean_npc_stress: float = 0.0
    radio_up: bool = True
    eligible_cards: list[str] = []
    opportunity_kinds: dict[str, str] = {}
    act_targets_unmet: list[str] = []
    act_option_counts: dict[ActorId, int] = {}
    act_ends_t: int
    seat_order: list[ActorId] = []
    last_contact_t: int
    last_player_progress_t: int
    last_npc_action_t: int
    last_seen_t: dict[ActorId, int] = {}
    player_core_failed: bool = False
    player_templates: list[str] = []
    npc_templates: dict[ActorId, list[str]] = {}
    deck: DeckState = DeckState()
    state: DirectorState = DirectorState()


class StoryMetrics(BaseModel):
    """The Storyteller's pacing measurements for one tick (docs/06 §A4).

    `tension` is 0..1. The gap and stagnation fields are minutes since the player last had contact
    with an NPC, since the player last made progress, and since any NPC last did something
    notable. `spotlight_debt` is, per NPC, minutes since the player last saw them act. `act` is the
    current act of the day's three-act structure.
    """

    tension: float
    player_contact_gap: int
    player_stagnation: int
    stagnation: int
    spotlight_debt: dict[ActorId, int]
    act: Literal[1, 2, 3]


class StrategicJobPriority(BaseModel):
    """Inputs that rank one queued strategic cognition job."""

    urgent: bool
    followup: bool
    debt: int
    salience: float
    targets_player: bool
    watched: bool


DirectiveKind = Literal[
    "fire_card",
    "lapse_card",
    "deal_opportunity",
    "prioritise",
    "hold_action",
    "utility_terms",
    "deal_situational_objective",
]


class Directive(BaseModel):
    """One Storyteller decision, applied by the runtime as a `director_changed` event.

    Which optional fields are set depends on `kind`; `reason` is a short human-readable note shown
    in the debrief.
    """

    kind: DirectiveKind
    card_id: str | None = None
    actor: ActorId | None = None
    proposal_id: str | None = None
    terms: list[UtilityTerm] = []
    until_t: int | None = None
    template_id: str | None = None
    reason: str
