"""Bodies shared by several routes: affordances, the actions offered to the player, and their parameters (docs/08 §4)."""

from typing import Literal

from pydantic import BaseModel

ChargeLiteral = Literal["suspect", "guilty", "clear", "no_confidence", "strike_seat"]
ParamName = Literal[
    "target",
    "item",
    "record",
    "location",
    "container",
    "door",
    "cameras",
    "secret",
    "leverage",
    "demand",
    "charge",
    "successor",
    "vote_yes",
    "minutes",
    "t_from",
    "t_to",
    "text",
    "choice",
    "access_tag",
]


class CostSpec(BaseModel):
    """The game-time cost of an affordance: a fixed number of minutes, or a formula the client can preview.

    The server recomputes the cost when the command arrives, and its value is the one that counts.
    """

    minutes: int | None = None
    per_minutes: int | None = None
    param: Literal["window", "minutes"] | None = None
    each: int | None = None


class ParamOption(BaseModel):
    """One legal value for a parameter, with its display label."""

    value: str
    label: str


class ParamSpec(BaseModel):
    """One input the player must supply for an affordance, with its kind and its legal values or limits."""

    name: ParamName
    kind: Literal["id", "id_list", "int", "bool", "text", "choice", "demand"]
    options: list[ParamOption] = []
    demand_kinds: list["DemandSpec"] = []
    max_span: int | None = None
    min_value: int | None = None
    max_value: int | None = None
    max_length: int | None = None
    max_items: int | None = None
    required: bool = True


class DemandSpec(BaseModel):
    """One kind of demand the player may make, such as handing over an item, and the legal values of each field."""

    kind: str
    label: str
    fields: list[ParamSpec]


class DemandDto(BaseModel):
    """A demand as the client sends it: what the player asks another character to do in a deal or a threat.

    Same fields as `Demand` in docs/04.
    """

    kind: str
    target: str | None = None
    item: str | None = None
    location: str | None = None
    door: str | None = None
    access_tag: str | None = None
    secret: str | None = None
    vote_yes: bool | None = None
    charge: ChargeLiteral | None = None


class Affordance(BaseModel):
    """One action the player can take right now.

    The id has no meaning to the client and stays the same for as long as the action remains available.
    """

    id: str
    verb: str
    label: str
    target_id: str | None = None
    cost: CostSpec
    params: list[ParamSpec] = []
    preview: str | None = None
    risk: Literal["none", "logged", "restricted", "irreversible"] = "none"


ParamSpec.model_rebuild()
