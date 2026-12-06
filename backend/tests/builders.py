"""Shared test helpers: loads the real content, builds worlds, and sets up the golden scenario.

The golden scenario is a fixed seed plus a short script in which Reyes plants Hale's glove in the
cold-store freezer, accuses Hale to Quinlan, and Quinlan goes and finds the glove.
"""

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel

from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.core.models import ActionParams, Proposal, Proposition, PublicIncident
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import ScriptStep
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.scenario.models import Fixture
from hidden_agenda.scenario.static import build_world
from hidden_agenda.sim.models import World

CONTENT_ROOT = Path(__file__).resolve().parents[2] / "content"
GOLDEN_SEED = 5
INCIDENT = PublicIncident(
    id="incident:pair",
    item="item:sample_erb7",
    scene="loc:cold_store",
    window_from=120,
    window_to=240,
)


@lru_cache(maxsize=1)
def content() -> ContentBundle:
    """Loads the repository's real content files once and returns the cached bundle."""
    return load_content(CONTENT_ROOT)


class WorldBuilder(BaseModel):
    """Builds a start-of-day world and moves things around before the run starts."""

    world: World

    @classmethod
    def start(cls) -> "WorldBuilder":
        """Create a builder with the normal start-of-day world."""
        return cls(world=build_world(content()))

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

    def only_keycard(self, item: str) -> "WorldBuilder":
        """Remove every keycard from the world except the specified one."""
        self.world.items = {
            item_id: state
            for item_id, state in self.world.items.items()
            if state.kind != "keycard" or item_id == item
        }
        return self

    def access(self, actor_id: str, access_tag: str) -> "WorldBuilder":
        """Give an actor one access tag."""
        self.world.actors[actor_id].access = self.world.actors[actor_id].access | {access_tag}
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
    return (
        WorldBuilder.start()
        .at("char:reyes", "loc:cold_store")
        .give("item:glove_hale", "char:reyes")
        .access("char:reyes", "science")
        .at("char:quinlan", "loc:corridor_a")
        .at("char:hale", "loc:quarters")
        .at("char:player", "loc:control")
        .build()
    )


def golden_scripts() -> list[ScriptStep]:
    """Return the scripted actions for the golden replay run."""
    accusation = Proposition(
        subject="char:hale",
        predicate="took",
        object="item:sample_erb7",
    )
    return [
        ScriptStep(
            at_t=365,
            actor="char:reyes",
            def_id="plant_item",
            params=ActionParams(
                item="item:glove_hale",
                container="cont:cold_store_freezer",
            ),
        ),
        ScriptStep(
            at_t=370,
            actor="char:reyes",
            def_id="move",
            params=ActionParams(location="loc:corridor_a"),
        ),
        ScriptStep(
            at_t=375,
            actor="char:reyes",
            def_id="converse",
            params=ActionParams(
                target="char:quinlan",
                choice="in_person",
                claims=[accusation],
            ),
        ),
        ScriptStep(
            at_t=380,
            actor="char:quinlan",
            def_id="move",
            params=ActionParams(location="loc:cold_store"),
        ),
        ScriptStep(
            at_t=385,
            actor="char:quinlan",
            def_id="search",
        ),
        ScriptStep(
            at_t=405,
            actor="char:quinlan",
            def_id="inspect",
            params=ActionParams(item="item:glove_hale"),
        ),
    ]


def golden_run(seed: int = GOLDEN_SEED) -> RunContext:
    """Starts a new run of the golden scenario with its script and the public incident."""
    return new_run(
        content(),
        golden_world(),
        seed,
        scripts=golden_scripts(),
        incident=INCIDENT,
    )


def load_fixture(name: str) -> Fixture:
    """Load one YAML fixture from the test fixture directory."""
    path = Path(__file__).resolve().parent / "fixtures" / f"{name}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Fixture.model_validate(data)
