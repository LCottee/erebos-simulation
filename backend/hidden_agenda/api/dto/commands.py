"""Request and response bodies for player commands and for creating and listing runs (docs/08 §4\u2013§6)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from hidden_agenda.api.dto.shared import ChargeLiteral, DemandDto

PLAYER_NAME_MAX = 24


class CommandParams(BaseModel):
    """The values the player supplies for an affordance's parameters.

    Each field name matches a `ParamSpec.name`; fields the affordance does not ask for stay empty.
    """

    model_config = ConfigDict(extra="forbid")

    target: str | None = None
    item: str | None = None
    record: str | None = None
    location: str | None = None
    container: str | None = None
    door: str | None = None
    cameras: list[str] = []
    secret: str | None = None
    leverage: str | None = None
    demand: DemandDto | None = None
    charge: ChargeLiteral | None = None
    successor: str | None = None
    vote_yes: bool | None = None
    minutes: int | None = None
    t_from: int | None = None
    t_to: int | None = None
    text: str | None = None
    choice: str | None = None


class Command(BaseModel):
    """A player command: the id of an affordance the server offered, plus the chosen parameters.

    Resending a command with the same `client_cmd_id` never runs it twice.
    """

    client_cmd_id: str
    affordance_id: str
    params: CommandParams = CommandParams()


class CommandAccepted(BaseModel):
    """The HTTP 202 response to a command.

    `status` is `completed` for an instant action; otherwise it is `accepted` and the results follow on the stream.
    """

    action_id: str
    client_cmd_id: str
    status: Literal["accepted", "completed"]
    cost_min: int
    result_seq: int | None = None


class CreateRun(BaseModel):
    """Request body of `POST /v1/runs`, which starts a new run."""

    seed: int | None = None
    player_name: str = Field(min_length=1, max_length=PLAYER_NAME_MAX)
    abandon_active: bool = False


class RunCreated(BaseModel):
    """The HTTP 202 response to creating a run; the scenario is still being generated."""

    run_id: str
    seed: int
    status: Literal["generating"]


class RunMeta(BaseModel):
    """A run's public metadata, with nothing about objectives, secrets or which uncanny element the run uses.

    `t` is the current game time in minutes since 00:00 on day 1.
    """

    run_id: str
    seed: int
    status: Literal["generating", "active", "ended", "abandoned", "failed"]
    t: int
    player_name: str
    updated_at: datetime
    provider_kind: Literal["none", "remote", "local"]
    model_label: str | None


class RunList(BaseModel):
    """Response body of `GET /v1/runs`: the run the player can continue, if there is one."""

    runs: list[RunMeta]
