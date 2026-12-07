"""Computes values that the world does not store directly, such as where an item is or who is in a room.

Each fact about the world is stored in exactly one place (docs/02 §1.2 "One source of truth").
For example an item only records its holder, so its room is worked out here by following the
holder to an actor, a container or a location. Keeping these lookups in one module stops rules
from storing a second, possibly stale, copy.
"""

from hidden_agenda.core.ids import ActorId, ItemId, LocationId
from hidden_agenda.sim.models import Door, World

NO_LOCATION = None


def inventory(world: World, actor_id: str) -> list[ItemId]:
    """Returns the ids of the non-destroyed items the actor carries, sorted by id."""
    return sorted(item.id for item in world.items.values() if item.holder == actor_id and not item.destroyed)


def item_location(world: World, item_id: str) -> LocationId | None:
    """Returns the location an item is in, following its holder to an actor or container.

    Returns None when the holder is not an actor, a container or a location.
    """
    holder = world.items[item_id].holder
    if holder in world.actors:
        return world.actors[holder].location
    if holder in world.containers:
        return world.containers[holder].location
    return holder if holder in world.locations else NO_LOCATION


def bugs_in(world: World, location_id: str) -> list[ActorId]:
    """Returns who is listening in on a room: the owners of the working listening bugs planted there.

    A bug is an item lying in the room with a `bug_of` property naming its owner.
    """
    owners = {
        prop.value
        for item in world.items.values()
        if item.holder == location_id and not item.destroyed
        for prop in item.properties
        if prop.key == "bug_of"
    }
    return sorted(owners)


def guard_of(world: World, actor_id: str) -> ActorId | None:
    """Returns the free actor in the same room whose current activity is guarding this actor, or None."""
    target = world.actors[actor_id]
    for other in sorted(world.actors.values(), key=lambda a: a.id):
        activity = other.activity
        if (
            other.status == "free"
            and activity is not None
            and activity.action_def_id == "guard"
            and activity.params.target == actor_id
            and (
                other.location == target.location
                or ((door := cell_door(world)) is not None and {other.location, target.location} == {door.a, door.b})
            )
        ):
            return other.id
    return None


def human_id(world: World) -> ActorId | None:
    """Returns the player's actor id, or None if no actor is controlled by a human."""
    return next((a.id for a in world.actors.values() if a.controller == "human"), None)


def watched_cameras(world: World) -> list[str]:
    """Returns camera ids the player is actively watching from a terminal."""
    player_id = human_id(world)
    if player_id is None:
        return []
    player = world.actors[player_id]
    if (
        player.status not in {"free", "restrained", "detained"}
        or not world.locations[player.location].has_terminal
        or world.conversation is not None
    ):
        return []
    return list(world.player_channels.cameras)


def meeting_present(world: World) -> list[ActorId]:
    """Returns who attends the current meeting, sorted by id; empty when there is no meeting.

    Attendees are free actors in the meeting room plus those who joined by intercom because a
    locked door kept them out.
    """
    meeting = world.meeting
    if meeting is None:
        return []
    return sorted(
        a.id
        for a in world.actors.values()
        if a.status == "free" and (a.location == meeting.location or a.id in meeting.intercom)
    )


def voting_crew(world: World) -> list[ActorId]:
    """Returns the voting crew: everyone not dead, departed, detained, incapacitated or critical.

    This is the whole crew whether present at the meeting or not; a nomination needs yes votes
    from at least half of it to pass (docs/04 §7.2 step 5).
    """
    cannot_vote = {"dead", "departed", "detained", "incapacitated", "critical"}
    return sorted(a.id for a in world.actors.values() if a.status not in cannot_vote)


def in_player_conversation(world: World, actor_id: str) -> bool:
    """Returns whether the actor is the player's conversation partner."""
    return world.conversation is not None and world.conversation.partner == actor_id


def occupants(world: World, location_id: str) -> list[ActorId]:
    """Returns every actor at a location who has not left on the aircraft, sorted by id."""
    return sorted(a.id for a in world.actors.values() if a.location == location_id and a.status != "departed")


def door_between(world: World, location_a: str, location_b: str) -> Door | None:
    """Returns the door joining two locations in either direction, or None if they share no door."""
    for door in sorted(world.doors.values(), key=lambda d: d.id):
        if {door.a, door.b} == {location_a, location_b}:
            return door
    return None


