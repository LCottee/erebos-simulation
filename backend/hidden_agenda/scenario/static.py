"""Builds the start-of-day world directly from scenario content, with no generation step.

Tests and the headless runner use this world as is. The scenario generator also starts from it,
then adds roles, secrets, relationships and the incident night on top.
"""

from typing import Literal

from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.core.models import CommandState
from hidden_agenda.sim.models import (
    AbilityState,
    Actor,
    Camera,
    Container,
    Door,
    Item,
    Location,
    World,
)


def build_world(
    content: ContentBundle, npc_controller: Literal["llm", "script"] = "script"
) -> World:
    """Returns the start-of-day world: every character, the station map and the starting items.

    Args:
        content: The loaded content. Everyone starts at the map's `start_location`.
        npc_controller: Who drives the NPCs: `script` for scripted tests, `llm` for a played run.

    Returns:
        The world at `rules.start_t`, with no station commander set.
    """
    rules = content.tuning.rules
    layout = content.locations
    actors = {
        character.id: Actor(
            id=character.id,
            name=character.name,
            controller="human" if character.player else npc_controller,
            seat_order=character.seat_order,
            location=layout.start_location,
            access=set(character.access),
            item_limit=character.item_limit,
            traits=character.traits,
            skills=character.skills,
            abilities=[
                AbilityState(ability_id=ability.ability_id, uses_left=ability.uses)
                for ability in character.abilities
            ],
        )
        for character in content.characters.values()
    }
    return World(
        t=rules.start_t,
        deadline_t=rules.deadline_t,
        actors=actors,
        locations={location.id: Location(**location.model_dump()) for location in layout.locations},
        doors={door.id: Door(**door.model_dump()) for door in layout.doors},
        cameras={
            camera.id: Camera(
                id=camera.id, location=camera.location, label=camera.label, online=camera.online
            )
            for camera in layout.cameras
        },
        containers={
            container.id: Container(
                id=container.id,
                location=container.location,
                required_access=container.required_access,
            )
            for container in layout.containers
        },
        items={
            item.id: Item(
                id=item.id,
                kind=item.kind,
                name=item.name,
                holder=item.holder,
                concealment=item.concealment,
                properties=list(item.properties),
                tags=set(item.tags),
            )
            for item in content.items.values()
        },
        command=CommandState(commander=None),
    )
