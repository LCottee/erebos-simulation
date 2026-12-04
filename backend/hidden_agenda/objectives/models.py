"""Data models for objective resolution."""

from typing import Literal

from pydantic import BaseModel

from hidden_agenda.core.ids import ActorId, ObjectiveId


class ObjectiveOutcome(BaseModel):
    """An actor's objective that succeeded or failed this tick, and whether that ends the run."""

    actor: ActorId
    objective_id: ObjectiveId
    status: Literal["succeeded", "failed"]
    ends_run: bool
        
