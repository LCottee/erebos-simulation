"""Data models for the social package."""

from typing import Literal

from pydantic import BaseModel

from hidden_agenda.core.ids import ActorId, EventId
from hidden_agenda.core.models import Commitment


class CommitmentOutcome(BaseModel):
    """A commitment that changed status this tick, the event to record for it, and who noticed.

    `perceived_by` is empty for a voided commitment and for a breach the creditor did not see.
    """

    commitment: Commitment
    event_type: Literal["commitment_kept", "commitment_broken", "commitment_void"]
    causes: list[EventId]
    perceived_by: list[ActorId]

