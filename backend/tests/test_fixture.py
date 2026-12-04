"""Tests that the committed minimal scenario fixture matches the golden world and can be played."""

import asyncio

from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance
from tests.builders import content, golden_world, load_fixture


def test_fixture_matches_golden_world() -> None:
    """The world stored in `scenario_min.yaml` equals the world the golden builder makes."""
    assert load_fixture("scenario_min").world == golden_world()


def test_a_run_started_from_the_fixture_advances_the_clock() -> None:
    """A run started from the fixture advances game time by exactly the requested 30 minutes."""
    fixture = load_fixture("scenario_min")
    ctx = new_run(content(), fixture.world, seed=1, incident=fixture.incident)
    start = ctx.state.world.t

    asyncio.run(advance(ctx, 30))

    assert ctx.state.world.t == start + 30
    
