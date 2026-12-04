"""Follow-through: picks an NPC's next step toward its current intention without an LLM call (docs/03 §3.1).

An intention is the private one-sentence plan the strategist (the LLM decision call) wrote last
time, together with the entities it targets. When the NPC finishes an action, this module
checks whether one option clearly advances that plan, so the NPC can keep going without
waiting for another LLM call.
"""

from hidden_agenda.agents.models import ScoredOption
from hidden_agenda.agents.routine import MOVE, next_hop
from hidden_agenda.content_schemas.models import LocationsFile
from hidden_agenda.core.models import ActionOption, KnownWorld


def target_room(known: KnownWorld, target: str, rooms: set[str]) -> str | None:
    """Returns the room where the NPC thinks a target is, or None if it has no idea.

    The target may be a room itself, a person (their last known room), or an item (the room it
    lies in, the room of the container holding it, or the room of the person seen carrying it).
    """
    if target in rooms:
        return target
    if target in known.actor_locations:
        return known.actor_locations[target]
    holder = known.item_holders.get(target)
    if holder is None:
        return None
    return (
        holder
        if holder in rooms
        else known.container_locations.get(holder, known.actor_locations.get(holder))
    )


def follow_through_option(
    known: KnownWorld,
    targets: list[str],
    scored: list[ScoredOption],
    locations: LocationsFile,
    margin: float,
) -> ActionOption | None:
    """Returns the best-scoring option if it clearly serves the current intention, else None.

    The best option qualifies only when its utility beats the second best by at least `margin`,
    and it either involves one of the intention's targets or is a move one room closer to one.

    Args:
        known: What the NPC knows about the world.
        targets: Entity ids the current intention is about.
        scored: The NPC's options with their utility scores, best first.
        locations: The station map, used to find the shortest path to a target.
        margin: Minimum utility lead over the second-best option (`cognition.followup_margin`).
    """
    if not scored or not targets:
        return None
    top = scored[0]
    runner_up = scored[1].utility if len(scored) > 1 else top.utility - margin
    if top.utility - runner_up < margin:
        return None
    rooms = {loc.id for loc in locations.locations}
    goals = {room for target in targets if (room := target_room(known, target, rooms)) is not None}
    hops = {next_hop(locations, known.me.location, goal, set()) for goal in sorted(goals)}
    on_path = top.option.def_id == MOVE and top.option.params.location in hops
    return top.option if set(targets) & set(top.option.entities) or on_path else None
