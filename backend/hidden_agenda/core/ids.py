"""Typed id strings and the sorted-set type shared by every package (docs/02 §1.1).

Every entity id is a lowercase slug with a type prefix, such as `char:okafor`, `loc:lab_b` or
`evt:000123`. Each alias below checks the prefix when a Pydantic model is validated. `IdSet` is a set
that always serialises in sorted order, so saved runs and replays do not depend on hash order.
"""

from typing import Annotated

from pydantic import PlainSerializer, StringConstraints

ID_PATTERN = r"^[a-z]+:[a-z0-9_]+(\.[a-z0-9_]+)?$"
ID_PREFIXES = (
    "char",
    "loc",
    "spot",
    "item",
    "cont",
    "door",
    "cam",
    "secret",
    "obj",
    "role",
    "incident",
    "deck",
    "opp",
    "evt",
    "action",
    "intent",
    "claim",
    "fact",
    "assert",
    "commit",
    "lev",
    "fav",
    "msg",
    "order",
    "meet",
    "mem",
    "conv",
    "log",
    "run",
    "aff",
)

ActorId = Annotated[str, StringConstraints(pattern=r"^char:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
LocationId = Annotated[str, StringConstraints(pattern=r"^loc:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
SpotId = Annotated[str, StringConstraints(pattern=r"^spot:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
ItemId = Annotated[str, StringConstraints(pattern=r"^item:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
ContainerId = Annotated[str, StringConstraints(pattern=r"^cont:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
DoorId = Annotated[str, StringConstraints(pattern=r"^door:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
CameraId = Annotated[str, StringConstraints(pattern=r"^cam:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
SecretId = Annotated[str, StringConstraints(pattern=r"^secret:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
ObjectiveId = Annotated[str, StringConstraints(pattern=r"^obj:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
EventId = Annotated[str, StringConstraints(pattern=r"^evt:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
ClaimId = Annotated[str, StringConstraints(pattern=r"^claim:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
FactId = Annotated[str, StringConstraints(pattern=r"^fact:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
IncidentId = Annotated[str, StringConstraints(pattern=r"^incident:[a-z0-9_]+(\.[a-z0-9_]+)?$")]
AnyId = Annotated[str, StringConstraints(pattern=ID_PATTERN)]

HolderId = ActorId | LocationId | ContainerId
IdSet = Annotated[set[str], PlainSerializer(sorted, return_type=list[str])]
    
