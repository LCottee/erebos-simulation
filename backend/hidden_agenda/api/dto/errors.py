"""The error body that every unsuccessful (non-2xx) response carries (docs/08 §4, §11)."""

from pydantic import BaseModel

from hidden_agenda.api.dto.shared import Affordance


class ErrorDetail(BaseModel):
    """A stable error code and a message safe to show the player.

    `affordances` lists the actions available now when the one the player chose is no longer offered.
    """

    code: str
    message: str
    action_id: str | None = None
    affordances: list[Affordance] | None = None


class ErrorBody(BaseModel):
    """The body of every error response."""

    error: ErrorDetail
    