def door_locked_for(world: World, door: Door, actor_id: str | None) -> bool:
    """Returns whether a door is actually locked right now for this actor.

    A door is locked if its own lock is on or the station is in lockdown, unless it has been
    picked open, or it is a fail-safe door during a power brownout (fail-safe doors open when
    power drops). The commander is never locked in or out by a lockdown.

    Args:
        world: The current world.
        door: The door to check.
        actor_id: The actor trying the door, or None to ignore the commander's lockdown exemption.
    """
    if world.flags.lockdown and actor_id is not None and world.command.commander == actor_id:
        return False
    picked = door.picked_until_t is not None and world.t < door.picked_until_t
    brownout_open = door.fail_safe and world.flags.power == "brownout"
    return (door.locked or world.flags.lockdown) and not picked and not brownout_open


def door_passable(world: World, door: Door, actor_id: str) -> bool:
    """Returns whether an actor can go through a door: it is unlocked, or the actor has the door's access tag.

    During a lockdown an access tag does not help; only the commander can pass.
    """
    if not door_locked_for(world, door, actor_id):
        return True
    if world.flags.lockdown:
        return False
    actor = world.actors[actor_id]
    return door.required_access is not None and door.required_access in actor.access


def camera_effectively_online(world: World, camera_id: str) -> bool:
    """Returns whether a camera is recording: switched on, not broken, and not blacked out by a brownout."""
    camera = world.cameras[camera_id]
    darkened = world.flags.power == "brownout" and camera_id in world.flags.brownout_cameras
    return camera.online and not camera.broken and not darkened


def route_step_allowed(world: World, actor_id: str, here: str, there: str) -> bool:
    """Returns whether the actor can cross from one room to its neighbour."""
    door = door_between(world, here, there)
    return door is None or door_passable(world, door, actor_id)


def route_next(world: World, actor_id: str, goal: str) -> LocationId | None:
    """Returns the next room an actor should step into to reach `goal` by the shortest open route.

    A breadth-first search over adjacent locations, skipping doors the actor cannot pass.
    Returns None when the actor is already at `goal` or no open route exists. Equal-length
    routes are broken by taking the lower location id.
    """
    start = world.actors[actor_id].location
    first_step_toward: dict[str, str] = {start: start}
    frontier = [start]
    while frontier and goal not in first_step_toward:
        next_frontier: list[str] = []
        for here in frontier:
            reachable = [
                there
                for there in sorted(world.locations[here].adjacent)
                if there not in first_step_toward and route_step_allowed(world, actor_id, here, there)
            ]
            for there in reachable:
                first_step_toward[there] = there if here == start else first_step_toward[here]
                next_frontier.append(there)
        frontier = next_frontier
    first_step = first_step_toward.get(goal)
    return first_step if first_step != start else None


def cell_door(world: World) -> Door | None:
    """Returns the door of the isolation cell where detainees are held, or None if the map has none.

    It is the door marked `cell: true`; the location on its `b` side is the cell.
    """
    return next((d for d in sorted(world.doors.values(), key=lambda d: d.id) if d.cell), None)


def owed_favour(world: World, creditor: str, debtor: str) -> str | None:
    """Returns the id of the oldest unspent favour the debtor owes the creditor, or None."""
    return next(
        (
            favour.id
            for favour in sorted(world.favours.values(), key=lambda favour: favour.id)
            if favour.creditor == creditor and favour.debtor == debtor and not favour.spent
        ),
        None,
    )


def has_ability(world: World, actor_id: str, ability_id: str, unlocked_only: bool = True) -> bool:
    """Checks whether the actor holds an ability card.

    Reveal powers start locked and unlock when the holder confesses their secret. By default only
    unlocked abilities count; pass `unlocked_only=False` to count locked ones too.
    """
    return any(
        a.ability_id == ability_id and (a.unlocked or not unlocked_only) for a in world.actors[actor_id].abilities
    )


def entity_names(world: World) -> dict[str, str]:
    """Returns a map from id to display name for every actor, location and item.

    The topic of a conversation line is found by matching its text against these names.
    """
    return (
        {a.id: a.name for a in world.actors.values()}
        | {loc.id: loc.name for loc in world.locations.values()}
        | {i.id: i.name for i in world.items.values()}
    )
