"""Hands out every id created during a run (docs/02 §1.1).

Rules and the minds steps write placeholder ids such as `fact:pending_2`. When the runtime commits
an event it swaps every placeholder for the next counter value of that prefix, so ids depend only
on the order events are committed in, which keeps replays identical.
"""

import re

from hidden_agenda.sim.models import Event

PENDING = re.compile(r"^([a-z]+):pending(?:_\d+)?$")
EVENT_PREFIX = "evt"
EVENT_DIGITS = 6
JsonValue = str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]


def next_id(counters: dict[str, int], prefix: str) -> str:
    """Returns the next id for a prefix (e.g. `mem` gives `mem:12`) and advances its counter.

    Event ids are zero-padded, e.g. `evt:000123`.
    """
    counters[prefix] = counters.get(prefix, 0) + 1
    number = counters[prefix]
    return f"{prefix}:{number:0{EVENT_DIGITS}d}" if prefix == EVENT_PREFIX else f"{prefix}:{number}"


def remap(value: JsonValue, mapping: dict[str, str], counters: dict[str, int]) -> JsonValue:
    """Replaces placeholder ids anywhere inside a JSON-dumped event.

    Each distinct placeholder gets one real id, recorded in `mapping`, so repeated references to
    the same placeholder stay consistent.
    """
    if isinstance(value, str):
        match = PENDING.match(value)
        if match is None:
            return value
        if value not in mapping:
            mapping[value] = next_id(counters, match.group(1))
        return mapping[value]
    if isinstance(value, list):
        return [remap(item, mapping, counters) for item in value]
    if isinstance(value, dict):
        return {key: remap(item, mapping, counters) for key, item in value.items()}
    return value


def commit_ids(event: Event, counters: dict[str, int]) -> Event:
    """Returns a copy of the event with its own id and every placeholder id inside it replaced by real ids."""
    mapping = {event.id: next_id(counters, EVENT_PREFIX)} if PENDING.match(event.id) else {}
    dumped: JsonValue = event.model_dump(mode="json")
    return Event.model_validate(remap(dumped, mapping, counters))
            
