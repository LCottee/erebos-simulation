"""Routine behaviour: an NPC walks to where its daily schedule puts it, then waits there (docs/03 §10).

Routine is the fallback when there is no reactive rule and no LLM decision. It only ever picks
one of the NPC's legal options, so it cannot propose an illegal action.
"""

from collections import deque

from hidden_agenda.content_schemas.models import LocationsFile, RoutineEntry
from hidden_agenda.core.models import ActionOption
from hidden_agenda.epistemics.models import KnowledgeView

MOVE = "move"
IDLE = "wait"
MINUTES_PER_HOUR = 60


def clock_minutes(text: str) -> int:
    """Converts a clock time "HH:MM" to minutes since 00:00."""
    hours, minutes = text.split(":")
    return int(hours) * MINUTES_PER_HOUR + int(minutes)


def scheduled_location(routine: list[RoutineEntry], t: int, home: str) -> str:
    """Returns the room the schedule puts the NPC in at game time `t`, or `home` outside every block.

    Args:
        routine: The NPC's schedule blocks, each with a "HH:MM" start, end and room.
        t: Game time in minutes since 00:00 on day 1.
        home: Room id used when no block covers `t`.
    """
    for entry in routine:
        if clock_minutes(entry.from_) <= t < clock_minutes(entry.to):
            return entry.loc
    return home


def next_hop(locations: LocationsFile, start: str, goal: str, blocked: set[str]) -> str | None:
    """Returns the first room to enter on a shortest path from `start` to `goal`.

    Uses breadth-first search over room adjacency, never entering a room in `blocked`. Returns
    None when already at the goal or when no path exists.
    """
    if start == goal:
        return None
    adjacency = {loc.id: sorted(loc.adjacent) for loc in locations.locations}
    parents: dict[str, str] = {start: start}
    queue = deque([start])
    while queue:
        here = queue.popleft()
        for neighbour in adjacency.get(here, []):
            if neighbour in parents or neighbour in blocked:
                continue
            parents[neighbour] = here
            if neighbour == goal:
                return first_step(parents, start, goal)
            queue.append(neighbour)
    return None


def first_step(parents: dict[str, str], start: str, goal: str) -> str:
    """Walks the search's parent links back from `goal` and returns the room right after `start`."""
    node = goal
    while parents[node] != start:
        node = parents[node]
    return node


def move_option(view: KnowledgeView, location: str) -> ActionOption | None:
    """Returns the NPC's legal `move` option into `location`, or None if it cannot move there now."""
    return next(
        (
            option
            for option in view.options
            if option.def_id == MOVE and option.params.location == location
        ),
        None,
    )


def move_toward(view: KnowledgeView, locations: LocationsFile, goal: str) -> ActionOption | None:
    """Returns the legal move one room closer to `goal`, or None if already there or there is no path."""
    hop = next_hop(locations, view.known.me.location, goal, set())
    return move_option(view, hop) if hop else None


def routine_option(
    view: KnowledgeView, routine: list[RoutineEntry], locations: LocationsFile, home: str
) -> ActionOption | None:
    """Returns the routine choice: a move toward the scheduled room, otherwise the wait option."""
    goal = scheduled_location(routine, view.known.t, home)
    step = move_toward(view, locations, goal)
    if step is not None:
        return step
    return next((option for option in view.options if option.def_id == IDLE), None)
