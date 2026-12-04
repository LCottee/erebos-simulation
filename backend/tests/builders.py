"""Shared test builders for the Hidden Agenda backend."""

from pathlib import Path

import yaml

from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.core.models import ActionParams, Proposition, Proposal, PublicIncident
from hidden_agenda.runtime.models import ScriptStep
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.scenario.models import Fixture
from hidden_agenda.scenario.static import build_world
from hidden_agenda.sim.models import World

CONTENT_ROOT = Path(__file__).resolve().parents[2] / "content"
INCIDENT = PublicIncident(
    id="incident:pair",
    item="item:sample_erb7",
    scene="loc:cold_store",
    window_from=120,
    window_to=240,
)


def content() -> ContentBundle:
    """Load the real content bundle for tests."""
    return load_content(CONTENT_ROOT)


class WorldBuilder:
    """Build a small test world by starting from the station and changing facts."""

    def __init__(self) -> None:
        self.world = build_world(content())

    @classmethod
    def start(cls) -> "WorldBuilder":
        """Create a builder with the normal start-of-day world."""
        return cls()

    def at(self, actor_id: str, location_id: str) -> "WorldBuilder":
        """Place an actor at a location."""
        self.world.actors[actor_id].location = location_id
        return self

    def give(
        self,
        item_id: str,
        holder_id: str,
        concealment: int = 0,
    ) -> "WorldBuilder":
        """Move an item to an actor or container."""
        item = self.world.items[item_id]
        item.holder = holder_id
        item.concealment = concealment
        return self

    def access(self, actor_id: str, access_tag: str) -> "WorldBuilder":
        """Give an actor one access tag."""
        self.world.actors[actor_id].access.add(access_tag)
        return self

    def build(self) -> World:
        """Return the built world."""
        return self.world


def proposal(
    actor: str,
    def_id: str,
    **params: object,
) -> Proposal:
    """Build a test proposal."""
    action_params = ActionParams.model_validate(params)
    return Proposal(
        actor=actor,
        def_id=def_id,
        params=action_params,
        intent_id=None,
        rationale=None,
        causes=[],
        source="script",
    )


def golden_world() -> World:
    """Build the committed minimal scenario world."""
    world = build_world(content())
    placements = {
        "char:brandt": "loc:mess",
        "char:hale": "loc:quarters",
        "char:okafor": "loc:mess",
        "char:player": "loc:control",
        "char:quinlan": "loc:corridor_a",
        "char:reyes": "loc:cold_store",
        "char:vahl": "loc:mess",
    }
    for actor_id, location_id in placements.items():
        world.actors[actor_id].location = location_id
    world.actors["char:player"].name = "Comms Officer"
    world.items["item:glove_hale"].holder = "char:reyes"
    world.items["item:sample_erb7"].holder = "cont:cold_store_freezer"
    return world


def golden_scripts() -> list[ScriptStep]:
    """Return the scripted actions for the golden replay run."""
    claim = Proposition(
        subject="char:hale",
        predicate="is_culprit_of",
        object=INCIDENT.id,
    )
    return [
        ScriptStep(
            at_t=360,
            actor="char:reyes",
            def_id="plant_item",
            params=ActionParams(
                item="item:glove_hale",
                container="cont:cold_store_freezer",
            ),
        ),
        ScriptStep(
            at_t=365,
            actor="char:reyes",
            def_id="public_statement",
            params=ActionParams(
                text="Hale took the sample.",
                claims=[claim],
            ),
        ),
    ]


def golden_run() -> RunContext:
    """Create the golden replay run context."""
    return new_run(
        content(),
        golden_world(),
        seed=3,
        scripts=golden_scripts(),
        incident=INCIDENT,
    )


def load_fixture(name: str) -> Fixture:
    """Load one YAML fixture from the test fixture directory."""
    path = Path(__file__).resolve().parent / "fixtures" / f"{name}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Fixture.model_validate(data)